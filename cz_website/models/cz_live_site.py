"""The live B2B website, kept in this repository (cz_website/live).

On every install or upgrade of the module, _cz_apply_live_site() writes the
content of cz_website/live into the existing records of the live site:

- views listed in live/manifest.json, found by key on the website; every
  language listed for the view gets the same text, other languages are kept;
- website fields (custom_code_footer);
- CSS/JS files, as attachments owned by this module.

Rules (see CLAUDE.md, "Live site in the repository"):
- nothing is created except the module's own attachments, nothing is deleted;
- before a record is changed its current content is saved as a snapshot;
- when the record was changed outside the repository since the module last
  wrote it, that version is saved as an "edited" snapshot and a warning is
  logged;
- company data that must not be in the public repository (WhatsApp number,
  IBAN) is stored in Website settings and put in place of the {{cz:...}} tokens.
"""
import hashlib
import json
import logging
import re
from pathlib import Path

from odoo import api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

LIVE_DIR = Path(__file__).resolve().parent.parent / 'live'
TOKEN_RE = re.compile(r'\{\{cz:([a-z_]+)(?::([\w.-]+))?\}\}')
FOOTER_KEY = 'website.template_footer_minimalist'
CONFIRMATION_KEY = 'website_sale.confirmation_oe_structure_website_sale_confirmation_1'


def read_live(relpath):
    """Read a file of cz_website/live exactly as stored (no line-ending conversion)."""
    with open(LIVE_DIR / relpath, encoding='utf-8', newline='') as f:
        return f.read()


