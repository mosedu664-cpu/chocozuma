# -*- coding: utf-8 -*-
"""A WhatsApp message keeps the time it was written, not the time Odoo stored it.

A delivery that is retried (collision, safety-net replay) or delivered late by Meta was
stored with the time of the retry, so a guest's question could appear AFTER the reply the
staff typed on the phone meanwhile. whatsapp.account._process_messages /
_process_message_echoes put the WhatsApp timestamps in the context
(``wacoex_real_dates``: wamid -> naive UTC datetime); the post uses them as its date.
"""
from odoo import models


class DiscussChannel(models.Model):
    _inherit = "discuss.channel"

    def message_post(self, **kwargs):
        dates = self.env.context.get("wacoex_real_dates")
        uid = kwargs.get("whatsapp_inbound_msg_uid")
        if dates and uid and uid in dates and "date" not in kwargs:
            kwargs["date"] = dates[uid]
        return super().message_post(**kwargs)
