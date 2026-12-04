from odoo import api, fields, models


class CzWebsiteBranch(models.Model):
    _name = 'cz.website.branch'
    _description = 'Choco Zuma branch shown on the website'
    _order = 'sequence, id'

    name = fields.Char(required=True, translate=True, help='Shown as "Choco Zuma <name>".')
    slug = fields.Char(
        required=True, help='Web address part: /sube/<slug>. Lowercase, no spaces.')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    district = fields.Char(translate=True)
    address = fields.Text()
    hours = fields.Char(translate=True, help='For example: Her gun 09:00 - 00:00')
    phone = fields.Char(help='Optional. Shown as a call button.')
    menu_url = fields.Char('Menu link (FineDine)')
    maps_url = fields.Char('Directions link')
    review_url = fields.Char('Google review link')
    website_url = fields.Char(compute='_compute_website_url')

    _sql_constraints = [
        ('slug_uniq', 'unique(slug)', 'Each branch needs its own web address (slug).'),
    ]

    @api.onchange('name')
    def _onchange_name_slug(self):
        for branch in self:
            if branch.name and not branch.slug:
                branch.slug = self.env['ir.http']._slugify(branch.name)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('slug'):
                vals['slug'] = self.env['ir.http']._slugify(vals['slug'])
        return super().create(vals_list)

    def write(self, vals):
        if vals.get('slug'):
            vals['slug'] = self.env['ir.http']._slugify(vals['slug'])
        return super().write(vals)

    @api.depends('slug')
    def _compute_website_url(self):
        for branch in self:
            branch.website_url = f'/sube/{branch.slug}' if branch.slug else False
