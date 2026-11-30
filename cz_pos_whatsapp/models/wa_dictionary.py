# -*- coding: utf-8 -*-
from odoo import api, fields, models

from . import wa_text

TAG_SELECTION = [(k, v) for k, v in wa_text.TAG_LABELS.items()]


class CzPosWaQuickReply(models.Model):
    _name = "cz.pos.wa.quick.reply"
    _description = "Kakao Hattı quick reply"
    _order = "sequence, id"

    name = fields.Char(string="Chip", required=True, help="Short label on the chip (Menü, Ödeme…)")
    code = fields.Char(index=True, help="Technical code used by the panel (beklet, alindi, ozet, kakao, sure…)")
    body = fields.Text(string="Text", required=True, translate=False,
                       help="Placeholders: {ad} {menü_linki} {süre} {toplam} {ürünler} {ödeme} {adres} {durum} {kalan} {hediye}")
    tags = fields.Char(help="Tag codes that bring this chip to the front, comma separated "
                            "(siparis, adres, odeme, durum, sikayet, soru, rezervasyon)")
    kind = fields.Selection([("chip", "Chip"), ("system", "Used by a button")], default="chip", required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    config_ids = fields.Many2many(
        "pos.config", "cz_pos_wa_quick_reply_config_rel", "quick_reply_id", "config_id", string="Şubeler",
        help="Empty = every POS. Filled = only these POS see this reply. A reply limited to a POS replaces, on "
             "that POS, the general reply that has the same code (so each branch can have its own «Havale» "
             "text with its own company's bank details, or its own greeting).")

    @api.model
    def _cz_for_config(self, config):
        """The replies one POS may use: the general ones (no branch) + the ones of this POS; a branch reply
        hides the general reply with the same code. Order: sequence, id (the model order)."""
        replies = self.sudo().search(["|", ("config_ids", "=", False), ("config_ids", "in", config.ids)])
        own_codes = {r.code for r in replies if r.config_ids and r.code}
        return replies.filtered(lambda r: r.config_ids or not r.code or r.code not in own_codes)

    def _cz_dict(self):
        return [{"id": r.id, "name": r.name, "code": r.code or "", "body": r.body or "",
                 "tags": [t.strip() for t in (r.tags or "").split(",") if t.strip()], "kind": r.kind} for r in self]


class CzPosWaAlias(models.Model):
    _name = "cz.pos.wa.alias"
    _description = "Kakao Hattı dictionary (guest words → product)"
    _order = "hits desc, id desc"

    name = fields.Char(string="Guest wrote", required=True)
    key = fields.Char(index=True, compute="_compute_key", store=True, readonly=False)
    product_id = fields.Many2one("product.product", required=True, ondelete="cascade", index=True)
    config_id = fields.Many2one("pos.config", string="Branch", ondelete="cascade", index=True,
                                help="Empty = every branch")
    hits = fields.Integer(default=1, help="Times a cashier chose this product for these words")
    seeded = fields.Boolean(help="Added by hand / at setup: trusted from day one")
    confirmed = fields.Boolean(compute="_compute_confirmed", store=True,
                               help="Green in the draft cart: seeded or chosen at least twice")

    _sql_constraints = [("key_product_branch_uniq", "unique(key, product_id, config_id)",
                         "This word is already linked to this product for this branch.")]

    @api.depends("name")
    def _compute_key(self):
        for a in self:
            a.key = wa_text.alias_key(a.name) if a.name else False

    @api.depends("hits", "seeded")
    def _compute_confirmed(self):
        for a in self:
            a.confirmed = bool(a.seeded or a.hits >= 2)

    @api.model
    def _cz_learn(self, key, product, config):
        """A cashier picked `product` for the guest words `key`: count it (2 identical picks = green)."""
        key = wa_text.alias_key(key)
        if not key or not product:
            return False
        alias = self.sudo().search([("key", "=", key), ("product_id", "=", product.id),
                                    ("config_id", "=", config.id)], limit=1)
        if alias:
            alias.hits += 1
        else:
            alias = self.sudo().create({"name": key, "key": key, "product_id": product.id, "config_id": config.id})
        return alias


class CzPosWaSent(models.Model):
    _name = "cz.pos.wa.sent"
    _description = "Kakao Hattı message sent from the POS"
    _order = "id desc"

    mail_message_id = fields.Many2one("mail.message", ondelete="cascade", index=True)
    channel_id = fields.Many2one("discuss.channel", ondelete="cascade", index=True)
    config_id = fields.Many2one("pos.config", ondelete="set null")
    user_id = fields.Many2one("res.users", default=lambda self: self.env.user, ondelete="set null")
    employee_name = fields.Char()
    employee_label = fields.Char(help="Shown on the bubble (first name)")
    quick_reply_id = fields.Many2one("cz.pos.wa.quick.reply", ondelete="set null")
    kind = fields.Char(help="free, chip, beklet, alindi, ozet")
    ok = fields.Boolean()
    error = fields.Char()
