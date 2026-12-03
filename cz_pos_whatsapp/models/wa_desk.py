# -*- coding: utf-8 -*-
"""cz.pos.wa.desk — the only door between the POS panel and WhatsApp.

Every public method starts with _cz_guard(): Kakao Hattı group, read access to
the POS, conversation on one of the POS's accounts (never a loyalty bot
account). Only after the guard do we switch to sudo.
"""
import logging
import time
from datetime import datetime, timedelta

import pytz
from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import AccessError, UserError

from . import wa_text
from .wa_thread import MEDIA_LABELS, media_kind

_logger = logging.getLogger(__name__)

TZ = pytz.timezone("Europe/Istanbul")
GROUP_XMLID = "cz_pos_whatsapp.group_wa_desk"
COLLISION_SECONDS = 60
HOLD_MINUTES = 5
ACTIVE_HOURS = 48  # the list shows what is waiting now + what moved in the last two days
MAX_TEXT = 4096
_PRODUCT_CACHE = {}  # (db, config_id) -> (timestamp, [{"id", "names", "name", "price"}])
PRODUCT_CACHE_TTL = 300

MSG = {
    "no_group": "Kakao Hattı yetkiniz yok.",
    "no_config": "Bu kasa bulunamadı.",
    "no_account": "Bu kasada Kakao Hattı kapalı.",
    "no_channel": "Bu konuşma bu kasaya ait değil.",
    "empty": "Boş mesaj gönderilemez.",
    "too_long": "Mesaj çok uzun (en fazla 4096 karakter).",
    "placeholder": "Mesajda doldurulmamış alan var: %s",
    "mode_off": "Kakao Hattı gönderimi kapalı (yalnız okuma). Yönetici ayarlardan açabilir.",
    "mode_test": "Test modunda yalnız test numaralarına yazılabilir.",
    "window": "24 saatlik pencere kapandı. Bu misafire şimdilik telefondan yazın.",
    "hold_used": "Beklet bu turda bir kez kullanıldı. Lütfen misafire cevap yazın.",
    "send_failed": "Gönderilemedi · Tekrar dene",
}


