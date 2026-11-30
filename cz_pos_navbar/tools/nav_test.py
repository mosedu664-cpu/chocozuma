#!/usr/bin/env python3
"""cz_pos_navbar: screenshots + assertions on the REAL Navbar (see nav_build.py).

    python3 nav_test.py     -> nav_*.png, nav_sheet_*.png (contact sheets) and a PASS/FAIL list (exit 1 on any FAIL)
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

import nav_build

# output folder (harness html + screenshots); vendor/owl.iife.min.js (Owl 2.5.1, the build Odoo 18 ships) is read from it
HERE = os.environ.get("CZ_NAV_OUT", "/home/claude/wa-desk")
PAGE = "file://" + nav_build.build()
BASE = "file://" + nav_build.build(False, os.path.join(HERE, "nav_harness_base.html"))
NOANIM = "*,*::before,*::after{animation:none !important;transition:none !important;caret-color:transparent !important}"

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("   -> " + str(detail)[:600]) if (detail and not cond) else ""))


GEOMETRY = """() => {
  const bar = document.querySelector(".pos-topheader"); const W = window.innerWidth; const br = bar.getBoundingClientRect();
  const vis = (el) => { const r = el.getBoundingClientRect(); const cs = getComputedStyle(el); return r.width > 0 && r.height > 0 && cs.visibility !== "hidden" && cs.display !== "none"; };
  const name = (el) => (el.className && String(el.className).split(" ").filter((c) => c.startsWith("cz-") || c.includes("header") || c === "cashier-name" || c === "lock-screen" || c === "o-dropdown").join(".") || el.tagName) + ":" + (el.textContent || "").trim().slice(0, 14);
  const leaves = [];
  for (const el of bar.querySelectorAll(".navbar-menu button, .cz-nv-mid > *, .status-buttons > *")) {
    if (!vis(el)) continue;
    if (el.classList.contains("cz-nv-tools")) { for (const c of el.children) if (vis(c)) leaves.push(c); continue; }
    leaves.push(el);
  }
  const rect = (el) => { const r = el.getBoundingClientRect(); return { l: r.left, r: r.right, t: r.top, b: r.bottom, n: name(el) }; };
  const rs = leaves.map(rect).sort((a, b) => a.l - b.l);
  const out = rs.filter((r) => r.l < -0.5 || r.r > W + 0.5 || r.t < br.top - 0.5 || r.b > br.bottom + 0.5).map((r) => r.n);
  const overlaps = [];
  for (let i = 0; i + 1 < rs.length; i++) if (rs[i].r > rs[i + 1].l + 0.5) overlaps.push(rs[i].n + " | " + rs[i + 1].n);
  const small = rs.filter((r) => r.b - r.t < 44 || r.r - r.l < 44).filter((r) => !r.n.startsWith("cz-nv-lbl") && !r.n.startsWith("cz-nv-empty")).map((r) => r.n + " " + Math.round(r.r - r.l) + "x" + Math.round(r.b - r.t));
  const chips = [...bar.querySelectorAll(".cz-nv-chip")];
  const clipped = chips.filter((c) => { const t = c.querySelector(".cz-nv-txt").getBoundingClientRect(); const m = c.querySelector(".cz-nv-min").getBoundingClientRect(); const cr = c.getBoundingClientRect(); return t.right > m.left + 0.5 || m.right > cr.right - 4; }).length;
  const noEllipsis = [...bar.querySelectorAll(".cz-nv-nm, .cz-nv-sub, .cz-nv-empty")].filter((e) => e.scrollWidth > e.clientWidth + 1 && getComputedStyle(e).textOverflow !== "ellipsis").length;
  const pops = [...bar.querySelectorAll(".cz-nv-pop")].map((p) => p.getBoundingClientRect()).filter((r) => r.left < 0 || r.right > W || r.bottom > window.innerHeight + 0.5).length;
  const order = rs.filter((r) => r.l > bar.querySelector(".pos-rightheader").getBoundingClientRect().left - 1).map((r) => r.n.split(":")[0]);
  return { W, barH: Math.round(br.height), docW: document.documentElement.scrollWidth, out, overlaps, small, chips: chips.length, clipped, noEllipsis, pops,
    more: (bar.querySelector(".cz-nv-more") || {}).textContent || "", plusSq: Boolean(bar.querySelector(".cz-nv-plus-sq")), label: Boolean(bar.querySelector(".cz-nv-lbl")),
    order, rightEdge: Math.round(W - Math.max(...rs.map((r) => r.r))), errors: window.__errors.slice(), consoleErrors: window.__consoleErrors.slice() };
}"""


def mount(page, opts):
    page.evaluate("(o) => { window.__errors.length = 0; window.__consoleErrors.length = 0; if (window.unmountBar) unmountBar(); return mountBar(o); }", opts)
    page.wait_for_timeout(120)


def geometry(page, tag, expect_chips=None):
    g = page.evaluate(GEOMETRY)
    ok = (not g["out"] and not g["overlaps"] and g["docW"] <= g["W"] and g["barH"] == 61 and not g["clipped"]
          and not g["noEllipsis"] and not g["pops"] and not g["errors"] and not g["consoleErrors"] and g["chips"] <= 4 and not g["small"])
    check("layout %s (chips=%s more=%r)" % (tag, g["chips"], g["more"].strip()), ok, json.dumps({k: v for k, v in g.items() if v not in ([], 0, False, "")}, ensure_ascii=False))
    if expect_chips is not None:
        check("chips %s == %s" % (tag, expect_chips), g["chips"] == expect_chips, g["chips"])
    return g


def shot(page, name):
    path = os.path.join(HERE, name)
    page.screenshot(path=path)
    return path


def sheet(name, paths):
    """Contact sheet: the screenshots under each other, with their file name, for reading in one go."""
    from PIL import Image, ImageDraw
    ims = [Image.open(p).convert("RGB") for p in paths]
    w = max(i.width for i in ims)
    h = sum(i.height + 22 for i in ims)
    out = Image.new("RGB", (w, h), "#2a211e")
    d = ImageDraw.Draw(out)
    y = 0
    for p, im in zip(paths, ims):
        d.text((6, y + 4), os.path.basename(p), fill="#e8c98a")
        out.paste(im, (0, y + 22))
        y += im.height + 22
    out.save(os.path.join(HERE, name))


with sync_playwright() as pw:
    browser = pw.chromium.launch()

    def new_page(w, h, url=PAGE):
        ctx = browser.new_context(viewport={"width": w, "height": h})
        ctx.set_default_timeout(4000)
        page = ctx.new_page()
        page.goto(url)
        page.add_style_tag(content=NOANIM)
        return page

    # ------------------------------------------------------------------ 1. the matrix: widths x number of quick orders
    for width in (2560, 1920, 1366, 1024):
        page = new_page(width, 140)
        paths = []
        for n in (0, 3, 4, 7):
            # product screen = the widest case (core search box showing), Kakao Hattı on, a quick order on screen
            mount(page, {"orders": n, "kakao": True, "current": 0 if n else "table", "screen": "product"})
            g = geometry(page, "%dpx %d orders" % (width, n))
            if width >= 1920:
                check("%dpx %d orders: %d chips" % (width, n, min(n, 4)), g["chips"] == min(n, 4), g)
            if n == 0:
                check("%dpx empty text" % width, page.locator(".cz-nv-empty").count() == 1 and "Açık hızlı sipariş yok" in page.locator(".cz-nv-empty").inner_text())
            if n == 7:
                check("%dpx overflow button counts the rest" % width, g["more"].strip() == "+%d" % (7 - g["chips"]), g["more"])
            paths.append(shot(page, "nav_%d_%d.png" % (width, n)))
        # floor screen (no search box), no Kakao Hattı, photo avatar, printer alert
        mount(page, {"orders": 7, "kakao": False, "kakaoInstalled": False, "current": "table", "screen": "floor", "photo": True, "pending": 3})
        geometry(page, "%dpx floor, no Kakao, photo, 3 print jobs" % width)
        paths.append(shot(page, "nav_%d_floor_photo_printer.png" % width))
        sheet("nav_sheet_%d.png" % width, paths)
        page.context.close()

    # ------------------------------------------------------------------ 2. dropdowns
    page = new_page(1366, 420)
    mount(page, {"orders": 7, "kakao": True, "current": 0})
    page.click(".cz-nv-more")
    page.wait_for_timeout(80)
    g = geometry(page, "1366 «+N» open")
    rows = page.locator(".cz-nv-pop-list .cz-nv-row").count()
    check("«+N» lists the hidden orders", rows == 7 - g["chips"] and rows > 0, rows)
    check("rows are 44px+ tall", page.evaluate("[...document.querySelectorAll('.cz-nv-row')].every((r) => r.getBoundingClientRect().height >= 44)"))
    p1 = shot(page, "nav_1366_more_open.png")
    page.click(".cz-nv-kasa")
    page.wait_for_timeout(80)
    check("one dropdown at a time (Kasa closes «+N»)", page.locator(".cz-nv-pop-list").count() == 0 and page.locator(".cz-nv-pop-kasa").count() == 1)
    geometry(page, "1366 Kasa open")
    check("Kasa has Masraf / Sayım / Küçük Kasa", page.locator(".cz-nv-pop-kasa .cz-nv-nm").all_inner_texts() == ["Masraf", "Sayım", "Küçük Kasa"],
          page.locator(".cz-nv-pop-kasa .cz-nv-nm").all_inner_texts())
    p2 = shot(page, "nav_1366_kasa_open.png")
    page.keyboard.press("Escape")
    page.wait_for_timeout(60)
    check("Escape closes the dropdown", page.locator(".cz-nv-pop").count() == 0)
    page.click(".cz-nv-kasa")
    page.mouse.click(400, 300)
    page.wait_for_timeout(60)
    check("outside tap closes the dropdown", page.locator(".cz-nv-pop").count() == 0)
    for label, call in (("Masraf", "cashMove"), ("Sayım", "czDrawerCheck"), ("Küçük Kasa", "czOpenSafe")):
        page.click(".cz-nv-kasa")
        page.click(".cz-nv-pop-kasa .cz-nv-row:has(.cz-nv-nm:text-is('%s'))" % label)
        page.wait_for_timeout(60)
        calls = page.evaluate("window.__pos.calls.map((c) => c[0])")
        check("Kasa › %s calls pos.%s() and closes" % (label, call), calls.count(call) == 1 and page.locator(".cz-nv-pop").count() == 0, calls)
    page.context.close()

    page = new_page(1024, 420)
    mount(page, {"orders": 7, "kakao": True, "current": 0, "pending": 3})
    page.click(".cz-nv-more")
    page.wait_for_timeout(80)
    geometry(page, "1024 «+N» open, printer alert")
    p3 = shot(page, "nav_1024_more_open.png")
    page.click(".cz-nv-kasa")
    page.wait_for_timeout(80)
    geometry(page, "1024 Kasa open")
    p4 = shot(page, "nav_1024_kasa_open.png")
    page.context.close()
    sheet("nav_sheet_dropdowns.png", [p1, p2, p3, p4])

    # ------------------------------------------------------------------ 3. right-zone variants at 1366 / 1920
    page = new_page(1920, 140)
    paths = []
    variants = [
        ("kakao_initials", {"orders": 3, "kakao": True, "current": 2, "screen": "floor"}),
        ("nokakao_photo", {"orders": 3, "kakao": False, "kakaoInstalled": False, "current": 2, "screen": "floor", "photo": True}),
        ("printer3", {"orders": 3, "kakao": True, "current": 2, "screen": "floor", "pending": 3}),
        ("printer_offline", {"orders": 3, "kakao": True, "current": 2, "screen": "floor", "offline": True}),
        ("one_kasa_button", {"orders": 3, "kakao": True, "current": 2, "screen": "floor", "safe": False, "check": False}),
        ("no_cash_control", {"orders": 3, "kakao": True, "current": 2, "screen": "floor", "cash": False}),
        ("long_cashier", {"orders": 3, "kakao": True, "current": 2, "screen": "floor", "cashier": "ilker ışık Abdurrahmanoğulları"}),
    ]
    for tag, opts in variants:
        mount(page, opts)
        g = geometry(page, "1920 " + tag)
        paths.append(shot(page, "nav_1920_%s.png" % tag))
        if tag == "kakao_initials":
            check("right zone order: Kakao · Kasa · cashier · lock · menu", g["order"] == ["cz-wa-navbtn", "cz-nv-ddwrap", "cashier-name.cz-nv-cashier", "lock-screen", "o-dropdown"], g["order"])
            check("initials ÖA + first name Öykü", page.locator(".cz-nv-av").inner_text() == "ÖA" and page.locator(".cz-nv-first").inner_text() == "Öykü")
            check("old printer counter hidden, no pill when nothing waits", page.locator(".js_connected, .js_connecting, .js_disconnected").count() == 0 and page.locator(".cz-nv-pill").count() == 0)
            check("old Masraf/Sayım/Küçük Kasa buttons not rendered", page.locator(".cz-nav-buttons").count() == 0)
            check("Odoo logo hidden", not page.locator(".pos-logo").is_visible())
            check("core «+» hidden", not page.locator(".list-plus-btn").is_visible())
            check("current chip highlighted", page.locator(".cz-nv-chip.cz-nv-act").count() == 1 and page.locator(".cz-nv-chip.cz-nv-act .cz-nv-nm").inner_text() == "#525")
            cls = page.evaluate("[...document.querySelectorAll('.cz-nv-chip')].map((c) => c.classList.contains('cz-nv-late') ? 'late' : c.classList.contains('cz-nv-warn') ? 'warn' : 'ok')")
            check("colours: 24 dk crimson, 12 dk mustard, 3 dk green", cls == ["late", "warn", "ok"], cls)
            check("minutes text", page.locator(".cz-nv-chip .cz-nv-min").all_inner_texts() == ["24 dk", "12 dk", "3 dk"], page.locator(".cz-nv-chip .cz-nv-min").all_inner_texts())
            check("type label only where order.takeaway", page.locator(".cz-nv-chip .cz-nv-sub").all_inner_texts() == ["870,00 ₺ · Gel-al", "445,00 ₺ · Gel-al", "160,00 ₺"], page.locator(".cz-nv-chip .cz-nv-sub").all_inner_texts())
        if tag == "nokakao_photo":
            check("photo avatar shown, no initials", page.locator(".cashier-name img.avatar").count() == 1 and page.locator(".cz-nv-av").count() == 0)
            check("right zone order without Kakao", g["order"] == ["cz-nv-ddwrap", "cashier-name.cz-nv-cashier", "lock-screen", "o-dropdown"], g["order"])
        if tag == "printer3":
            check("printer pill «3 bekliyor»", page.locator(".cz-nv-pill").inner_text().replace("\n", " ").strip() == "3 bekliyor", page.locator(".cz-nv-pill").inner_text())
            before = page.evaluate("window.__pos.calls.filter((c) => c[0] === 'refresh_printer_info').length")
            page.evaluate("window.__pos.serverPending = 0")
            page.click(".cz-nv-pill")
            page.wait_for_timeout(120)
            after = page.evaluate("window.__pos.calls.filter((c) => c[0] === 'refresh_printer_info').length")
            check("tap on the pill = pos.refresh_printer_info(), pill clears when nothing waits", after == before + 1 and page.locator(".cz-nv-pill").count() == 0, (before, after))
        if tag == "printer_offline":
            check("printer pill «Yazıcı kapalı» when the print host is offline", "Yazıcı kapalı" in page.locator(".cz-nv-pill").inner_text())
        if tag == "one_kasa_button":
            check("one visible action = plain «Masraf» button, no dropdown", page.locator(".cz-nv-kasa-one").inner_text().strip() == "Masraf" and page.locator(".cz-nv-kasa").count() == 0)
            page.click(".cz-nv-kasa-one")
            check("plain button calls pos.cashMove()", page.evaluate("window.__pos.calls.filter((c) => c[0] === 'cashMove').length") == 1)
        if tag == "no_cash_control":
            check("no cash control = no Kasa button at all", page.locator(".cz-nv-kasa, .cz-nv-kasa-one").count() == 0)
        if tag == "long_cashier":
            check("Turkish initials İA + first name ilker", page.locator(".cz-nv-av").inner_text() == "İA" and page.locator(".cz-nv-first").inner_text() == "ilker", page.locator(".cz-nv-av").inner_text())
    sheet("nav_sheet_variants.png", paths)

    # template order: cz_pos_navbar before or after cz_pos_whatsapp must look the same
    mount(page, {"orders": 3, "kakao": True, "current": 2, "screen": "floor"})
    a = page.evaluate(GEOMETRY)["order"]
    mount(page, {"orders": 3, "kakao": True, "current": 2, "screen": "floor", "navFirst": True})
    b = page.evaluate(GEOMETRY)["order"]
    check("same order whichever of cz_pos_navbar / cz_pos_whatsapp loads first", a == b and a[0] == "cz-wa-navbtn", (a, b))

    # ------------------------------------------------------------------ 4. behaviour
    mount(page, {"orders": 4, "kakao": True, "current": "table", "screen": "floor"})
    check("on the floor screen no chip is highlighted", page.locator(".cz-nv-chip.cz-nv-act").count() == 0)
    uuid = page.evaluate("window.__pos.orders[1].uuid")
    page.click(".cz-nv-chip:has-text('Mert Kaya')")
    page.wait_for_timeout(80)
    st = page.evaluate("({ sel: window.__pos.selectedOrderUuid, table: window.__pos.selectedTable, calls: window.__pos.calls.map((c) => c.join(':')) })")
    check("tap chip: core selectFloatingOrder (set_order, no table, ProductScreen, dialogs closed)",
          st["sel"] == uuid and st["table"] is None and "set_order:" + uuid in st["calls"] and "showScreen:ProductScreen" in st["calls"] and "dialog.closeAll" in st["calls"], st)
    check("tapped chip becomes the highlighted one", page.locator(".cz-nv-chip.cz-nv-act .cz-nv-nm").inner_text() == "Mert Kaya")
    n_before = page.evaluate("window.__pos.orders.length")
    page.click(".cz-nv-plus")
    page.wait_for_timeout(80)
    st = page.evaluate("({ n: window.__pos.orders.length, table: window.__pos.selectedTable, sel: window.__pos.selectedOrderUuid, last: window.__pos.orders[window.__pos.orders.length - 1].uuid, add: window.__pos.calls.filter((c) => c[0] === 'add_new_order').length, calls: window.__pos.calls.map((c) => c.join(':')) })")
    check("«+ Hızlı»: core newFloatingOrder (one add_new_order, no table, ProductScreen)",
          st["add"] == 1 and st["n"] == n_before + 1 and st["table"] is None and st["sel"] == st["last"] and st["calls"][-2:] == ["showScreen:ProductScreen", "dialog.closeAll"], st)
    check("the new empty order is a visible, highlighted chip («şimdi»), 4 chips + «+1»",
          page.locator(".cz-nv-chip.cz-nv-act .cz-nv-min").all_inner_texts() == ["şimdi"] and page.locator(".cz-nv-chip").count() == 4 and page.locator(".cz-nv-more").inner_text().strip() == "+1")
    # an empty order that is not on screen is not listed
    page.evaluate("window.__pos.showScreen('FloorScreen')")
    page.wait_for_timeout(80)
    check("blank auto-created order disappears once it is not the current one", page.locator(".cz-nv-chip").count() + (1 if page.locator(".cz-nv-more").count() else 0) >= 1 and page.evaluate("document.querySelectorAll('.cz-nv-chip').length") == 4)
    # core buttons still the core ones
    page.click(".back-button")
    check("Plan button still calls core showScreen('FloorScreen')", page.evaluate("window.__pos.calls[window.__pos.calls.length - 1].join(':')") == "showScreen:FloorScreen")
    page.click(".cashier-name")
    check("cashier button keeps the pos_hr cashier switch", page.evaluate("window.__pos.calls.some((c) => c[0] === 'selectCashier' && c[2] === true && c[3] === true)"))
    page.click(".lock-screen")
    check("lock button unchanged", page.evaluate("window.__pos.calls[window.__pos.calls.length - 1][0]") == "showLoginScreen")
    page.click(".cz-wa-navbtn")
    check("Kakao Hattı button still toggles its panel", page.evaluate("window.__pos.calls[window.__pos.calls.length - 1][0]") == "czWaToggle")

    # timers: one interval for the whole bar, gone after unmount
    info = page.evaluate("navClock()")
    check("one shared 30 s clock while mounted", info["running"] and info["users"] == 2, info)
    page.evaluate("unmountBar()")
    info = page.evaluate("navClock()")
    check("clock stopped and no users after unmount", (not info["running"]) and info["users"] == 0, info)

    page.context.close()

    # ageing: the label follows the clock without a reload (fake timers installed before the page scripts run)
    ctx = browser.new_context(viewport={"width": 1920, "height": 140})
    ctx.set_default_timeout(4000)
    page = ctx.new_page()
    page.clock.install()
    page.goto(PAGE)
    mount(page, {"orders": 3, "kakao": True, "current": 2, "screen": "floor"})
    first = page.locator(".cz-nv-chip .cz-nv-min").all_inner_texts()
    page.clock.run_for(8 * 60 * 1000 + 31000)
    page.wait_for_timeout(50)
    later = page.locator(".cz-nv-chip .cz-nv-min").all_inner_texts()
    cls = page.evaluate("[...document.querySelectorAll('.cz-nv-chip')].map((c) => c.classList.contains('cz-nv-late') ? 'late' : c.classList.contains('cz-nv-warn') ? 'warn' : 'ok')")
    check("minutes move with the clock (8½ min later) and colours follow", first == ["24 dk", "12 dk", "3 dk"] and later == ["32 dk", "20 dk", "11 dk"] and cls == ["late", "late", "warn"], (first, later, cls))
    ctx.close()

    # printer: a job sent -> one refresh 6 s later; while the pill shows, a refresh on every clock tick
    ctx = browser.new_context(viewport={"width": 1920, "height": 140})
    ctx.set_default_timeout(4000)
    page = ctx.new_page()
    page.clock.install()
    page.goto(PAGE)
    mount(page, {"orders": 1, "kakao": True, "screen": "floor"})
    n0 = page.evaluate("window.__pos.calls.filter((c) => c[0] === 'refresh_printer_info').length")
    page.evaluate("window.__pos.serverPending = 2; window.__pos.direct_printer.sendPrintingJob([{}])")
    page.clock.run_for(5000)
    n1 = page.evaluate("window.__pos.calls.filter((c) => c[0] === 'refresh_printer_info').length")
    page.clock.run_for(2000)
    page.wait_for_timeout(50)
    n2 = page.evaluate("window.__pos.calls.filter((c) => c[0] === 'refresh_printer_info').length")
    check("after a print job: nothing for 5 s, one refresh at 6 s, pill appears", n1 == n0 and n2 == n0 + 1 and page.locator(".cz-nv-pill").count() == 1, (n0, n1, n2))
    page.evaluate("window.__pos.serverPending = 0")
    page.clock.run_for(31000)
    page.wait_for_timeout(50)
    n3 = page.evaluate("window.__pos.calls.filter((c) => c[0] === 'refresh_printer_info').length")
    check("while the pill shows it re-checks on the 30 s tick and clears itself", n3 == n2 + 1 and page.locator(".cz-nv-pill").count() == 0, (n2, n3))
    page.clock.run_for(65000)
    n4 = page.evaluate("window.__pos.calls.filter((c) => c[0] === 'refresh_printer_info').length")
    check("no polling when nothing waits", n4 == n3, (n3, n4))
    ctx.close()

    # ------------------------------------------------------------------ 5. zero effect when off / small, fallback when it crashes
    def bar_html(page):
        return page.evaluate("document.querySelector('.pos-topheader').outerHTML")

    base = new_page(1920, 140, BASE)
    page = new_page(1920, 140)
    for tag, opts in (("flag off", {"orders": 4, "kakao": True, "current": 1, "flag": False}),
                      ("flag off, floor", {"orders": 4, "kakao": True, "current": "table", "screen": "floor", "flag": False, "pending": 5}),
                      ("flag on but small screen (handheld)", {"orders": 4, "kakao": True, "current": 1, "small": True})):
        mount(base, dict(opts, withNav=False))
        mount(page, opts)
        h1, h2 = bar_html(base), bar_html(page)
        check("%s: bar DOM identical to the bar without the module" % tag, h1 == h2 and "cz-nv" not in h2 and 'cz-nav"' not in h2 and "cz-nav " not in h2.replace("cz-nav-", ""), (len(h1), len(h2)))
        if tag == "flag off":
            check("flag off: no shared clock started, no errors", page.evaluate("navClock().running") is False and not page.evaluate("window.__consoleErrors.length"))
            shot(page, "nav_1920_flag_off.png")
            shot(base, "nav_1920_without_module.png")
    mount(page, {"orders": 2, "kakao": True, "flag": False, "pending": 5})
    check("flag off: old printer counter shows the module's own number", page.locator(".js_msg").inner_text().strip() == "5")

    # crash at first render -> standard bar, app alive
    mount(page, {"orders": 4, "kakao": True, "current": 1})
    check("sanity: new bar on", page.locator(".pos-topheader.cz-nav").count() == 1)
    page.evaluate("unmountBar()")
    page.evaluate("""() => { window.__boom = true; }""")
    page.evaluate("""async () => {
        const real = window.makePosReal || makePos; window.makePosReal = real;
        makePos = (o) => { const p = real(o); if (window.__boom) Object.defineProperty(p.config, "cz_nav_warn_min", { get() { throw new Error("boom (test)"); } }); return p; };
    }""")
    mount(page, {"orders": 4, "kakao": True, "current": 1})
    page.wait_for_timeout(150)
    st = page.evaluate("({ nav: document.querySelectorAll('.pos-topheader.cz-nav, .cz-nv-mid, .cz-nv-tools').length, plus: !!document.querySelector('.list-plus-btn'), old: !!document.querySelector('.cz-nav-buttons'), crashed: navState().crashed, errs: window.__errors.slice(), bar: !!document.querySelector('.pos-topheader') })")
    check("crash while rendering (first mount): standard bar comes back, nothing escapes", st["bar"] and st["nav"] == 0 and st["plus"] and st["old"] and st["crashed"] and not st["errs"], st)
    mount(base, {"orders": 4, "kakao": True, "current": 1, "withNav": False})
    check("after the crash the bar is the plain standard bar", bar_html(base) == bar_html(page))
    page.click(".back-button")
    check("after the crash the POS still answers (Plan works)", page.evaluate("window.__pos.calls[window.__pos.calls.length - 1].join(':')") == "showScreen:FloorScreen")
    shot(page, "nav_1920_after_crash.png")

    # crash later (bar already mounted) -> same fallback
    page.evaluate("window.__boom = false")
    mount(page, {"orders": 4, "kakao": True, "current": 1})
    check("sanity: new bar on again", page.locator(".pos-topheader.cz-nav").count() == 1)
    page.evaluate("""() => { Object.defineProperty(window.__pos.orders[0], "tracking_number_x", { value: 1 }); window.__pos.orders[2].get_total_with_tax = () => { throw new Error("total boom"); }; window.__pos.orders[2]._total = 1; }""")
    page.wait_for_timeout(100)
    check("a failing order total is swallowed (chip stays, no crash)", page.locator(".pos-topheader.cz-nav").count() == 1 and page.locator(".cz-nv-chip").count() == 4)
    page.evaluate("""() => { const o = window.__pos.orders[1]; Object.defineProperty(o, "partner_id", { get() { throw new Error("late boom (test)"); } }); o.takeaway = !o.takeaway; }""")
    page.wait_for_timeout(200)
    st = page.evaluate("({ nav: document.querySelectorAll('.pos-topheader.cz-nav, .cz-nv-mid, .cz-nv-tools').length, plus: !!document.querySelector('.list-plus-btn'), crashed: navState().crashed, errs: window.__errors.slice(), clock: navClock() })")
    check("crash after mount: standard bar comes back, timers released", st["nav"] == 0 and st["plus"] and st["crashed"] and not st["errs"] and not st["clock"]["running"], st)

    # handler errors never escape
    page.evaluate("window.__boom = false")
    mount(page, {"orders": 3, "kakao": True, "current": 1})
    page.evaluate("""() => { window.__pos.cashMove = () => { throw new Error("handler boom (test)"); }; }""")
    page.click(".cz-nv-kasa")
    page.click(".cz-nv-pop-kasa .cz-nv-row >> nth=0")
    page.wait_for_timeout(80)
    st = page.evaluate("({ errs: window.__errors.slice(), logged: window.__consoleErrors.some((e) => e.includes('handler boom')), nav: document.querySelectorAll('.pos-topheader.cz-nav').length })")
    check("an exception in a handler is logged, not thrown; the bar stays", not st["errs"] and st["logged"] and st["nav"] == 1, st)
    page.evaluate("""() => { window.__pos.set_order = () => { throw new Error("select boom (test)"); }; }""")
    page.click(".cz-nv-chip >> nth=0")
    page.wait_for_timeout(80)
    check("an exception inside the core select call is contained too", not page.evaluate("window.__errors.length") and page.locator(".pos-topheader.cz-nav").count() == 1)

    browser.close()

failed = [r for r in results if not r[1]]
print("\n%d checks, %d failed" % (len(results), len(failed)))
sys.exit(1 if failed else 0)
