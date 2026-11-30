# -*- coding: utf-8 -*-
import logging

_logger = logging.getLogger(__name__)


def post_init_hook(env):
    """Fill the Kakao Hattı list from the WhatsApp history already in the database (loyalty bot excluded).
    Never blocks the install: a failure only means the list fills up with the next messages."""
    try:
        count = env["cz.pos.wa.thread"].sudo()._cz_rebuild()
        _logger.info("cz_pos_whatsapp: %s conversations indexed at install", count)
    except Exception:  # noqa: BLE001
        _logger.exception("cz_pos_whatsapp: initial backfill failed (run «Konuşmaları yeniden tara» later)")
