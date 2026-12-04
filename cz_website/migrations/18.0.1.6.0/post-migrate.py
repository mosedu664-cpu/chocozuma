"""Batch 1, decision of 4 Dec 2026: B2B list prices are public.

Visitors see the "B2B Base" list prices; logged-in customers keep their own
pricelist. Switching "Fiyatlar herkese açık" off in Website settings (block
"Choco Zuma") brings back the old behaviour in one step.
"""
import logging

from odoo import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    website = env['website'].search([], order='id', limit=1)
    if not website or website.cz_public_pricelist_id:
        return
    Pricelist = env['product.pricelist'].with_context(active_test=False)
    domain = [('name', '=ilike', 'B2B Base'), ('active', '=', True)]
    pricelist = Pricelist.search(domain + [('company_id', 'in', [website.company_id.id, False])], limit=1)
    if not pricelist:
        _logger.warning('cz_website: pricelist "B2B Base" not found, prices stay hidden for visitors.')
        return
    website.write({'cz_public_pricelist_id': pricelist.id, 'cz_public_prices': True})
    _logger.info('cz_website: visitors now see the list prices of pricelist %s.', pricelist.id)
