"""Batch 1: the brand homepage switch ("Yeni ana sayfa").

Staging (neutralized database) switches it on so it can be checked there.
Production keeps it off: until the domain day b2b.chocozuma.com keeps opening
the B2B landing page directly, and Mo switches it on himself in Website
settings on that day (decision of 4 Dec 2026).
"""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    if not env['ir.config_parameter'].sudo().get_param('database.is_neutralized'):
        return
    websites = env['website'].search([('cz_new_home', '=', False)], order='id', limit=1)
    websites.write({'cz_new_home': True})
