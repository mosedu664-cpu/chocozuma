# -*- coding: utf-8 -*-
"""cz.wa.webhook.log: the raw journal of every WhatsApp webhook delivery Meta hands us.

Life of a row
-------------
received   written in a SEPARATE, immediately committed transaction before processing starts, so
           it survives whatever happens to the request (rollback, 500, worker killed).
done       the request's own transaction committed and no change failed (postcommit hook).
failed     a change failed (even one the vendor swallowed), the request rolled back, or the row
           stayed "received" for too long (worker died). The cron replays it.
replayed   a replay succeeded.
ignored    nothing to process (bad JSON, payload for another business account, bad signature).
"""
import json
import logging
import traceback
from datetime import timedelta

from markupsafe import Markup

from odoo import SUPERUSER_ID, _, api, fields, models
from odoo.exceptions import UserError

from . import collector as wa_collector
from . import wa_safety_logic as logic

_logger = logging.getLogger(__name__)

PARAM_ALERT_PARTNERS = "cz_wa_safety.alert_partner_ids"
PARAM_LAST_ALERT = "cz_wa_safety.last_alert_at"
PARAM_TEST_MARKER = "cz_wa_safety.simulate_failure_marker"
PARAM_STATUSES = "cz_wa_safety.statuses_enabled"

STATES = [
    ("received", "Alındı"),
    ("done", "İşlendi"),
    ("failed", "Hatalı"),
    ("replayed", "Yeniden işlendi"),
    ("ignored", "Yok sayıldı"),
]


# ---------------------------------------------------------------------------------------------
# Journal writes in their own transaction. Never raise: the journal must not break the webhook.
# ---------------------------------------------------------------------------------------------
def journal_open(registry, route, raw_text, account_id=False):
    """Insert a "received" row in a separate committed transaction. Returns its id or None."""
    try:
        payload = logic.parse_payload(raw_text)
        info = logic.summarize(payload) if payload else {}
        text = raw_text if len(raw_text) <= logic.MAX_PAYLOAD_CHARS else raw_text[:logic.MAX_PAYLOAD_CHARS]
        with registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, {})
            row = env["cz.wa.webhook.log"].create({
                "route": route,
                "account_id": account_id or False,
                "change_fields": ",".join(info.get("fields") or []),
                "payload": text,
                "payload_truncated": len(raw_text) > logic.MAX_PAYLOAD_CHARS,
                "wamids": " ".join(info.get("wamids") or [])[:20000],
                "message_count": info.get("message_count") or 0,
                "status_count": info.get("status_count") or 0,
                "state": "received",
            })
            return row.id
    except Exception:  # noqa: BLE001
        _logger.warning("cz_wa_safety: could not journal a %s webhook delivery", route, exc_info=True)
        return None


def journal_close(registry, log_id, state, error=None, notes=None, fast_retry=False):
    """Set the final state of a row, in a separate committed transaction. Never raises."""
    if not log_id:
        return
    try:
        with registry.cursor() as cr:
            env = api.Environment(cr, SUPERUSER_ID, {})
            row = env["cz.wa.webhook.log"].browse(log_id).exists()
            if not row:
                return
            vals = {"state": state, "processed_at": fields.Datetime.now()}
            if error:
                vals["error"] = logic.tail(error, max_lines=200, max_chars=20000)
            if state == "failed" and not row.failed_at:
                vals["failed_at"] = fields.Datetime.now()
            if notes:
                vals["notes"] = "\n".join(notes)[:10000]
            row.write(vals)
            if state == "failed" and fast_retry and not row.attempts:
                schedule_fast_retry(env)
    except Exception:  # noqa: BLE001
        _logger.warning("cz_wa_safety: could not close journal row %s as %s", log_id, state, exc_info=True)


def schedule_fast_retry(env):
    """Wake the replay cron in FAST_RETRY_SECONDS (first replay has no backoff): a collision
    between two deliveries of the same guest is fixed in seconds, not at the next 10-min run.
    Never raises."""
    try:
        cron = env.ref("cz_wa_safety.cron_cz_wa_replay", raise_if_not_found=False)
        if cron and cron.active:
            cron._trigger(at=fields.Datetime.now() + timedelta(seconds=logic.FAST_RETRY_SECONDS))
    except Exception:  # noqa: BLE001
        _logger.warning("cz_wa_safety: could not schedule a fast retry", exc_info=True)


def outcome(collector, extra_error=None):
    """(state, error) from what was collected while the delivery was processed."""
    errors = list(collector.failures if collector else [])
    if extra_error:
        errors.append(extra_error)
    if errors:
        return "failed", "\n\n".join(errors)
    return "done", None


