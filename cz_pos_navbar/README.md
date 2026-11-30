# POS üst şerit — Hızlı siparişler (`cz_pos_navbar`)

Odoo 18 Enterprise, version `18.0.1.0.1` (1.0.1 = "+ Hızlı" on the left, tablets from 768 px, device matrix; see «Devices»).
Depends on `point_of_sale`, `pos_restaurant`, `pos_hr`, `cz_cash_control`, `pos_direct_print`.
Works with `cz_pos_whatsapp` (Kakao Hattı ✦) without depending on it.

## What it does
One switch per POS (**Point of Sale › Settings › the POS › "Choco Zuma — POS üst şerit" › Yeni üst şerit**,
field `cz_nav_enabled`, default off). When it is on, and the screen is not a handheld (`ui.isSmall`),
the top bar has three zones:

| zone | content |
|---|---|
| left | **Plan** and the current table button: the core buttons, same clicks, restyled. Odoo logo hidden. The lone "+" and the core order tabs hidden (their job moves to the middle). |
| middle | **HIZLI** · **+ Hızlı** · the open quick orders as chips, oldest first, at most 4 (fewer when the bar is narrow) · the rest under **+N ▾**. Empty: "Açık hızlı sipariş yok" after the button. The button never moves when chips come and go: its place and its shape ("+ Hızlı", or a square "+" when fewer than two chips would fit beside it) depend on the width of the zone only (`czQuickLayout` in `nav_state.js`); the word HIZLI shows only when it costs no chip. |
| right | product search / barcode / sync (core, unchanged) · ✦ Kakao Hattı (unchanged) · **Kasa ▾** (Masraf / Sayım / Küçük Kasa) · red printer pill only when something waits · cashier (photo or initials + first name) · lock · ☰ |

When the switch is off the bar is the standard one: the tests compare the DOM of the bar with the module
installed and switched off against the bar without the module, and they are identical.

### Quick order ("Hızlı"): the exact rule
`czQuickOrders()` in `static/src/nav_state.js`:

1. start from `pos.get_open_orders()` (core: not finalized and `uiState.displayed`);
2. keep the orders with **no `table_id`** (this is exactly the core `Navbar.getOrderTabs()`);
3. drop the blank orders the POS creates by itself: no line, no customer, no typed name
   (`floating_order_name`), unless that blank order is the one on screen (`pos.get_order()`);
4. sort by `date_order`, oldest first.

Chip: title = customer name, else the name typed in the core table selector, else `#` + `tracking_number`
(the number printed on the ticket: `cnc_pos_receipt` prints "Paket #<trackingNumber>", `pos_direct_print` prints
`headerData.trackingNumber`). Second line = total (POS currency formatter) and "Gel-al" only when
`pos.config.takeaway` is on and `order.takeaway` is true. Odoo 18.0 stores no other order type
(no delivery flag, no presets), so no "Kurye" label is shown. Right side = minutes since `date_order`
("şimdi", "3 dk", "24 dk", "2 sa"), refreshed every 30 s by one timer shared by the whole bar.
Colours: green below `cz_nav_warn_min` (10), mustard from there, crimson from `cz_nav_late_min` (20).
The order on screen is always a visible, highlighted chip (it takes the last slot if it would be under "+N").

Tap a chip = `OrderTabs.prototype.selectFloatingOrder` (core). "+ Hızlı" = `OrderTabs.prototype.newFloatingOrder`
(core). Nothing else touches orders.

### Kasa ▾
Same handlers and same conditions as the three `cz_cash_control` buttons (which are not rendered while the new
bar is on): Masraf = `pos.cashMove()` if `cash_control`; Sayım = `pos.czDrawerCheck()` if `pos.czShowDrawerCheck`;
Küçük Kasa = `pos.czOpenSafe()` if `pos.czShowSafe`; all only if `pos.config.cz_cash_control`.
One visible action = a plain button, none = nothing.

### Printer pill (what the old "97" was)
`pos_direct_print` shows `pending_print_jobs + receiptQueue.length`, where the server computes
`pending_print_jobs` as **every `print.jobs` of the receipt printer whose state is not `Done`**
(`pos_direct_print/models/pos_config.py`, `get_direct_printer_info`). The states are Queue, In Progress,
Done (= sent to the print host), Print Done and Failed, so that number also counts every job that printed fine
and ended in "Print Done", plus old failures: it only grows and is not a queue. It is refreshed at POS load, after an
automatic non-XML receipt and on a tap, never otherwise.

