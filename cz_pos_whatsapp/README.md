# Kakao Hattı ✦ — WhatsApp inside the POS (`cz_pos_whatsapp`)

Phase 1 (Day 1 + Day 2 of `ARCHITECTURE.md`). Odoo 18 Enterprise, version `18.0.1.0.0`.
Depends on `point_of_sale`, `pos_restaurant`, `whatsapp`, `mail`, `cz_loyalty`.
`pos_preparation_display` is not used.

## What it does
* **Button in the POS top bar** (✦ Kakao Hattı + badge). It shows only when the session user is in the
  group **Kakao Hattı kullanıcısı** *and* the POS has at least one Kakao Hattı WhatsApp account.
  The navbar shows an amber or crimson line at 5 or 10 minutes. A 3 px line glows on the right edge of the
  screen, and on Payment/Receipt it becomes a 6 px strip only (no badge, no sound). On a phone-width screen
  a floating ✦ button replaces the navbar button.
* **Conversation list**: *Bekleyen* (last real message from the guest) and *Cevaplandı*. The direction is
  decided by the **author**: guest, POS, phone echo («Telefondan»), automatic or Discuss. It never uses
  `whatsapp.message.message_type`, because coexistence echoes are stored as `inbound`. Closers
  («teşekkürler», «tamam», a lone emoji) never start a timer. The timer counts from the first unanswered
  message and pauses outside opening hours («Açılışta»). Rows are sorted by urgency (minutes × tag weight).
  Each row shows the 24 h window ring, Turkish keyword tags and the guest's Kakao Hazinesi beans.
* **Conversation**: text, photos (tap to enlarge), voice notes and videos (streamed through a guarded
  controller), delivery ticks, «Gönderilemedi · Tekrar dene», the loyalty strip and the last order.
* **Composer**: tag-aware quick replies (tap = insert, long press = send), ETA chips for {süre}/{kalan},
  **Beklet** (once per waiting round, colour stays neutral 5 min) and **Alındı ✦** (manual, asks for the ETA).
  The collision guard shows «Telefondan N sn önce cevap verildi», and the button turns into «Yine de gönder».
  When the 24 h window is closed, the composer is disabled.
* **Sepete Dök ✦**: the server parses the guest messages since our last reply. It splits segments on
  newline , ; + «ve» «bir de», reads quantities (digits, tane/adet/porsiyon, x2, number words, yarım) and
  treats «11'li» as a pack size, never a quantity. It also reads modifiers (-siz/-suz, bol, az, ekstra…),
  address and payment lines, and drops greetings and questions. Fuzzy matching uses max(token Jaccard,
  difflib, trigram) over the POS products in English and Turkish, plus a built-in TR→EN word map and the
  branch dictionary. The draft sheet shows confidence colours (green ≥ 0.85, mustard 0.6–0.85, grey «Bu
  ürünü seçin»), alternatives, product search, qty −/+, notes, address and payment chips, and an ≈ total.
  **Paket / Kurye** creates a **new** order with the partner, the WhatsApp pricelist and fiscal position
  (optional), the floating name «WA · name» and the note «WA ✦ Kurye · +90 532 … 47 · address · Kapıda kart».
  The order the cashier had open is never modified. Nothing is sent to the kitchen. If something fails, the
  half order is removed. Each correction is learned (2 identical picks = green); manage them under **Sözlük**.
  After the order is created, the order summary reply is pre-filled for one-tap sending.
* **Metrics** on `cz.pos.wa.thread`: last reply delay, message → order delay, order ref, handled by.

## Files
```
cz_pos_whatsapp/
├── __manifest__.py, __init__.py, hooks.py   post_init_hook = backfill from history
├── models/
│   ├── wa_text.py          PURE Python: normaliser, tags, closers, parser, matcher, thread state machine
│   ├── pos_config.py       settings + computed cz_wa_desk / cz_wa_desk_info (per session user)
│   ├── wa_thread.py        cz.pos.wa.thread (one row per conversation), classification, bus, rebuild
│   ├── wa_desk.py          cz.pos.wa.desk (AbstractModel): every RPC, _cz_guard first, sudo after
│   ├── wa_dictionary.py    quick replies, alias dictionary, sent log
│   ├── discuss_channel.py  message_post hook (savepoint, never raises)
│   └── whatsapp_message.py create fallback (history import) + tick notifications
├── controllers/main.py     GET /cz_pos_whatsapp/media/<att_id>?config_id=…  (auth=user, guarded)
├── security/               group «Kakao Hattı kullanıcısı», ACLs
├── data/quick_reply_data.xml   15 Turkish quick replies (noupdate)
├── views/                  pos.config settings block, menus Kakao Hattı ✦ → Konuşmalar / Hızlı cevaplar / Sözlük / Kasadan gönderilenler
├── static/src/stub/        ALWAYS in point_of_sale._assets_pos, inert unless the flag is true
│   ├── wa_store.js         PosStore patch (initServerData returns at once without the flag), bus, badge, chime, lazy load
│   ├── wa_util.js          timers / levels / window ring helpers
│   ├── host.js, host.xml   navbar button (t-if flag) + host (edge strip, fab, panel, onError)
│   └── stub.scss
├── static/src/panel/       LAZY bundle cz_pos_whatsapp.assets_panel (loadBundle on first click)
│   ├── wa_panel.js/.xml/.scss   list → conversation → draft cart
│   └── wa_order.js         new POS order from the draft (feature-detected POS API)
└── tests/test_matcher.py   Turkish cases; runs with plain python3 too
```

