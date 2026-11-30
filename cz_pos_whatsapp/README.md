# Kakao Hattı ✦ — WhatsApp inside the POS (`cz_pos_whatsapp`)

Phase 1 (Day 1 + Day 2 of `ARCHITECTURE.md`). Odoo 18 Enterprise, version `18.0.1.1.3`
(1.1.0 = honest «Bekleyen» rule; 1.1.1 = the panel looks and behaves like the phone messenger the cashiers
already use; 1.1.2 = the panel follows the on-screen keyboard, see «On-screen keyboard» below; 1.1.3 = no
shake when the iPad keyboard opens, Arabic text, quick replies per POS, device matrix: see «What changed in
18.0.1.1.3», «Devices» and «Second branch (Metrokent)»).
Depends on `point_of_sale`, `pos_restaurant`, `whatsapp`, `mail`, `cz_loyalty`.
`pos_preparation_display` is not used.

## What it does
* **Button in the POS top bar** (✦ Kakao Hattı + badge). It shows only when the session user is in the
  group **Kakao Hattı kullanıcısı** *and* the POS has at least one Kakao Hattı WhatsApp account.
  The navbar shows an amber or crimson line at 5 or 10 minutes. A 3 px line glows on the right edge of the
  screen, and on Payment/Receipt it becomes a 6 px strip only (no badge, no sound). On a phone-width screen
  a floating ✦ button replaces the navbar button.
* **Conversation list**, laid out like a phone messenger: flat 72 px rows, round avatar (colour from the name,
  a person glyph for an unknown number), name + time, one line of the last message + a round green badge with
  the number of unread guest messages. Our own last message starts with its tick (one grey = sent, two grey =
  delivered, two blue = read); a media message shows a small icon + «Fotoğraf / Video / Sesli mesaj / Belge».
  Above the list: search and four filter pills, **Tümü · Bekleyen n · Okunmamış · Sipariş**.
  It is one chronological list; guests who are waiting are pinned on top (most urgent first).
  The direction is decided by the **author**: guest, POS, phone echo («Telefondan»), automatic or Discuss.
  It never uses `whatsapp.message.message_type`, because coexistence echoes are stored as `inbound`.
  A conversation is in **Bekleyen** (and in the badge) only when all three are true:
  1. the last real message is the guest's;
  2. it is not a closer / acknowledgement — «Teşekkür ler», «Tamam dır», «tmm», «tşk», «eyvallah», «sağ ol(un)»,
     «rica ederim», «peki», «olur», «anlaştık», «görüşürüz», «sorun yok», «kolay gelsin», «(5 dakikaya) geliyorum»,
     a lone emoji or sticker, a lone «evet» / «hayır» (unless our last message was a question);
  3. the guest wrote inside the 24 h window. Older unanswered messages look like ordinary read chats
     (the chat itself says «pencere kapandı»): never pinned, never red, never counted.

  A photo, video or voice note alone is **not** a closer (it may be a payment receipt), but it too waits only
  inside the window. Politeness sent within 2 minutes of an unanswered request («2 latte» + «teşekkürler»)
  does not close it; an acknowledgement («tamam») always does.
  The timer counts from the guest's **first** unanswered message. Only a message that arrived while the shop
  was closed (after the last closing) starts counting at opening time; an older message is never moved
  forward. Outside opening hours the timer pauses («Açılışta»).
  The waiting signal inside a row is deliberately small: the time slot shows the waiting minutes with a tiny
  clock («6 dk») — green, mustard from 5 min, crimson from 10 min — plus a 3 px bar on the left edge from
  5 min. Nothing pulses. A non-waiting row always shows a clock time or a day, never minutes. Answered,
  closed and window-closed threads look like ordinary read chats.
