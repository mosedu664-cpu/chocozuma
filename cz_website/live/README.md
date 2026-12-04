# Live B2B website

The pages, styles and scripts of the live website (b2b.chocozuma.com), copied
from the database. This folder is the only place they are changed: nobody edits
these pages in the Odoo website editor or in the database (see CLAUDE.md).

- `manifest.json` lists what the module writes. Views are found by their key on
  the website; each listed language gets the same text, other languages stay.
- `views/<id>-<name>.xml` is the stored view text. `{{cz:block:<file>}}` is
  replaced with `blocks/<file>` (XML-escaped). A block used in several places
  (the same script twice in one view, the same style in several pages) is one
  file, so the copies cannot drift apart.
- `assets/` are the CSS/JS files the pages load, served as attachments owned by
  the module (`/web/content/cz_website.live_asset_*/<name>`). Bump the `?v=` in
  the view when a file changes.
- `website/custom_code_footer.html` is the website's footer code.
- `{{cz:whatsapp}}`, `{{cz:phone}}` and `{{cz:iban}}` come from Website settings
  (block "Choco Zuma"); they are never written in this repository.

Every module upgrade writes this folder into the database. Before changing a
record the module saves its current content in Website > Configuration >
Choco Zuma > Sayfa yedekleri, where a version can be restored in an emergency.

`website/custom_code_head.html` holds the order rules (`window.CZ`). Contract
customers are not listed there: the page body adds the logged-in user's own id
to `window.CZ.ANLASMALI` only when their company has the "Anlaşmalı müşteri"
box ticked (customer card, Sales tab).

`window.CZ.FIYAT_ACIK` is set in the page body only for visitors while
"Fiyatlar herkese açık" is on (Website settings). The page scripts show list
prices when it is set and mask them when it is not, so switching the setting
off is the whole rollback.
