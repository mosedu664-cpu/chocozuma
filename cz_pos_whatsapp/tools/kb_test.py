#!/usr/bin/env python3
"""On-screen keyboard test: mounts the REAL panel (harness) and fakes window.visualViewport.

    python3 kb_test.py        -> kb_desktop.png, kb_ipad.png, kb_phone.png (+ variants) and a PASS/FAIL list
"""
import json, os, subprocess, sys
from urllib.parse import quote
from playwright.sync_api import sync_playwright

HERE = os.environ.get("CZ_NAV_OUT", "/home/claude/wa-desk")  # output folder (harness html + screenshots)
HARNESS = os.path.join(HERE, "kb_harness.html")
subprocess.check_call([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "build_preview.py"), "--harness", HARNESS])

FAKE_VV = """
(() => {
  if (window.__noVV) { Object.defineProperty(window, "visualViewport", { value: undefined, configurable: true }); return; }
  const vv = new EventTarget();
  vv.height = window.innerHeight; vv.width = window.innerWidth; vv.offsetTop = 0; vv.offsetLeft = 0; vv.scale = 1;
  Object.defineProperty(window, "visualViewport", { value: vv, configurable: true });
  // the "keyboard": a grey slab over everything the fake viewport says is not visible
  window.__kb = (h, top) => {
    vv.height = h; vv.offsetTop = top || 0;
    let k = document.getElementById("fake-kb");
    if (!k) {
      k = document.createElement("div"); k.id = "fake-kb"; document.body.appendChild(k);
      k.style.cssText = "position:fixed;left:0;right:0;bottom:0;z-index:99999;background:repeating-linear-gradient(90deg,#c9ccd3 0 58px,#b9bcc4 58px 62px);border-top:2px solid #8e929c;font:600 15px Arial;color:#555;display:flex;align-items:center;justify-content:center";
      k.textContent = "ekran klavyesi";
    }
    const kh = window.innerHeight - (vv.offsetTop + h);
    k.style.height = Math.max(0, kh) + "px"; k.style.display = kh > 0 ? "flex" : "none";
    vv.dispatchEvent(new Event("resize")); vv.dispatchEvent(new Event("scroll"));
  };
})();
"""
NOANIM = "*,*::before,*::after{animation:none !important;transition:none !important;caret-color:transparent !important}"

PROBE = """() => {
  const q = (s) => document.querySelector(".cz-wa-panel " + s);
  const r = (el) => { if (!el) return null; const b = el.getBoundingClientRect(); return { top: Math.round(b.top), bottom: Math.round(b.bottom), h: Math.round(b.height), w: Math.round(b.width) }; };
  const root = document.querySelector(".cz-wa-panel"); const sc = q(".cz-wa-msgs");
  const bubbles = [...document.querySelectorAll(".cz-wa-panel .cz-wa-msg")]; const last = bubbles[bubbles.length - 1];
  return { cls: root.className, style: root.getAttribute("style"), root: r(root), head: r(q(".cz-wa-chathead") || q(".cz-wa-head")),
    ctx: r(q(".cz-wa-ctx")), msgs: r(sc), foot: r(q(".cz-wa-foot")), input: r(q("textarea.cz-wa-input")), last: r(last),
    gap: sc ? Math.round(sc.scrollHeight - sc.scrollTop - sc.clientHeight) : null, jump: Boolean(q(".cz-wa-jump")),
    pill: (q(".cz-wa-modepill") || {}).textContent || "", modeline: r(q(".cz-wa-modeline")),
    sheet: r(q(".cz-wa-sheet")), actions: r(q(".cz-wa-draft-actions")), scrollY: window.scrollY, htmlTop: document.documentElement.scrollTop,
    active: document.activeElement && (document.activeElement.className || document.activeElement.tagName),
    activeRect: r(document.activeElement), errors: window.__errors.slice(), inputFont: q("textarea.cz-wa-input") ? getComputedStyle(q("textarea.cz-wa-input")).fontSize : "" };
}"""

results = []
def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS " if cond else "FAIL ") + name + (("  " + str(detail)) if (detail and not cond) else ""))

def open_page(browser, w, h, opts, no_vv=False):
    ctx = browser.new_context(viewport={"width": w, "height": h}, has_touch=True)
    page = ctx.new_page()
    if no_vv:
        page.add_init_script("window.__noVV = true;")
    page.add_init_script(FAKE_VV)
    page.goto("file://" + HARNESS + "#" + quote(json.dumps(opts)))
    page.add_style_tag(content=NOANIM)
    assert page.evaluate("window.__ready")
    page.wait_for_timeout(300)
    return page

def kb(page, h, top=0):
    page.evaluate("([h, t]) => window.__kb(h, t)", [h, top])
    page.wait_for_timeout(900)

