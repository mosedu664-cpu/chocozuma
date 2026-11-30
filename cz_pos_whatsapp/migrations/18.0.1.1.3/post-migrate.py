# -*- coding: utf-8 -*-
"""18.0.1.1.3 — quick replies can belong to a POS (cz.pos.wa.quick.reply.config_ids, empty = every POS).

Existing replies keep working: an empty «Şubeler» means "every POS", exactly as before. Two careful touches,
each in its own savepoint, none of which can block the upgrade:

1. «Selam» named one branch («Choco Zuma Kayaşehir'e hoş geldiniz»). The record is noupdate, so the new
   branch-neutral text of the data file would never reach an existing database: it is written here, and only
   if the text is still exactly the one this module shipped (a text edited by the manager is left alone).

2. A reply that carries bank details (an IBAN) belongs to ONE company. Until now every reply was global, so
   such a reply would show up on the next branch that gets Kakao Hattı, with another company's IBAN. Each
   global reply whose text contains an IBAN is limited to the POS that have actually sent it
   (cz.pos.wa.sent); if it was never sent, to the POS that have a Kakao Hattı account today. The other
   branch then simply has no such reply until the manager creates its own (same code, its own «Şubeler»).
   Nothing is read from or written to the repository: the bank details stay in the database.
"""
import logging
import re

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)

OLD_SELAM = "Merhaba, Choco Zuma Kayaşehir'e hoş geldiniz ✦ Size nasıl yardımcı olabiliriz?"
NEW_SELAM = "Merhaba, Choco Zuma'ya hoş geldiniz ✦ Size nasıl yardımcı olabiliriz?"
# TR + 2 check digits + 22 digits, written with or without spaces; or the word itself next to digits
IBAN_RE = re.compile(r"\bTR\s?\d{2}(?:\s?\d){20,22}\b|\bIBAN\b[^\n]{0,40}\d{4}", re.I)


def _neutral_greeting(env):
    reply = env.ref("cz_pos_whatsapp.qr_selam", raise_if_not_found=False)
    if reply and (reply.body or "").strip() == OLD_SELAM:
        reply.body = NEW_SELAM
        _logger.info("cz_pos_whatsapp 18.0.1.1.3: «Selam» is now branch-neutral")


def _bind_bank_replies(env):
    Reply = env["cz.pos.wa.quick.reply"].with_context(active_test=False)
    env.cr.execute("SELECT DISTINCT config_id FROM cz_pos_wa_config_account_rel")
    configured = env["pos.config"].browse([r[0] for r in env.cr.fetchall()]).exists()
    for reply in Reply.search([("config_ids", "=", False)]):
        if not IBAN_RE.search(reply.body or ""):
            continue
        used = env["cz.pos.wa.sent"].search([("quick_reply_id", "=", reply.id), ("config_id", "!=", False)]).mapped("config_id")
        target = used or configured
        if not target:
            _logger.warning("cz_pos_whatsapp 18.0.1.1.3: quick reply %s (%s) has bank details but no POS uses "
                            "Kakao Hattı yet: set its «Şubeler» by hand", reply.id, reply.name)
            continue
        reply.config_ids = [(6, 0, target.ids)]
        _logger.info("cz_pos_whatsapp 18.0.1.1.3: quick reply %s (%s) has bank details: limited to POS %s",
                     reply.id, reply.name, target.ids)


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    for step in (_neutral_greeting, _bind_bank_replies):
        try:
            with cr.savepoint():
                step(env)
        except Exception:  # noqa: BLE001 — never block the upgrade
            _logger.exception("cz_pos_whatsapp 18.0.1.1.3: %s failed (set «Şubeler» on the quick replies by hand)",
                              step.__name__)
