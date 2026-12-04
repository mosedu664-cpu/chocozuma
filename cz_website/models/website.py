from urllib.parse import quote

from odoo import fields, models

B2B_MENU_NAME = 'İşletmeler için'


class Website(models.Model):
    _inherit = 'website'

    cz_new_home = fields.Boolean(
        'Choco Zuma new homepage',
        help='On: "/" shows the new brand homepage and the B2B landing lives at /b2b. '
             'Off: the previous homepage is shown again.')
    cz_whatsapp = fields.Char(
        'WhatsApp number',
        help='International format without + or spaces, for example 905xxxxxxxxx. '
             'Used by the WhatsApp buttons. Empty hides the buttons.')

    def write(self, vals):
        res = super().write(vals)
        if 'cz_new_home' in vals:
            for website in self:
                website._cz_sync_menu()
        return res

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

    def cz_whatsapp_url(self, text=None):
        self.ensure_one()
        number = ''.join(ch for ch in (self.cz_whatsapp or '') if ch.isdigit())
        if not number:
            return False
        url = f'https://wa.me/{number}'
        if text:
            url += f'?text={quote(text)}'
        return url
