# -*- coding: utf-8 -*-
import logging
from datetime import datetime, time, timedelta

import pytz
from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.tools import html2plaintext

from .tools import CONSENT_WINDOW_HOURS, GIFT_NAMES, MESSAGES, bean_row, extract_code_ex, fmt_token, keyword_intent, normalize_phone

_logger = logging.getLogger(__name__)

STALE_HOURS = 2  # inbound messages older than this (history sync, very late webhooks) are not answered

TZ = pytz.timezone("Europe/Istanbul")
BACKOFF_MIN = [1, 1, 2, 5, 15, 60, 240]
PENDING_RETRY_MIN = 2  # backup only: paying the bill wakes the waiting scans at once
PAID_STATES = ("paid", "done", "invoiced")


class CzLoyaltyInbound(models.Model):
    _name = "cz.loyalty.inbound"
    _description = "Kakao Hazinesi inbound message queue"
    _order = "id desc"

    wa_message_id = fields.Many2one("whatsapp.message", ondelete="set null", index=True)
    msg_uid = fields.Char(index=True, help="Meta message id; Meta can deliver the same message twice")
    mobile_raw = fields.Char()
    code = fields.Char(index=True, help="Receipt code found in the message (scanned or typed)")
    phone = fields.Char(index=True)
    bsuid = fields.Char(string="WhatsApp user id (BSUID)", index=True,
                        help="Meta's business-scoped user id. A guest who uses a WhatsApp username has no phone here.")
    body = fields.Text()
    received_at = fields.Datetime(default=fields.Datetime.now, required=True)
    simulated = fields.Boolean(help="Created by the Simulate wizard: nothing is sent to WhatsApp")
    via_branch = fields.Boolean(help="Received on a branch (shop) number: only codes and program words are handled")
    state = fields.Selection(
        [("queued", "Queued"), ("pending", "Waiting for receipt"), ("done", "Done"),
         ("ignored", "Ignored"), ("failed", "Retrying"), ("dead", "Failed — check")],
        default="queued", required=True, index=True,
    )
    result = fields.Char(help="Decision code: credited, reward, used, expired, invalid, daily, small, ...")
    member_id = fields.Many2one("cz.loyalty.member", ondelete="set null")
    pos_order_id = fields.Many2one("pos.order", ondelete="set null")
    reply_text = fields.Text()
    attempts = fields.Integer(default=0)
    next_attempt_at = fields.Datetime(default=fields.Datetime.now)
    error = fields.Text()

    def init(self):
        super().init()
        self.env.cr.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS cz_loyalty_inbound_msg_uid "
            "ON cz_loyalty_inbound (msg_uid) WHERE msg_uid IS NOT NULL"
        )

    # ------------------------------------------------------------------ enqueue
    @api.model
    def _enqueue(self, wa_messages):
        cfg = self.env["cz.loyalty.config"].get()
        if cfg.mode == "off":
            return self.browse()
        created = self.browse()
        stale_before = fields.Datetime.now() - timedelta(hours=STALE_HOURS)
        for msg in wa_messages:
            on_program = not cfg.wa_account_ids or msg.wa_account_id in cfg.wa_account_ids
            on_branch = not on_program and msg.wa_account_id in cfg.branch_wa_account_ids
            if not on_program and not on_branch:
                continue
            mail = msg.mail_message_id
            # Shop number in coexistence: what the staff type on the phone comes back as an "echo"
            # written by an internal user. It is the shop talking, never a guest.
            author = mail.author_id
            if author and (author == self.env.ref("base.partner_root")
                           or author.user_ids.filtered(lambda u: not u.share)):
                continue
            # History imported when a number is connected arrives with its old dates: never answer it.
            if mail and mail.date and mail.date < stale_before:
                continue
            if msg.msg_uid and self.search_count([("msg_uid", "=", msg.msg_uid)]):
                continue
            body = html2plaintext(msg.body or "").strip()
            phone = normalize_phone(msg.mobile_number)
            bsuid = self._message_bsuid(msg) or False
            if on_branch and not self._branch_relevant(body, phone, bsuid, msg.wa_account_id):
                continue  # an order or a question on the shop number: the staff answer it
            created |= self.create({
                "wa_message_id": msg.id,
                "msg_uid": msg.msg_uid or False,
                "mobile_raw": msg.mobile_number,
                "phone": phone,
                "bsuid": bsuid,
                "body": body,
                "via_branch": on_branch,
            })
        # Any message that shows both ids teaches the wallet its BSUID, so a member who later
        # turns on a WhatsApp username (and hides the number) keeps the same wallet.
        for rec in created.filtered(lambda r: r.phone and r.bsuid):
            try:
                with self.env.cr.savepoint():
                    member = self.env["cz.loyalty.member"].sudo().search([("phone", "=", rec.phone)], limit=1)
                    if member:
                        member._learn_identity(rec.phone, rec.bsuid)
            except Exception:  # noqa: BLE001
                _logger.warning("cz_loyalty: could not link the BSUID of %s", rec.phone, exc_info=True)
        return created

    # ------------------------------------------------------------------ branch numbers
    @api.model
    def _branch_relevant(self, body, phone, bsuid, account):
        """Is a message on a branch (shop) number for Kakao Hazinesi?

        Guests sometimes send their receipt code, «kese» or «kod» to the shop's own number. Only
        that is taken; orders, questions and chat stay with the staff (no automatic answer)."""
        code, bare = extract_code_ex(body)
        if code and (not bare or self.env["pos.order"].sudo().search_count([("cz_loyalty_code", "=", code)])):
            return True
        intent = keyword_intent(body)
        if intent in ("balance", "code"):
            return True
        if intent in ("optin", "consent_no", "optout"):
            # «evet» / «hayır» also answer order questions: only right after a scan on this number
            domain = [("via_branch", "=", True), ("wa_message_id.wa_account_id", "=", account.id),
                      ("result", "in", ("credited_new", "gift_small_new", "gift_big_new")),
                      ("received_at", ">=", fields.Datetime.now() - timedelta(hours=CONSENT_WINDOW_HOURS))]
            if phone and bsuid:
                domain += ["|", ("phone", "=", phone), ("bsuid", "=", bsuid)]
            elif phone or bsuid:
                domain += [("phone", "=", phone)] if phone else [("bsuid", "=", bsuid)]
            else:
                return False
            return bool(self.search_count(domain))
        return False

    # ------------------------------------------------------------------ guest identity
    @api.model
    def _message_bsuid(self, msg):
        """The guest's WhatsApp user id (BSUID) for a whatsapp.message, if Odoo knows it
        (official module whatsapp_identifiers). Never raises."""
        try:
            if "recipient_wa_bsuid" in msg._fields and msg.recipient_wa_bsuid:
                return msg.recipient_wa_bsuid
            mm = msg.mail_message_id
            if mm and mm.model == "discuss.channel":
                channel = self.env["discuss.channel"].sudo().browse(mm.res_id).exists()
                partner = channel.whatsapp_partner_id if channel and "whatsapp_partner_id" in channel._fields else False
                if partner and "wa_bsuid" in partner._fields:
                    return partner.sudo().with_context(whatsapp_account_id=channel.wa_account_id.id).wa_bsuid or False
        except Exception:  # noqa: BLE001
            _logger.warning("cz_loyalty: could not read the BSUID of WhatsApp message %s", msg.id, exc_info=True)
        return False

    def _guest_domain(self):
        """Inbound records of the same guest (by phone, else by WhatsApp user id)."""
        self.ensure_one()
        if self.phone and self.bsuid:
            return ["|", ("phone", "=", self.phone), ("bsuid", "=", self.bsuid)]
        if self.phone:
            return [("phone", "=", self.phone)]
        if self.bsuid:
            return [("bsuid", "=", self.bsuid)]
        return [("id", "=", self.id)]

    def _guest_label(self):
        return self.phone or (self.bsuid and "@" + self.bsuid) or "?"

    def _guest_member(self):
        return self.env["cz.loyalty.member"]._find_guest(self.phone, self.bsuid)

    def _guest_allowed(self, cfg):
        """May this guest earn and receive replies? A guest known only by BSUID has no phone
        to check against the staff/test lists: allowed in live mode, never in test mode."""
        if self.phone:
            return cfg.is_allowed(self.phone)
        return bool(self.bsuid) and cfg.mode == "live"

    def _guest_is_staff(self, cfg):
        return bool(self.phone) and cfg.is_staff(self.phone)

    # ------------------------------------------------------------------ cron
    @api.model
    def _wake_for_orders(self, orders):
        """A bill was paid: scans that were waiting for it are processed at once instead of at the next retry."""
        codes = [c for c in orders.mapped("cz_loyalty_code") if c]
        if not codes:
            return
        waiting = self.browse()
        for code in codes:
            waiting |= self.search([("state", "in", ("pending", "failed")), "|", ("code", "=", code), ("body", "ilike", code)])
        if waiting:
            waiting.write({"next_attempt_at": fields.Datetime.now()})
            cron = self.env.ref("cz_loyalty.ir_cron_cz_loyalty_inbound", raise_if_not_found=False)
            if cron:
                cron._trigger()

    @api.model
    def _cron_process(self, limit=50):
        self.env.cr.execute(
            """SELECT id FROM cz_loyalty_inbound
               WHERE state IN ('queued', 'pending', 'failed')
                 AND (next_attempt_at IS NULL OR next_attempt_at <= now() AT TIME ZONE 'UTC')
               ORDER BY id LIMIT %s FOR UPDATE SKIP LOCKED""",
            (limit,),
        )
        ids = [r[0] for r in self.env.cr.fetchall()]
        for rec in self.browse(ids):
            rec.invalidate_recordset(["state"])
            if rec.state not in ("queued", "pending", "failed"):
                continue  # closed meanwhile by another scan of the same receipt
            try:
                with self.env.cr.savepoint():
                    rec._process()
            except Exception as e:  # noqa: BLE001 — logged and retried, never lost
                _logger.exception("cz_loyalty: inbound %s failed", rec.id)
                rec._schedule_retry(str(e))
            self.env.cr.commit()

    @api.model
    def _cron_safety_net(self, lookback_min=180):
        """Every few minutes: nothing a guest sends may be lost or left unanswered without someone knowing.
        1) inbound WhatsApp messages with no queue record are queued; 2) stuck, dead and unsent replies are reported."""
        cfg = self.env["cz.loyalty.config"].get()
        if cfg.mode == "off":
            return
        now = fields.Datetime.now()
        WA = self.env["whatsapp.message"].sudo()
        acc = [("wa_account_id", "in", cfg.wa_account_ids.ids)] if cfg.wa_account_ids else []
        problems = []
        if cfg.branch_wa_account_ids:
            branch_in = WA.search([("wa_account_id", "in", cfg.branch_wa_account_ids.ids),
                                   ("message_type", "=", "inbound"), ("msg_uid", "!=", False),
                                   ("create_date", ">=", now - timedelta(minutes=lookback_min)),
                                   ("create_date", "<", now - timedelta(minutes=1))])
            branch_known = set(self.search([("msg_uid", "in", branch_in.mapped("msg_uid"))]).mapped("msg_uid"))
            branch_new = self._enqueue(branch_in.filtered(lambda m: m.msg_uid not in branch_known))
            if branch_new:
                problems.append("%s şube mesajı (kod/kese) sıraya geri alındı: %s"
                                % (len(branch_new), ", ".join(r._guest_label() for r in branch_new)))
                cron = self.env.ref("cz_loyalty.ir_cron_cz_loyalty_inbound", raise_if_not_found=False)
                if cron:
                    cron._trigger()
        inbound = WA.search(acc + [("message_type", "=", "inbound"), ("msg_uid", "!=", False),
                                   ("create_date", ">=", now - timedelta(minutes=lookback_min)),
                                   ("create_date", "<", now - timedelta(minutes=1))])
        if inbound:
            known = set(self.search([("msg_uid", "in", inbound.mapped("msg_uid"))]).mapped("msg_uid"))
            missing = inbound.filtered(lambda m: m.msg_uid not in known)
            if missing:
                created = self._enqueue(missing)
                if created:
                    problems.append("%s mesaj sıraya geri alındı: %s" % (len(created), ", ".join(r._guest_label() for r in created)))
                    cron = self.env.ref("cz_loyalty.ir_cron_cz_loyalty_inbound", raise_if_not_found=False)
                    if cron:
                        cron._trigger()
        ICP = self.env["ir.config_parameter"].sudo()
        last = int(ICP.get_param("cz_loyalty.last_failed_wa_id", 0) or 0)
        failed = WA.search(acc + [("message_type", "=", "outbound"), ("state", "=", "error"), ("id", ">", last),
                                  ("wa_template_id", "=", False), ("create_date", ">=", now - timedelta(hours=23))], order="id")
        if failed:
            ICP.set_param("cz_loyalty.last_failed_wa_id", failed[-1].id)
            problems += ["Gönderilemedi %s: %s %s" % (w.mobile_number, w.failure_type or "", (w.failure_reason or "")[:120])
                         for w in failed]
        stuck = self.search([("state", "in", ("queued", "failed")), ("received_at", "<", now - timedelta(minutes=10))])
        if stuck:
            problems.append("%s mesaj 10 dakikadan uzun süredir bekliyor" % len(stuck))
        dead = self.search([("state", "=", "dead"), ("write_date", ">=", now - timedelta(minutes=lookback_min)),
                            ("write_date", "<", now - timedelta(minutes=0))])
        last_dead = int(ICP.get_param("cz_loyalty.last_dead_id", 0) or 0)
        dead = dead.filtered(lambda r: r.id > last_dead)
        if dead:
            ICP.set_param("cz_loyalty.last_dead_id", max(dead.ids))
            problems.append("%s mesaj cevaplanamadı: %s" % (len(dead), ", ".join(r._guest_label() for r in dead)))
        if problems:
            _logger.warning("cz_loyalty safety net: %s", " | ".join(problems))
            if cfg.alert_partner_ids:
                cfg.message_post(body=Markup("<b>Kakao Hazinesi uyarı</b><br/>") + Markup("<br/>").join(escape(p) for p in problems),
                                 partner_ids=cfg.alert_partner_ids.ids, message_type="comment", subtype_xmlid="mail.mt_comment")

    @api.model
    def _cron_daily_check(self):
        """Every morning: did every code and every «kese»/«kod» of the last 24 h get its answer?

        Looks at the WhatsApp messages themselves (all program and branch numbers), not only at the
        queue, so a message the program never saw is found too. Sent to the alert recipients."""
        cfg = self.env["cz.loyalty.config"].get()
        if cfg.mode == "off" or not cfg.alert_partner_ids:
            return
        body = self._daily_check_report(cfg)
        cfg.message_post(body=body, partner_ids=cfg.alert_partner_ids.ids,
                         message_type="comment", subtype_xmlid="mail.mt_comment")

    @api.model
    def _daily_check_report(self, cfg, hours=24):
        now = fields.Datetime.now()
        since = now - timedelta(hours=hours)
        accounts = cfg.wa_account_ids | cfg.branch_wa_account_ids
        WA = self.env["whatsapp.message"].sudo()
        msgs = WA.search([("wa_account_id", "in", accounts.ids), ("message_type", "=", "inbound"),
                          ("create_date", ">=", since), ("create_date", "<", now - timedelta(minutes=5))])
        by_uid = {r.msg_uid: r for r in self.search([("msg_uid", "in", [m.msg_uid for m in msgs if m.msg_uid])])}
        lines, problems = [], []
        for account in accounts:
            mine = msgs.filtered(lambda m, a=account: m.wa_account_id == a)
            asked = 0
            for m in mine:
                text = html2plaintext(m.body or "").strip()
                code, bare = extract_code_ex(text)
                if bare and not self.env["pos.order"].sudo().search_count([("cz_loyalty_code", "=", code)]):
                    code = False
                if not code and keyword_intent(text) not in ("balance", "code"):
                    continue
                asked += 1
                rec = by_uid.get(m.msg_uid)
                who = normalize_phone(m.mobile_number) or "?"
                if not rec and code and self.search_count([("code", "=", code), ("result", "=like", "credited%")]) \
                        + self.search_count([("code", "=", code), ("result", "=like", "gift%")]):
                    continue  # the guest sent it again elsewhere (e.g. the program number) and was credited there
                if not rec:
                    problems.append("%s · %s: «%s» — programa ulaşmadı" % (account.name, who, text[:40]))
                elif rec.state not in ("done", "ignored"):
                    problems.append("%s · %s: «%s» — %s %s" % (account.name, who, text[:40], rec.state, (rec.error or "")[:60]))
                elif rec.state == "ignored" and rec.result not in ("staff", "conversation"):
                    problems.append("%s · %s: «%s» — cevapsız (%s)" % (account.name, who, text[:40], rec.result))
            lines.append("%s: %s kod/kese mesajı" % (account.name, asked))
        recs = self.search([("received_at", ">=", since)])
        earned = len(recs.filtered(lambda r: (r.result or "").startswith(("credited", "gift"))))
        failed_out = WA.search_count([("wa_account_id", "in", accounts.ids), ("message_type", "=", "outbound"),
                                      ("state", "=", "error"), ("wa_template_id", "=", False),
                                      ("create_date", ">=", since)])
        if failed_out:
            problems.append("%s giden mesaj gönderilemedi (tüm numaralar)" % failed_out)
        head = Markup("<b>Kakao Hazinesi günlük kontrol</b> — son %s saat<br/>") % hours
        summary = escape(" · ".join(lines)) + Markup("<br/>") + escape("Kesesine tane eklenen tarama: %s" % earned)
        if problems:
            status = Markup("<br/><b>⚠ Kontrol edin (%s):</b><br/>") % len(problems) + Markup("<br/>").join(escape(p) for p in problems)
        else:
            status = Markup("<br/><b>✓ Her mesaj cevaplandı.</b>")
        return head + summary + status

    def _schedule_retry(self, error):
        self.ensure_one()
        attempts = self.attempts + 1
        if attempts > len(BACKOFF_MIN):
            self.write({"state": "dead", "attempts": attempts, "error": error})
            return
        self.write({
            "state": "failed", "attempts": attempts, "error": error,
            "next_attempt_at": fields.Datetime.now() + timedelta(minutes=BACKOFF_MIN[attempts - 1]),
        })

    # ------------------------------------------------------------------ logic
    def _process(self):
        self.ensure_one()
        cfg = self.env["cz.loyalty.config"].get()
        if not self._guest_allowed(cfg):
            self.write({"state": "ignored", "result": "staff" if self._guest_is_staff(cfg) else "not_allowed"})
            return
        code, bare = extract_code_ex(self.body)
        if code and bare and not self.env["pos.order"].sudo().search_count([("cz_loyalty_code", "=", code)]):
            code = False  # 8 typed characters that are not one of our receipts: a normal message
        if code:
            if self.code != code:
                self.code = code
            return self._handle_code(cfg, code)
        member = self._guest_member()
        intent = keyword_intent(self.body)
        consent_open = bool(
            member and member.awaiting_consent and member.first_visit
            and fields.Datetime.now() - member.first_visit <= timedelta(hours=CONSENT_WINDOW_HOURS))
        if intent == "optin" and consent_open:
            member.write({"marketing_optin": True, "marketing_optin_date": fields.Datetime.now(), "awaiting_consent": False})
            return self._finish("optin", MESSAGES["optin"], member)
        if (member and intent == "optout") or (intent == "consent_no" and consent_open):
            member.write({"marketing_optin": False, "awaiting_consent": False})
            return self._finish("optout", MESSAGES["optout"], member)
        if member and intent == "balance":
            return self._finish("balance", self._balance_text(cfg, member), member)
        if member and intent == "code":
            return self._finish("code", self._codes_text(cfg, member), member)
        if self.via_branch:
            # On a shop number never the program's intro: one short answer to «kese» / «kod», else the staff
            if intent in ("balance", "code"):
                return self._finish("branch_no_member", MESSAGES["branch_no_member"])
            self.write({"state": "ignored", "result": "conversation", "member_id": member.id or False})
            return
        # A first-time writer who did not send a code: explain the program once, then leave it to the staff.
        if not member and self._should_send_intro(cfg):
            texts = [MESSAGES["intro"].format(small_at=cfg.small_at, cycle_len=cfg.cycle_len, contact=cfg._contact_line())]
            if cfg._is_prelaunch():
                texts.insert(0, MESSAGES["prelaunch_intro"].format(day=self._fmt_launch(cfg.launch_date)))
            return self._finish("intro", texts)
        # Anything else is a normal conversation: leave it to the staff.
        self.write({"state": "ignored", "result": "conversation", "member_id": member.id or False})

    def _should_send_intro(self, cfg):
        """Once a day at most, never to staff or to people who receive our reports on this number."""
        if not cfg.intro_enabled or self.simulated and not self.phone:
            return False
        if self._guest_is_staff(cfg):
            return False
        since = fields.Datetime.now() - timedelta(hours=24)
        if self.search_count(self._guest_domain() + [("result", "=", "intro"), ("create_date", ">=", since),
                                                      ("id", "!=", self.id)]):
            return False
        msg = self.wa_message_id
        if msg:
            # Report recipients (accounting, managers) get template messages from this number: they are not guests.
            if msg.mobile_number and self.env["whatsapp.message"].sudo().search_count([
                    ("mobile_number", "=", msg.mobile_number), ("message_type", "=", "outbound"),
                    ("wa_template_id", "!=", False)]):
                return False
            partner = self._channel().whatsapp_partner_id if "whatsapp_partner_id" in self.env["discuss.channel"]._fields else False
            if partner and partner.user_ids.filtered(lambda u: not u.share):
                return False
        return True

    def _handle_code(self, cfg, code):
        Order = self.env["pos.order"].sudo()
        order = Order.search([("cz_loyalty_code", "=", code)], limit=1)
        age = fields.Datetime.now() - self.received_at
        window = timedelta(hours=cfg.code_valid_hours)
        if not order:
            # The order may still be syncing from the POS: look once more in 2 minutes, then give up.
            if self.state != "pending":
                return self._finish("pending_sync", False, state="pending",
                                    next_at=fields.Datetime.now() + timedelta(minutes=2))
            return self._finish("invalid", MESSAGES["invalid"])
        if order.state not in PAID_STATES:
            # Bill printed but not paid yet: tell the guest once, then wait until it is paid.
            if order.state == "cancel" or age >= window:
                return self._finish("invalid", MESSAGES["invalid"])
            if self.result != "pending":
                return self._finish("pending", MESSAGES["pending"], state="pending",
                                    next_at=fields.Datetime.now() + timedelta(minutes=PENDING_RETRY_MIN))
            self.next_attempt_at = fields.Datetime.now() + timedelta(minutes=PENDING_RETRY_MIN)
            return
        self.pos_order_id = order.id
        if order.config_id not in cfg.pos_config_ids:
            return self._finish("invalid", MESSAGES["invalid"])
        launch_start = cfg._launch_start_utc()
        deadline = order.date_order + window
        if launch_start and launch_start - timedelta(days=3) <= order.date_order < launch_start:
            # Sealed receipts of the last days before launch say "scan on launch day": keep them alive until then.
            deadline = max(deadline, launch_start + window)
        if self.received_at > deadline:
            return self._finish("expired", MESSAGES["expired"])
        if order.amount_total < cfg.min_order_amount:
            return self._finish("small_order", MESSAGES["small_order"])
        if order.partner_id and order.partner_id.id in cfg._platform_partner_ids():
            return self._finish("platform_order", MESSAGES["small_order"])
        if self._is_refunded(order):
            return self._finish("refunded", MESSAGES["invalid"])
        Ledger = self.env["cz.loyalty.ledger"].sudo()
        earned = Ledger.search([("pos_order_id", "=", order.id), ("kind", "=", "earn")], limit=1)
        if earned:
            if earned.member_id == self._guest_member():
                if self.state == "pending":
                    # This scan was waiting for the payment, and the guest scanned again meanwhile: already credited.
                    return self._finish("superseded", False, earned.member_id)
                # The same guest scanned the same receipt again: reassure, do not accuse.
                return self._finish("already_yours", MESSAGES["already_yours"].format(
                    **self._progress(cfg, earned.member_id.beans)), earned.member_id)
            return self._finish("used", MESSAGES["used"])
        member, is_new = self.env["cz.loyalty.member"]._find_or_create(
            self.phone, self._profile_name(), bsuid=self.bsuid, partner=self._guest_partner())
        if member.blocked:
            return self._finish("blocked", False, member)
        skip_daily = cfg.mode == "test" and cfg.test_skip_daily_limit
        # One bean per business day of the RECEIPT (06:00 → 06:00), so receipts from different days scanned
        # together (e.g. sealed pre-launch receipts on launch day) each count.
        day_start = self._local_day_start_utc(order.date_order)
        if not skip_daily and Ledger.search_count([
                ("member_id", "=", member.id), ("kind", "=", "earn"),
                ("pos_order_id.date_order", ">=", day_start),
                ("pos_order_id.date_order", "<", day_start + timedelta(days=1))]):
            return self._finish("daily", MESSAGES["daily"], member)
        before = member.beans
        base = {"member_id": member.id, "pos_order_id": order.id, "pos_config_id": order.config_id.id,
                "company_id": order.company_id.id}
        Ledger.create(dict(base, kind="earn", beans=1))
        first_ever = is_new or not member.first_visit
        if first_ever and cfg.welcome_beans > 0:
            Ledger.create({"member_id": member.id, "kind": "welcome", "beans": cfg.welcome_beans, "note": "Hoş geldin tanesi"})
        now = fields.Datetime.now()
        member.write({"last_visit": now, "first_visit": member.first_visit or now})
        after = member.beans
        texts, result = [], "credited"
        if before < cfg.small_at <= after and after < cfg.cycle_len and not member.reward_ids.filtered(
                lambda r: r.kind == "small" and r.cycle == member.cycles_done and r.state != "cancelled"):
            reward = self.env["cz.loyalty.reward"]._issue(member, "small")
            texts.append(MESSAGES["gift_small"].format(dish=cfg.reward_small_dish or "Şefin İkramı", token=fmt_token(reward.token), expiry=self._fmt_date(reward.expires_at)))
            result = "gift_small"
        elif after >= cfg.cycle_len:
            reward = self.env["cz.loyalty.reward"]._issue(member, "big")
            texts.append(MESSAGES["gift_big"].format(dish=cfg.reward_big_dish or "Hazine Tabağı", token=fmt_token(reward.token), expiry=self._fmt_date(reward.expires_at)))
            result = "gift_big"
        else:
            key = "welcome" if first_ever else "credit"
            texts.append(MESSAGES[key].format(name="", contact=cfg._contact_line() if key == "welcome" and not self.via_branch else "",
                                              **self._progress(cfg, after)))
        if cfg._is_prelaunch():
            texts.insert(0, MESSAGES["prelaunch"].format(day=self._fmt_launch(cfg.launch_date)))
        if first_ever:
            member.awaiting_consent = True
            texts.append(MESSAGES["consent"].format(kvkk_url=cfg.kvkk_url or ""))
            result += "_new"
        # Close the other waiting scans of this receipt by this guest BEFORE anything is sent, so a lock
        # conflict can only roll back silently and retry, never after a reply already went out.
        siblings = self.search([("id", "!=", self.id), ("state", "in", ("pending", "queued", "failed"))]
                               + self._guest_domain()
                               + ["|", ("code", "=", order.cz_loyalty_code), ("body", "ilike", order.cz_loyalty_code)])
        if siblings:
            self.env.cr.execute("SELECT id FROM cz_loyalty_inbound WHERE id IN %s FOR UPDATE NOWAIT", (tuple(siblings.ids),))
            siblings.write({"state": "done", "result": "superseded"})
        res = self._finish(result, texts, member)
        if result.startswith("gift_"):
            self._send_gift_qr(reward)
        return res

    def _send_gift_qr(self, reward):
        """Second message with the gift code as a QR picture, so the cashier can scan the guest's phone.
        Best effort: the code was already sent as text."""
        if self.simulated or not self.wa_message_id:
            return
        try:
            with self.env.cr.savepoint():
                channel = self._channel()
                if not channel:
                    return
                png = self.env["ir.actions.report"].sudo().barcode("QR", reward.token, width=400, height=400)
                channel.message_post(
                    body=Markup("%s") % ("%s kodunuz" % GIFT_NAMES[reward.kind]),
                    attachments=[("ikram-%s.png" % reward.token[-4:], png)],
                    message_type="whatsapp_message", subtype_xmlid="mail.mt_comment",
                )
        except Exception:  # noqa: BLE001
            _logger.exception("cz_loyalty: gift QR picture not sent (text code was sent)")

    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _progress(cfg, beans):
        small = beans < cfg.small_at
        target = cfg.small_at if small else cfg.cycle_len
        return {"row": bean_row(beans, cfg.small_at, cfg.cycle_len), "gift": GIFT_NAMES["small" if small else "big"],
                "left": max(target - beans, 0), "beans": beans}

    def _balance_text(self, cfg, member):
        text = MESSAGES["balance"].format(**self._progress(cfg, member.beans))
        ready = member.reward_ids.filtered(lambda r: r.state == "issued")
        for r in ready:
            text += "\n" + MESSAGES["code_line"].format(gift=GIFT_NAMES[r.kind], token=fmt_token(r.token), expiry=self._fmt_date(r.expires_at))
        return text

    def _codes_text(self, cfg, member):
        ready = member.reward_ids.filtered(lambda r: r.state == "issued")
        if not ready:
            return MESSAGES["no_code"].format(**self._progress(cfg, member.beans))
        return "\n".join(MESSAGES["code_line"].format(gift=GIFT_NAMES[r.kind], token=fmt_token(r.token),
                                                      expiry=self._fmt_date(r.expires_at)) for r in ready)

    def _channel(self):
        msg = self.wa_message_id
        Channel = self.env["discuss.channel"].sudo()
        if not msg:
            return Channel
        mm = msg.mail_message_id
        if mm and mm.model == "discuss.channel":
            channel = Channel.browse(mm.res_id).exists()
            if channel:
                return channel
        return Channel.search([
            ("channel_type", "=", "whatsapp"),
            ("wa_account_id", "=", msg.wa_account_id.id),
            ("whatsapp_number", "=", msg.mobile_number),
        ], limit=1)

    def _guest_partner(self):
        """The conversation's partner when the guest has no phone (Odoo created it from the BSUID)."""
        if self.phone:
            return False
        try:
            channel = self._channel()
            return channel.whatsapp_partner_id if channel and "whatsapp_partner_id" in channel._fields else False
        except Exception:  # noqa: BLE001
            return False

    def _profile_name(self):
        """First name from the guest's WhatsApp profile (Odoo stores it on the conversation's partner)."""
        try:
            channel = self._channel()
            return channel.whatsapp_partner_id.name if channel and "whatsapp_partner_id" in channel._fields else False
        except Exception:  # noqa: BLE001 — a missing name must never block a credit
            return False

    def _is_refunded(self, order):
        Line = self.env["pos.order.line"].sudo()
        if "refunded_orderline_id" not in Line._fields:
            return False
        return bool(Line.search_count([("refunded_orderline_id", "in", order.lines.ids)]))

    @staticmethod
    def _fmt_launch(day):
        months = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
        return "%d %s" % (day.day, months[day.month - 1])

    @staticmethod
    def _local_day_start_utc(at_utc=None):
        local_now = pytz.utc.localize(at_utc).astimezone(TZ) if at_utc else datetime.now(TZ)
        start = TZ.localize(datetime.combine(local_now.date(), time(6, 0)))
        if local_now < start:  # business day runs 06:00 → 06:00 (late-night tables)
            start -= timedelta(days=1)
        return start.astimezone(pytz.utc).replace(tzinfo=None)

    @staticmethod
    def _fmt_date(dt):
        return pytz.utc.localize(dt).astimezone(TZ).strftime("%d.%m.%Y") if dt else ""

    def _finish(self, result, texts, member=False, state="done", next_at=False):
        vals = {"result": result, "state": state, "error": False}
        if member:
            vals["member_id"] = member.id
        if next_at:
            vals["next_attempt_at"] = next_at
        self.write(vals)
        if isinstance(texts, str):
            texts = [texts]
        for text in texts or []:
            self._send_reply(text)

    def _send_reply(self, text):
        self.reply_text = (self.reply_text + "\n\n— — —\n\n" if self.reply_text else "") + text
        if self.simulated or not self.wa_message_id:
            return
        channel = self._channel()
        if not channel:
            raise RuntimeError("No WhatsApp conversation found for %s" % self._guest_label())
        body = Markup("<br/>").join(escape(line) for line in text.split("\n"))
        mail = channel.message_post(body=body, message_type="whatsapp_message", subtype_xmlid="mail.mt_comment")
        wa = mail.wa_message_ids.filtered(lambda w: w.message_type == "outbound")[:1] if mail and "wa_message_ids" in mail._fields else False
        if wa and wa.state == "error":
            # Meta refused the reply: roll back and retry soon instead of leaving the guest without an answer.
            raise RuntimeError("WhatsApp send failed (%s): %s" % (wa.failure_type or "", wa.failure_reason or ""))
