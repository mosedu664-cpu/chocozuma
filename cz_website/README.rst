==================
Choco Zuma Website
==================

* ``/`` brand homepage (chocolate and brunch) with a strong entrance for
  businesses ("İşletmeler için"). Switched on and off in Website settings,
  block "Choco Zuma", setting "Yeni ana sayfa". It switches on by itself only
  on neutralized databases (Odoo.sh staging); production is switched on by
  hand on the domain day.
* Public B2B prices: setting "Fiyatlar herkese açık" (same block). On: visitors
  see the list prices of the chosen pricelist ("B2B Base") on /b2b, /shop and
  product pages, per box and per piece, and cannot add to cart. Logged-in
  customers keep their own pricelist. Off: visitors get the hidden-price
  pricelist again and the page scripts mask prices (one-step rollback).
* ``/b2b`` serves the existing B2B homepage view (the website.page at "/")
  unchanged. No live view is copied or modified. With the switch off, /b2b
  redirects to "/".
* ``/subelerimiz`` and ``/sube/<slug>`` branch pages (Kayaşehir and Metrokent);
  an unknown or removed branch URL redirects to /subelerimiz. Branches are records in
  Website > Configuration > Choco Zuma > Şubeler.
* Body font Jost is served from this module (static/fonts, OFL 1.1).

Turning the switch on adds the menu entry "İşletmeler için" and points the
"/#teslimat" menu entry to "/b2b#teslimat". Turning it off reverses both.

Live B2B site
=============

``live/`` holds the pages, styles and scripts of the live B2B website. Every
install or upgrade writes them into the existing database records (found by
view key), after saving the current content as a snapshot (Website >
Configuration > Choco Zuma > Sayfa yedekleri). Nothing is deleted. Change these
pages only here, never in the website editor. Do not uninstall this module on
production: the pages would keep their content but lose their CSS/JS files.
See ``live/README.md`` and CLAUDE.md.

