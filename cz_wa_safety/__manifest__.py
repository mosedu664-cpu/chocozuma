# -*- coding: utf-8 -*-
{
    "name": "Choco Zuma — WhatsApp webhook safety net",
    "version": "18.0.1.0.3",
    "summary": "Journal every WhatsApp webhook delivery before processing; replay failures; alert admins; delivery ticks on coexistence",
    "description": """
No WhatsApp payload Meta hands us may be lost silently.

* Every POST on /whatsapp/webhook/ and /whatsapp/coexistence/webhook/... is written raw to
  «Webhook günlüğü» in its own committed transaction before processing.
* Failed deliveries (even a single change the vendor swallowed) are replayed every 10 minutes,
  idempotently (wamid), max 5 attempts with backoff; button «Yeniden işle».
* Admins get an internal Odoo message (never WhatsApp) when a row still fails after a replay or
  more than 3 fail within an hour; one alert per hour max.
* Retention: processed rows 14 days, failed rows 60 days (KVKK).
* Direct coexistence route: delivery statuses (ticks), forward only.
* Quiet notify users (1.0.1): the account's "Users to notify" are kept out of the customer
  conversations, so no Discuss popup or badge for every guest message. Switch:
  ``cz_wa_safety.quiet_notify_users`` (1 = on, 0 = off). The upgrade removes them from the
  existing WhatsApp conversations once; messages are untouched.
* 1.0.2: depends on Odoo's official ``whatsapp_identifiers`` (WhatsApp usernames / BSUID, June
  2026): without it a guest who hides their number cannot be received nor answered. The quiet
  notify hook moved to ``_find_active_channel_from_identifiers``, the path every lookup takes.
* 1.0.3: a delivery that failed in a collision (several messages of one guest within seconds,
  e.g. stickers; Odoo's phone-blacklist row or channel member created twice) is replayed about
  20 s later through a cron trigger, instead of waiting for the next 10-minute run.

Rollback: uninstall. RC Studio's whatsapp_coexistence files are not modified.
    """,
    "author": "Choco Zuma Yönetim",
    "license": "LGPL-3",
    "category": "Marketing/WhatsApp",
    "depends": ["mail", "whatsapp", "whatsapp_identifiers", "whatsapp_coexistence"],
    "data": [
        "security/ir.model.access.csv",
        "data/config_data.xml",
        "data/cron.xml",
        "views/webhook_log_views.xml",
    ],
    "uninstall_hook": "uninstall_hook",
    "installable": True,
    "application": False,
}