* **Conversation**, like the phone: header (back, avatar, name, «phone · pencere açık 23 sa / pencere
  kapanıyor · 40 dk / pencere kapandı», ✓ **Çözüldü**, ⋮ with «Yok say», «Kakao Hazinesi'ni anlat», «Paneli
  kapat»). Wallpaper, white incoming and light-green outgoing bubbles, a tail on the first bubble of a run,
  time + ticks inside the bubble, centred day pills («Bugün», «Dün», «28 Kasım») and centred notes when the
  sender changes («Kasadan yanıtlandı · Ayşe», «Otomatik mesaj»). A message typed on the shop phone only gets
  a tiny phone glyph next to its time. Photos open full size on tap; a voice note is a play button + bars
  (our own small player on a hidden `<audio>`; if the device cannot play it, the row offers «Dosyayı aç»).
  The view stays at the newest message; when the cashier scrolls up a round **↓** appears with the number
  of new guest messages. «Gönderilemedi · Tekrar dene» stays under a failed bubble.
* **Guest strip**: one slim tappable line under the header («✦ 3 tane · Son sipariş 3 gün önce · Sipariş»)
  that opens the Kakao Hazinesi line, the last order, the topics and «Hediyeyi hatırlat». Hidden when empty.
* **Bubble menu**: tap (or long-press / right-click, or the small arrow with a mouse) on a guest bubble →
  «Sepete ekle», «Adres olarak kaydet».
* **Composer**, like the phone: ⚡ on the left opens **Hızlı cevaplar** as a bottom sheet (title + preview,
  searchable, tag-aware order; typing «/» in the box opens it too and filters, Enter picks the first).
  Tap = the text goes into the box (never sent by itself); {süre}/{kalan} ask «Kaç dakika?» in the same
  sheet. The two actions that send at once sit on top of the sheet and say so: **Alındı ✦** (asks for the
  ETA) and **Beklet** (once per waiting round, colour stays neutral 5 min). Round green send button, grey
  while the box is empty. The collision guard shows «Telefondan N sn önce cevap verildi — yine de
  göndermek için tekrar basın» and the button turns mustard. When the 24 h window is closed, a lock and
  «24 saat penceresi kapandı» replace the box.
