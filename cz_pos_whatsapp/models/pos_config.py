# -*- coding: utf-8 -*-
import logging

from odoo import api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

DEFAULT_TEST_PHONES = "+905444436338\n+905333760295"
GROUP_XMLID = "cz_pos_whatsapp.group_wa_desk"


class PosConfig(models.Model):
    _inherit = "pos.config"

    # Settings (back office, POS managers). They are restricted to managers so a plain cashier session
    # never even loads them: the POS only reads the two computed fields below.
    cz_wa_account_ids = fields.Many2many(
        "whatsapp.account", "cz_pos_wa_config_account_rel", "config_id", "account_id",
        string="Kakao Hattı: WhatsApp hesapları", groups="point_of_sale.group_pos_manager",
        help="WhatsApp numbers this POS reads and answers. Empty = Kakao Hattı is off for this POS (rollback). "
             "The loyalty bot accounts (Kakao Hazinesi settings) can never be chosen.")
    cz_wa_send_mode = fields.Selection(
        [("off", "Kapalı (yalnız okuma)"), ("test", "Test (yalnız test numaraları)"), ("live", "Canlı")],
        string="Kakao Hattı: gönderim", default="test", required=True, groups="point_of_sale.group_pos_manager",
        help="Off: the cashier can read but not send. Test: replies only go to the test phones below. Live: everyone.")
    cz_wa_test_phones = fields.Text(
        string="Kakao Hattı: test numaraları", default=DEFAULT_TEST_PHONES, groups="point_of_sale.group_pos_manager",
        help="One phone per line or comma separated. In Test mode only these numbers can receive replies.")
    cz_wa_menu_url = fields.Char(
        string="Kakao Hattı: menü linki", groups="point_of_sale.group_pos_manager",
        help="Filled into the «Menü» quick reply ({menü_linki}).")
    cz_wa_open_from = fields.Float(
        string="Kakao Hattı: açılış saati", default=8.0, groups="point_of_sale.group_pos_manager",
        help="Timers pause outside opening hours and show «Açılışta». Same value for open and close = always open.")
    cz_wa_open_to = fields.Float(string="Kakao Hattı: kapanış saati", default=23.5, groups="point_of_sale.group_pos_manager")
    cz_wa_pricelist_id = fields.Many2one(
        "product.pricelist", string="Kakao Hattı: WhatsApp fiyat listesi", groups="point_of_sale.group_pos_manager",
        help="Applied to orders created with «Sepete Dök» (must also be one of this POS's available pricelists).")
    cz_wa_fiscal_position_id = fields.Many2one(
        "account.fiscal.position", string="Kakao Hattı: paket mali pozisyonu", groups="point_of_sale.group_pos_manager",
        help="Applied to orders created with «Sepete Dök» (must also be one of this POS's fiscal positions).")

    # Read by the POS (non-stored, computed per session user: zero cost and no button for everyone else).
    cz_wa_desk = fields.Boolean(compute="_compute_cz_wa_desk")
    cz_wa_desk_info = fields.Json(compute="_compute_cz_wa_desk")

    @api.model
    def _cz_wa_all_companies_ctx(self):
        """Context that switches off company filtering. The POS may load with allowed_company_ids=[branch]
        while the WhatsApp account is allowed for another company only: the Many2many then reads back
        EMPTY and the button silently disappears (seen on staging)."""
        try:
            return {"allowed_company_ids": self.env["res.company"].sudo().search([]).ids}
        except Exception:  # noqa: BLE001
            return {}

    @api.model
    def _cz_wa_bot_accounts(self):
        """Loyalty bot numbers (Kakao Hazinesi): their conversations never reach the cashier panel."""
        try:
            Config = self.env["cz.loyalty.config"].sudo().with_context(**self._cz_wa_all_companies_ctx())
            return Config.get().wa_account_ids.sudo()
        except Exception:  # noqa: BLE001
            _logger.exception("cz_pos_whatsapp: could not read the loyalty bot accounts")
            return self.env["whatsapp.account"].sudo()

    def _cz_wa_configured_accounts(self):
        """The accounts chosen on this POS, whatever the company context of the caller.

        Two independent reads, merged: the ORM with every company allowed, and the relation table itself
        (immune to record rules, company filters and a cached, filtered value of the field)."""
        self.ensure_one()
        Account = self.env["whatsapp.account"].sudo().with_context(**self._cz_wa_all_companies_ctx())
        accounts = Account
        try:
            accounts |= self.sudo().with_context(**self._cz_wa_all_companies_ctx()).cz_wa_account_ids
        except Exception:  # noqa: BLE001
            _logger.exception("cz_pos_whatsapp: ORM read of the POS accounts failed (config %s)", self.id)
        if isinstance(self.id, int):
            try:
                self.flush_model(["cz_wa_account_ids"])
                self.env.cr.execute(
                    "SELECT account_id FROM cz_pos_wa_config_account_rel WHERE config_id = %s", (self.id,))
                ids = [r[0] for r in self.env.cr.fetchall()]
                if ids:
                    accounts |= Account.browse(ids).exists()
            except Exception:  # noqa: BLE001
                _logger.exception("cz_pos_whatsapp: SQL read of the POS accounts failed (config %s)", self.id)
        return accounts

    def _cz_wa_allowed_accounts(self):
        """Accounts this POS may read and answer: configured − loyalty bot. Company context is ignored on
        purpose (see _cz_wa_all_companies_ctx); the security is the group + the explicit choice on the POS."""
        self.ensure_one()
        accounts = self._cz_wa_configured_accounts()
        return accounts - self._cz_wa_bot_accounts().with_env(accounts.env)

    def _compute_cz_wa_desk(self):
        in_group = False
        try:
            in_group = self.env.user.has_group(GROUP_XMLID)
        except Exception:  # noqa: BLE001
            in_group = False
        for config in self:
            config.cz_wa_desk = False
            config.cz_wa_desk_info = {}
            if not in_group or not config.id:
                continue
            try:
                accounts = config._cz_wa_allowed_accounts()
                if not accounts:
                    continue
                sudo = config.sudo()
                config.cz_wa_desk = True
                config.cz_wa_desk_info = {
                    "account_ids": accounts.ids,
                    "send_mode": sudo.cz_wa_send_mode,
                    "menu_url": sudo.cz_wa_menu_url or "",
                    "open_from": sudo.cz_wa_open_from or 0.0,
                    "open_to": sudo.cz_wa_open_to or 0.0,
                    "pricelist_id": sudo.cz_wa_pricelist_id.id or False,
                    "fiscal_position_id": sudo.cz_wa_fiscal_position_id.id or False,
                    "branch": config.name,
                }
            except Exception:  # noqa: BLE001 — never break the POS load
                _logger.exception("cz_pos_whatsapp: flag computation failed for config %s", config.id)
                config.cz_wa_desk = False
                config.cz_wa_desk_info = {}

    @api.constrains("cz_wa_account_ids")
    def _check_cz_wa_accounts(self):
        bots = self._cz_wa_bot_accounts()
        for config in self:
            chosen = config._cz_wa_configured_accounts()
            clash = chosen & bots.with_env(chosen.env)
            if clash:
                raise ValidationError(
                    "Kakao Hazinesi bot numarası (%s) kasada gösterilemez. Bu konuşmaları bot cevaplıyor."
                    % ", ".join(clash.mapped("name")))

    def _cz_wa_test_phone_set(self):
        from odoo.addons.cz_loyalty.models.tools import normalize_phone
        out = set()
        for chunk in (self.sudo().cz_wa_test_phones or "").replace(",", "\n").splitlines():
            p = normalize_phone(chunk.strip())
            if p:
                out.add(p)
        return out

    def action_cz_wa_rebuild(self):
        """Re-read the recent WhatsApp history into the Kakao Hattı list (safe to run any time)."""
        count = self.env["cz.pos.wa.thread"].sudo()._cz_rebuild()
        return {
            "type": "ir.actions.client", "tag": "display_notification",
            "params": {"title": "Kakao Hattı ✦", "message": "%s konuşma yeniden tarandı." % count,
                       "type": "success", "sticky": False},
        }
