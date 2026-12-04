==================
Choco Zuma Website
==================

Versioned website pages for Choco Zuma, replacing hand-pasted Embed Code.

* ``/`` new brand homepage, with a clear entrance for businesses. Switched on and
  off in Website > Configuration > Settings > Choco Zuma > "Yeni ana sayfa".
  It switches on by itself only on neutralized databases (Odoo.sh staging).
* ``/b2b`` B2B landing: catalog by eCommerce category (no prices for visitors),
  delivery days by district, tasting-box request form that creates a CRM
  opportunity in the website's company (tag "Deneme Kutusu").
* ``/subelerimiz`` and ``/sube/<slug>`` branch pages.
* Branches and delivery zones: Website > Configuration > Choco Zuma.
* WhatsApp number: Website settings. Empty hides every WhatsApp button.

Trade-off: these pages live in code. Text changed later in the website editor
is stored in the database and can drift from this module; change content here.
