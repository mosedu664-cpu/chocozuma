# -*- coding: utf-8 -*-
import logging

from odoo import api, models

_logger = logging.getLogger(__name__)


class WhatsappMessage(models.Model):
    _inherit = "whatsapp.message"

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        # Fallback for messages written without message_post (coexistence history import, other modules).
        # Idempotent: a message already folded in by message_post is skipped. Never raises.
        try:
            Thread = self.env["cz.pos.wa.thread"].sudo()
            Channel = self.env["discuss.channel"].sudo()
            for wa in records:
                mail = wa.mail_message_id
                if not mail or mail.model != "discuss.channel" or not mail.res_id:
                    continue
                with self.env.cr.savepoint():
                    channel = Channel.browse(mail.res_id).exists()
                    if channel and channel.channel_type == "whatsapp":
                        Thread._cz_note_message(channel, mail, wa_message=wa)
        except Exception:  # noqa: BLE001
            _logger.exception("cz_pos_whatsapp: conversation row update failed (message is unaffected)")
        return records

    def write(self, vals):
        res = super().write(vals)
        # Delivery ticks (sent ✓, delivered ✓✓, read, error): tell the open panels, best effort.
        if "state" in vals:
            try:
                self._cz_notify_state()
            except Exception:  # noqa: BLE001
                _logger.exception("cz_pos_whatsapp: tick notification failed")
        return res

    def _cz_notify_state(self):
        mails = self.mapped("mail_message_id").filtered(lambda m: m.model == "discuss.channel" and m.res_id)
        if not mails:
            return
        threads = self.env["cz.pos.wa.thread"].sudo().search([("channel_id", "in", mails.mapped("res_id"))])
        if threads:
            threads._cz_notify()
