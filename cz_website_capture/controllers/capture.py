"""TEMPORARY read-only route for Task 2: copy the live website into the repository.

TEMPORARY MODULE: delete the whole cz_website_capture folder before anything is merged to main.
Install it on staging before cz_website, so the capture is the database content as copied from production.

- Answers only on a neutralized database (Odoo.sh staging); 404 elsewhere.
- Answers only to a system administrator authenticated with an API key
  (Authorization: Bearer), on a read-only cursor.
- Only SELECT queries; it writes nothing.
"""
import base64
import json

from odoo import http
from odoo.http import request
from werkzeug.exceptions import NotFound

TEXT_MIMETYPES = ('text/css', 'text/javascript', 'application/javascript', 'text/scss', 'text/x-scss')


class CzWebsiteCapture(http.Controller):

    @http.route('/cz/website-capture', type='http', auth='bearer', methods=['GET'], readonly=True, csrf=False)
    def cz_website_capture(self, **kw):
        env = request.env
        params = env['ir.config_parameter'].sudo()
        if not params.get_param('database.is_neutralized') or not env.user.has_group('base.group_system'):
            raise NotFound()
        cr = env.cr

        def rows(query, args=None):
            cr.execute(query, args or ())
            cols = [c[0] for c in cr.description]
            return [dict(zip(cols, r)) for r in cr.fetchall()]

        websites = rows("""
            SELECT w.id, w.name, w.domain, w.default_lang_id, w.custom_code_head, w.custom_code_footer,
                   w.homepage_url,
                   (SELECT array_agg(l.code) FROM website_lang_rel r JOIN res_lang l ON l.id = r.lang_id
                     WHERE r.website_id = w.id) AS langs,
                   (SELECT code FROM res_lang WHERE id = w.default_lang_id) AS default_lang
              FROM website w ORDER BY w.id""")
        pages = rows("""
            SELECT p.id, p.url, p.view_id, p.website_id, p.is_published, p.website_indexed,
                   p.header_visible, p.footer_visible, p.header_overlay, p.date_publish
              FROM website_page p ORDER BY p.id""")
        # Views created or edited in the database: website-specific copies, page views,
        # and any qweb view that does not come from a module file.
        views = rows("""
            SELECT v.id, v.name, v.key, v.type, v.mode, v.priority, v.active, v.website_id,
                   v.inherit_id, v.model, v.arch_fs, v.arch_updated, v.track, v.visibility,
                   v.customize_show, v.website_meta_title, v.website_meta_description,
                   v.website_meta_keywords, v.website_meta_og_img, v.seo_name,
                   v.write_date, v.arch_db,
                   (SELECT array_agg(d.module || '.' || d.name) FROM ir_model_data d
                     WHERE d.model = 'ir.ui.view' AND d.res_id = v.id) AS xmlids
              FROM ir_ui_view v
             WHERE v.type = 'qweb'
               AND (v.website_id IS NOT NULL
                    OR v.id IN (SELECT view_id FROM website_page)
                    OR v.arch_fs IS NULL
                    OR v.arch_updated)
             ORDER BY v.id""")
        assets = rows("""
            SELECT id, name, bundle, directive, path, target, active, sequence, website_id
              FROM ir_asset ORDER BY id""")
        menus = rows("""
            SELECT id, name, url, parent_id, sequence, website_id, page_id, controller_page_id,
                   new_window, mega_menu_classes, mega_menu_content
              FROM website_menu ORDER BY id""")
        rewrites = rows("""
            SELECT id, name, url_from, url_to, redirect_type, website_id, active, sequence
              FROM website_rewrite ORDER BY id""")
        attachments = rows("""
            SELECT id, name, url, mimetype, res_model, res_id, res_field, public, type,
                   checksum, file_size, website_id, write_date
              FROM ir_attachment
             WHERE (mimetype = ANY(%s) OR res_model = 'ir.ui.view' OR url LIKE '/cz%%'
                    OR name ILIKE 'cz-%%' OR name ILIKE 'cz_%%')
               AND res_field IS NULL
             ORDER BY id""", (list(TEXT_MIMETYPES),))
        att_model = env['ir.attachment'].sudo()
        for att in attachments:
            if att['mimetype'] in TEXT_MIMETYPES and att['type'] == 'binary':
                raw = att_model.browse(att['id']).raw or b''
                att['content_b64'] = base64.b64encode(raw).decode()
        data = {
            'websites': websites, 'pages': pages, 'views': views, 'assets': assets,
            'menus': menus, 'rewrites': rewrites, 'attachments': attachments,
        }
        return request.make_response(
            json.dumps(data, default=str, ensure_ascii=False),
            headers=[('Content-Type', 'application/json; charset=utf-8'), ('Cache-Control', 'no-store')])