## Zero effect for everyone else
* `pos.config.cz_wa_desk` is a non-stored computed field: true only for group users on a POS with an
  allowed account. Navbar markup sits behind `t-if="pos.config.cz_wa_desk and pos.czWa"`.
* The `initServerData` patch returns right after `super()` when the flag is false, so there is no RPC,
  no bus subscription, no timer and no bundle download.
* The settings fields are restricted to `point_of_sale.group_pos_manager`, so a plain cashier session does
  not even load them.
* Bus messages go only to the partners of the group users (`bus.bus._sendone(partner, "cz_pos_whatsapp/thread", …)`),
  never to the POS config channel.
* **Rollback**: empty «Kakao Hattı: WhatsApp hesapları» on the POS.

## Lazy bundle
The panel is **lazy**: `loadBundle("cz_pos_whatsapp.assets_panel")` runs on the first click. The panel
module registers itself in `registry.category("cz_pos_whatsapp")` under `"Panel"`, and the stub waits up
to 3 s for it. All template *extensions* (navbar) are in the stub, because a lazy bundle cannot extend a
template that is already compiled. The panel only defines new templates. The panel SCSS uses plain CSS
variables, so the lazy bundle compiles without Bootstrap/Odoo SCSS includes.
**Fallback (one line):** if lazy loading misbehaves on staging, add `"cz_pos_whatsapp/static/src/panel/**/*"`
to `point_of_sale._assets_pos` in the manifest. The stub finds the registered panel immediately and never
calls `loadBundle`. The panel still stays unmounted unless the flag is true and the cashier opens it.

## Safety
* `_cz_guard(config_id, channel_id)` runs on every public method: group, `config.check_access("read")`,
  allowed accounts = `config.cz_wa_account_ids − cz.loyalty.config.get().wa_account_ids`, and the
  conversation is `whatsapp` on an allowed account. Only then does the code use sudo.
* A constraint rejects bot accounts on pos.config. Bot conversations never get a row.
* Send mode is enforced **on the server**:
  * Off: read only.
  * Test: only the numbers in `cz_wa_test_phones`, message «Test modunda yalnız test numaralarına yazılabilir.»
  * Live: everyone.
* The 24 h window is checked before every free-form reply («24 saatlik pencere kapandı. Bu misafire şimdilik
  telefondan yazın.»). Unfilled `{placeholders}` are refused.
* Panel errors cannot block a sale: Owl `onError` on the host closes the panel with «WhatsApp paneli kapandı —
  satış etkilenmedi.». Every handler and RPC goes through try/catch (`guard`). The panel root stops
  keydown/keyup/keypress propagation, so the numpad, barcode reader and hotkeys never see panel typing.
* Server hooks (`message_post`, `whatsapp.message.create/write`) run in a savepoint inside try/except and
  never raise.

## Risky Odoo APIs used, with their fallbacks
| API | Used for | Fallback |
|---|---|---|
| `PosStore.initServerData` (patch) | start the desk | none needed (same as cz_platform_orders) |
| `env.services.bus_service.subscribe` | live threads | `this.bus` / `this.data.bus`, then `this.data.connectWebSocket`; 30 s polling while the panel is open and no bus message has arrived |
| `@web/core/assets` `loadBundle` | lazy panel | manifest one-liner (see above); calm notification if loading fails |
| `t-portal="'body'"` | panel outside the navbar's overflow/stacking | — (Owl 2 feature) |
| `pos.add_new_order` / `addNewOrder` | new order | both detected; error → nothing changed |
| `order.set_partner` / `setPartner`, `set_pricelist`, `set_fiscal_position`, `setFloatingOrderName`, `setGeneralNote`, `line.setNote` | order fields | `record.update({...})`, then plain assignment |
| `pos.addLineToOrder(vals, order, {merge:false}, false)` | lines | same pattern as cz_loyalty; combo products are skipped and reported |
| `pos.removeOrder(order, false)` / `remove_order` / `order.delete()` | cleanup on failure | the previous order is selected again with `set_order` / `setOrder` |
| `pos.data.read` / `searchRead` (res.partner) | partner not yet in the POS | order is created without partner if both fail |
| `pos.mainScreen.component.name` / `router.state.current` | compact mode on Payment/Receipt | none (strip mode simply not applied) |
| `pos.selectedTable = null` | never attach a WA order to a table | ignored if read-only |
| `config._get_available_product_domain()` | matcher product set | `available_in_pos` + `sale_ok` (+ categories) |
| `ir.binary._get_stream_from(att).get_response()` | media | raw bytes response |
| `bus.bus._sendone` | notify group users | `partner._bus_send` |
| `config.check_access("read")` | guard | `check_access_rights` + `check_access_rule` |
| `res.groups.users` | group partners | `user_ids` |

