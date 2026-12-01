# -*- coding: utf-8 -*-
from odoo import api, fields, models


class CzLoyaltyMember(models.Model):
    _name = "cz.loyalty.member"
    _description = "Kakao Hazinesi member (one wallet per phone, all branches)"
    _order = "last_visit desc, id desc"
    _rec_name = "display_label"

    phone = fields.Char(index=True, help="Normalised +90XXXXXXXXXX. Empty for a guest who hides their number "
                                         "behind a WhatsApp username: then wa_bsuid identifies them.")
    wa_bsuid = fields.Char(string="WhatsApp user id (BSUID)", index=True, copy=False,
                           help="Meta's business-scoped user id (e.g. TR.1177606498252423), sent with every "
                                "message since June 2026. The only identifier of a guest who uses a WhatsApp "
                                "username and hides their number.")
    partner_id = fields.Many2one("res.partner", ondelete="restrict", index=True)
    name = fields.Char(string="First name")
    display_label = fields.Char(compute="_compute_display_label")
    ledger_ids = fields.One2many("cz.loyalty.ledger", "member_id")
    reward_ids = fields.One2many("cz.loyalty.reward", "member_id")
    beans = fields.Integer(compute="_compute_beans", store=True, help="Beans in the current bowl")
    total_visits = fields.Integer(compute="_compute_beans", store=True)
    cycles_done = fields.Integer(compute="_compute_beans", store=True, help="Full pouches completed")
    first_visit = fields.Datetime()
    last_visit = fields.Datetime(index=True)
    awaiting_consent = fields.Boolean(default=False)
    marketing_optin = fields.Boolean(string="Marketing consent")
    marketing_optin_date = fields.Datetime()
    blocked = fields.Boolean(help="Blocked members never earn (fraud review).")

    _sql_constraints = [
        ("phone_uniq", "unique(phone)", "One wallet per phone number."),
        ("wa_bsuid_uniq", "unique(wa_bsuid)", "One wallet per WhatsApp user id."),
        ("identity_set", "CHECK(phone IS NOT NULL OR wa_bsuid IS NOT NULL)",
         "A wallet needs a phone number or a WhatsApp user id."),
    ]

    @api.depends("name", "phone", "wa_bsuid")
    def _compute_display_label(self):
        for m in self:
            m.display_label = f"{m.name or '—'} ({m.phone or 'WhatsApp @' + (m.wa_bsuid or '?')})"

    @api.depends("ledger_ids.beans", "ledger_ids.kind")
    def _compute_beans(self):
        for m in self:
            m.total_visits = len(m.ledger_ids.filtered(lambda l: l.kind == "earn"))
            m.cycles_done = len(m.ledger_ids.filtered(lambda l: l.kind == "bowl"))
            m.beans = max(sum(m.ledger_ids.mapped("beans")), 0)

    @api.model
    def _find_guest(self, phone=False, bsuid=False):
        """The wallet of a guest known by phone and/or WhatsApp user id (BSUID)."""
        Member = self.sudo()
        member = Member.search([("phone", "=", phone)], limit=1) if phone else Member
        if not member and bsuid:
            member = Member.search([("wa_bsuid", "=", bsuid)], limit=1)
        return member

    def _learn_identity(self, phone=False, bsuid=False):
        """Complete a wallet with the identifier it lacks (never overwrite one it has, never
        take one another wallet already owns: two wallets of one person are merged by hand)."""
        self.ensure_one()
        vals = {}
        if bsuid and not self.wa_bsuid and not self.sudo().search_count([("wa_bsuid", "=", bsuid)]):
            vals["wa_bsuid"] = bsuid
        if phone and not self.phone and not self.sudo().search_count([("phone", "=", phone)]):
            vals["phone"] = phone
        if vals:
            self.sudo().write(vals)

    @api.model
    def _find_or_create(self, phone, profile_name=False, bsuid=False, partner=False):
        member = self._find_guest(phone, bsuid)
        if member:
            member._learn_identity(phone, bsuid)
            return member, False
        if not phone and not bsuid:
            raise ValueError("cz_loyalty: a wallet needs a phone number or a WhatsApp user id")
        Partner = self.env["res.partner"].sudo()
        if not partner and phone:
            partner = Partner.search([("phone_sanitized", "=", phone)], limit=1)
            if not partner:
                tail = phone[-10:]
                partner = Partner.search(["|", ("mobile", "like", tail), ("phone", "like", tail)], limit=1)
        if not partner:
            partner = Partner.create({"name": profile_name or phone or "WhatsApp", "mobile": phone or False,
                                      "company_id": False})
        name = (profile_name or partner.name or "").strip()
        if not name or sum(c.isdigit() for c in name) >= 6 or name.startswith(("*", "!")):
            name = False
        return self.sudo().create({"phone": phone or False, "wa_bsuid": bsuid or False, "partner_id": partner.id,
                                   "name": name and name.split(" ")[0].capitalize()}), True


class CzLoyaltyLedger(models.Model):
    _name = "cz.loyalty.ledger"
    _description = "Kakao Hazinesi bean movement"
    _order = "id desc"

    member_id = fields.Many2one("cz.loyalty.member", required=True, ondelete="cascade", index=True)
    kind = fields.Selection(
        [("earn", "Visit"), ("welcome", "Welcome bean"), ("reverse", "Refund reversal"), ("bowl", "Pouch full (new cycle)"),
         ("manual", "Manual correction"), ("migration", "Migration")],
        required=True,
    )
    beans = fields.Integer(required=True)
    pos_order_id = fields.Many2one("pos.order", index=True, ondelete="set null")
    pos_config_id = fields.Many2one("pos.config", string="Branch")
    company_id = fields.Many2one("res.company", string="Issuing company", help="Company whose sale earned the bean")
    reward_id = fields.Many2one("cz.loyalty.reward")
    note = fields.Char()

    def init(self):
        super().init()
        # One earn line per receipt, enforced by the database (idempotency guarantee).
        self.env.cr.execute(
            "CREATE UNIQUE INDEX IF NOT EXISTS cz_loyalty_ledger_earn_once "
            "ON cz_loyalty_ledger (pos_order_id) WHERE kind = 'earn'"
        )