* **Sepete Dök ✦**: the server parses the guest messages since our last reply. It splits segments on
  newline , ; + «ve» «bir de», reads quantities (digits, tane/adet/porsiyon, x2, number words, yarım) and
  treats «11'li» as a pack size, never a quantity. It also reads modifiers (-siz/-suz, bol, az, ekstra…),
  address and payment lines, and drops greetings and questions. Fuzzy matching uses max(token Jaccard,
  difflib, trigram) over the POS products in English and Turkish, plus a built-in TR→EN word map and the
  branch dictionary. The button is one slim row just above the composer and shows only while the guest's
  messages since our last reply contain an order. The draft is a bottom sheet over the chat: one row per
  product with −/+ , «Kontrol edin» in mustard (0.6–0.85) with the alternatives, «Ürün seçin» when nothing
  matched; tapping a row opens product search, note and delete. Then address, payment (Nakit / Kapıda kart /
  Havale/EFT), note and an approximate total.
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
├── migrations/18.0.1.1.0/post-migrate.py    recompute every conversation row once (new «Bekleyen» rule)
├── migrations/18.0.1.1.3/post-migrate.py    branch-neutral «Selam»; replies with bank details limited to their POS
├── models/
│   ├── wa_text.py          PURE Python: normaliser, tags, closers, parser, matcher, thread state machine,
│   │                       wait_status (waiting / stale / answered), opening hours + honest timer
│   ├── pos_config.py       settings + computed cz_wa_desk / cz_wa_desk_info (per session user)
│   ├── wa_thread.py        cz.pos.wa.thread (one row per conversation), classification, bus, rebuild
│   ├── wa_desk.py          cz.pos.wa.desk (AbstractModel): every RPC, _cz_guard first, sudo after
│   ├── wa_dictionary.py    quick replies (optional «Şubeler» = pos.config), alias dictionary, sent log
│   ├── discuss_channel.py  message_post hook (savepoint, never raises)
│   └── whatsapp_message.py create fallback (history import) + tick notifications
├── controllers/main.py     GET /cz_pos_whatsapp/media/<att_id>?config_id=…  (auth=user, guarded)
├── security/               group «Kakao Hattı kullanıcısı», ACLs
├── data/quick_reply_data.xml   15 Turkish quick replies (noupdate); none names a branch, none has bank details
├── views/                  pos.config settings block, menus Kakao Hattı ✦ → Konuşmalar / Hızlı cevaplar / Sözlük / Kasadan gönderilenler
├── static/src/stub/        ALWAYS in point_of_sale._assets_pos, inert unless the flag is true
│   ├── wa_store.js         PosStore patch (initServerData returns at once without the flag), bus, badge, chime, lazy load
│   ├── wa_util.js          timers / levels / window ring / relative time / avatar colour helpers (pure)
│   ├── host.js, host.xml   navbar button (t-if flag) + host (edge strip, fab, panel, onError)
│   └── stub.scss
├── static/src/panel/       LAZY bundle cz_pos_whatsapp.assets_panel (loadBundle on first click)
│   ├── wa_panel.js/.xml/.scss   chat list → conversation → bottom sheets (the .scss is PLAIN, flat CSS on
│   │                            purpose; icons are inline SVG symbols in the .xml)
│   └── wa_order.js         new POS order from the draft (feature-detected POS API)
├── tools/                  NOT loaded by Odoo: build_preview.py (the real panel on a bare page), kb_test.py,
│                           dev_matrix.py (device matrix, see «Devices»)
└── tests/
    ├── test_quick_reply.py quick replies per POS (needs Odoo)
    ├── test_matcher.py     Turkish parser / matcher cases; runs with plain python3 too
    ├── test_waiting.py     closers, 24 h window, honest timer (every example of the owner's bug report)
    └── test_wa_util.mjs    the same timer rules on the client helpers; runs with plain node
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

## Company context (multi-company)
The POS can load with `allowed_company_ids=[branch company]` while the WhatsApp account is allowed for
another company only. A normal read of the Many2many `cz_wa_account_ids` then comes back **empty**, and the
button silently disappears (seen on staging: POS in company 2, account allowed for company 1; fixed there by
data). `pos.config._cz_wa_configured_accounts()` therefore ignores company filtering: it reads the field
under sudo with every company allowed **and** reads the relation table `cz_pos_wa_config_account_rel`
directly, then merges both. The loyalty bot accounts are read the same way. Security does not rely on the
company: it is the group «Kakao Hattı kullanıcısı» + the explicit choice of accounts on the POS + `_cz_guard`.

## On-screen keyboard (18.0.1.1.2)
* **Bug** (Windows touch tablet PWA, iPad): tapping the message box opened the keyboard, the browser scrolled
  the page to show the field, and the fixed full-height drawer went with it — header and messages off-screen,
  blank wallpaper, composer alone above the keyboard, POS behind left shifted.
* **Now**, like a phone messenger: the panel sits in the *visible* area. The component reads
  `window.visualViewport` (resize + scroll; also window resize / rotation, and `navigator.virtualKeyboard`
  `geometrychange` when the browser has it — read only, `overlaysContent` is never set) and writes
  `--czwa-vv-top` / `--czwa-vv-h` on the panel root (`.cz-wa-vv`: `top` + `height` instead of `bottom: 0`).
  Header on top of what is visible, messages in between (still at the newest one; a cashier who scrolled up
  stays there and keeps «↓ n»), composer right above the keyboard. Without `visualViewport` the old box stays.
* The page scroll / pan the browser did to reveal the field is put back (window + our ancestors, to the
  positions remembered at mount): once, in the same frame as the new box, at most once more when the viewport
  has been quiet for 110 ms, and when the keyboard closes and on unmount. If the browser pans again after
  that, the panel sits inside the panned area instead (see «What changed in 18.0.1.1.3»).
* `.cz-wa-kb` (visible height < 75 % of the full height, or a virtualKeyboard height) compacts the panel:
  48 px chat header, guest strip / list sub-line / sheet grip hidden, tighter paddings, bottom sheets may use
  the whole visible height (their focused field is scrolled into the sheet body, the action buttons stay
  visible). With less than 380 px left under the POS top bar the panel covers the top bar while typing.
* Test mode is a small **TEST** pill in the chat header (tap = the full sentence) instead of a row above the
  composer; «SALT OKUNUR» for read-only mode, which also keeps its line while the keyboard is closed.
* Typing comfort: `enterkeyhint="send"`, sentence capitalisation, 16 px fields (no iOS zoom). Enter sends,
  Shift+Enter is a new line (unchanged; ignored while an IME is composing). Tapping the round send button no
  longer blurs the box (`pointerdown`/`mousedown` prevented on the composer row), so the keyboard stays open
  between messages and the focus stays in the box after sending. ⚡ still releases the keyboard on purpose.
* Test without a device: `python3 tools/kb_test.py` mounts the real panel in headless Chrome with a fake
  `visualViewport` (1280×800, 1180×820, 414×800; keyboard at 450 and 360 px) and writes `kb_*.png`;
  `tools/dev_matrix.py` does the same on every device viewport and in three engines (see «Devices»).

## What changed in 18.0.1.1.3
### The iPad shake («يرج قليلا») — cause and fix
* **Cause.** When the iPad keyboard slides in, iPadOS does not shrink the page: it shrinks
  `visualViewport` and *pans* it (`offsetTop` grows frame by frame) to bring the focused field into view,
  sending a burst of `visualViewport` `scroll` events and one or two `resize` events. 18.0.1.1.2 answered
  **every** one of those events synchronously with three things:
  1. a new box (`top` / `height`) stored in the component state — which Owl paints on the **next** animation
     frame, so the box on screen was always one frame behind the viewport it was computed for, and it
     followed the pan pixel by pixel (`top = max(bar, offsetTop)`);
  2. `window.scrollTo()` to cancel the pan — **before** that new box had reached the DOM, so for the browser
     the field was still under the keyboard and it panned again, which fired the next event: a tug of war
     between our scroll and the browser's pan on alternating frames;
  3. a fresh series of timers (next frame, 50, 300 and 650 ms) that each did 1 + 2 again, re-armed by every
     event.
  On top of that, the `.cz-wa-kb` compaction (header 60 → 48 px, guest strip hidden) flipped in the middle of
  the movement. Result: several different boxes and several scroll resets inside one 300 ms keyboard
  animation — the visible jitter. (The message box was also re-measured on every re-render.)
* **Fix** (`wa_panel.js`, «on-screen keyboard / visible viewport»):
  * events only *ask* for work (`scheduleViewport`); the work runs **at most once per animation frame**;
  * in that frame only a **smaller** visible area (or another screen width) is applied — so the composer is
    never under the keyboard — and it is written **straight to the element** (the two CSS variables and the
    two classes) in the same frame as the measurement; the state gets the same values, so the later Owl
    render changes nothing;
  * **geometry first, then the page**: `window.scrollTo` runs once, after the box is in the DOM, when the
    field is already above the keyboard and the browser has no reason left to pan;
  * the pan is no longer followed pixel by pixel: the box is computed as if the pan were already undone. Only
    if the browser pans again after two attempts does the panel accept it and sit inside the panned area
    (`_panKept`) — it never fights;
  * everything else (a **larger** visible area when the keyboard closes, the focused field of a sheet, the
    last look at the page scroll) waits until the viewport has been quiet for 110 ms: one change, not ten;
  * nothing moves the message list while a finger is on the panel (`touchstart` … `touchend`); the newest
    message is pinned in the same frame as the box, and identical or sub-pixel values write nothing;
  * no CSS transition on `top` / `height`: animating them would lay the whole conversation out again on every
    frame. Under `.cz-wa-kb` the slide-in animation stays off.
  * The message box is measured for auto-grow only when its text or width changed.
  Every keyboard behaviour of 1.1.2 is kept (header pinned, newest messages visible, composer above the
  keyboard, send keeps the focus, sheets inside the visible area): `tools/kb_test.py` (93 checks) passes
  unchanged, and `tools/dev_matrix.py` replays an iOS-like burst (one viewport `scroll` event per frame for
  320 ms while the pan grows to 120 px) at 1366×1024. Measured on the same page: 1.1.2 put **11 different
  boxes** on screen and called `window.scrollTo` **46 times** during that one animation; 1.1.3 puts **2**
  (the keyboard box, then — because the simulated viewport refuses to be scrolled back — the accepted pan)
  and calls it **twice**. Without a pan: one box, no scroll. On a real iPad the first `scrollTo` should
  succeed, which leaves one box; that last step can only be confirmed on the device.
### Also in 1.1.3
* **Arabic / Hebrew text**: message text, guest names, list previews and the message box carry `dir="auto"`.
  A right-to-left message is right-aligned inside its bubble (the bubble itself stays on its side: guest
  left, ours right) and its time gets a line of its own, because the spacer that reserved room for the time
  is at the *end* of the text, which is on the left in RTL (before: the time sat on top of the first words).
  Mixed messages get a direction per paragraph (`unicode-bidi: plaintext`).
* **Quick replies per POS**: `cz.pos.wa.quick.reply.config_ids` («Şubeler», empty = every POS). `quick_replies`
  returns the general replies plus the ones of the calling POS; a reply limited to a POS **replaces**, on
  that POS, the general reply with the same `code`. So each branch can have its own «Havale» text with its
  own company's bank details, or its own greeting. No bank detail is, or may be, written in this repository.
  Upgrade (`migrations/18.0.1.1.3/post-migrate.py`, savepoints, never blocks): existing replies stay general,
  except that a general reply whose text contains an IBAN is limited to the POS that have actually sent it
  (or, if never sent, to the POS that have a Kakao Hattı account at that moment); «Selam» loses the branch
  name if its text is still the shipped one.
* **Touch targets**: − / + and Nakit / Kapıda kart / Havale in the draft were 42 px tall, «Sepete Dök» 38 px
  while typing: all 44 px now. Badge above 99 shows «99+».
* **Short screens**: while «Hızlı cevap ara» has the keyboard, the «Sepete Dök» row gives its height to the
  sheet (a 601 px high tablet with a 330 px keyboard left a 116 px sheet).
* **Safe areas**: composer, draft buttons and (full screen) the header add `env(safe-area-inset-*)` with a
  plain fallback. Odoo's POS page does not ask for `viewport-fit=cover`, so today these are 0 everywhere.
* Server guards, send modes, lazy bundle, error isolation, key-event isolation: untouched.

## Devices
`tools/dev_matrix.py` mounts the **real** panel (same .js / .xml / .scss, compiled alone like the lazy bundle)
next to the **real** POS top bar (core 18.0 templates + every extension, with or without `cz_pos_navbar`), with
a controllable `visualViewport`, and runs the same assertions in every engine: panel inside the visible area,
header pinned, composer at the bottom and above the keyboard, nothing sticking out sideways, bubbles on their
side and inside the list, time never over the text, Arabic right-aligned, sheets / menus / photo inside the
panel, targets ≥ 44 px, fields ≥ 16 px, no page scroll, focus kept, no JS error.
Scenes: list, conversation, long / Arabic / emoji / 30-line messages, quick replies, draft cart, closed
24 h window, photo viewer; keyboard at 45 / 55 / 65 % of the height with and without a 90 px pan (message
box, quick-reply search, draft note, list search); keyboard closing; rotation while a conversation is open;
bar + drawer together; the drawer / full-screen switch at 1023 / 1024 / 1025 px.

| device (owner's list) | CSS viewport used | source · confidence |
|---|---|---|
| Kayaşehir till: iPad Air 13" (M3) | 1366×1024 (landscape, home-screen app), 1366×950 (Safari with its bars), 1024×1366 (portrait) | Apple spec 2732×2048 at 264 ppi, ÷2 · high for 1366×1024; the 950 is an estimate of Safari's bars |
| Kayaşehir customer display: iPad mini 8.3" | 1133×744 | Apple spec 2266×1488 at 326 ppi, ÷2 · high. Kakao Hattı is not on that page at all (see below) |
| Metrokent till: iMin Swan 1 Pro | 1920×1080, 1707×960, 1280×720 | iMin product page: Android 13, 15.6" 1920×1080 · high for the panel; the CSS size depends on the Android display-size setting, unknown · low, hence three sizes |
| waiter tablet (model unknown) | 1280×800, 800×1280, 1024×768, 962×601, 768×1024, 600×960 | assumption |
| Windows touch tablet (PWA) | 1280×800, 1366×1024, 1440×900 | assumption |
| phones, future screens, 200 % zoom | 414×896, 360×740, 2560×1440, 683×512, 640×400 | — |

Engines (run on 1 Dec 2026, same harness and assertions in each):

| engine | what it stands for | result |
|---|---|---|
| Chrome 153.0.8010 (headless) | Windows tablet PWA, current Android | all 20 viewports + 7 breakpoint widths: 854 checks, 0 failed |
| Chromium 100.0.4896 (Electron 18) | the oldest WebView an Android 13 terminal can have (iMin Swan) | all 20 viewports + 7 breakpoint widths: 854 checks, 0 failed |
| WebKitGTK 2.52 (`AppleWebKit/605.1.15`) | the engine family of iPad Safari / Chrome | 18 viewports + 7 breakpoint widths, 0 failed; 414 and 360 px wide not reachable (MiniBrowser's window is at least 447 px), rotation of 640×400 skipped for the same reason |

Playwright's WebKit build could not be downloaded here (its CDN is blocked), so WebKit = Ubuntu's WebKitGTK
MiniBrowser through WebKitWebDriver: the same layout and JS engine as Safari, **not** iPadOS — no real
on-screen keyboard, no real touch, no iOS scrolling. Old-feature lint of the module's CSS / JS (grep for
`:has()`, container queries, nesting, `inset`, `dvh`, flex `gap`, `color-mix`, `structuredClone`, `.at()`,
`??=` …): nothing newer than Chromium 100 / Safari 16 is used; `ResizeObserver`, `visualViewport` and
`navigator.virtualKeyboard` are feature-tested.

**Known limit**: with less than about 240 px visible (a 400 – 512 px high window, i.e. 200 % zoom, plus a
keyboard) the quick-reply sheet is 74 – 124 px high: usable for one or two rows, still inside the screen.

**Customer display** (iPad mini, iMin second screen): Odoo 18 serves it at
`/pos_customer_display/<config>/<token>` from the template `point_of_sale.customer_display_index`, which loads
only the bundle `point_of_sale.customer_display_assets`. This module adds files to `point_of_sale._assets_pos`
(stub) and to its own lazy `cz_pos_whatsapp.assets_panel`, nothing else, and its templates extend
`point_of_sale.Navbar` only: no code, style or DOM of Kakao Hattı can reach that page. One data path does
exist and is core behaviour: the customer display prints the order's general note, and an order made with
«Sepete Dök» carries the note «WA ✦ Kurye · masked phone · address · payment», so a guest at the counter
could read that address while that order is on screen.

**Only a physical device can confirm**
* iPad Air 13: that the shake is gone with the real keyboard, in Safari, in Chrome and as a home-screen app;
  with the Netum scanner paired (iPadOS then hides the keyboard: nothing should move at all) and with the
  keyboard forced on (scanner double-press / on-screen button); floating and split keyboards; rotation with
  the keyboard open; Split View and Stage Manager widths.
* iMin Swan 1 Pro: the real WebView version (`chrome://version`), the real CSS size (`window.innerWidth`),
  whether its keyboard resizes the page or covers it, `audio/ogg` voice notes.
* Windows tablet: whether the docked keyboard reports through `visualViewport` or only through
  `navigator.virtualKeyboard` (both are read).
* Everywhere: real touch scrolling of the list while a message arrives, and long-press on a bubble.

## Second branch (Metrokent)
POS config 13 «Choco Zuma Metrokent» (company Mayapan). Kakao Hattı stays invisible there until the account
is bound in step 6 — everything before it can be prepared now.
1. Upgrade the module to 18.0.1.1.3 (staging first). Check the log line of the migration: which quick
   replies were limited to which POS.
2. **Kakao Hattı ✦ → Hızlı cevaplar**: the reply that holds Kayaşehir's bank details (company Tonalli) must
   show «Şubeler» = *Choco Zuma kayaşehir*. Create Metrokent's own reply with the **same code**, «Şubeler» =
   *Choco Zuma Metrokent* and Mayapan's bank details — typed by the owner in Odoo, never in this repository.
   Until it exists, Metrokent simply has no such reply. Read the other 15 once: none names a branch.
3. **Users**: add the group «Kakao Hattı kullanıcısı» to the session users of the Metrokent tills.
4. **POS 13, section «Kakao Hattı ✦»**: Gönderim = **Test**; Test numaraları = the owner's test phones; Menü
   linki; açılış / kapanış saati of Metrokent; optional WhatsApp fiyat listesi and paket mali pozisyonu — both
   must belong to Mayapan and be available on POS 13.
5. The Kakao Hazinesi bot number can never be chosen (constraint). The WhatsApp account may belong to another
   company than the POS: `_cz_wa_configured_accounts()` ignores the company filter on purpose.
6. **When the Metrokent number is linked** (WhatsApp Business account created in Odoo): set «WhatsApp
   hesapları» on POS 13 to that account, press «Konuşmaları yeniden tara» once, reload the POS: the ✦ button
   appears for the group users. Test with the test phones, then Gönderim = **Canlı**.
7. Rollback: empty «WhatsApp hesapları» on POS 13.

## What changed in 18.0.1.1.1 (phone-messenger panel)
* **Why**: the cashiers use the messenger on the shop phone all day. The panel now has the same layout,
  rhythm and behaviours (see «What it does»), so it needs no training; our extra powers (waiting timer,
  Sepete Dök, guest strip, quick actions) are discreet. No logo, wordmark or asset of any messenger is used:
  generic layout, our own icons, «Kakao Hattı ✦» as the title, green `#318D85` as the one accent
  (`#1F6F68` where white text sits on it or green text sits on white, for WCAG AA), mustard / crimson only
  for waiting guests and errors.
* **Drawer**: 412 px, flat (hairline + soft shadow), from 1024 px up; full screen below.
* **Touch first**: every tap target is at least 44 px, base text 16 px, no hover-only action (the bubble
  arrow is an extra for the mouse), all motion ≤ 200 ms and off under `prefers-reduced-motion`.
* **Old Android Chromium**: no `:has()`, no container queries, no CSS nesting, no `inset`, no CSS masks —
  the icons are inline `<svg><use href="#czwa-…"/></svg>` symbols defined once in the template
  `cz_pos_whatsapp.Icons`. Every rule is scoped under `.cz-wa-panel` so POS / Bootstrap button and input
  styles cannot leak in.
* **Payload** (display only, no schema change, no upgrade script): `list_threads` and the bus payload gained
  `out_preview` (text of OUR last message, so the row can show it with its tick) and `unread` (guest
  messages the desk has not opened yet: the guest's last run after our last reply, inside the 24 h window,
  capped at 99). Both are computed with two small ORM reads per call; a failure logs and returns nothing
  (the row then falls back to the guest preview and a «1» badge). The waiting rule, `_cz_guard`, the send
  modes and the badge are untouched.
* Removed from the panel: section headers Bekleyen/Bugün/Eski, avatar rings, per-row chips, quick-reply
  chip strip, long-press-to-send. Kept: every safety property (zero effect without the flag, `onError`
  isolation, key events stopped, data loaded after mount, `useState(this.pos.czWa)`, guarded handlers,
  lazy bundle that compiles alone).
* The preview is no longer drawn by hand: `wa-desk/build_preview.py` mounts the real panel (same .js, .xml,
  .scss) with Owl and a fake store → `preview.html`.

## What changed in 18.0.1.1.0
* **«Bekleyen» rule** (see above): wider Turkish closers, 24 h window, stale state, timer never restarted at
  opening time for old threads. New field `cz.pos.wa.thread.last_out_question`. The thread payload gained
  `stale`, `last_dir`, `last_in_msg_id`, `last_out_state`; `unanswered` now means "really waiting now".
* **Upgrade**: `migrations/18.0.1.1.0/post-migrate.py` recomputes every row once (same code as the button
  **Konuşmaları yeniden tara**: one SQL pass, last 30 messages per conversation, a savepoint per conversation,
  never blocks the upgrade). The button can be pressed again at any time.
* Nothing changed in the server guards, the send modes, the lazy loading or the error isolation.
* (The warm-card panel that shipped with 1.1.0 was replaced in 1.1.1, see above.)

## Lazy bundle
The panel is **lazy**: `loadBundle("cz_pos_whatsapp.assets_panel")` runs on the first click. The panel
module registers itself in `registry.category("cz_pos_whatsapp")` under `"Panel"`, and the stub waits up
to 3 s for it. All template *extensions* (navbar) are in the stub, because a lazy bundle cannot extend a
template that is already compiled. The panel only defines new templates. The panel stylesheet is plain,
flat CSS with CSS variables (no nesting, no Sass function, no Bootstrap/Odoo include), so the lazy bundle
compiles on its own; avoid `min()` / `max()` / `color-mix()` there (libsass). The panel loads its data
**after mount** (never a blocking `onWillStart`) and subscribes to the store with `useState(this.pos.czWa)`.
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
11. **Layout** at 1280×800 (drawer 412 px over the product grid, cart visible) and below 1024 px (full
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
    * The «Selam» text no longer names a branch (1.1.3; the migration rewrites it only if nobody edited it).
15. Kakao Hazinesi data access: `cz.loyalty.member` / `reward` fields (`beans`, `reward_ids`, `token`,
    `expires_at`) as in cz_loyalty 0.6.2.

16. **After the upgrade to 18.0.1.1.0** (the migration recomputes the rows; if the log shows a failure, press
    «Konuşmaları yeniden tara»):
    * «Bekleyen» holds only today's real unanswered guests; the badge equals that number; threads ending in
      «Evet», «Tamam dır», «Teşekkür ler», «Rica ederim», «5 dakikaya geliyorum» or a sticker are not
      pinned and show no timer; photo-only threads older than 24 h are ordinary rows («pencere kapandı»).
    * No timer shows the minutes since opening on an old thread; a message sent at night starts at opening.
    * Send «Tamam» from a test phone after a reply → the row leaves «Bekleyen». Send «Evet» after a reply that
      ends with a question → it stays.
    * The lazy bundle still compiles (open the panel once with `?debug=assets` and once without) and the
      drawer animates in and out.
    * Multi-company: open the POS as a user whose allowed company differs from the WhatsApp account's
      company → the button is there.

17. **After the upgrade to 18.0.1.1.1** (on the iMin Swan itself, not only on a laptop):
    * Every icon shows (inline SVG `<use href>`): back arrow, ticks, bell, ⚡, send, clock in waiting rows.
    * A row whose last message is ours shows OUR text with the right tick; the unread badge counts the
      guest's new messages and disappears when the chat is opened; the navbar badge still equals «Bekleyen n».
    * Tap a guest bubble → the small menu opens next to it and stays inside the panel; long-press does the
      same and does not open the browser's own menu.
    * The on-screen keyboard does not cover the message box; the box grows to 4 lines; «/» opens the quick
      replies; a quick reply is never sent before the send button is pressed.
    * Voice notes: the play button plays `audio/ogg`; if not, «Dosyayı aç» appears.
    * Scroll up in a busy chat, send a message from a test phone → «↓ 1» appears and the view does not jump.
    * Typing in the search box, the message box and the draft fields never reaches the numpad / barcode
      reader (the panel root is focusable and stops key events).
    * The POS CSS does not restyle the panel (buttons without borders, labels not bold, 16 px text).

18. **After the upgrade to 18.0.1.1.2 — on-screen keyboard** (on the real devices: Windows touch tablet PWA,
    iPad Safari/Chrome landscape, iMin Swan):
    * Tap the message box: header (back, name, ✓, ⋮) stays on top, the last messages are visible, the box
      sits right above the keyboard, nothing blank. Close the keyboard: the panel is full height again and
      the POS behind is not shifted.
    * Send three messages in a row with the round button: the keyboard never closes.
    * Scroll up, then tap the box: the view does not jump down; «↓» is there.
    * Same for the list search, «Hızlı cevap ara» and the draft's Adres / Not fields (Paket / Kurye visible).
    * Test mode shows the «TEST» pill in the chat header; no page zoom when a field gets the focus (iPad).
    * Windows only: note whether the docked keyboard shrinks the page or covers it (if the box ends up under
      the keyboard, tell us — the fallback is the VirtualKeyboard overlay mode).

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
python3 cz_pos_whatsapp/tests/test_waiting.py                 # pure, no Odoo
node cz_pos_whatsapp/tests/test_wa_util.mjs                   # client timer helpers, plain node
odoo-bin -d <db> -u cz_pos_whatsapp --test-tags cz_pos_whatsapp  # inside Odoo
```