def _checksum(value):
    if isinstance(value, dict):
        value = json.dumps(value, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256((value or '').encode()).hexdigest()


def _xml_escape(text):
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def phone_display(digits):
    """905xxxxxxxxx -> 05xx xxx xx xx"""
    return f'0{digits[2:5]} {digits[5:8]} {digits[8:10]} {digits[10:12]}'


def render(text, values, escape_blocks):
    """Replace {{cz:block:<file>}} with the block file and the other tokens with values."""
    def sub(match):
        name, arg = match.group(1), match.group(2)
        if name == 'block':
            block = TOKEN_RE.sub(sub, read_live(f'blocks/{arg}'))
            return _xml_escape(block) if escape_blocks else block
        if name not in values:
            raise ValueError(f'Unknown token in cz_website/live: {name}')
        return values[name]
    result = TOKEN_RE.sub(sub, text)
    if '{{cz:' in result:
        raise ValueError('Unresolved token in cz_website/live')
    return result


class CzWebsiteSnapshot(models.Model):
    _name = 'cz.website.snapshot'
    _description = 'Choco Zuma website content snapshot'
    _order = 'id desc'

    name = fields.Char(required=True, readonly=True)
    target_model = fields.Selection(
        [('ir.ui.view', 'Sayfa / görünüm'), ('website', 'Website'), ('ir.attachment', 'Dosya')],
        required=True, readonly=True)
    target_id = fields.Integer(required=True, readonly=True)
    target_field = fields.Char(required=True, readonly=True)
    kind = fields.Selection([
        ('before', 'Modül yazmadan önce'),
        ('written', 'Modülün yazdığı'),
        ('edited', 'Depo dışında değiştirilmiş'),
    ], required=True, readonly=True)
    content = fields.Text(readonly=True, help='JSON for translated fields, text otherwise.')
    checksum = fields.Char(readonly=True)
    module_version = fields.Char(readonly=True)

    def action_restore(self):
        """Emergency rollback: put this saved content back (the current one is saved first).
        The next module upgrade writes the repository version again."""
        live = self.env['cz.website.live']
        for snap in self:
            if snap.kind == 'written' or snap.content is False:
                raise UserError(self.env._('Only snapshots with saved content can be restored.'))
            value = json.loads(snap.content) if snap.target_model == 'ir.ui.view' else snap.content
            live._cz_write(snap.target_model, snap.target_id, snap.target_field, value, snap.name,
                           reason='restore')
        return True


class CzWebsiteLive(models.AbstractModel):
    _name = 'cz.website.live'
    _description = 'Choco Zuma live website writer'

    # ---------------------------------------------------------------- reading
    def _cz_read(self, model, res_id, field):
        if model == 'ir.attachment':
            att = self.env['ir.attachment'].sudo().browse(res_id)
            return (att.raw or b'').decode()
        table = self.env[model]._table
        self.env.cr.execute(f'SELECT "{field}" FROM "{table}" WHERE id = %s', (res_id,))
        row = self.env.cr.fetchone()
        return row[0] if row else None

    def _cz_last_written(self, model, res_id, field):
        return self.env['cz.website.snapshot'].sudo().search([
            ('target_model', '=', model), ('target_id', '=', res_id),
            ('target_field', '=', field), ('kind', '=', 'written'),
        ], limit=1)

    # ---------------------------------------------------------------- writing
    def _cz_write(self, model, res_id, field, value, label, reason='upgrade'):
        """Write value if it differs from the database, with snapshots. Returns True if written."""
        Snapshot = self.env['cz.website.snapshot'].sudo()
        version = self.env['ir.module.module'].sudo().search(
            [('name', '=', 'cz_website')], limit=1).latest_version
        current = self._cz_read(model, res_id, field)
        if model == 'ir.ui.view' and isinstance(current, dict):
            value = {**current, **value}  # languages not managed here are kept as they are
        last = self._cz_last_written(model, res_id, field)
        if _checksum(current) == _checksum(value):
            if not last or last.checksum != _checksum(value):
                # baseline, so a later change outside the repository is recognised
                Snapshot.create({
                    'name': label, 'target_model': model, 'target_id': res_id, 'target_field': field,
                    'kind': 'written', 'checksum': _checksum(value), 'module_version': version,
                })
            return False
        kind = 'edited' if last and last.checksum != _checksum(current) else 'before'
        if kind == 'edited':
            _logger.warning('cz_website: %s was changed outside the repository; '
                            'that version is kept as a snapshot and replaced.', label)
        Snapshot.create({
            'name': label, 'target_model': model, 'target_id': res_id, 'target_field': field,
            'kind': kind, 'checksum': _checksum(current), 'module_version': version,
            'content': json.dumps(current, ensure_ascii=False) if isinstance(current, dict) else current,
        })
        if model == 'ir.attachment':
            att = self.env['ir.attachment'].sudo().browse(res_id)
            att.write({'raw': value.encode(), 'mimetype': att.mimetype})
        elif model == 'ir.ui.view':
            self.env.cr.execute(
                'UPDATE ir_ui_view SET arch_db = %s::jsonb, write_date = now() at time zone \'UTC\' '
                'WHERE id = %s', (json.dumps(value, ensure_ascii=False), res_id))
            self.env['ir.ui.view'].invalidate_model(['arch_db'])
        else:
            table = self.env[model]._table
            self.env.cr.execute(f'UPDATE "{table}" SET "{field}" = %s WHERE id = %s', (value, res_id))
            self.env[model].invalidate_model([field])
        Snapshot.create({
            'name': label, 'target_model': model, 'target_id': res_id, 'target_field': field,
            'kind': 'written', 'checksum': _checksum(value), 'module_version': version,
        })
        _logger.info('cz_website: wrote %s (%s)', label, reason)
        return True

    # ---------------------------------------------------------------- values
    def _cz_find_view(self, website, key):
        return self.env['ir.ui.view'].sudo().with_context(active_test=False).search(
            [('key', '=', key), ('website_id', '=', website.id)])

    def _cz_init_settings(self, website):
        """First run: read the WhatsApp number and the IBAN from the live site itself."""
        if not website.cz_whatsapp:
            view = self._cz_find_view(website, FOOTER_KEY)
            arch = (view[:1] and self._cz_read('ir.ui.view', view[:1].id, 'arch_db') or {}).get('en_US') or ''
            match = re.search(r'wa\.me/(90\d{10})', arch)
            if match:
                website.with_context(cz_live_init=True).cz_whatsapp = match.group(1)
        if not website.cz_iban:
            view = self._cz_find_view(website, CONFIRMATION_KEY)
            arch = (view[:1] and self._cz_read('ir.ui.view', view[:1].id, 'arch_db') or {}).get('en_US') or ''
            match = re.search(r'IBAN\s*=\s*"(TR[\d ]+)"', arch)
            if match:
                website.with_context(cz_live_init=True).cz_iban = match.group(1)

    def _cz_import_contract_list(self, website):
        """Contract customers used to be a list of user ids in custom_code_head
        (window.CZ.ANLASMALI). Before that head is replaced by the repository
        version, tick "Anlaşmalı müşteri" on the companies of those users."""
        head = self._cz_read('website', website.id, 'custom_code_head') or ''
        match = re.search(r'ANLASMALI\s*:\s*\[(.*?)\]', head, re.DOTALL)
        if not match:
            return
        body = re.sub(r'/\*.*?\*/|//[^\n]*', '', match.group(1), flags=re.DOTALL)
        uids = [int(x) for x in re.findall(r'\d+', body)]
        users = self.env['res.users'].sudo().with_context(active_test=False).browse(uids).exists()
        partners = users.partner_id.commercial_partner_id.filtered(lambda p: not p.cz_contract)
        if partners:
            partners.write({'cz_contract': True})
            _logger.info('cz_website: %s contract customer(s) moved from custom_code_head to the '
                         '"Anlaşmalı müşteri" box.', len(partners))

    def _cz_values(self, website):
        digits = re.sub(r'\D', '', website.cz_whatsapp or '')
        if not re.fullmatch(r'90\d{10}', digits) or not website.cz_iban:
            return None
        return {'whatsapp': digits, 'phone': phone_display(digits), 'iban': website.cz_iban.strip()}

    # ---------------------------------------------------------------- entry point
    @api.model
    def _cz_apply_live_site(self):
        manifest = json.loads(read_live('manifest.json'))
        websites = self.env['website'].sudo().search([], order='id', limit=20)
        website = next((w for w in websites if self._cz_find_view(w, FOOTER_KEY)), None)
        if not website:
            _logger.info('cz_website: live site views not found in this database, nothing written.')
            return
        self._cz_init_settings(website)
        self._cz_import_contract_list(website)
        values = self._cz_values(website)
        if not values:
            _logger.warning('cz_website: WhatsApp number or IBAN missing in Website settings; '
                            'live site not written.')
            return
        written = 0
        for asset in manifest['assets']:
            att = self.env.ref(f'cz_website.{asset["xmlid"]}').sudo()
            text = render(read_live(asset['file']), values, escape_blocks=False)
            if att.mimetype != asset['mimetype']:
                att.write({'mimetype': asset['mimetype']})
            written += self._cz_write('ir.attachment', att.id, 'raw', text, f'file {asset["name"]}')
        for spec in manifest['views']:
            view = self._cz_find_view(website, spec['key'])
            if len(view) != 1:
                _logger.warning('cz_website: view %s not found once on %s, skipped.', spec['key'], website.name)
                continue
            text = render(read_live(spec['file']), values, escape_blocks=True)
            written += self._cz_write('ir.ui.view', view.id, 'arch_db', {lang: text for lang in spec['langs']},
                                      f'view {spec["key"]} ({view.id})')
        for spec in manifest['website_fields']:
            text = render(read_live(spec['file']), values, escape_blocks=False)
            written += self._cz_write('website', website.id, spec['field'], text, f'website {spec["field"]}')
        if written:
            self.env.registry.clear_cache('templates')
            self.env.registry.clear_cache()
        _logger.info('cz_website: live site applied, %s record(s) written.', written)
