# -*- coding: utf-8 -*-
{
    "name": "Choco Zuma — Kakao Hattı ✦ (WhatsApp in the POS)",
    "version": "18.0.1.1.6",
    "summary": "The branch WhatsApp inside the POS: waiting list with honest timers, replies, Sepete Dök (message → new order)",
    "description": """
Kakao Hattı ✦
=============
Phase 1 (Day 1 + Day 2) of the cashier WhatsApp desk:

* Only users in the group «Kakao Hattı kullanıcısı» on a POS with a Kakao Hattı WhatsApp account see the
  button; everyone else loads nothing extra (no RPC, no bus subscription, no panel bundle).
* Conversation list laid out like a phone messenger (waiting guests pinned on top, unread badges, ticks,
  filters Tümü · Bekleyen · Okunmamış · Sipariş): waiting vs answered decided by author (guest / staff / phone
  echo / bot); a guest waits only if the last message is theirs, is not a closer and is inside the 24 h
  window; waiting minutes green → mustard at 5 min → crimson at 10 min.
* Conversation view with photos and voice notes, «Telefondan» echo labels, delivery ticks, quick replies,
  Beklet, collision guard with the shop phone, send mode Off / Test / Live enforced on the server.
* Sepete Dök: Turkish order parser + fuzzy matcher + learning dictionary → draft cart → a NEW POS order
  (partner, note, WhatsApp pricelist); the open order is never touched; nothing is sent to the kitchen.
* «Alındı» status message (manual button), loyalty strip (Kakao Hazinesi beans / open gifts), metrics.

The loyalty bot accounts (Kakao Hazinesi settings) never appear in the panel.
Rollback: empty «Kakao Hattı: WhatsApp hesapları» on the POS.
    """,
    "author": "Choco Zuma Yönetim",
    "license": "LGPL-3",
    "category": "Sales/Point of Sale",
    "depends": ["point_of_sale", "pos_restaurant", "whatsapp", "mail", "cz_loyalty"],
    "data": [
        "security/cz_pos_whatsapp_security.xml",
        "security/ir.model.access.csv",
        "data/quick_reply_data.xml",
        "views/pos_config_views.xml",
        "views/wa_desk_views.xml",
    ],
    "assets": {
        # Small stub, always loaded but inert unless pos.config.cz_wa_desk is true for the session user.
        "point_of_sale._assets_pos": [
            "cz_pos_whatsapp/static/src/stub/**/*",
        ],
        # The panel itself, fetched with loadBundle() on the first click of the button.
        # Fallback if lazy loading misbehaves on staging: add this same glob to point_of_sale._assets_pos
        # (the panel stays unmounted unless the flag is true) — see README «Lazy bundle».
        "cz_pos_whatsapp.assets_panel": [
            "cz_pos_whatsapp/static/src/panel/**/*",
        ],
    },
    "post_init_hook": "post_init_hook",
    "installable": True,
    "application": False,
}
