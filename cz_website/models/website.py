from odoo import fields, models

B2B_MENU_NAME = 'İşletmeler için'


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

    def write(self, vals):
        res = super().write(vals)
        if 'cz_new_home' in vals:
            for website in self:
                website._cz_sync_menu()
        if {'cz_whatsapp', 'cz_iban'} & set(vals) and not self.env.context.get('cz_live_init'):
            self.env['cz.website.live']._cz_apply_live_site()
        return res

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