class CzWaWebhookLog(models.Model):
    _name = "cz.wa.webhook.log"
    _description = "WhatsApp webhook delivery journal (safety net)"
    _order = "received_at desc, id desc"
    _rec_name = "display_label"

    received_at = fields.Datetime("Alındı", default=fields.Datetime.now, required=True, index=True,
                                  readonly=True)
    route = fields.Selection([("direct", "Direct (coexistence)"), ("native", "Native /whatsapp/webhook/")],
                             required=True, readonly=True)
    account_id = fields.Many2one("whatsapp.account", "Hesap", ondelete="set null", readonly=True)
    change_fields = fields.Char("Alan(lar)", readonly=True, help="Meta change fields in this delivery")
    payload = fields.Text("Ham gövde (JSON)", readonly=True,
                          help="The exact request body Meta sent. Personal data: kept 14 days when processed, "
                               "60 days when failed.")
    payload_truncated = fields.Boolean(readonly=True)
    payload_pretty = fields.Text("Gövde (okunur)", compute="_compute_payload_pretty")
    state = fields.Selection(STATES, "Durum", default="received", required=True, index=True)
    error = fields.Text("Hata", readonly=True)
    error_line = fields.Char("Hata (özet)", compute="_compute_error_line")
    notes = fields.Text("Uyarılar", readonly=True)
    attempts = fields.Integer("Deneme", default=0, readonly=True)
    last_attempt_at = fields.Datetime("Son deneme", readonly=True)
    next_attempt_at = fields.Datetime("Sonraki deneme", readonly=True)
    processed_at = fields.Datetime("İşlenme", readonly=True)
    failed_at = fields.Datetime("İlk hata", readonly=True, index=True)
    alerted = fields.Boolean("Uyarı gönderildi", readonly=True)
    wamids = fields.Text("wamid'ler", readonly=True)
    message_count = fields.Integer("Mesaj", readonly=True)
    status_count = fields.Integer("Durum bildirimi", readonly=True)
    display_label = fields.Char(compute="_compute_display_label")

    def init(self):
        # The cron's queries: failed rows due for a replay, stale "received" rows, retention.
        self.env.cr.execute("""
            CREATE INDEX IF NOT EXISTS cz_wa_webhook_log_state_received_idx
                ON cz_wa_webhook_log (state, received_at)
        """)

    @api.depends("payload")
    def _compute_payload_pretty(self):
        for row in self:
            data = logic.parse_payload(row.payload)
            row.payload_pretty = (json.dumps(data, indent=2, ensure_ascii=False)
                                  if data is not None else row.payload)

    @api.depends("error")
    def _compute_error_line(self):
        for row in self:
            row.error_line = logic.first_line(row.error)

    @api.depends("received_at", "change_fields", "route")
    def _compute_display_label(self):
        for row in self:
            row.display_label = "%s %s %s" % (row.received_at or "", row.route or "", row.change_fields or "")

    # -----------------------------------------------------------------------------------------
    # Replay
    # -----------------------------------------------------------------------------------------
    def action_replay(self):
        """Button / server action "Yeniden işle": replay now, ignoring backoff and max attempts."""
        if not self.env.user.has_group("base.group_system"):
            raise UserError(_("Only administrators can replay webhook deliveries."))
        rows = self  # any state: a replay is idempotent (known wamids are skipped)
        if not rows:
            raise UserError(_("Select deliveries to replay."))
        for row in rows.sudo():
            row._replay_one(commit=False)
        failed = rows.filtered(lambda r: r.state == "failed")
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Yeniden işle"),
                "message": _("%(ok)s başarılı, %(ko)s hâlâ hatalı.",
                             ok=len(rows) - len(failed), ko=len(failed)),
                "type": "warning" if failed else "success",
                "next": {"type": "ir.actions.act_window_close"},
            },
        }

    def _replay_one(self, commit=False):
        """Feed the stored payload through the processing path again. Idempotent."""
        self.ensure_one()
        now = fields.Datetime.now()
        self.write({"attempts": self.attempts + 1, "last_attempt_at": now})
        if self.payload_truncated:
            self.write({"state": "failed", "next_attempt_at": False,
                        "error": _("Payload was truncated when stored: cannot be replayed.")})
            return False
        payload = logic.parse_payload(self.payload)
        if payload is None:
            self.write({"state": "ignored", "next_attempt_at": False,
                        "error": _("Body is not a JSON object: nothing to replay.")})
            return True
        if self.route == "direct" and not self.account_id:
            self.write({"state": "ignored", "next_attempt_at": False,
                        "error": _("The WhatsApp account of this delivery no longer exists.")})
            return True
        collector, token = wa_collector.begin()
        extra = None
        try:
            with self.env.cr.savepoint():
                self.env["whatsapp.account"].sudo()._cz_dispatch_payload(
                    payload, route=self.route, account=self.account_id, raw_text=self.payload)
        except Exception:  # noqa: BLE001
            extra = logic.tail(traceback.format_exc())
        finally:
            wa_collector.end(token)
        state, error = outcome(collector, extra)
        vals = {"processed_at": fields.Datetime.now()}
        if collector.notes:
            vals["notes"] = "\n".join(collector.notes)[:10000]
        if state == "done":
            vals.update(state="replayed", next_attempt_at=False)
        else:
            delay = logic.next_attempt_delay(self.attempts)
            vals.update(state="failed", error=logic.tail(error, max_lines=200, max_chars=20000),
                        next_attempt_at=(now + delay) if delay is not None else False)
            if not self.failed_at:
                vals["failed_at"] = now
        self.write(vals)
        if commit:
            self.env.cr.commit()  # pylint: disable=invalid-commit - cron: one row per transaction
        return state == "done"

    # -----------------------------------------------------------------------------------------
    # Crons
    # -----------------------------------------------------------------------------------------
    @api.model
    def _cron_replay_failed(self, limit=50):
        now = fields.Datetime.now()
        # 1. rows never confirmed (worker killed, timeout, postcommit lost) become failed
        stale = self.search([
            ("state", "=", "received"),
            ("received_at", "<", now - timedelta(minutes=logic.STALE_RECEIVED_MINUTES)),
        ], limit=500)
        if stale:
            stale.write({"state": "failed", "failed_at": now,
                         "error": _("Processing was never confirmed (worker stopped, timeout or "
                                    "rolled back without notice). Replaying.")})
            self.env.cr.commit()  # pylint: disable=invalid-commit
        # 2. replay what is due; SKIP LOCKED so a manual replay or a second cron never double-runs
        self.env.cr.execute("""
            SELECT id FROM cz_wa_webhook_log
             WHERE state = 'failed' AND attempts < %s
               AND (next_attempt_at IS NULL OR next_attempt_at <= %s)
             ORDER BY received_at
             LIMIT %s
        """, (logic.MAX_ATTEMPTS, now, limit))
        ids = [r[0] for r in self.env.cr.fetchall()]
        for row in self.browse(ids):
            try:
                # lock this row (a manual "Yeniden işle" may be running on it) and re-check its state
                self.env.cr.execute("""
                    SELECT id FROM cz_wa_webhook_log WHERE id = %s AND state = 'failed'
                    FOR UPDATE SKIP LOCKED
                """, (row.id,))
                if not self.env.cr.fetchone():
                    continue
                row.invalidate_recordset()
                row._replay_one(commit=True)
            except Exception:  # noqa: BLE001 - one row must not stop the others
                self.env.cr.rollback()
                _logger.exception("cz_wa_safety: replay of journal row %s crashed", row.id)
        # 3. alert if needed
        try:
            self._check_alerts()
        except Exception:  # noqa: BLE001
            _logger.exception("cz_wa_safety: alert check failed")

    @api.model
    def _cron_retention(self):
        now = fields.Datetime.now()
        old_ok = self.search([
            ("state", "in", ("done", "replayed", "ignored")),
            ("received_at", "<", now - timedelta(days=logic.KEEP_DONE_DAYS)),
        ])
        old_failed = self.search([
            ("state", "in", ("failed", "received")),
            ("received_at", "<", now - timedelta(days=logic.KEEP_FAILED_DAYS)),
        ])
        count = len(old_ok) + len(old_failed)
        (old_ok | old_failed).unlink()
        if count:
            _logger.info("cz_wa_safety: retention removed %s webhook journal rows", count)

    # -----------------------------------------------------------------------------------------
    # Alerts (internal Odoo message, never WhatsApp: it may be the broken channel)
    # -----------------------------------------------------------------------------------------
    def _alert_partners(self):
        ICP = self.env["ir.config_parameter"].sudo()
        ids = logic.parse_ids(ICP.get_param(PARAM_ALERT_PARTNERS) or "")
        partners = self.env["res.partner"].sudo().browse(ids).exists()
        if not partners:
            users = self.env["res.users"].sudo().search([
                ("active", "=", True), ("share", "=", False),
                ("groups_id", "in", self.env.ref("base.group_system").id),
                ("id", "!=", SUPERUSER_ID),
            ])
            partners = users.partner_id
        return partners

    @api.model
    def _check_alerts(self):
        now = fields.Datetime.now()
        after_replay = self.search([("state", "=", "failed"), ("attempts", ">=", 1), ("alerted", "=", False)])
        # every row that failed within the window, even if a replay fixed it since
        burst = self.search([("failed_at", ">=", now - timedelta(minutes=logic.ALERT_WINDOW_MINUTES))])
        ICP = self.env["ir.config_parameter"].sudo()
        last = ICP.get_param(PARAM_LAST_ALERT)
        last_dt = fields.Datetime.to_datetime(last) if last else None
        if not logic.should_alert(bool(after_replay), len(burst), last_dt, now):
            return False
        rows = (after_replay | burst.filtered(lambda r: not r.alerted))
        if not rows:
            return False
        partners = self._alert_partners()
        if not partners:
            _logger.warning("cz_wa_safety: %s failed webhook deliveries but nobody to alert", len(rows))
            return False
        lines = Markup("").join(
            Markup("<li>%s%s · %s · %s · deneme %s · %s</li>") % (
                Markup("<b>KAKAO KODU — müşteri cevap bekliyor</b> · ") if "ZUMA-" in (r.payload or "") else "",
                fields.Datetime.to_string(r.received_at) if r.received_at else "-",
                r.account_id.display_name or "-", r.change_fields or "-", r.attempts, r.error_line or "")
            for r in rows[:20])
        body = Markup(
            "<p><b>WhatsApp webhook güvenlik ağı:</b> %s teslimat işlenemedi "
            "(son 1 saatte %s hata). Ham gövdeler saklandı, kaybolmadı; otomatik yeniden deneme "
            "sürüyor (en fazla %s).</p><ul>%s</ul>"
            "<p>Ayarlar &gt; Teknik değil: <i>WhatsApp &gt; Yapılandırma &gt; Webhook günlüğü</i>, "
            "filtre «Hatalı», gerekirse «Yeniden işle».</p>"
        ) % (len(rows), len(burst), logic.MAX_ATTEMPTS, lines)
        account = rows.account_id[:1] or self.env["whatsapp.account"].sudo().search([], limit=1)
        try:
            if account:
                account.sudo().message_post(
                    body=body, partner_ids=partners.ids, message_type="comment",
                    subtype_xmlid="mail.mt_comment", subject="WhatsApp webhook: işlenemeyen teslimatlar")
            else:
                self.env["mail.thread"].sudo().message_notify(
                    partner_ids=partners.ids, body=body,
                    subject="WhatsApp webhook: işlenemeyen teslimatlar")
        except Exception:  # noqa: BLE001
            _logger.exception("cz_wa_safety: could not post the alert")
            return False
        rows.write({"alerted": True})
        ICP.set_param(PARAM_LAST_ALERT, fields.Datetime.to_string(now))
        _logger.warning("cz_wa_safety: alert sent to %s about %s failed deliveries", partners.ids, len(rows))
        return True

    # -----------------------------------------------------------------------------------------
    # Menu under WhatsApp > Configuration, found at runtime (enterprise xmlids are not in the repo)
    # -----------------------------------------------------------------------------------------
    @api.model
    def _cz_ensure_menu(self):
        xmlid = "cz_wa_safety.menu_cz_wa_webhook_log"
        action = self.env.ref("cz_wa_safety.action_cz_wa_webhook_log")
        parent = self._cz_find_whatsapp_config_menu()
        Menu = self.env["ir.ui.menu"].sudo()
        vals = {
            "name": "Webhook günlüğü",
            "parent_id": parent.id if parent else False,
            "action": "ir.actions.act_window,%d" % action.id,
            "sequence": 90,
            "groups_id": [(6, 0, [self.env.ref("base.group_system").id])],
        }
        menu = self.env.ref(xmlid, raise_if_not_found=False)
        if menu:
            menu.sudo().write(vals)
        else:
            menu = Menu.create(vals)
            self.env["ir.model.data"].sudo()._update_xmlids([{
                "xml_id": xmlid, "record": menu, "noupdate": True}])
        return menu

    @api.model
    def _cz_find_whatsapp_config_menu(self):
        Menu = self.env["ir.ui.menu"].sudo().with_context(active_test=False)
        # 1. the parent of the menu that opens the WhatsApp accounts = WhatsApp > Configuration
        actions = self.env["ir.actions.act_window"].sudo().search([("res_model", "=", "whatsapp.account")])
        for act in actions:
            menu = Menu.search([("action", "=", "ir.actions.act_window,%d" % act.id)], limit=1)
            if menu and menu.parent_id:
                return menu.parent_id
        # 2. well-known xmlids, then 3. Settings > Technical
        for xmlid in ("whatsapp.whatsapp_configuration_menu", "whatsapp.whatsapp_menu_configuration",
                      "base.menu_custom"):
            menu = self.env.ref(xmlid, raise_if_not_found=False)
            if menu and menu._name == "ir.ui.menu":
                return menu
        return Menu.browse()
