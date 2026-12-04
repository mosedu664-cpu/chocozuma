from odoo import http
from odoo.addons.account.controllers.terms import TermsController
from odoo.addons.website.controllers.main import Website
from odoo.http import request

TERMS_URL = '/satis-sozlesmesi'


def sitemap_branches(env, rule, qs):
    for branch in env['cz.website.branch'].sudo().search([]):
        loc = f'/sube/{branch.slug}'
        if not qs or qs.lower() in loc:
            yield {'loc': loc}


class CzWebsite(Website):

    def _cz_b2b_home_page(self):
        """The website.page currently served at "/" (the live B2B homepage)."""
        return request.env['website.page'].sudo().search(
            [('url', '=', '/')] + request.website.website_domain(),
            order='website_id asc, id desc', limit=1)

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

    @http.route('/b2b', type='http', auth='public', website=True, sitemap=True)
    def cz_b2b(self, **kw):
        """Serve the live B2B homepage view, unchanged, at /b2b.

        The view itself (website.homepage) is not copied or modified: it stays
        the single source of the B2B landing until it is moved into this
        module. With the switch off, /b2b simply goes back to "/"."""
        page = self._cz_b2b_home_page()
        if not request.website.cz_new_home or not page or not page.is_visible:
            return request.redirect('/', code=302)
        # Same call Odoo uses to serve a website.page (ir.http._serve_page).
        return request.render(page.view_id.id, {
            'main_object': page.with_context(can_publish_unsudo_main_object=True),
        })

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

    @http.route('/franchise', type='http', auth='public', website=True, sitemap=True)
    def cz_franchise(self, **kw):
        return request.render('cz_website.franchise', {
            'additional_title': 'Franchise başvurusu',
            'website_meta_description': (
                'Choco Zuma franchise başvurusu: bütçenizi ve yatırım düşündüğünüz '
                'lokasyonu paylaşın, ekibimiz sizinle iletişime geçsin.'),
        })

    @http.route('/basvuru-kvkk', type='http', auth='public', website=True, sitemap=False)
    def cz_application_kvkk(self, **kw):
        return request.render('cz_website.basvuru_kvkk', {
            'additional_title': 'KVKK Aydınlatma Metni (başvurular)',
            'website_meta_description': 'İş ve franchise başvuruları için KVKK Aydınlatma Metni.',
        })

    @http.route('/basvuru-acik-riza', type='http', auth='public', website=True, sitemap=False)
    def cz_application_consent(self, **kw):
        return request.render('cz_website.basvuru_acik_riza', {
            'additional_title': 'KVKK Açık Rıza Onay Metni (başvurular)',
            'website_meta_description': 'İş ve franchise başvuruları için KVKK Açık Rıza Onay Metni.',
        })

    @http.route('/kariyer', type='http', auth='public', website=True, sitemap=False)
    def cz_careers(self, **kw):
        """Careers are not collected on the site: the contact page instead."""
        return request.redirect('/iletisim', code=301)


class CzTerms(TermsController):

    @http.route('/terms', type='http', auth='public', website=True, sitemap=False)
    def terms_conditions(self, **kwargs):
        """Odoo's own /terms page is empty for us (an error page). Product pages and
        the checkout link to it, so it points to the sales contract instead."""
        return request.redirect(TERMS_URL, code=301)
