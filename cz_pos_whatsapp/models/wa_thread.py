# -*- coding: utf-8 -*-
"""cz.pos.wa.thread — one row per guest WhatsApp conversation, kept up to date live.

The row holds what the cashier list needs (waiting or answered, since when, tags,
preview, 24 h window, stage) so the panel never scans mail_message. It is
updated from discuss.channel.message_post (inbound, POS replies, phone echoes)
with a fallback on whatsapp.message.create (history import writes directly),
and rebuilt from history at install.
"""
import logging
from datetime import timedelta

from odoo import api, fields, models
from odoo.tools import html2plaintext

from . import wa_text

_logger = logging.getLogger(__name__)

BUS_TYPE = "cz_pos_whatsapp/thread"
LIVE_MINUTES = 15  # older messages (history, late webhooks) update the row but never ring the bell
STAGES = [("yeni", "Yeni"), ("bekliyor", "Bekliyor"), ("sipariste", "Siparişte"), ("tamam", "Tamam"), ("yoksay", "Yok say")]


def media_kind(mimetype, name=""):
    m = (mimetype or "").lower()
    if m.startswith("image/webp") and "sticker" in (name or "").lower():
        return "sticker"
    if m.startswith("image/"):
        return "image"
    if m.startswith("audio/"):
        return "audio"
    if m.startswith("video/"):
        return "video"
    return "file"


MEDIA_LABELS = {"image": "Fotoğraf", "audio": "Sesli mesaj", "video": "Video", "file": "Dosya", "sticker": "Çıkartma"}


