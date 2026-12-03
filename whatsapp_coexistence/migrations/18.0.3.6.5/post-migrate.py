# -*- coding: utf-8 -*-
"""3.6.5: the empty bubbles left by customer reactions get their emoji back.

Before 3.6.5 a reaction to a message typed on the shop phone (its wamid built on the
customer's BSUID, the reaction's on the phone number) was posted by Odoo as an EMPTY
message. Their emoji is still in the cz_wa_safety journal (raw payloads): write it as the
message text (a lone emoji is a "closer" for Kakao Hattı, so the conversation no longer
looks unanswered), then rebuild the Kakao Hattı rows. Nothing is deleted."""
import json
import logging

from markupsafe import Markup

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    if "cz.wa.webhook.log" not in env:
        return
    cr.execute("""
        SELECT m.id, w.msg_uid
          FROM mail_message m
          JOIN whatsapp_message w ON w.mail_message_id = m.id
         WHERE m.model = 'discuss.channel' AND m.message_type = 'whatsapp_message'
           AND COALESCE(NULLIF(regexp_replace(COALESCE(m.body, ''), '<[^>]*>', '', 'g'), ''), '') = ''
           AND NOT EXISTS (SELECT 1 FROM message_attachment_rel r WHERE r.message_id = m.id)
           AND m.create_date > now() - interval '60 days'
           AND w.msg_uid IS NOT NULL
    """)
    rows = cr.fetchall()
    Log = env["cz.wa.webhook.log"].with_context(active_test=False)
    fixed = 0
    for mail_id, uid in rows:
        log = Log.search([("wamids", "ilike", uid)], limit=1)
        if not log:
            continue
        try:
            payload = json.loads(log.payload or "{}")
        except ValueError:
            continue
        emoji = None
        for entry in payload.get("entry") or []:
            for change in entry.get("changes") or []:
                value = change.get("value") or {}
                for msg in (value.get("messages") or []) + (value.get("message_echoes") or []):
                    if msg.get("id") == uid and msg.get("type") == "reaction":
                        emoji = (msg.get("reaction") or {}).get("emoji")
        if emoji:
            env["mail.message"].browse(mail_id).write({"body": Markup("<p>%s</p>") % emoji})
            fixed += 1
    _logger.info("whatsapp_coexistence 3.6.5: %s empty reaction bubble(s) of %s got their emoji", fixed, len(rows))
    if fixed and "cz.pos.wa.thread" in env:
        try:
            env["cz.pos.wa.thread"]._cz_rebuild()
        except Exception:  # noqa: BLE001
            _logger.warning("whatsapp_coexistence 3.6.5: Kakao Hattı rebuild failed", exc_info=True)
