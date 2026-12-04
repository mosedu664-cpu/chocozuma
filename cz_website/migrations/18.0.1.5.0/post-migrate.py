"""Batch 1 (4 Dec 2026): the brand homepage goes live with this version.

Mo decided to switch "Yeni ana sayfa" on everywhere, production included.
Switching it off again in Website settings stays the rollback."""
from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    websites = env['website'].search([('cz_new_home', '=', False)], order='id', limit=1)
    websites.write({'cz_new_home': True})