## To verify on staging
1. **POS loads for everyone**: open config 6 and config 13 as a user **outside** the group, and as a POS
   manager outside the group. Confirm there is no button, no `cz.pos.wa.desk` request and no
   `cz_pos_whatsapp.assets_panel` download in the network tab. Also check that the pos.config M2M to
   `whatsapp.account` (manager-only field) does not disturb the POS loader for managers.
2. **Lazy bundle** loads on the first click. In debug=assets the files load one by one. If either fails,
   apply the manifest fallback.
3. **Bus**: the group user's browser receives `cz_pos_whatsapp/thread` notifications. This needs the mail
   partner channel in `ir.websocket`. Check whether `bus_service` is reachable as
   `pos.env.services.bus_service`. If not, the `connectWebSocket` fallback is used. Check the 2 s
   coalescing and the 8 s chime gap.
4. **Inbound passes through `discuss.channel.message_post`** (Odoo whatsapp `_process_messages`), and the
   `whatsapp.message.create` fallback catches history imports. Rows appear for the ~6,000 synced messages
   after install (backfill = last 30 messages per conversation).
5. **Direction**:
   * Echoes typed on the shop phone (author = account notify user / partner_root, wa type `inbound`) show as
     «Telefondan» and count as answered.
   * Guest messages show as Misafir.
   * Template messages show as Otomatik.
   * Edge case: if a test guest's WhatsApp partner *is* the replying user's partner, Odoo's whatsapp module
     itself may treat the reply as inbound.
6. **post_reply**:
   * `message_post(message_type="whatsapp_message")` under sudo keeps the session user as author and really
     sends.
   * `mail.wa_message_ids` exposes the outbound state (error → «Gönderilemedi»).
   * Check that test mode blocks non-test numbers.
   * Check that the closed window blocks.
7. **Sepete Dök**:
   * `add_new_order` creates a direct order **without a table** while a table order is open, and the
     previous order stays intact in the open-orders list.
   * Partner, pricelist and fiscal position are applied.
   * `floating_order_name` and `general_note` appear on the order, the ticket and the kitchen.
   * Line notes (`setNote`) reach the kitchen.
   * The order is not sent to the kitchen until the cashier presses the normal button.
8. **Product loading**: products of the draft must exist in `pos.models["product.product"]`. If the POS
   loads products lazily, a matched product may be "kasada yok" (skipped and reported).
9. **Media** controller streams images and voice notes (`ir.binary`). Check that the iMin Swan's browser
   plays `audio/ogg` (WhatsApp voice notes). If it does not, the placeholder link still opens the file.
10. **Screen names** `PaymentScreen`/`ReceiptScreen`/`TicketScreen` are read from `pos.mainScreen`. Check
    strip mode on payment.
11. **Layout** at 1280×800 (panel 400 px over the product grid, cart visible) and at phone width (full
    screen, floating ✦). Check the panel's top offset under `.pos-topheader`.
12. **Keyboard isolation**: typing in the composer and the search boxes never adds to the POS numpad or
    fires the barcode reader.
13. **pos_hr**: every employee logged in by PIN on a device whose session user is in the group sees the panel.
    This is accepted for phase 1; confirm it with Mo.
14. **Wording** to confirm with Mo:
    * Bean wording: the panel and the explainer use «tane», like the live Kakao Hazinesi messages, where
      DESIGN said «çekirdek».
    * Whether havale/EFT is accepted for WhatsApp orders.
    * The menu link (`cz_wa_menu_url`).
    * The «Selam» text names «Kayaşehir»; edit it before Metrokent.
15. Kakao Hazinesi data access: `cz.loyalty.member` / `reward` fields (`beans`, `reward_ids`, `token`,
    `expires_at`) as in cz_loyalty 0.6.2.

## Post-install setup
1. Settings → Users: add **Kakao Hattı kullanıcısı** (category «Kakao Hattı») to ADMIN (id 2),
   «Kayasehir manager» (11) and «kaya kasa garc» (22).
2. Point of Sale → Configuration → Point of Sales → **Choco Zuma kayaşehir** (id 6), section «Kakao Hattı ✦»:
   * WhatsApp hesapları = **Choco Zuma Kayaşehir** (staging: whatsapp.account 8). Never account 1; the
     constraint refuses it.
   * Gönderim = **Test**; Test numaraları = `+905444436338`, `+905333760295` (the defaults).
   * Optional: Menü linki, açılış/kapanış saati (08:00–23:30 by default), WhatsApp fiyat listesi, paket mali
     pozisyonu. Both the pricelist and the fiscal position must also be available on this POS.
   * Press **Konuşmalar yeniden tara** once if the list looks empty.
3. Reload the POS as one of the three users. The ✦ Kakao Hattı button appears next to the cashier name.
4. To go live after closing: Gönderim = **Canlı**. Rollback = empty the accounts field.

## Tests
```
python3 cz_pos_whatsapp/tests/test_matcher.py                 # pure, no Odoo
odoo-bin -d <db> -u cz_pos_whatsapp --test-tags cz_pos_whatsapp  # inside Odoo
```
