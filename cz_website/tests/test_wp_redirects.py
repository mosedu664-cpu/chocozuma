from odoo.tests import BaseCase, tagged

from ..models.ir_http import WP_REDIRECTS, cz_wordpress_redirect


@tagged('post_install', '-at_install')
class TestWordPressRedirects(BaseCase):

    def test_map(self):
        self.assertEqual(cz_wordpress_redirect('/about/'), ('/hakkimizda', 301))
        self.assertEqual(cz_wordpress_redirect('/about'), ('/hakkimizda', 301))
        self.assertEqual(cz_wordpress_redirect('/choco-zuma-l-mobile-kayasehir/'), ('/sube/kayasehir', 301))
        self.assertEqual(cz_wordpress_redirect('/choco-zuma-l-mobile-metrokent/'), ('/sube/metrokent', 301))
        self.assertEqual(cz_wordpress_redirect('/choco-zuma-l-mobile-golet/'), ('/subelerimiz', 301))
        self.assertEqual(cz_wordpress_redirect('/menu-sec-4/'), ('/subelerimiz', 301))
        self.assertEqual(cz_wordpress_redirect('/kvkk/'), ('/basvuru-kvkk', 301))
        self.assertEqual(cz_wordpress_redirect('/kvkk-onay/'), ('/basvuru-acik-riza', 301))
        self.assertEqual(cz_wordpress_redirect('/logisitcs/'), ('/b2b#teslimat', 301))
        self.assertEqual(cz_wordpress_redirect('/yonetim/'), ('/', 301))
        self.assertEqual(cz_wordpress_redirect('/store/', 'a=1'), ('/b2b?a=1', 301))

    def test_careers_go_to_contact(self):
        for path in ('/karyier/', '/kariyer-thank-you/', '/hiring_old/', '/karyier'):
            self.assertEqual(cz_wordpress_redirect(path), ('/iletisim', 301))
        # Every redirect is permanent and stays on the same host.
        for key in WP_REDIRECTS:
            url, code = cz_wordpress_redirect(key + '/')
            self.assertEqual(code, 301)
            self.assertTrue(url.startswith('/'), url)

    def test_no_loop_and_odoo_routes_untouched(self):
        # Pages that exist on Odoo: only the old trailing-slash form moves.
        self.assertIsNone(cz_wordpress_redirect('/franchise'))
        self.assertEqual(cz_wordpress_redirect('/franchise/'), ('/franchise', 301))
        self.assertIsNone(cz_wordpress_redirect('/subelerimiz'))
        for path in ('/', '/shop', '/b2b', '/web/login', '/my', '/hakkimizda', '/sube/kayasehir', '/iletisim', '/kariyer',
                     '/basvuru-kvkk', '/whatsapp/webhook', '/odoo'):
            self.assertIsNone(cz_wordpress_redirect(path), path)
        # A target never redirects again.
        for target in WP_REDIRECTS.values():
            if target.startswith('/'):
                self.assertIsNone(cz_wordpress_redirect(target.split('#')[0]), target)
