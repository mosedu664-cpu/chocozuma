# -*- coding: utf-8 -*-
"""Processing helpers on whatsapp.account used by the safety net.

* ``_cz_dispatch_payload``: the replay path. Same per-change dispatch as the coexistence routes
  (``_process_messages`` / ``_process_message_echoes`` / ``_process_history``), made idempotent:
  messages whose wamid already exists in whatsapp.message are removed before
  ``_process_messages``; echoes and history are already deduplicated by wamid in the vendor code
  (``_process_message_echoes``: ``search_count msg_uid``; ``_wacoex_import_history_message``:
  ``search_count msg_uid``; ``_wacoex_history_media`` only completes a placeholder without file).
* ``_cz_process_statuses``: delivery ticks for coexistence accounts, forward-only.
* ``_find_active_channel_from_identifiers``: keeps the account's "Users to notify" out of the customer
  conversations (no Discuss popups/badges for them on every guest message). Kakao Hattı and the
  WhatsApp app read the conversations with sudo, so nothing else depends on that membership.
"""
import json
import logging
import traceback

from odoo import api, models

from . import collector as wa_collector
from . import wa_safety_logic as logic

_logger = logging.getLogger(__name__)


class WhatsAppAccount(models.Model):
    _inherit = "whatsapp.account"

    # -----------------------------------------------------------------------------------------
    # Replay
    # -----------------------------------------------------------------------------------------
    @api.model
    def _cz_dispatch_payload(self, payload, route, account=None, raw_text=None):
        """Process a stored delivery again. Each change in its own savepoint; failures are
        recorded in the current collector (the caller decides the row's state)."""
        Account = self.sudo()
        coll = wa_collector.current()
        marker = self.env["ir.config_parameter"].sudo().get_param("cz_wa_safety.simulate_failure_marker")
        for entry_id, field, value in logic.iter_changes(payload):
            if route == "direct":
                # same rule as the direct route: only the business account that owns the URL
                if not account or entry_id != (account.sudo().account_uid or ""):
                    if coll:
                        coll.note("entry %s is not this account's business account: dropped" % entry_id)
                    continue
            siblings = Account.search([("account_uid", "=", entry_id)]) if entry_id else Account.browse()
            if not siblings:
                if coll:
                    coll.note("no WhatsApp account for business account %s: dropped" % entry_id)
                continue
            if coll:
                coll.field = field
            try:
                with self.env.cr.savepoint():
                    if marker and logic.matches_marker(marker, json.dumps(value, ensure_ascii=False)):
                        raise RuntimeError("cz_wa_safety: simulated failure (system parameter "
                                           "cz_wa_safety.simulate_failure_marker)")
                    siblings._cz_process_one_change(field, value, replay=True)
            except Exception:  # noqa: BLE001 - one bad change must not lose the others
                if coll:
                    coll.fail(logic.tail(traceback.format_exc()))
                _logger.warning("cz_wa_safety: replay of a %s change failed", field, exc_info=True)
            finally:
                if coll:
                    coll.field = None

    def _cz_target(self, value):
        """The account of the number the change belongs to (same rule as the vendor routes)."""
        phone_uid = (value.get("metadata") or {}).get("phone_number_id")
        return self.filtered(lambda a: a.phone_uid == phone_uid)[:1] if phone_uid else self[:1]

    def _cz_process_one_change(self, field, value, replay=False):
        target = self._cz_target(value)
        if not target:
            coll = wa_collector.current()
            if coll:
                coll.note("change %s for a number not configured here: dropped" % field)
            return
        if field == "messages":
            if value.get("statuses"):
                target._cz_process_statuses(value)
            if value.get("messages"):
                uids = [m.get("id") for m in value["messages"] if isinstance(m, dict) and m.get("id")]
                known = self.env["whatsapp.message"].sudo().search([("msg_uid", "in", uids)]).mapped("msg_uid") \
                    if uids else []
                new_value, skipped = logic.filter_new_messages(value, known)
                if skipped:
                    _logger.info("cz_wa_safety: replay skipped %s message(s) already in Odoo", skipped)
                if new_value.get("messages"):
                    target._process_messages(new_value)
        elif field == "smb_message_echoes":
            target._process_message_echoes(value)  # deduplicated by wamid in the vendor code
        elif field == "history":
            target._process_history(value)  # deduplicated by wamid in the vendor code
        else:
            _logger.info("cz_wa_safety: replay ignores field %r", field)

    # -----------------------------------------------------------------------------------------
    # Quiet notify users: not members of the customer conversations
    # -----------------------------------------------------------------------------------------
    @api.model
    def _cz_quiet_notify_enabled(self):
        flag = self.env["ir.config_parameter"].sudo().get_param("cz_wa_safety.quiet_notify_users", "1")
        return str(flag).strip().lower() not in ("0", "false", "no", "")

    def _cz_remove_notify_members(self, channels):
        """Drop this account's "Users to notify" from ``channels`` (WhatsApp conversations).
        Never raises: a failure here must not cost the guest's message."""
        if not channels or not self._cz_quiet_notify_enabled():
            return 0
        partners = self.sudo().notify_user_ids.partner_id
        if not partners:
            return 0
        try:
            with self.env.cr.savepoint():
                members = self.env["discuss.channel.member"].sudo().search([
                    ("channel_id", "in", channels.ids), ("partner_id", "in", partners.ids)])
                count = len(members)
                members.unlink()
                return count
        except Exception:  # noqa: BLE001
            _logger.warning("cz_wa_safety: could not remove notify users from channel(s) %s",
                            channels.ids, exc_info=True)
            return 0

    def _find_active_channel_from_identifiers(self, *args, **kwargs):
        # Every lookup goes through here: number (_find_active_channel), and number/BSUID/wa_id
        # (_find_active_channel_from_whatsapp_message_values with whatsapp_identifiers installed).
        channel = super()._find_active_channel_from_identifiers(*args, **kwargs)
        if channel:
            for account in self:
                account._cz_remove_notify_members(channel)
        return channel

    # -----------------------------------------------------------------------------------------
    # Delivery statuses (ticks), forward-only
    # -----------------------------------------------------------------------------------------
    @api.model
    def _cz_statuses_enabled(self):
        flag = self.env["ir.config_parameter"].sudo().get_param("cz_wa_safety.statuses_enabled", "1")
        return str(flag).strip().lower() not in ("0", "false", "no", "")

    def _cz_process_statuses(self, value):
        """Apply ``value['statuses']`` without ever moving a tick backwards.

        The statuses that pass the forward-only filter are handed to the native
        ``whatsapp.message._process_statuses`` (the same helper Odoo's own webhook uses, already
        overridden by whatsapp_coexistence to tolerate unknown statuses such as ``played``), so
        failures get Odoo's own error handling. If that helper does not exist, a minimal write of
        ``state`` (and ``failure_reason`` when the field exists) is done instead.
        Returns the number of statuses applied.
        """
        if not self._cz_statuses_enabled():
            return 0
        statuses = [s for s in (value.get("statuses") or []) if isinstance(s, dict)]
        if not statuses:
            return 0
        WaMessage = self.env["whatsapp.message"].sudo()
        known_states = set(WaMessage._fields["state"].get_values(self.env))
        uids = list({s.get("id") for s in statuses if s.get("id")})
        messages = WaMessage.search([("msg_uid", "in", uids)]) if uids else WaMessage
        current = {m.msg_uid: m.state for m in messages}
        keep = logic.filter_statuses(statuses, current, known_states)
        if not keep:
            return 0
        if hasattr(WaMessage, "_process_statuses"):
            WaMessage._process_statuses(dict(value, statuses=[entry for entry, _state in keep]))
        else:  # pragma: no cover - fallback, native helper missing
            by_uid = {m.msg_uid: m for m in messages}
            has_reason = "failure_reason" in WaMessage._fields
            for entry, state in keep:
                vals = {"state": state}
                if state == "error" and has_reason:
                    vals["failure_reason"] = logic.failure_reason(entry)
                by_uid[entry["id"]].write(vals)
        return len(keep)
