from odoo import fields, models

# Sort Turkish letters right after their Latin base letter.
TR_SORT = str.maketrans({
    'Ç': 'C~', 'ç': 'c~', 'Ğ': 'G~', 'ğ': 'g~', 'İ': 'I~', 'ı': 'i', 'Ö': 'O~',
    'ö': 'o~', 'Ş': 'S~', 'ş': 's~', 'Ü': 'U~', 'ü': 'u~',
})


class CzWebsiteZone(models.Model):
    _name = 'cz.website.zone'
    _description = 'B2B delivery zone (districts and fixed delivery days)'
    _order = 'sequence, id'

    name = fields.Char(required=True, help='Internal name, for example "Bolge A".')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    days = fields.Char(
        required=True, translate=True,
        help='Delivery days, comma separated. For example: Carsamba, Cuma')
    cutoffs = fields.Char(
        translate=True, help='Order cut-offs, comma separated. For example: Sali 14:00, Persembe 14:00')
    districts = fields.Text(
        required=True, help='Districts served by this zone, comma separated.')

    def _split(self, value):
        return [part.strip() for part in (value or '').split(',') if part.strip()]

    def get_days(self):
        self.ensure_one()
        return self._split(self.days)

    def get_cutoffs(self):
        self.ensure_one()
        return self._split(self.cutoffs)

    def get_districts(self):
        self.ensure_one()
        return self._split(self.districts)

    def get_district_options(self):
        """Sorted (district, zone) pairs for every active zone."""
        pairs = [(district, zone) for zone in self for district in zone.get_districts()]
        return sorted(pairs, key=lambda pair: pair[0].translate(TR_SORT))
