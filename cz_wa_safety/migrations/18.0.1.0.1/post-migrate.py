# -*- coding: utf-8 -*-
"""1.0.1: take the WhatsApp accounts' "Users to notify" out of the existing customer
conversations, once. Only channel memberships are removed; messages, conversations and
Kakao Hattı rows are untouched. Rollback: set cz_wa_safety.quiet_notify_users = 0 (new
conversations add them again natively); the old memberships are not restored."""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    flag = env["ir.config_parameter"].get_param("cz_wa_safety.quiet_notify_users", "1")
    if str(flag).strip().lower() in ("0", "false", "no", ""):
        return
    Channel = env["discuss.channel"].with_context(active_test=False)
    total = 0
    for account in env["whatsapp.account"].with_context(active_test=False).search([]):
        partners = account.notify_user_ids.partner_id
        if not partners:
            continue
        members = env["discuss.channel.member"].search([
            ("channel_id", "in", Channel.search([("channel_type", "=", "whatsapp"),
                                                 ("wa_account_id", "=", account.id)]).ids),
            ("partner_id", "in", partners.ids)])
        total += len(members)
        members.unlink()
    _logger.info("cz_wa_safety 1.0.1: removed %s notify-user membership(s) from WhatsApp conversations", total)