With the new bar on, the same call returns in the same key the jobs that really wait
(`_cz_nav_pending_print_jobs`): receipt printer + preparation printers of this POS, state Failed, or
Queue / In Progress for more than 20 s, created in the last 120 min. One `search_count`, no new RPC.
The pill "🖨 N bekliyor" shows only when that number is above 0; "🖨 Yazıcı kapalı" when the print host answered
"offline" (up to 1200 px wide the pill is the icon + the number only; the words stay in its title / aria-label). A tap does what the old counter did (`pos.refresh_printer_info()`). The bar also asks once 6 s after
each print job, and every 30 s only while the pill is showing.
With the switch off the number is the original one.

### Cashier
The core `CashierName` button, its click (pos_hr cashier switch) and its hooks are untouched; only its content
changes: the photo if there is a real one, otherwise initials (Turkish upper case: i→İ, ı→I) in a circle whose
colour comes from the name, plus the first name (hidden at 1500 px and below).
"Real photo" is found by one GET of the avatar URL the `<img>` already uses: Odoo answers with a generated SVG letter
when there is no picture.

## Safety
* Every new piece is a child component under `CzNavGuard` (`onError`). If one throws, the guard empties itself,
  then the Navbar turns the flag `crashed` on and renders the standard bar until the page is reloaded.
  Tested for a crash during the very first render and for a crash later.
* Every click handler is wrapped (`czSafe`): an exception is logged to the console, never thrown.
* No `onWillStart`, no RPC at POS load. Three plain fields on `pos.config` (loaded with the config as every
  `pos.config` field is).
* Handheld layout (`ui.isSmall` = window up to 767 px wide, see «Devices»), customer display and POS with the
  switch off: untouched.
* Dropdowns live inside the bar (no portal), one at a time, closed by an outside tap, Escape or a choice.
* CSS: everything under `.pos-topheader.cz-nav`; no `:has()`, container queries, `inset`, native nesting or
  flex `gap` in our own boxes; `prefers-reduced-motion` respected.

## Files
* `models/pos_config.py`: the three fields, the pending print jobs count.
* `static/src/nav_state.js`: shared state, the clock, the quick-order rule, the width layout rule.
* `static/src/nav_quick.*`: middle zone. `static/src/nav_tools.*`: Kasa + printer pill.
* `static/src/nav_guard.js`: error boundary. `static/src/nav_dropdown.js`: one-open-at-a-time hook.
* `static/src/navbar_patch.js` + `navbar.xml`: the extension of `point_of_sale.Navbar` and `point_of_sale.CashierName`.
* `static/src/printer_patch.js`: follows `DirectPrinter.refresh_printer_info` / `sendPrintingJob`.
* `tools/nav_build.py`, `tools/nav_test.py`: the harness (not loaded by Odoo).
* `tools/dev_matrix.py`: the device matrix (bar + Kakao Hattı panel on every device viewport, three engines).

## Tests run without Odoo
`python3 tools/nav_test.py` (needs an Odoo 18.0 checkout in `$ODOO18`, Owl 2.5.1 in `$CZ_NAV_OUT/vendor`, playwright,
libsass). It mounts the **real** `point_of_sale.Navbar` with the real `pos_restaurant`, `pos_hr`, `cz_cash_control`,
`pos_direct_print` and `cz_pos_whatsapp` template extensions and patches, applied with Odoo's own
`template_inheritance.js` and `patch.js`; only the POS store, the services and a few leaf components are fakes.
106 checks: layout at 2560 / 1920 / 1366 / 1024 px with 0, 3, 4, 7 quick orders (nothing outside the bar, no overlap,
bar height 61 px, ellipsis, targets 44 px+), dropdowns, Kasa actions, printer pill, avatar, both load orders of
`cz_pos_navbar` / `cz_pos_whatsapp`, chip tap, "+ Hızlı", timers released, switch off = identical DOM, crash fallback.

What that harness cannot prove is listed below.

