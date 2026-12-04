from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    cz_contract = fields.Boolean(
        'Anlaşmalı müşteri',
        help='İşaretliyse bu firmanın kullanıcıları sitede minimum sipariş tutarı görmez ve teslimat '
             'ücretsiz görünür. Firmanın ana kaydında işaretleyin; bağlı kişiler ondan alır.')