class CzPosWaThread(models.Model):
    _name = "cz.pos.wa.thread"
    _description = "Kakao Hattı conversation"
    _order = "last_activity_at desc, id desc"
    _rec_name = "display_label"

    channel_id = fields.Many2one("discuss.channel", required=True, ondelete="cascade", index=True)
    account_id = fields.Many2one("whatsapp.account", index=True, ondelete="set null")
    phone = fields.Char(index=True, help="Normalised +90XXXXXXXXXX")
    partner_id = fields.Many2one("res.partner", ondelete="set null")
    guest_name = fields.Char()
    display_label = fields.Char(compute="_compute_display_label")
    last_in_at = fields.Datetime()
    last_in_msg_id = fields.Integer()
    last_out_at = fields.Datetime()
    last_out_kind = fields.Selection(
        [("pos", "Kasa"), ("phone", "Telefon"), ("auto", "Otomatik"), ("odoo", "Odoo")])
    last_out_label = fields.Char()
    last_activity_at = fields.Datetime(index=True)
    last_msg_id = fields.Integer(help="Last mail.message folded into this row (idempotency)")
    unanswered = fields.Boolean(
        index=True,
        help="The last real message is the guest's and not a closer. It ALARMS (list «Bekleyen», badge, timer) "
             "only while that message is inside the 24 h window: see _cz_waiting_domain / wa_text.wait_status.")
    last_out_question = fields.Boolean(
        help="Our last message asked the guest something: a lone «evet» / «hayır» after it is an answer, not a closer")
    wait_since = fields.Datetime(help="First unanswered guest message (timers count from here)")
    hold_until = fields.Datetime(help="Beklet: timer colour stays neutral until then")
    hold_used = fields.Boolean(help="Beklet already used in this waiting round")
    preview = fields.Char()
    tags = fields.Char(help="Comma separated tag codes, strongest first")
    intent = fields.Char(help="Strongest tag")
    desk_seen_msg_id = fields.Integer()
    stage = fields.Selection(STAGES, default="yeni", index=True)
    handled_by = fields.Char()
    # metrics (DESIGN §1): first inbound of the round → first human reply → order created
    reply_delay_sec = fields.Integer(string="Last reply delay (s)")
    order_created_at = fields.Datetime()
    order_delay_sec = fields.Integer(string="Message → order (s)")
    order_ref = fields.Char()
    order_count = fields.Integer()

    _sql_constraints = [("channel_uniq", "unique(channel_id)", "One Kakao Hattı row per conversation.")]

    @api.depends("guest_name", "phone")
    def _compute_display_label(self):
        for t in self:
            t.display_label = t.guest_name or t.phone or "—"

    # ------------------------------------------------------------------ classification
    @api.model
    def _cz_internal_partner_ids(self):
        self.env.cr.execute("SELECT DISTINCT partner_id FROM res_users WHERE share IS NOT TRUE AND partner_id IS NOT NULL")
        return {r[0] for r in self.env.cr.fetchall()}

    @api.model
    def _cz_classify(self, channel, author_id, wa_type=None, wa_template=False, sent_label=None,
                     internal_ids=None, root_id=None, notify_ids=None):
        """(dir, kind, label) of a message, decided by its AUTHOR (never by whatsapp.message.message_type:
        coexistence echoes are written by staff but stored as 'inbound')."""
        guest_id = channel.whatsapp_partner_id.id if "whatsapp_partner_id" in channel._fields else False
        if internal_ids is None:
            internal_ids = self._cz_internal_partner_ids()
        if root_id is None:
            root = self.env.ref("base.partner_root", raise_if_not_found=False)
            root_id = root.id if root else 0
        if sent_label:
            return "out", "pos", sent_label  # posted from the POS (checked first: a test guest may be staff)
        if author_id and (author_id == guest_id or (author_id != root_id and author_id not in internal_ids)):
            return "in", "guest", "Misafir"
        if wa_template:
            return "out", "auto", "Otomatik"
        if notify_ids is None:
            account = channel.wa_account_id if "wa_account_id" in channel._fields else False
            notify_ids = set(account.notify_user_ids.partner_id.ids) if account and "notify_user_ids" in account._fields else set()
        if wa_type == "inbound" or not author_id or author_id == root_id or author_id in notify_ids:
            # shop phone typing (echo) or history written from the phone
            return "out", "phone", "Telefondan"
        author = self.env["res.partner"].sudo().browse(author_id)
        return "out", "odoo", (author.name or "Odoo").split(" ")[0]

    @api.model
    def _cz_bot_account_ids(self):
        return set(self.env["pos.config"]._cz_wa_bot_accounts().ids)

    @staticmethod
    def _cz_message_text(message):
        return (html2plaintext(message.body or "") or "").strip()

    # ------------------------------------------------------------------ waiting / stale
    @api.model
    def _cz_window_start(self):
        """Guest messages older than this are outside the 24 h window: «Eski · pencere kapandı», never an alarm."""
        return fields.Datetime.now() - timedelta(hours=wa_text.WINDOW_HOURS)

    @api.model
    def _cz_waiting_domain(self):
        """Really waiting for us NOW: unanswered, not ignored, and the guest wrote inside the 24 h window."""
        return [("unanswered", "=", True), ("stage", "!=", "yoksay"), ("last_in_at", ">", self._cz_window_start())]

    def _cz_wait_status(self):
        """'waiting' | 'stale' | 'answered' (pure rule in wa_text.wait_status + the «Yok say» stage)."""
        self.ensure_one()
        if self.stage == "yoksay":
            return "answered"
        return wa_text.wait_status(
            {"unanswered": self.unanswered, "last_in_at": self.last_in_at, "wait_since": self.wait_since},
            fields.Datetime.now())

    def _cz_last_out_states(self):
        """{thread id: whatsapp state of our LAST message (sent / delivered / read / error)} — one query."""
        ids = [t.last_msg_id for t in self if t.last_msg_id and t.last_msg_id != t.last_in_msg_id]
        if not ids or "whatsapp.message" not in self.env:
            return {}
        try:
            self.env.cr.execute(
                "SELECT mail_message_id, state FROM whatsapp_message WHERE mail_message_id = ANY(%s) ORDER BY id",
                (ids,))
            by_msg = dict(self.env.cr.fetchall())
        except Exception:  # noqa: BLE001 — ticks are a detail, never an error
            _logger.exception("cz_pos_whatsapp: last message states failed")
            return {}
        return {t.id: by_msg.get(t.last_msg_id) or "" for t in self}

    def _cz_out_previews(self):
        """{thread id: text of OUR last message} for the rows whose last message is ours, so the list can show
        it like a messenger («✓✓ Hemen hazırlıyoruz»). One read; a detail, never an error."""
        ids = {t.last_msg_id: t.id for t in self
               if t.last_msg_id and t.last_out_at and t.last_msg_id != t.last_in_msg_id}
        if not ids:
            return {}
        out = {}
        try:
            for m in self.env["mail.message"].sudo().browse(list(ids)).exists():
                text = self._cz_message_text(m)
                if not text and m.attachment_ids:
                    att = m.attachment_ids[:1]
                    text = MEDIA_LABELS.get(media_kind(att.mimetype, att.name), "Dosya")
                out[ids[m.id]] = (text or "")[:160]
        except Exception:  # noqa: BLE001
            _logger.exception("cz_pos_whatsapp: last message previews failed")
            return {}
        return out

    def _cz_unread_counts(self):
        """{thread id: guest messages the desk has not opened yet} — only the guest's last run (a reply from
        the phone or the POS resets it), only inside the 24 h window, capped at 99. Display only: the
        «Bekleyen» rule and the badge never read this."""
        rows = self.filtered(lambda t: t.channel_id and t.last_in_msg_id and t.last_in_msg_id == t.last_msg_id
                             and t.last_in_msg_id > (t.desk_seen_msg_id or 0))
        if not rows:
            return {}
        try:
            seen = {t.channel_id.id: (t.desk_seen_msg_id or 0) for t in rows}
            by_channel = {t.channel_id.id: t for t in rows}
            messages = self.env["mail.message"].sudo().search_read(
                [("model", "=", "discuss.channel"), ("res_id", "in", list(seen)),
                 ("message_type", "in", ("whatsapp_message", "comment")),
                 ("id", ">", min(seen.values())), ("date", ">", self._cz_window_start())],
                ["res_id", "author_id"], order="id", limit=5000)
            sent_ids = set(self.env["cz.pos.wa.sent"].sudo().search(
                [("mail_message_id", "in", [m["id"] for m in messages])]).mapped("mail_message_id").ids)
            internal_ids = self._cz_internal_partner_ids()
            root = self.env.ref("base.partner_root", raise_if_not_found=False)
            root_id = root.id if root else 0
            counts = {}
            for m in messages:
                channel_id = m["res_id"]
                if m["id"] <= seen.get(channel_id, 0):
                    continue
                thread = by_channel[channel_id]
                channel = thread.channel_id
                guest_id = channel.whatsapp_partner_id.id if "whatsapp_partner_id" in channel._fields else False
                author_id = m["author_id"][0] if m["author_id"] else False
                # same author rule as _cz_classify (POS replies first: a test guest may be staff)
                inbound = bool(m["id"] not in sent_ids and author_id and (
                    author_id == guest_id or (author_id != root_id and author_id not in internal_ids)))
                counts[thread.id] = counts.get(thread.id, 0) + 1 if inbound else 0
            return {tid: min(n, 99) for tid, n in counts.items() if n > 0}
        except Exception:  # noqa: BLE001
            _logger.exception("cz_pos_whatsapp: unread counts failed")
            return {}

    # ------------------------------------------------------------------ live upkeep
    @api.model
    def _cz_get_or_create(self, channel):
        thread = self.search([("channel_id", "=", channel.id)], limit=1)
        if thread:
            return thread
        try:
            with self.env.cr.savepoint():
                return self.create(self._cz_channel_vals(channel))
        except Exception:  # noqa: BLE001 — concurrent insert
            return self.search([("channel_id", "=", channel.id)], limit=1)

    @api.model
    def _cz_channel_vals(self, channel):
        from odoo.addons.cz_loyalty.models.tools import normalize_phone
        partner = channel.whatsapp_partner_id if "whatsapp_partner_id" in channel._fields else self.env["res.partner"]
        name = (partner.name or "").strip()
        if not name or sum(c.isdigit() for c in name) >= 6:
            name = False
        return {
            "channel_id": channel.id,
            "account_id": channel.wa_account_id.id if "wa_account_id" in channel._fields else False,
            "phone": normalize_phone(channel.whatsapp_number) if "whatsapp_number" in channel._fields else False,
            "partner_id": partner.id or False,
            "guest_name": name,
        }

    def _cz_state(self):
        self.ensure_one()
        return {
            "unanswered": self.unanswered, "wait_since": self.wait_since or False,
            "tags": [t for t in (self.tags or "").split(",") if t], "preview": self.preview or "",
            "last_in_at": self.last_in_at or False, "last_in_msg_id": self.last_in_msg_id or 0,
            "last_out_at": self.last_out_at or False, "last_out_kind": self.last_out_kind or False,
            "last_out_label": self.last_out_label or False, "last_out_question": bool(self.last_out_question),
            "last_activity_at": self.last_activity_at or False,
            "last_msg_id": self.last_msg_id or 0, "hold_until": self.hold_until or False,
            "hold_used": self.hold_used, "reply_delay_sec": self.reply_delay_sec or 0, "reopened": False,
        }

    @staticmethod
    def _cz_state_vals(st):
        vals = {k: st[k] for k in (
            "unanswered", "wait_since", "preview", "last_in_at", "last_in_msg_id", "last_out_at", "last_out_kind",
            "last_out_label", "last_activity_at", "last_msg_id", "hold_until", "hold_used", "reply_delay_sec")}
        vals["last_out_question"] = bool(st.get("last_out_question"))
        vals["tags"] = ",".join(st.get("tags") or [])
        vals["intent"] = wa_text.primary_tag(st.get("tags")) or False
        return vals

    @api.model
    def _cz_note_message(self, channel, message, wa_message=None):
        """Fold one new mail.message of a WhatsApp conversation into its row and alert the cashiers.
        Caller wraps this in a savepoint; it may raise."""
        if not channel or channel.channel_type != "whatsapp" or not message:
            return False
        if message.message_type not in ("whatsapp_message", "comment"):
            return False
        account = channel.wa_account_id if "wa_account_id" in channel._fields else False
        if account and account.id in self._cz_bot_account_ids():
            return False  # Kakao Hazinesi bot: never in the cashier panel
        thread = self._cz_get_or_create(channel)
        if message.id <= (thread.last_msg_id or 0):
            return thread
        if wa_message is None and "wa_message_ids" in message._fields:
            wa_message = message.wa_message_ids[:1]
        wa_type = wa_message.message_type if wa_message else None
        wa_template = bool(wa_message and "wa_template_id" in wa_message._fields and wa_message.wa_template_id)
        sent_label = self.env.context.get("cz_wa_sent_label")
        if not sent_label:
            sent = self.env["cz.pos.wa.sent"].sudo().search([("mail_message_id", "=", message.id)], limit=1)
            sent_label = sent.employee_label if sent else None
        direction, kind, label = self._cz_classify(
            channel, message.author_id.id, wa_type=wa_type, wa_template=wa_template, sent_label=sent_label)
        attachments = message.attachment_ids
        kind_media = media_kind(attachments[:1].mimetype, attachments[:1].name) if attachments else False
        msg = {
            "id": message.id, "date": message.date or fields.Datetime.now(), "dir": direction,
            "text": self._cz_message_text(message), "kind": kind, "label": label,
            "media_kind": kind_media, "media_label": MEDIA_LABELS.get(kind_media, "") if kind_media else "",
        }
        was_waiting = thread._cz_wait_status() == "waiting"
        st = wa_text.fold_thread_state(thread._cz_state(), msg)
        vals = self._cz_state_vals(st)
        if direction == "in":
            fresh = self._cz_channel_vals(channel)
            vals.update({k: v for k, v in fresh.items() if k != "channel_id" and v})
            if st["unanswered"] and thread.stage in ("tamam", "yoksay", "sipariste") and st.get("reopened"):
                vals["stage"] = "yeni"
        thread.write(vals)
        live = msg["date"] >= fields.Datetime.now() - timedelta(minutes=LIVE_MINUTES)
        if live:
            now_waiting = wa_text.wait_status(st, fields.Datetime.now()) == "waiting"
            thread._cz_notify(new_wait=bool(now_waiting and not was_waiting), direction=direction)
        return thread

    # ------------------------------------------------------------------ bus
    @api.model
    def _cz_group_partners(self):
        group = self.env.ref("cz_pos_whatsapp.group_wa_desk", raise_if_not_found=False)
        if not group:
            return self.env["res.partner"]
        users = group.users if "users" in group._fields else group.user_ids
        return users.filtered(lambda u: u.active).partner_id

    def _cz_notify(self, new_wait=False, direction=None):
        """Small payload to the Kakao Hattı users only (never a POS-wide broadcast)."""
        partners = self._cz_group_partners()
        if not partners:
            return
        Bus = self.env["bus.bus"].sudo()
        states = self._cz_last_out_states()
        previews = self._cz_out_previews()
        unread = self._cz_unread_counts()
        for thread in self:
            payload = {"thread": thread._cz_thread_dict(out_state=states.get(thread.id),
                                                        out_preview=previews.get(thread.id, ""),
                                                        unread=unread.get(thread.id, 0)),
                       "new_wait": bool(new_wait), "dir": direction or ""}
            for partner in partners:
                try:
                    if hasattr(Bus, "_sendone"):
                        Bus._sendone(partner, BUS_TYPE, payload)
                    else:
                        partner._bus_send(BUS_TYPE, payload)
                except Exception:  # noqa: BLE001
                    _logger.exception("cz_pos_whatsapp: bus notification failed")

    # ------------------------------------------------------------------ serialisation
    @staticmethod
    def _dt(value):
        return fields.Datetime.to_string(value) if value else False

    def _cz_thread_dict(self, member=None, out_state=None, out_preview=None, unread=None):
        self.ensure_one()
        channel = self.channel_id
        status = self._cz_wait_status()
        if out_state is None:
            out_state = self._cz_last_out_states().get(self.id)
        if out_preview is None:
            out_preview = self._cz_out_previews().get(self.id, "")
        if unread is None:
            unread = self._cz_unread_counts().get(self.id, 0)
        last_dir = "in" if (self.last_in_msg_id and self.last_in_msg_id == self.last_msg_id) else (
            "out" if self.last_out_at else "")
        valid_until = channel.whatsapp_channel_valid_until if "whatsapp_channel_valid_until" in channel._fields else False
        return {
            "id": channel.id,
            "thread_id": self.id,
            "account_id": self.account_id.id or False,
            "name": self.guest_name or "",
            "phone": self.phone or "",
            "partner_id": self.partner_id.id or False,
            # "unanswered" = really waiting for us now (recent, not a closer); "stale" = an old unanswered
            # message whose 24 h window has closed: shown calmly under «Eski», never counted, never red.
            "unanswered": status == "waiting",
            "stale": status == "stale" and self.stage != "tamam",
            "wait_since": self._dt(self.wait_since),
            "hold_until": self._dt(self.hold_until),
            "hold_used": bool(self.hold_used),
            "last_activity_at": self._dt(self.last_activity_at),
            "last_in_at": self._dt(self.last_in_at),
            "last_out_at": self._dt(self.last_out_at),
            "last_out_kind": self.last_out_kind or "",
            "last_out_label": self.last_out_label or "",
            "last_out_state": out_state or "",
            "last_dir": last_dir,
            "last_in_msg_id": self.last_in_msg_id or 0,
            "preview": self.preview or "",
            # messenger list: our own last message (shown with its tick when last_dir == "out") and how many
            # guest messages the desk has not opened yet. Display only.
            "out_preview": out_preview or "",
            "unread": int(unread or 0),
            "tags": [t for t in (self.tags or "").split(",") if t],
            "intent": self.intent or "",
            "valid_until": self._dt(valid_until),
            "stage": self.stage or "yeni",
            "last_msg_id": self.last_msg_id or 0,
            "seen_msg_id": self.desk_seen_msg_id or 0,
            "order_ref": self.order_ref or "",
            "beans": member.beans if member else None,
        }

    # ------------------------------------------------------------------ backfill
    @api.model
    def _cz_rebuild(self, per_channel=30):
        """Rebuild every row from the last messages of each WhatsApp conversation (install, upgrade to
        18.0.1.1.0, manual button «Konuşmaları yeniden tara»). One SQL pass over mail_message; bot
        conversations are skipped; a savepoint per conversation, so one bad row never stops the rest.
        Safe to run at any time: stage, metrics and «seen» marks are kept."""
        from odoo.addons.cz_loyalty.models.tools import normalize_phone  # noqa: F401 (import check)
        Channel = self.env["discuss.channel"].sudo()
        if "wa_account_id" not in Channel._fields:
            return 0
        bots = self._cz_bot_account_ids()
        channels = Channel.with_context(active_test=False).search([("channel_type", "=", "whatsapp")])
        channels = channels.filtered(lambda c: not c.wa_account_id or c.wa_account_id.id not in bots)
        if not channels:
            return 0
        internal_ids = self._cz_internal_partner_ids()
        root = self.env.ref("base.partner_root", raise_if_not_found=False)
        root_id = root.id if root else 0
        self.env.cr.execute("""
            SELECT id, res_id, author_id, date FROM (
                SELECT m.id, m.res_id, m.author_id, m.date,
                       row_number() OVER (PARTITION BY m.res_id ORDER BY m.id DESC) AS rn
                  FROM mail_message m
                 WHERE m.model = 'discuss.channel' AND m.res_id = ANY(%s)
                   AND m.message_type IN ('whatsapp_message', 'comment')
            ) t WHERE rn <= %s ORDER BY res_id, id
        """, (channels.ids, per_channel))
        rows = self.env.cr.fetchall()
        msg_ids = [r[0] for r in rows]
        wa_info = {}
        if msg_ids:
            has_tpl = "wa_template_id" in self.env["whatsapp.message"]._fields
            self.env.cr.execute(
                "SELECT mail_message_id, message_type%s FROM whatsapp_message WHERE mail_message_id = ANY(%%s)"
                % (", wa_template_id" if has_tpl else ""), (msg_ids,))
            for rec in self.env.cr.fetchall():
                wa_info[rec[0]] = (rec[1], bool(rec[2]) if has_tpl else False)
        sent = {s.mail_message_id.id: s.employee_label for s in
                self.env["cz.pos.wa.sent"].sudo().search([("mail_message_id", "in", msg_ids)])} if msg_ids else {}
        messages = {m.id: m for m in self.env["mail.message"].sudo().browse(msg_ids)}
        by_channel = {}
        for mid, res_id, author_id, date in rows:
            by_channel.setdefault(res_id, []).append((mid, author_id, date))
        count = 0
        for channel in channels:
            try:
                with self.env.cr.savepoint():
                    account = channel.wa_account_id
                    notify_ids = set(account.notify_user_ids.partner_id.ids) if account and "notify_user_ids" in account._fields else set()
                    st = wa_text.new_state()
                    for mid, author_id, date in by_channel.get(channel.id, []):
                        message = messages.get(mid)
                        wa_type, wa_tpl = wa_info.get(mid, (None, False))
                        direction, kind, label = self._cz_classify(
                            channel, author_id, wa_type=wa_type, wa_template=wa_tpl, sent_label=sent.get(mid),
                            internal_ids=internal_ids, root_id=root_id, notify_ids=notify_ids)
                        atts = message.attachment_ids if message else False
                        mk = media_kind(atts[:1].mimetype, atts[:1].name) if atts else False
                        st = wa_text.fold_thread_state(st, {
                            "id": mid, "date": date, "dir": direction, "kind": kind, "label": label,
                            "text": self._cz_message_text(message) if message else "",
                            "media_kind": mk, "media_label": MEDIA_LABELS.get(mk, "") if mk else "",
                        })
                    vals = self._cz_channel_vals(channel)
                    vals.update(self._cz_state_vals(st))
                    thread = self.search([("channel_id", "=", channel.id)], limit=1)
                    if thread:
                        vals.pop("channel_id")
                        thread.write(vals)
                    else:
                        self.create(vals)
                    count += 1
            except Exception:  # noqa: BLE001
                _logger.exception("cz_pos_whatsapp: rebuild of conversation %s failed", channel.id)
        return count
