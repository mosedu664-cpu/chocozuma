# -*- coding: utf-8 -*-
{
    "name": "Choco Zuma — POS üst şerit (Hızlı siparişler)",
    "summary": "POS top bar in three zones: navigation · open quick orders (Hızlı) · tools (Kasa ▾, printer alert, cashier)",
    "description": """
Choco Zuma POS navbar
=====================
Reorganises the POS top bar, per POS, behind one switch (``cz_nav_enabled``):

* left: Plan + current table (core, untouched), Odoo logo and the lone "+" hidden;
* middle: "HIZLI", then "+ Hızlı", then the open table-less orders of the POS as chips (name /
  #number, total, waiting minutes with a green / mustard / crimson edge), the rest under "+N";
* right: Kakao Hattı ✦ (if installed, untouched), one "Kasa" menu for Masraf / Sayım / Küçük Kasa,
  a red printer pill only when print jobs are really waiting, the cashier as avatar or initials,
  lock and menu unchanged.

With the switch off the bar is exactly the standard one. Nothing is changed in how orders are
created or synchronised: the module only reads the POS state and calls the existing core methods.
See README.md (staging checklist included).
    """,
    "author": "Choco Zuma Yönetim",
    "website": "https://chocozuma.com",
    "category": "Sales/Point of Sale",
    "version": "18.0.1.0.1",
    "license": "LGPL-3",
    "depends": ["point_of_sale", "pos_restaurant", "pos_hr", "cz_cash_control", "pos_direct_print"],
    "data": [
        "views/pos_config_views.xml",
    ],
    "assets": {
        "point_of_sale._assets_pos": [
            "cz_pos_navbar/static/src/**/*",
        ],
    },
    "installable": True,
    "application": False,
}