## Devices (18.0.1.0.1)
`tools/dev_matrix.py` (needs `CZ_REPO`, `CZ_WA_MODULE`, `ODOO18`; `tools/nav_build.py` builds the page) mounts the
real bar exactly as `nav_test.py` does, together with the real Kakao Hattı panel, and runs the same assertions in
every engine at every viewport below. Per viewport: 0 / 1 / 3 / 4 / 7 / 12 quick orders with long Turkish and Arabic
names, a typed name, totals up to 999.999,99 ₺; Kakao Hattı present / absent with badge 0 / 2 / 9 / 99 / 99+ and its
amber / red line; printer pill none / "3 bekliyor" / "12 bekliyor" / "Yazıcı kapalı"; cashier with photo, initials,
a very long name; Kasa with 3 / 2 / 1 / 0 actions; floor screen and product screen (search box); "+N" and Kasa
open; bar and Kakao drawer together; switch off; small screen.
Assertions: no control outside the viewport or the bar, no two controls overlapping, bar height 61 px, every
tappable control ≥ 44×44 px, no text cut without an ellipsis, no scrollbar in the bar, no sideways page scroll,
chips ≥ 150 px with name and minutes apart, chips + "+N" = number of orders, order of the middle zone
(HIZLI · + Hızlı · chips · +N), "+ Hızlı" at the same x for 0 / 1 / 2 / 3 / 5 / 12 orders, dropdown inside the
viewport with every visible row hit-testable (nothing on top of it) and ≥ 44 px, a tap on Kasa closes the Kakao
drawer (which would cover the dropdown) and a tap on ✦ closes the dropdown, no JS / console error; with the switch
off or the screen small the bar's `outerHTML` equals the bar of a page **without** the module, character for
character.

