"""Domain switch (see CLAUDE.md, Task 1 decisions).

Once the website's own address (Website settings > Domain) is set to the new
canonical address, public pages opened on the old b2b.chocozuma.com address get
a 301 to the same page on the new address. Only the allowlisted public pages
move: login, portal, cart, checkout, payment, POS, backend, webhooks and every
API route keep working on the old address. While the website address is empty
or still b2b.chocozuma.com, nothing happens.
"""
import re
from urllib.parse import urlsplit

import werkzeug
from odoo import models
from odoo.http import request

OLD_HOST = 'b2b.chocozuma.com'
REDIRECT_PATHS = {
    '/', '/b2b', '/shop', '/subelerimiz', '/hakkimizda', '/iletisim', '/deneme-kutusu',
    '/teslimat-iptal-iade', '/gizlilik-kvkk', '/satis-sozlesmesi', '/kvkk-aydinlatma-metni',
    '/franchise', '/basvuru-kvkk', '/basvuru-acik-riza',
    '/kakao-hazinesi-kvkk',
}
REDIRECT_RE = re.compile(
    r'^/(?:sube/[\w-]+|shop/page/\d+|shop/category/[\w-]+(?:/page/\d+)?|shop/[\w-]+-\d+)/?$')


# Old WordPress URLs of chocozuma.com (page-sitemap.xml, 4 Dec 2026). Once
# www.chocozuma.com points to Odoo, links to these old pages land here; the bare
# chocozuma.com does the same with deploy/hostinger/htaccess.txt (same map).
# Keys without the trailing slash. A value equal to the key means: only the
# old "/key/" form moves (the page exists on Odoo without the slash).
WP_REDIRECTS = {
    '/about': '/hakkimizda',
    '/subelerimiz': '/subelerimiz',
    '/choco-zuma-l-mobile': '/subelerimiz',
    '/choco-zuma-l-mobile-kayasehir': '/sube/kayasehir',
    '/choco-zuma-l-mobile-metrokent': '/sube/metrokent',
    '/choco-zuma-l-mobile-golet': '/subelerimiz',
    '/choco-zuma-l-mobile-atakent': '/subelerimiz',
    '/choco-zuma-l-mobile-beylikduzu': '/subelerimiz',
    '/choco-zuma-l-mobile-karakoy': '/subelerimiz',
    '/drinks': '/subelerimiz',
    '/extra': '/subelerimiz',
    '/menu-2': '/subelerimiz',
    '/menu-final': '/subelerimiz',
    '/menu-sec-2': '/subelerimiz',
    '/menu-sec-3': '/subelerimiz',
    '/menu-sec-4': '/subelerimiz',
    '/menu-sec-5': '/subelerimiz',
    '/price-list': '/subelerimiz',
    '/franchise': '/franchise',
    '/franchise-thank-you': '/franchise',
    '/hiring_old': '/iletisim',  # careers are no longer collected on the site
    '/karyier': '/iletisim',
    '/kariyer-thank-you': '/iletisim',
    '/kvkk': '/basvuru-kvkk',
    '/kvkk-onay': '/basvuru-acik-riza',
    '/our-products': '/b2b',
    '/packges': '/b2b',
    '/store': '/b2b',
    '/logisitcs': '/b2b#teslimat',
    '/yonetim': '/',
}


def cz_wordpress_redirect(path, query=''):
    """(url, 301) for an old WordPress URL, or None."""
    key = path.rstrip('/') if path != '/' else path
    target = WP_REDIRECTS.get(key)
    if not target or (target == key and not path.endswith('/')):
        return None
    if query and '#' not in target:
        target = f'{target}?{query}'
    return target, 301


def cz_canonical_url(host, path, query, website_domain):
    """The new URL for a request, or None when the request stays where it is."""
    if (host or '').split(':')[0].lower() != OLD_HOST or not website_domain:
        return None
    target = urlsplit(website_domain if '://' in website_domain else f'https://{website_domain}')
    if not target.hostname or target.hostname.lower() == OLD_HOST:
        return None
    if path not in REDIRECT_PATHS and not REDIRECT_RE.match(path):
        return None
    return f'https://{target.netloc}{path}' + (f'?{query}' if query else '')


class IrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    @classmethod
    def _frontend_pre_dispatch(cls):
        super()._frontend_pre_dispatch()
        httpreq = request.httprequest
        if httpreq.method not in ('GET', 'HEAD') or not getattr(request, 'website', None):
            return
        url = cz_canonical_url(httpreq.host, httpreq.path, httpreq.query_string.decode(),
                               request.website.domain)
        if url:
            werkzeug.exceptions.abort(request.redirect(url, code=301, local=False))

    @classmethod
    def _serve_fallback(cls):
        """Old WordPress URLs have no Odoo route: answer them before Odoo looks
        for a page or returns a 404. Odoo's own routes never get here."""
        httpreq = request.httprequest
        if httpreq.method in ('GET', 'HEAD'):
            hit = cz_wordpress_redirect(httpreq.path, httpreq.query_string.decode())
            if hit:
                url, code = hit
                return request.redirect(url, code=code)
        return super()._serve_fallback()
