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
    '/kakao-hazinesi-kvkk',
}
REDIRECT_RE = re.compile(
    r'^/(?:sube/[\w-]+|shop/page/\d+|shop/category/[\w-]+(?:/page/\d+)?|shop/[\w-]+-\d+)/?$')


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
