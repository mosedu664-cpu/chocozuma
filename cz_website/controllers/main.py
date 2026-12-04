import logging
import re

from markupsafe import Markup
from odoo import http
from odoo.addons.website.controllers.main import Website
from odoo.http import request

_logger = logging.getLogger(__name__)

PHONE_RE = re.compile(r'^\+?[0-9 ()-]{10,20}$')
MAX_LEN = 120
PRODUCTS_PER_CATEGORY = 6


def sitemap_branches(env, rule, qs):
    for branch in env['cz.website.branch'].sudo().search([]):
        loc = f'/sube/{branch.slug}'
        if not qs or qs.lower() in loc:
            yield {'loc': loc}


class CzWebsite(Website):

    # ------------------------------------------------------------------
    # Homepage
    # ------------------------------------------------------------------
    @http.route('/', type='http', auth='public', website=True, sitemap=True)
    def index(self, **kw):
        if not request.website.cz_new_home:
            return super().index(**kw)
        return request.render('cz_website.home', {
            'branches': request.env['cz.website.branch'].sudo().search([]),
            'additional_title': 'Çikolata, kahvaltı ve tatlı',
            'website_meta_description': (
                "Choco Zuma: 2018'den beri İstanbul'da eritilmiş çikolata, kruvasan "
                "kahvaltı ve tatlılar. Şubelerimizi ve menümüzü keşfedin; işletmeler "
                "için toptan viennoiserie ve tatlı."),
        })

    # ------------------------------------------------------------------
    # B2B landing
    # ------------------------------------------------------------------
    def _cz_catalog(self):
        """Top-level eCommerce categories with a few published products each."""
        Category = request.env['product.public.category']
        Product = request.env['product.template']
        website_domain = request.website.website_domain()
        catalog = []
        for category in Category.search([('parent_id', '=', False)] + website_domain):
            products = Product.search(
                [('public_categ_ids', 'child_of', category.id), ('is_published', '=', True)]
                + website_domain,
                limit=PRODUCTS_PER_CATEGORY, order='website_sequence, id')
            if products:
                catalog.append((category, products))
        return catalog

    @http.route('/b2b', type='http', auth='public', website=True, sitemap=True)
    def cz_b2b(self, talep=None, **kw):
        zones = request.env['cz.website.zone'].sudo().search([])
        return request.render('cz_website.b2b', {
            'catalog': self._cz_catalog(),
            'zones': zones,
            'district_options': zones.get_district_options(),
            'branches': request.env['cz.website.branch'].sudo().search([]),
            'is_member': not request.website.is_public_user(),
            'request_state': talep,
            'additional_title': 'İşletmeler için toptan viennoiserie ve tatlı',
            'website_meta_description': (
                "Kafe, restoran ve oteller için %100 tereyağlı viennoiserie ve servise "
                "hazır tatlılar. Fırından vitrine 8 dakika, İstanbul Avrupa Yakası'nda "
                "haftada 2 sabit teslimat günü. Ücretsiz deneme kutusu isteyin."),
        })

    @http.route('/b2b/deneme-talebi', type='http', auth='public', website=True,
                methods=['POST'], sitemap=False)
    def cz_b2b_tasting_request(self, **post):
        # Honeypot: real visitors never fill the hidden "website" field.
        if post.get('website'):
            return request.redirect('/b2b?talep=ok#deneme')

        values = {key: (post.get(key) or '').strip()[:MAX_LEN]
                  for key in ('business', 'contact', 'phone', 'district')}
        zones = request.env['cz.website.zone'].sudo().search([])
        districts = {district for district, _zone in zones.get_district_options()}
        districts.add('Diğer')
        valid = (
            values['business'] and values['contact']
            and PHONE_RE.match(values['phone'])
            and values['district'] in districts
            and post.get('consent')
        )
        if not valid:
            return request.redirect('/b2b?talep=hata#deneme')

        website = request.website
        lead_vals = {
            'name': f"Deneme kutusu: {values['business']}",
            'type': 'opportunity',
            'partner_name': values['business'],
            'contact_name': values['contact'],
            'phone': values['phone'],
            'description': Markup('İlçe: {}<br/>Kaynak: {}/b2b deneme kutusu formu<br/>KVKK onayı: evet').format(
                values['district'], website.domain or ''),
            'company_id': website.company_id.id,
            'tag_ids': [(4, request.env.ref('cz_website.crm_tag_tasting_box').id)],
            'source_id': request.env.ref('cz_website.utm_source_tasting_box').id,
        }
        lead = request.env['crm.lead'].sudo().with_company(website.company_id).create(lead_vals)
        _logger.info('cz_website: tasting box lead %s created', lead.id)
        return request.redirect('/b2b?talep=ok#deneme')

    # ------------------------------------------------------------------
    # Branches
    # ------------------------------------------------------------------
    @http.route('/subelerimiz', type='http', auth='public', website=True, sitemap=True)
    def cz_branches(self, **kw):
        return request.render('cz_website.branches', {
            'branches': request.env['cz.website.branch'].sudo().search([]),
            'additional_title': 'Şubelerimiz',
            'website_meta_description': (
                'Choco Zuma şubeleri: adres, çalışma saatleri, menü ve yol tarifi.'),
        })

    @http.route('/sube/<string:slug>', type='http', auth='public', website=True,
                sitemap=sitemap_branches)
    def cz_branch(self, slug, **kw):
        branch = request.env['cz.website.branch'].sudo().search([('slug', '=', slug)], limit=1)
        if not branch:
            return request.redirect('/subelerimiz', code=301)
        return request.render('cz_website.branch', {
            'branch': branch,
            'additional_title': f'Choco Zuma {branch.name}',
            'website_meta_description': (
                f"Choco Zuma {branch.name}: {branch.address or ''}. {branch.hours or ''}"),
        })
