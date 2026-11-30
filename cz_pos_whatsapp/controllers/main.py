# -*- coding: utf-8 -*-
from odoo import http
from odoo.exceptions import AccessError
from odoo.http import request


class CzPosWaMedia(http.Controller):

    @http.route("/cz_pos_whatsapp/media/<int:att_id>", type="http", auth="user", methods=["GET"])
    def media(self, att_id, config_id=None, **kw):
        """Photo / voice note of a guest conversation, for the POS panel only (guarded like every RPC)."""
        Desk = request.env["cz.pos.wa.desk"]
        att = request.env["ir.attachment"].sudo().browse(att_id).exists()
        if not att:
            return request.not_found()
        channel_id = att.res_id if att.res_model == "discuss.channel" else None
        if not channel_id:
            mail = request.env["mail.message"].sudo().search(
                [("attachment_ids", "in", att.id), ("model", "=", "discuss.channel")], limit=1)
            channel_id = mail.res_id if mail else None
        if not channel_id:
            return request.not_found()
        try:
            Desk._cz_guard(config_id, channel_id)
        except (AccessError, ValueError, TypeError):
            return request.not_found()
        try:
            stream = request.env["ir.binary"]._get_stream_from(att)
            response = stream.get_response()
        except Exception:  # noqa: BLE001 — fallback for an older ir.binary
            data = att.raw or b""
            response = request.make_response(
                data, headers=[("Content-Type", att.mimetype or "application/octet-stream"),
                               ("Cache-Control", "private, max-age=3600")])
        return response