class CzPosWaDesk(models.AbstractModel):
    _name = "cz.pos.wa.desk"
    _description = "Kakao Hattı — POS WhatsApp desk (RPC entry points)"

    # ------------------------------------------------------------------ guard
    @api.model
    def _cz_guard(self, config_id, channel_id=None):
        """(config, channel) — raise AccessError unless this user may use Kakao Hattı on this POS/conversation."""
        if not self.env.user.has_group(GROUP_XMLID):
            raise AccessError(MSG["no_group"])
        try:
            config = self.env["pos.config"].browse(int(config_id)).exists()
        except (TypeError, ValueError):
            config = self.env["pos.config"]
        if not config:
            raise AccessError(MSG["no_config"])
        if hasattr(config, "check_access"):
            config.check_access("read")
        else:  # pragma: no cover — older API
            config.check_access_rights("read")
            config.check_access_rule("read")
        config = config.sudo()
        accounts = config._cz_wa_allowed_accounts()
        if not accounts:
            raise AccessError(MSG["no_account"])
        channel = self.env["discuss.channel"]
        if channel_id is not None:
            try:
                channel = self.env["discuss.channel"].sudo().browse(int(channel_id)).exists()
            except (TypeError, ValueError):
                channel = self.env["discuss.channel"]
            if (not channel or channel.channel_type != "whatsapp"
                    or "wa_account_id" not in channel._fields or channel.wa_account_id not in accounts):
                raise AccessError(MSG["no_channel"])
        return config, channel, accounts

    @api.model
    def _cz_thread(self, channel):
        return self.env["cz.pos.wa.thread"].sudo()._cz_get_or_create(channel)

    @staticmethod
    def _now_str():
        return fields.Datetime.to_string(fields.Datetime.now())

    @staticmethod
    def _today_start_utc():
        local = datetime.now(TZ)
        start = TZ.localize(datetime(local.year, local.month, local.day))
        return start.astimezone(pytz.utc).replace(tzinfo=None)

    def _cz_members(self, phones):
        phones = [p for p in phones if p]
        if not phones or "cz.loyalty.member" not in self.env:
            return {}
        members = self.env["cz.loyalty.member"].sudo().search([("phone", "in", phones)])
        return {m.phone: m for m in members}

    @staticmethod
    def _cz_reactions(message):
        """Emoji reactions on a message (customer ❤️ / shop 👍), in order, without repeats."""
        seen = []
        for reaction in (message.sudo().reaction_ids if "reaction_ids" in message._fields else []):
            if reaction.content and reaction.content not in seen:
                seen.append(reaction.content)
        return seen

    def _cz_member_of_partner(self, channel, partner):
        """Wallet of a guest who hides their number (WhatsApp username): by the conversation's
        partner, else by the guest's BSUID on this account."""
        if "cz.loyalty.member" not in self.env:
            return False
        Member = self.env["cz.loyalty.member"].sudo()
        member = Member.search([("partner_id", "=", partner.id)], limit=1)
        if not member and "wa_bsuid" in partner._fields and "wa_bsuid" in Member._fields:
            bsuid = partner.sudo().with_context(whatsapp_account_id=channel.wa_account_id.id).wa_bsuid
            if bsuid:
                member = Member.search([("wa_bsuid", "=", bsuid)], limit=1)
        return member

    # ------------------------------------------------------------------ list
    @api.model
    def list_threads(self, config_id, flt="active", search="", offset=0, limit=30):
        config, _channel, accounts = self._cz_guard(config_id)
        Thread = self.env["cz.pos.wa.thread"].sudo()
        base = [("account_id", "in", accounts.ids)]
        domain = list(base)
        search = (search or "").strip()
        if search:
            digits = "".join(c for c in search if c.isdigit())
            terms = [("guest_name", "ilike", search), ("preview", "ilike", search)]
            if len(digits) >= 3:
                terms.append(("phone", "ilike", digits[-10:]))
            domain += ["|"] * (len(terms) - 1) + terms
        elif flt == "waiting":
            domain += Thread._cz_waiting_domain()
        limit = max(1, min(int(limit or 30), 100))
        offset = max(0, int(offset or 0))
        order = "last_activity_at desc, id desc"
        if not search and flt not in ("waiting", "all"):
            # «active»: every guest who is really waiting now comes first (never cut off by the limit), then
            # what moved in the last 48 h (answered today, old unanswered = «Eski»).
            waiting_rows = Thread.search(base + Thread._cz_waiting_domain(), limit=limit, order=order) if not offset else Thread
            since = fields.Datetime.now() - timedelta(hours=ACTIVE_HOURS)
            rest_domain = base + [("last_activity_at", ">=", since)]
            if not offset:
                rest_domain.append(("id", "not in", waiting_rows.ids))
            else:
                rest_domain += ["!", "&", "&"] + Thread._cz_waiting_domain()
            room = max(1, limit - len(waiting_rows))
            rest = Thread.search(rest_domain, offset=offset, limit=room + 1, order=order)
            has_more = len(rest) > room
            threads = waiting_rows + rest[:room]
        else:
            threads = Thread.search(domain, offset=offset, limit=limit + 1, order=order)
            has_more = len(threads) > limit
            threads = threads[:limit]
        members = self._cz_members(threads.mapped("phone"))
        states = threads._cz_last_out_states()
        previews = threads._cz_out_previews()
        unread = threads._cz_unread_counts()
        # the badge counts only guests who are really waiting now (see wa_text.wait_status)
        waiting = Thread.search_count(base + Thread._cz_waiting_domain())
        today = Thread.search_count(base + [("last_in_at", ">=", self._today_start_utc())])
        return {
            "threads": [t._cz_thread_dict(member=members.get(t.phone), out_state=states.get(t.id, ""),
                                          out_preview=previews.get(t.id, ""), unread=unread.get(t.id, 0))
                        for t in threads],
            "has_more": has_more,
            "counts": {"waiting": waiting, "today": today},
            "server_now": self._now_str(),
        }

    # ------------------------------------------------------------------ conversation
    @api.model
    def read_messages(self, config_id, channel_id, before_id=0, limit=40):
        config, channel, _accounts = self._cz_guard(config_id, channel_id)
        Thread = self.env["cz.pos.wa.thread"].sudo()
        thread = self._cz_thread(channel)
        limit = max(1, min(int(limit or 40), 100))
        domain = [("model", "=", "discuss.channel"), ("res_id", "=", channel.id),
                  ("message_type", "in", ("whatsapp_message", "comment"))]
        if before_id:
            domain.append(("id", "<", int(before_id)))
        messages = self.env["mail.message"].sudo().search(domain, order="id desc", limit=limit + 1)
        has_more = len(messages) > limit
        # shown in the order they were written (a late delivery keeps its WhatsApp time)
        messages = messages[:limit].sorted(lambda m: (m.date or m.create_date, m.id))
        sent = {s.mail_message_id.id: s.employee_label for s in
                self.env["cz.pos.wa.sent"].sudo().search([("mail_message_id", "in", messages.ids)])}
        internal_ids = Thread._cz_internal_partner_ids()
        root = self.env.ref("base.partner_root", raise_if_not_found=False)
        account = channel.wa_account_id
        notify_ids = set(account.notify_user_ids.partner_id.ids) if "notify_user_ids" in account._fields else set()
        out = []
        for m in messages:
            wa = m.wa_message_ids[:1] if "wa_message_ids" in m._fields else False
            wa_tpl = bool(wa and "wa_template_id" in wa._fields and wa.wa_template_id)
            direction, kind, label = Thread._cz_classify(
                channel, m.author_id.id, wa_type=wa.message_type if wa else None, wa_template=wa_tpl,
                sent_label=sent.get(m.id), internal_ids=internal_ids, root_id=root.id if root else 0,
                notify_ids=notify_ids)
            text = Thread._cz_message_text(m)
            atts = []
            for att in m.attachment_ids:
                mk = media_kind(att.mimetype, att.name)
                atts.append({"id": att.id, "name": att.name or "", "mimetype": att.mimetype or "", "kind": mk,
                             "label": MEDIA_LABELS.get(mk, "Dosya"),
                             "url": "/cz_pos_whatsapp/media/%s?config_id=%s" % (att.id, config.id)})
            out.append({
                "id": m.id,
                "date": fields.Datetime.to_string(m.date) if m.date else False,
                "dir": direction,
                "kind": kind,
                "label": label,
                "text": text,
                "attachments": atts,
                "wa_state": (wa.state if wa else "") or "",
                "wa_error": ((wa.failure_reason or "") if wa and "failure_reason" in wa._fields else "")[:200],
                "tags": wa_text.classify(text) if direction == "in" and text else [],
                "closer": bool(direction == "in" and text and wa_text.is_closer(text)),
                "reactions": self._cz_reactions(m),
            })
        return {"messages": out, "has_more": has_more, "thread": thread._cz_thread_dict(),
                "server_now": self._now_str()}

    @api.model
    def mark_seen(self, config_id, channel_id, msg_id):
        _config, channel, _accounts = self._cz_guard(config_id, channel_id)
        thread = self._cz_thread(channel)
        msg_id = int(msg_id or 0)
        if msg_id > (thread.desk_seen_msg_id or 0):
            thread.desk_seen_msg_id = msg_id
        return True

    @api.model
    def set_stage(self, config_id, channel_id, stage):
        _config, channel, _accounts = self._cz_guard(config_id, channel_id)
        if stage not in dict(self.env["cz.pos.wa.thread"]._fields["stage"].selection):
            raise UserError("Geçersiz durum.")
        thread = self._cz_thread(channel)
        vals = {"stage": stage, "handled_by": self.env.user.name}
        if stage in ("tamam", "yoksay"):
            vals.update({"unanswered": False, "wait_since": False, "hold_until": False})
        thread.write(vals)
        thread._cz_notify()
        return thread._cz_thread_dict()

    @api.model
    def quick_replies(self, config_id):
        config = self._cz_guard(config_id)[0]
        return self.env["cz.pos.wa.quick.reply"]._cz_for_config(config)._cz_dict()

    # ------------------------------------------------------------------ send
    @api.model
    def post_reply(self, config_id, channel_id, text, quick_reply_id=False, employee_name="", kind="free", force=False):
        config, channel, _accounts = self._cz_guard(config_id, channel_id)
        thread = self._cz_thread(channel)
        text = (text or "").replace("\r\n", "\n").strip()
        if not text:
            return {"ok": False, "error": MSG["empty"]}
        if len(text) > MAX_TEXT:
            return {"ok": False, "error": MSG["too_long"]}
        left = wa_text.unresolved_placeholders(text)
        if left:
            return {"ok": False, "error": MSG["placeholder"] % ", ".join(left)}
        mode = config.cz_wa_send_mode or "test"
        if mode == "off":
            return {"ok": False, "error": MSG["mode_off"]}
        if mode != "live":
            from odoo.addons.cz_loyalty.models.tools import normalize_phone
            phone = normalize_phone(channel.whatsapp_number)
            if not phone or phone not in config._cz_wa_test_phone_set():
                return {"ok": False, "error": MSG["mode_test"], "blocked": "test"}
        valid_until = channel.whatsapp_channel_valid_until if "whatsapp_channel_valid_until" in channel._fields else False
        if not valid_until or valid_until <= fields.Datetime.now():
            return {"ok": False, "error": MSG["window"], "blocked": "window"}
        if kind == "beklet" and thread.hold_used:
            return {"ok": False, "error": MSG["hold_used"]}
        if not force and thread.last_out_at and thread.last_out_kind != "pos":
            age = (fields.Datetime.now() - thread.last_out_at).total_seconds()
            if 0 <= age < COLLISION_SECONDS:
                return {"ok": False, "collision": True, "seconds": int(age),
                        "error": "%s %s sn önce cevap verildi" % (thread.last_out_label or "Telefondan", int(age))}
        label = (employee_name or self.env.user.name or "Kasa").strip().split(" ")[0][:30]
        before = {"wait_since": thread.wait_since, "tags": thread.tags, "intent": thread.intent,
                  "unanswered": thread.unanswered}
        body = Markup("<br/>").join(escape(line) for line in text.split("\n"))
        try:
            with self.env.cr.savepoint():
                mail = channel.with_context(cz_wa_sent_label=label).message_post(
                    body=body, message_type="whatsapp_message", subtype_xmlid="mail.mt_comment")
        except (UserError, AccessError) as e:
            return {"ok": False, "error": "%s: %s" % (MSG["send_failed"], e)}
        wa = mail.wa_message_ids.filtered(lambda w: w.message_type == "outbound")[:1] \
            if mail and "wa_message_ids" in mail._fields else False
        ok = not (wa and wa.state == "error")
        error = False
        if not ok:
            error = (wa.failure_reason or "") if "failure_reason" in wa._fields else ""
        qr = self.env["cz.pos.wa.quick.reply"].sudo().browse(int(quick_reply_id)).exists() if quick_reply_id else False
        self.env["cz.pos.wa.sent"].sudo().create({
            "mail_message_id": mail.id if mail else False, "channel_id": channel.id, "config_id": config.id,
            "employee_name": employee_name or False, "employee_label": label,
            "quick_reply_id": qr.id if qr else False, "kind": kind or "free", "ok": ok, "error": error or False,
        })
        # make sure the row reflects the reply even if the hooks were skipped
        try:
            with self.env.cr.savepoint():
                self.env["cz.pos.wa.thread"].sudo().with_context(cz_wa_sent_label=label)._cz_note_message(channel, mail)
        except Exception:  # noqa: BLE001
            _logger.exception("cz_pos_whatsapp: thread update after reply failed")
        thread.invalidate_recordset()
        if kind == "beklet" and before["unanswered"]:
            # Beklet answers politely but the guest is still waiting: keep the timer, neutral colour for 5 min.
            thread.write({"unanswered": True, "wait_since": before["wait_since"], "tags": before["tags"],
                          "intent": before["intent"], "hold_used": True,
                          "hold_until": fields.Datetime.now() + timedelta(minutes=HOLD_MINUTES)})
            thread._cz_notify()
        elif not thread.handled_by or thread.handled_by != label:
            thread.handled_by = label
        return {"ok": ok, "error": (MSG["send_failed"] + (": " + error if error else "")) if not ok else False,
                "message_id": mail.id if mail else False, "thread": thread._cz_thread_dict()}

    # ------------------------------------------------------------------ guest context (loyalty, last orders)
    @api.model
    def guest_context(self, config_id, channel_id):
        _config, channel, _accounts = self._cz_guard(config_id, channel_id)
        thread = self._cz_thread(channel)
        res = {"member": False, "orders": [], "partner": False}
        partner = channel.whatsapp_partner_id if "whatsapp_partner_id" in channel._fields else False
        if partner:
            res["partner"] = {"id": partner.id, "name": partner.name or "", "street": partner.street or ""}
        try:
            member = self._cz_members([thread.phone]).get(thread.phone)
            if not member and partner:
                member = self._cz_member_of_partner(channel, partner)
            if member:
                cfg = self.env["cz.loyalty.config"].sudo().get()
                small = member.beans < cfg.small_at
                target = cfg.small_at if small else cfg.cycle_len
                dish = (cfg.reward_small_dish if small else cfg.reward_big_dish) or ""
                rewards = []
                for r in member.reward_ids.filtered(lambda r: r.state == "issued"):
                    rdish = (cfg.reward_small_dish if r.kind == "small" else cfg.reward_big_dish) or ""
                    rewards.append({"gift": dict(r._fields["kind"].selection).get(r.kind, ""), "dish": rdish,
                                    "last4": (r.token or "")[-4:],
                                    "expires": fields.Datetime.to_string(r.expires_at) if r.expires_at else False})
                res["member"] = {"name": member.name or "", "beans": member.beans,
                                 "left": max(target - member.beans, 0), "next_dish": dish, "rewards": rewards}
        except Exception:  # noqa: BLE001 — loyalty is a bonus line, never an error
            _logger.exception("cz_pos_whatsapp: loyalty context failed")
        try:
            partner_ids = set([partner.id] if partner else [])
            if thread.phone:
                tail = thread.phone[-10:]
                partner_ids |= set(self.env["res.partner"].sudo().search(
                    ["|", ("mobile", "like", tail), ("phone", "like", tail)], limit=5).ids)
            if partner_ids:
                orders = self.env["pos.order"].sudo().search(
                    [("partner_id", "in", list(partner_ids)), ("state", "not in", ("cancel", "draft"))],
                    order="date_order desc", limit=3)
                now = fields.Datetime.now()
                for o in orders:
                    items = ", ".join("%g× %s" % (l.qty, l.product_id.display_name) for l in o.lines[:4])
                    res["orders"].append({"ref": o.pos_reference or o.name, "date": fields.Datetime.to_string(o.date_order),
                                          "days": (now - o.date_order).days if o.date_order else 0,
                                          "amount": o.amount_total, "items": items, "branch": o.config_id.name or ""})
        except Exception:  # noqa: BLE001
            _logger.exception("cz_pos_whatsapp: last orders failed")
        return res

    # ------------------------------------------------------------------ Sepete Dök
    @api.model
    def _cz_product_rows(self, config):
        key = (self.env.cr.dbname, config.id)
        hit = _PRODUCT_CACHE.get(key)
        if hit and time.time() - hit[0] < PRODUCT_CACHE_TTL:
            return hit[1]
        Product = self.env["product.product"].sudo()
        try:
            domain = config._get_available_product_domain()
        except Exception:  # noqa: BLE001
            domain = [("available_in_pos", "=", True), ("sale_ok", "=", True)]
            if getattr(config, "limit_categories", False) and getattr(config, "iface_available_categ_ids", False):
                domain.append(("pos_categ_ids", "in", config.iface_available_categ_ids.ids))
        products = Product.search(domain, limit=3000)
        langs = ["en_US"]
        if self.env["res.lang"].sudo().search_count([("code", "=", "tr_TR"), ("active", "=", True)]):
            langs.append("tr_TR")
        names = {p.id: [] for p in products}
        for lang in langs:
            for p in products.with_context(lang=lang):
                names[p.id] += [p.name, p.display_name]
                if "short_name" in p._fields and p.short_name:
                    names[p.id].append(p.short_name)
        rows = [{"id": p.id, "names": [n for n in names[p.id] if n], "name": p.display_name,
                 "price": p.lst_price} for p in products]
        _PRODUCT_CACHE[key] = (time.time(), rows)
        return rows

    @api.model
    def _cz_index(self, config):
        rows = self._cz_product_rows(config)
        aliases = self.env["cz.pos.wa.alias"].sudo().search(
            ["|", ("config_id", "=", config.id), ("config_id", "=", False)])
        alias_rows = [{"key": a.key, "product_id": a.product_id.id, "confirmed": a.confirmed} for a in aliases if a.key]
        return wa_text.ProductIndex(rows, alias_rows), {r["id"]: r for r in rows}

    @api.model
    def parse_order(self, config_id, channel_id, message_ids=None):
        config, channel, _accounts = self._cz_guard(config_id, channel_id)
        Thread = self.env["cz.pos.wa.thread"].sudo()
        msgs = self.env["mail.message"].sudo().search(
            [("model", "=", "discuss.channel"), ("res_id", "=", channel.id),
             ("message_type", "in", ("whatsapp_message", "comment"))], order="id desc", limit=40).sorted("id")
        internal_ids = Thread._cz_internal_partner_ids()
        root = self.env.ref("base.partner_root", raise_if_not_found=False)
        sent_ids = set(self.env["cz.pos.wa.sent"].sudo().search([("mail_message_id", "in", msgs.ids)]).mapped("mail_message_id").ids)
        guest = []
        for m in msgs:
            direction, _kind, _label = Thread._cz_classify(
                channel, m.author_id.id, sent_label="x" if m.id in sent_ids else None,
                internal_ids=internal_ids, root_id=root.id if root else 0)
            if direction == "in":
                guest.append(m)
            elif not message_ids:
                guest = []  # by default: every guest message since our last reply
        if message_ids:
            wanted = {int(i) for i in message_ids}
            guest = [m for m in guest if m.id in wanted]
        text = "\n".join(Thread._cz_message_text(m) for m in guest)
        index, by_id = self._cz_index(config)
        res = wa_text.parse_order(text, index)
        for line in res["lines"]:
            for c in line["candidates"]:
                row = by_id.get(c["product_id"], {})
                c["name"] = row.get("name", "")
                c["price"] = row.get("price", 0.0)
        partner = channel.whatsapp_partner_id if "whatsapp_partner_id" in channel._fields else False
        if not res["address"] and partner and partner.street:
            res["address_saved"] = ", ".join(p for p in (partner.street, partner.street2) if p)
        res["text"] = text
        res["message_ids"] = [m.id for m in guest]
        res["payment_label"] = wa_text.PAYMENT_LABELS.get(res["payment"] or "", "")
        return res

    @api.model
    def learn_alias(self, config_id, key, product_id):
        config, _channel, _accounts = self._cz_guard(config_id)
        product = self.env["product.product"].sudo().browse(int(product_id)).exists()
        key = wa_text.alias_key(key or "")
        if not product or not key or len(key) > 80:
            return {"ok": False}
        alias = self.env["cz.pos.wa.alias"].sudo()._cz_learn(key, product, config)
        return {"ok": bool(alias), "confirmed": bool(alias and alias.confirmed), "key": key,
                "product_name": product.display_name}

    @api.model
    def prepare_order_partner(self, config_id, channel_id, address=""):
        """Partner of the guest for the new order (the conversation's partner, or found/created by phone)."""
        _config, channel, _accounts = self._cz_guard(config_id, channel_id)
        thread = self._cz_thread(channel)
        Partner = self.env["res.partner"].sudo()
        partner = channel.whatsapp_partner_id if "whatsapp_partner_id" in channel._fields else Partner
        if not partner and thread.phone:
            tail = thread.phone[-10:]
            partner = Partner.search(["|", ("mobile", "like", tail), ("phone", "like", tail)], limit=1)
            if not partner:
                partner = Partner.create({"name": thread.guest_name or thread.phone, "mobile": thread.phone,
                                          "company_id": False})
        address = (address or "").strip()[:250]
        if partner and address and not partner.street:
            try:
                with self.env.cr.savepoint():
                    partner.street = address
            except Exception:  # noqa: BLE001
                _logger.info("cz_pos_whatsapp: could not save the address on partner %s", partner.id)
        return {"partner_id": partner.id or False, "name": partner.name or "", "phone": thread.phone or ""}

    @api.model
    def log_order(self, config_id, channel_id, order_ref="", employee_name=""):
        _config, channel, _accounts = self._cz_guard(config_id, channel_id)
        thread = self._cz_thread(channel)
        now = fields.Datetime.now()
        start = thread.wait_since or thread.last_in_at
        thread.write({
            "order_created_at": now,
            "order_delay_sec": int((now - start).total_seconds()) if start else 0,
            "order_ref": (order_ref or "")[:64],
            "order_count": (thread.order_count or 0) + 1,
            "stage": "sipariste",
            "handled_by": (employee_name or self.env.user.name or "")[:64],
        })
        thread._cz_notify()
        return thread._cz_thread_dict()