def run(browser, tag, w, h, kb_heights, shot):
    nav = 57 if w >= 1024 else 0  # top bar 56 px + 1 px border
    page = open_page(browser, w, h, {"scene": "chat", "info": {"send_mode": "test"}})
    base = page.evaluate(PROBE)
    check(f"{tag}: baseline box", base["root"]["top"] == nav and base["root"]["bottom"] == h, base["root"])
    check(f"{tag}: TEST pill in header, no hint row", base["pill"] == "TEST" and base["modeline"] is None, (base["pill"], base["modeline"]))
    check(f"{tag}: input font >= 16px", float(base["inputFont"].replace("px", "")) >= 16, base["inputFont"])
    page.click("textarea.cz-wa-input")
    page.wait_for_timeout(200)
    for i, vh in enumerate(kb_heights):
        kb(page, vh)
        p = page.evaluate(PROBE)
        top = nav if vh - nav >= 380 else 0
        check(f"{tag}@{vh}: kb class", "cz-wa-kb" in p["cls"], p["cls"])
        check(f"{tag}@{vh}: panel = visible area", p["root"]["top"] == top and p["root"]["bottom"] == vh, p["root"])
        check(f"{tag}@{vh}: header pinned on top", p["head"]["top"] == top and p["head"]["h"] <= 50, p["head"])
        check(f"{tag}@{vh}: guest strip hidden", p["ctx"] is None or p["ctx"]["h"] == 0, p["ctx"])
        check(f"{tag}@{vh}: composer right above keyboard", p["foot"]["bottom"] == vh and p["input"]["bottom"] <= vh, p["foot"])
        check(f"{tag}@{vh}: newest message visible", p["gap"] <= 1 and p["last"]["bottom"] <= p["foot"]["top"] and p["last"]["top"] >= p["head"]["bottom"], (p["gap"], p["last"], p["foot"]))
        check(f"{tag}@{vh}: no blank between list and composer", p["msgs"]["bottom"] == p["foot"]["top"] and p["msgs"]["h"] >= 90, p["msgs"])
        check(f"{tag}@{vh}: focus kept", "cz-wa-input" in str(p["active"]), p["active"])
        page.screenshot(path=os.path.join(HERE, shot if i == len(kb_heights) - 1 else shot.replace(".png", f"_{vh}.png")))
    # send with the round button: focus stays, text cleared, still at the newest message
    page.keyboard.type("Hemen hazırlıyoruz")
    page.wait_for_timeout(100)
    page.tap(".cz-wa-panel .cz-wa-send")
    page.wait_for_timeout(700)
    p = page.evaluate(PROBE)
    val = page.evaluate("document.querySelector('textarea.cz-wa-input').value")
    check(f"{tag}: send button keeps focus + clears", "cz-wa-input" in str(p["active"]) and val == "" and p["gap"] <= 1, (p["active"], val, p["gap"]))
    page.screenshot(path=os.path.join(HERE, shot.replace(".png", "_sent.png")))
    # hardware Enter sends, Shift+Enter makes a new line
    page.keyboard.type("bir")
    page.keyboard.press("Shift+Enter")
    page.keyboard.type("iki")
    v1 = page.evaluate("document.querySelector('textarea.cz-wa-input').value")
    n0 = page.evaluate("window.__h.pos.calls.filter((c) => c[0] === 'post_reply').length")
    page.keyboard.press("Enter")
    page.wait_for_timeout(500)
    n1 = page.evaluate("window.__h.pos.calls.filter((c) => c[0] === 'post_reply').length")
    check(f"{tag}: Shift+Enter newline, Enter sends", v1 == "bir\niki" and n1 == n0 + 1, (v1, n0, n1))
    # the browser scrolled the page to reveal the field: it is put back
    page.evaluate("() => { const d = document.createElement('div'); d.style.height = '3000px'; document.body.appendChild(d); window.scrollTo(0, 240); window.visualViewport.dispatchEvent(new Event('scroll')); }")
    page.wait_for_timeout(500)
    check(f"{tag}: page scroll countered", page.evaluate("window.scrollY") == 0, page.evaluate("window.scrollY"))
    # pan like iPadOS: offsetTop > 0
    kb(page, kb_heights[-1], 100)
    p = page.evaluate(PROBE)
    check(f"{tag}: follows a panned viewport (offsetTop)", p["root"]["top"] == max(100, nav if kb_heights[-1] - max(0, nav - 100) >= 380 else 100) and p["root"]["bottom"] == 100 + kb_heights[-1], p["root"])
    # keyboard closes: everything back
    page.evaluate("document.activeElement.blur()")
    kb(page, h)
    p = page.evaluate(PROBE)
    check(f"{tag}: restored after keyboard", "cz-wa-kb" not in p["cls"] and p["root"] == base["root"] and p["head"]["h"] == base["head"]["h"] and (p["ctx"] or {}).get("h") == (base["ctx"] or {}).get("h") and p["scrollY"] == 0 and p["gap"] <= 1, (p["cls"], p["root"], p["head"], p["ctx"], p["scrollY"], p["gap"]))
    page.screenshot(path=os.path.join(HERE, shot.replace(".png", "_restored.png")))
    # reading older messages: the keyboard must not drag the view down
    page.evaluate("() => { const s = document.querySelector('.cz-wa-msgs'); s.scrollTop = 0; }")
    page.wait_for_timeout(300)
    page.click("textarea.cz-wa-input")
    kb(page, kb_heights[-1])
    p = page.evaluate(PROBE)
    scrolled = page.evaluate("document.querySelector('.cz-wa-msgs').scrollTop")
    check(f"{tag}: scrolled-up view is kept (jump button)", scrolled == 0 and p["jump"], (scrolled, p["jump"], p["gap"]))
    page.evaluate("document.activeElement.blur()")
    kb(page, h)
    # quick replies sheet + its search box
    page.evaluate("window.__h.comp.scrollToBottom(); window.__h.comp.openQuick()")
    page.wait_for_timeout(200)
    page.click(".cz-wa-search-sheet input")
    kb(page, kb_heights[-1])
    p = page.evaluate(PROBE)
    check(f"{tag}: quick sheet inside visible area", p["sheet"]["top"] >= p["head"]["bottom"] - 1 and p["sheet"]["bottom"] <= kb_heights[-1] and p["activeRect"]["bottom"] <= kb_heights[-1] and p["sheet"]["h"] >= 150, (p["sheet"], p["activeRect"]))
    page.screenshot(path=os.path.join(HERE, shot.replace(".png", "_quick.png")))
    page.evaluate("document.activeElement.blur(); window.__h.comp.closeQuick()")
    kb(page, h)
    # draft cart: note field (last one) focused
    page.evaluate("window.__h.comp.openDraft()")
    page.wait_for_timeout(400)
    page.click(".cz-wa-draft-form label:last-child input")
    kb(page, kb_heights[-1])
    p = page.evaluate(PROBE)
    rtop = p["root"]["top"]
    check(f"{tag}: draft sheet + field + buttons visible", p["sheet"]["top"] >= rtop and p["actions"]["bottom"] <= kb_heights[-1] and p["activeRect"]["top"] >= p["sheet"]["top"] and p["activeRect"]["bottom"] <= p["actions"]["top"], (p["sheet"], p["actions"], p["activeRect"]))
    page.screenshot(path=os.path.join(HERE, shot.replace(".png", "_draft.png")))
    check(f"{tag}: no JS errors", not p["errors"], p["errors"])
    page.context.close()

    # chat list + search
    page = open_page(browser, w, h, {"scene": "list", "info": {"send_mode": "test"}})
    page.click(".cz-wa-search input")
    kb(page, kb_heights[-1])
    p = page.evaluate(PROBE)
    rows = page.evaluate("[...document.querySelectorAll('.cz-wa-row')].filter((r) => r.getBoundingClientRect().bottom <= window.visualViewport.height).length")
    check(f"{tag}: list search visible with rows", p["root"]["bottom"] == kb_heights[-1] and p["activeRect"]["bottom"] <= kb_heights[-1] and rows >= 2, (p["root"], p["activeRect"], rows))
    page.screenshot(path=os.path.join(HERE, shot.replace(".png", "_list.png")))
    check(f"{tag}: list no JS errors", not p["errors"], p["errors"])
    page.context.close()

    # browser without visualViewport: the old box
    page = open_page(browser, w, h, {"scene": "chat"}, no_vv=True)
    p = page.evaluate(PROBE)
    check(f"{tag}: no visualViewport -> old box", "cz-wa-vv" not in p["cls"] and p["root"]["top"] == nav and p["root"]["bottom"] == h and not p["errors"], (p["cls"], p["root"], p["errors"]))
    page.context.close()

with sync_playwright() as pw:
    browser = pw.chromium.launch(channel="chrome", headless=True)
    run(browser, "desktop 1280x800", 1280, 800, [450, 360], "kb_desktop.png")
    run(browser, "ipad 1180x820", 1180, 820, [450, 360], "kb_ipad.png")
    run(browser, "phone 414x800", 414, 800, [450, 360], "kb_phone.png")
    browser.close()
bad = [r for r in results if not r[1]]
print("\n%d checks, %d failed" % (len(results), len(bad)))
sys.exit(1 if bad else 0)