| device (owner's list) | CSS viewport used | source · confidence | what the bar does there |
|---|---|---|---|
| Kayaşehir till: iPad Air 13" (M3) | 1366×1024, 1366×950, 1024×1366 | Apple spec 2732×2048 at 264 ppi, ÷2 · high (950 = estimate of Safari's bars) | new bar; at 1366 two chips + "+N" on the product screen, three or four on the floor; at 1024 one or two |
| Kayaşehir customer display: iPad mini 8.3" | 1133×744 | Apple spec 2266×1488 at 326 ppi, ÷2 · high | not concerned: another page, another bundle (below) |
| Metrokent till: iMin Swan 1 Pro (Android 13) | 1920×1080, 1707×960, 1280×720 | iMin product page: 15.6" 1920×1080; its 10.1" second screen 1280×800 · high for the panels; the CSS size depends on the Android display-size setting · low, so three sizes | new bar; four chips at 1920, one or two at 1280 |
| waiter tablet (model unknown) | 1280×800, 1024×768, 962×601, 800×1280, 768×1024, 600×960 | assumption | 768 px and wider: new bar in its smallest form; narrower: core handheld bar |
| Windows touch tablet (PWA) | 1280×800, 1366×1024, 1440×900 | assumption | new bar |
| phones, future, 200 % zoom | 414×896, 360×740, 2560×1440, 683×512, 640×400 | — | core handheld bar below 768 px; four chips + HIZLI at 2560 |

**The small-screen switch** is Odoo's, not ours: `ui.isSmall` = `size <= SIZES.SM` with `MEDIAS_BREAKPOINTS`
`…{min 576, max 767}, {min 768, max 991}…` (`web/static/src/core/ui/ui_service.js`), i.e. a window up to **767 px**
wide is small and gets the core handheld bar untouched; **768 px** is the first width with the new bar. The matrix
reads those breakpoints from the core file and checks 766 / 767 / 768 / 769 px (and the Kakao drawer / full-screen
switch at 1023 / 1024 / 1025 px). So a waiter's 8" tablet (800×1280) gets the new bar in **both** orientations when the
switch is on for its POS, and an iPad at 200 % zoom (683 px) or in a half Split View (≈ 678 px) gets the core bar.

**768 – 1023 px** (new in 1.0.1; 1.0.0 overlapped there: the search box sat on top of the quick orders): Plan and
table 52 px wide, a square "+", the quick orders under "+N" unless a chip fits, a slim search box, Kakao Hattı as
✦ + badge, the printer pill as icon (+ number), the cashier as a circle. **Up to 1200 px** the printer pill is icon
(+ number) and the search box is slimmer, so the order on screen keeps its chip at 1024 px.

**Waiters** (no cash rights, not in the Kakao Hattı group): the bar is Plan · table · + Hızlı · chips · search (product
screen) · cashier · lock · ☰ — no Kasa, no ✦, no printer pill, no empty gap; checked at every size (scenes `waiter`,
`waiter_floor`). Kasa follows `cz_cash_control`'s own conditions, so a POS without it shows no Kasa button at all.
Waiters can create quick orders with "+ Hızlı" exactly as they could with the core "+".

Engines (run on 1 Dec 2026, same harness and assertions in each):

| engine | what it stands for | result |
|---|---|---|
| Chrome 153.0.8010 (headless) | Windows tablet PWA, current Android | all 20 viewports + 7 breakpoint widths: 854 checks, 0 failed |
| Chromium 100.0.4896 (Electron 18) | the oldest WebView an Android 13 terminal can have (iMin Swan) | all 20 viewports + 7 breakpoint widths: 854 checks, 0 failed |
| WebKitGTK 2.52 (`AppleWebKit/605.1.15`) | the engine family of iPad Safari / Chrome | 18 viewports + 7 breakpoint widths, 0 failed; 414 and 360 px wide not reachable (MiniBrowser's window is at least 447 px), rotation of 640×400 skipped for the same reason |

Playwright's WebKit build could not be downloaded here (its CDN is blocked); WebKit = Ubuntu's WebKitGTK MiniBrowser
through WebKitWebDriver: Safari's layout and JS engine, **not** iPadOS (no real touch, no iOS text rendering).
The harness compiles stock Bootstrap + the real navbar SCSS files, not Odoo's themed bundle: fonts and paddings of
the core buttons can differ by a few px on the real POS. Old-feature lint of the module's CSS / JS: nothing newer
than Chromium 100 / Safari 16 (`ResizeObserver` is feature-tested; no `:has()`, container query, `inset`, `dvh`,
flex `gap`, nesting).

**Customer display** (iPad mini, iMin second screen): Odoo 18 serves it at `/pos_customer_display/<config>/<token>`
from `point_of_sale.customer_display_index`, which loads only `point_of_sale.customer_display_assets` (`base_app` +
order widget + `customer_display/**`). This module puts its files in `point_of_sale._assets_pos` only and extends
`point_of_sale.Navbar` / `point_of_sale.CashierName` only; no module of this repository touches the customer-display
bundle. The bar cannot change that page, and nothing it does changes what the page shows (the order lines and totals
the POS sends).

**Only a physical device can confirm**
* iMin Swan 1 Pro: `window.innerWidth` and the WebView version on the till itself (then compare with the table).
* iPad Air 13: the bar in Safari, in Chrome and as a home-screen app, in both orientations; Split View widths
  around 768 px; iOS font rendering of the chip text.
* Waiter tablet: its real width in both orientations, and whether a waiter needs the product search at 768 px.
* Everywhere: fingers on the 48 px buttons, the dropdowns over the real floor / product / payment screens.

## Read from source, not run (check these on staging)
| assumption | where it comes from |
|---|---|
| Table-less open orders = `pos.get_open_orders().filter(o => !o.table_id)` | `point_of_sale/static/src/app/navbar/navbar.js` › `Navbar.getOrderTabs`; `pos_store.js` › `get_open_orders` |
| Selecting / creating a quick order | `point_of_sale/static/src/app/components/order_tabs/order_tabs.js` › `OrderTabs.selectFloatingOrder`, `newFloatingOrder` (called on their prototype with `{pos, dialog, ui, env, props}`) |
| `date_order` is the creation time of an open order, a UTC `YYYY-MM-DD HH:MM:SS` string | `point_of_sale/static/src/app/models/pos_order.js` › `setup` |
| `tracking_number` is the number on the ticket; `floating_order_name` is the typed name | `pos_order.js` › `setup`, `getFloatingOrderName`; `cnc_pos_receipt/.../ReceiptHeader.xml` |
| `order.takeaway` + `pos.config.takeaway` is the only order type | `pos_restaurant/static/src/app/control_buttons/control_buttons.js` |
| On the floor screen `pos.get_order()` is empty | `pos_restaurant/static/src/overrides/models/pos_store.js` |
| `OrderTabs` accepts a `class` prop that lands on its root element | `order_tabs.js` (props), `generic_components/list_container/list_container.js` |
| xpath targets `pos-topheader`, `pos-leftheader/OrderTabs`, `pos-centerheader`, `CashierName`, `img` of the cashier | `point_of_sale/.../navbar.xml`, `cashier_name.xml` |
| xpath targets `div.cz-nav-buttons` and `DirectPrintPrinterstatus`, and their original `t-if` | `cz_cash_control/static/src/app/navbar/navbar.xml`, `pos_direct_print/static/src/overrides/navbar.xml` |
| The menu button carries the class `o-dropdown` | `web/static/src/core/dropdown/dropdown.js` (`target.classList.add("o-dropdown")`) |
| The search box root is `div.p-0.d-flex` | `point_of_sale/.../inputs/input/input.xml` + `class="'p-0'"` in `navbar.xml` |
| Cashier click = pos_hr `selectCashier(false, true, true)`; avatar URL | `pos_hr/static/src/overrides/components/cashier_name/cashier_name.js` / `.xml` |
| `avatar_128` without a picture is served as `image/svg+xml` | Odoo `avatar.mixin` behaviour, not in the files read here |
| `pos.config` fields reach the POS without a loader change | `point_of_sale/models/pos_load_mixin.py` › `_load_pos_data_fields` (returns all fields), as `cz_cash_control` already relies on |
| `print.jobs` states and what the host agent writes in them | `wk_odoo_direct_print/models/print_jobs.py` (the agent itself is not in the repo) |
| `pos.printer` may have `direct_printer_id` (kitchen printers) | used by `pos_direct_print/static/src/overrides/pos_store.js`; the Python field was not found in the repo, so the code checks for it |
| The dropdown (z-index 1035) sits above the screen under the bar and below dialogs | Bootstrap z-index scale; the real stacking of the POS screens was not run |
| Bar height 61 px, Bootstrap classes of the core buttons | `point_of_sale/static/src/scss/pos_variables_extra.scss`; the harness compiles stock Bootstrap, not Odoo's themed one, so fonts and paddings can differ by a few px |
| The cream gradient and mustard line | the approved mock-up; no stylesheet in this repo styles `.pos-topheader`, so the module sets them itself (only while on) |

## Staging checklist
Install `cz_pos_navbar` on staging. Do every step on **Choco Zuma kayaşehir (6)** on the till screen, then the
starred ones on **Metrokent (13)**.

**A. Switch off (must be done first)**
1. ★ Open the POS without touching the setting: the bar is exactly as before (Plan, table, +, logo, Masraf, Sayım,
   Küçük Kasa, Kakao Hattı, cashier, lock, printer counter, ☰). Browser console: no error.
2. The printer counter shows the same kind of number as before.

**B. Switch on** (settings › the POS › Yeni üst şerit, reload the POS)
3. ★ The POS loads; the bar shows the three zones; console: no error, no "cz_pos_navbar" line.
4. ★ Floor screen: Plan is dark; tap a table, the table button shows its number; tap Plan, back to the floor.
5. Tap the table button: the core table selector opens; type a number, it jumps to that table.
6. ★ "+ Hızlı": an empty order opens on the product screen with a highlighted chip "#… · şimdi". Add 2 products:
   the total on the chip follows. Go to Plan: the chip stays.
7. ★ Make 5 more quick orders, one with a customer: customer name on that chip; on the till screen 4 chips (or 3) and
   "+N ▾". Open "+N": the others are listed; tap one: it opens; the list closes.
8. ★ Tap a chip of an order that was on the payment screen: it comes back on the payment screen.
9. ★ Pay a quick order: its chip disappears. Open the POS on a second till: the quick orders of the first one appear
   after sync, with the same numbers.
10. Compare a chip number (`#…`) with the printed kitchen ticket and receipt of that order: same number.
11. If "Take out / Dine in" is used on this POS: switch an order to take out, the chip shows "· Gel-al".
12. Leave an order open 10 and 20 minutes (or set the two settings to 1 and 2 minutes): green → mustard → crimson
    without a reload, minutes move every 30 s.
13. Start a table order, add a product, do not send; open Plan: no chip appears for it. Transfer mode
    ("Select table to transfer order") still shows its text.
14. ★ Kasa ▾: three rows. Masraf opens the cash-out popup, Sayım asks reason then PIN, Küçük Kasa asks the PIN.
    Tap outside: it closes. Only one of Kasa / "+N" open at a time. With a cashier who is not allowed one of them,
    compare with the old bar (switch off): same actions visible.
15. ★ Kakao Hattı ✦ (a flagged user): the button is left of Kasa, badge and amber / red line work, tap opens the
    panel, the panel covers the bar dropdowns correctly. With a non-flagged user: no button, nothing shifted.
16. ★ Cashier: initials or photo + first name; tap opens the cashier list / PIN exactly as before; scan a badge:
    the cashier changes once (not twice). Lock button locks. ☰ menu: every entry as before.
17. An employee with a photo and one without: photo for the first, initials for the second.
18. ★ Printer: print a receipt and a kitchen ticket normally: no pill, or one that disappears within 30 s.
    Switch the print host / printer off and print: "🖨 N bekliyor" appears within 30 s; switch it on again: it clears
    within 30 s after the job prints. In **Settings › Technical › Print jobs** group by state and compare with N.
19. Dropdown under the bar on the floor screen, product screen, payment screen and ticket screen: fully visible,
    not hidden behind the screen, and hidden behind any open popup.
20. ★ Product screen: the search box still filters products; barcode scan still adds products.
21. Narrow the browser window slowly from full width down to a phone width: nothing wraps or leaves the bar; below
    the handheld width the standard small bar comes back.
22. Customer display and the handheld (waiter) layout: unchanged.
23. Old till browser: open `chrome://version` on the oldest till, note the version, repeat steps 3, 7, 14.
24. ★ Switch off again and reload: step 1 again.

**Rollback**: untick "Yeni üst şerit" on the POS and reload the POS. No data is written by the module.
