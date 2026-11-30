# -*- coding: utf-8 -*-
import logging

from odoo import models

_logger = logging.getLogger(__name__)


class DiscussChannel(models.Model):
    _inherit = "discuss.channel"

    def message_post(self, **kwargs):
        message = super().message_post(**kwargs)
        # Kakao Hattı upkeep: never raise, never block the webhook or the sender.
        try:
            for channel in self:
                if channel.channel_type == "whatsapp" and message:
                    with self.env.cr.savepoint():
                        self.env["cz.pos.wa.thread"].sudo()._cz_note_message(channel, message)
        except Exception:  # noqa: BLE001
            _logger.exception("cz_pos_whatsapp: conversation row update failed (message is unaffected)")
        return message
