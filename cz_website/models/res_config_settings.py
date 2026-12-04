from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    cz_new_home = fields.Boolean(related='website_id.cz_new_home', readonly=False)
    cz_whatsapp = fields.Char(related='website_id.cz_whatsapp', readonly=False)
    cz_iban = fields.Char(related='website_id.cz_iban', readonly=False)
