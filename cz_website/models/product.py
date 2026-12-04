"""Visitors see list prices but never buy: ordering stays with logged-in customers."""
from odoo import models


def _cz_visitor_prices(env):
    website = env['website'].get_current_website(fallback=False)
    return bool(website and website._cz_visitor_prices())


class ProductProduct(models.Model):
    _inherit = 'product.product'

    def _is_add_to_cart_allowed(self):
        if _cz_visitor_prices(self.env):
            return False
        return super()._is_add_to_cart_allowed()


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    def _website_show_quick_add(self):
        if _cz_visitor_prices(self.env):
            return False
        return super()._website_show_quick_add()
