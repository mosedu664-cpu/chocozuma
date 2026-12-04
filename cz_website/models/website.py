from odoo import fields, models
from odoo.http import request

B2B_MENU_NAME = 'İşletmeler için'
# Site name in Plausible: one site for b2b.chocozuma.com now and www.chocozuma.com later.
PLAUSIBLE_SITE = 'chocozuma.com'


class Website(models.Model):
    _inherit = 'website'

    cz_new_home = fields.Boolean(
        'Choco Zuma new homepage',
        help='On: "/" shows the brand homepage and the current B2B homepage is served at /b2b. '
             'Off: "/" shows the B2B homepage again and /b2b redirects to it.')

    cz_whatsapp = fields.Char(
        'WhatsApp numarası',
        help='Ülke koduyla, sadece rakam: 905xxxxxxxxx. Sitedeki WhatsApp bağlantıları ve telefon yazısı bundan gelir.')
    cz_iban = fields.Char('Banka IBAN', help='Havale ile ödemede sipariş onay sayfasında gösterilen IBAN.')

    cz_public_prices = fields.Boolean(
        'Fiyatlar herkese açık',
        help='Açık: giriş yapmamış ziyaretçiler B2B bölümünde (/b2b, /shop, ürün sayfaları) '
             'aşağıdaki fiyat listesinin fiyatlarını görür; sipariş yine yalnız giriş yapan '
             'müşterilere açıktır. Kapalı: ziyaretçiler fiyat görmez (eski düzen).')
    cz_public_pricelist_id = fields.Many2one(
        'product.pricelist', 'Ziyaretçi fiyat listesi',
        help='Giriş yapmamış ziyaretçilere gösterilen liste fiyatı (B2B Base).')

    def write(self, vals):
        res = super().write(vals)
        if 'cz_new_home' in vals:
            for website in self:
                website._cz_sync_menu()
        if {'cz_whatsapp', 'cz_iban'} & set(vals) and not self.env.context.get('cz_live_init'):
            self.env['cz.website.live']._cz_apply_live_site()
        return res

    def _cz_visitor_prices(self):
        """True when this request is a visitor's and visitors see list prices."""
        return bool(self.cz_public_prices and self.cz_public_pricelist_id
                    and self.env.user._is_public())

    def _get_current_pricelist(self):
        """Visitors (public user) get the public list price pricelist while
        "Fiyatlar herkese açık" is on. Logged-in customers are untouched: they keep
        their own pricelist (contract prices stay private to them)."""
        if self._cz_visitor_prices():
            return self.cz_public_pricelist_id.sudo()
        # /shop stores the visitor's pricelist in the session. Once the visitor logs
        # in, drop it so the customer gets their own pricelist, never the list price.
        if (request and self.cz_public_pricelist_id and not self.env.user._is_public()
                and request.session.get('website_sale_current_pl') == self.cz_public_pricelist_id.id):
            request.session.pop('website_sale_current_pl')
        return super()._get_current_pricelist()

    def _cz_plausible_domain(self):
        """Plausible site name for the visit counter, or False. No counting on
        staging (neutralized copy of production) or for staff."""
        if self.env['ir.config_parameter'].sudo().get_param('database.is_neutralized'):
            return False
        if self.env.user._is_internal():
            return False
        return PLAUSIBLE_SITE

    def _cz_contract_uid(self):
        """The current user's id if their company is a contract customer, else False.
        Rendered in the page body (never in the cached <head>), so each user only
        ever sees their own id, and only when the answer is yes."""
        user = self.env.user
        if user._is_public():
            return False
        return user.id if user.sudo().partner_id.commercial_partner_id.cz_contract else False

    def _cz_sync_menu(self):
        """Keep the top menu in step with the homepage switch:
        add or remove the "Isletmeler icin" entry and point the old
        "/#teslimat" anchor to the B2B page."""
        self.ensure_one()
        Menu = self.env['website.menu'].sudo()
        top = self.menu_id
        if not top:
            return
        menus = Menu.search([('website_id', '=', self.id), ('id', 'child_of', top.id)])
        entry = menus.filtered(lambda m: m.url == '/b2b' and m.parent_id == top)
        if self.cz_new_home:
            menus.filtered(lambda m: m.url == '/#teslimat').write({'url': '/b2b#teslimat'})
            if not entry:
                Menu.create({
                    'name': B2B_MENU_NAME,
                    'url': '/b2b',
                    'parent_id': top.id,
                    'website_id': self.id,
                    'sequence': max(top.child_id.mapped('sequence') or [0]) + 10,
                })
        else:
            menus.filtered(lambda m: m.url == '/b2b#teslimat').write({'url': '/#teslimat'})
            entry.unlink()
