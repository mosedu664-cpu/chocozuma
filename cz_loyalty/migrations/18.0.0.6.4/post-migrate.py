# -*- coding: utf-8 -*-
"""0.6.4: give every existing wallet its WhatsApp user id (BSUID).

A member who later turns on a WhatsApp username writes without a phone number; without
the BSUID on the wallet they would get a new empty wallet. Every message Meta delivers
carries both ``wa_id`` (the number) and ``user_id`` (the BSUID) in ``contacts`` while the
number is still visible: the cz_wa_safety journal keeps those payloads (14 days), so the
link is learned from there. Only the program's own accounts are read (a BSUID is scoped
to a business portfolio). Idempotent; never overwrites a BSUID; skips conflicts."""
import json
import logging
import re

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def _norm(raw):
    digits = re.sub(r"\D", "", str(raw or ""))
    if len(digits) == 11 and digits.startswith("05"):
        digits = "90" + digits[1:]
    elif len(digits) == 10 and digits.startswith("5"):
        digits = "90" + digits
    return "+" + digits if 8 <= len(digits) <= 15 else False


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    if "cz.wa.webhook.log" not in env:
        return
    cfg = env["cz.loyalty.config"].get()
    domain = [("account_id", "in", cfg.wa_account_ids.ids)] if cfg.wa_account_ids else []
    pairs = {}
    for log in env["cz.wa.webhook.log"].search(domain, order="id"):
        try:
            payload = json.loads(log.payload or "{}")
        except ValueError:
            continue
        for entry in payload.get("entry") or []:
            for change in entry.get("changes") or []:
                for contact in (change.get("value") or {}).get("contacts") or []:
                    phone, bsuid = _norm(contact.get("wa_id")), contact.get("user_id")
                    if phone and bsuid and not re.search(r"[A-Za-z]", str(contact.get("wa_id"))):
                        pairs[phone] = bsuid
    Member = env["cz.loyalty.member"]
    linked = 0
    for phone, bsuid in pairs.items():
        member = Member.search([("phone", "=", phone), ("wa_bsuid", "=", False)], limit=1)
        if member and not Member.search_count([("wa_bsuid", "=", bsuid)]):
            member.wa_bsuid = bsuid
            linked += 1
    _logger.info("cz_loyalty 0.6.4: %s wallet(s) linked to their WhatsApp user id (%s pairs seen)",
                 linked, len(pairs))
