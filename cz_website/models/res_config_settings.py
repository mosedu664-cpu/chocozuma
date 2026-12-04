from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    cz_new_home = fields.Boolean(related='website_id.cz_new_home', readonly=False)
