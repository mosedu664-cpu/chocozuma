# -*- coding: utf-8 -*-
"""18.0.1.1.0 — the «Bekleyen» rule changed (wider Turkish closers, 24 h window, honest timer).

Every conversation row is recomputed once from its last messages, so old threads that ended with
«Tamam», «Teşekkürler», a sticker… leave the waiting list, and the rest get a correct start time.
Same code as the button «Konuşmaları yeniden tara» (one SQL pass, last 30 messages per conversation,
a savepoint per conversation). It never blocks the upgrade: on failure the button can be pressed later.
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    try:
        with cr.savepoint():
            env = api.Environment(cr, SUPERUSER_ID, {})
            count = env["cz.pos.wa.thread"]._cz_rebuild()
        _logger.info("cz_pos_whatsapp 18.0.1.1.0: %s conversations recomputed", count)
    except Exception:  # noqa: BLE001
        _logger.exception("cz_pos_whatsapp 18.0.1.1.0: recompute failed — press «Konuşmaları yeniden tara» on the POS")
