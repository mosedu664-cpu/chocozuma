#!/usr/bin/env python3
"""Device matrix for cz_pos_navbar + cz_pos_whatsapp: the REAL components on one page, every device viewport.

The page holds
  * the real POS Navbar with every template extension and patch (tools/nav_build.py: Odoo's own
    template_inheritance.js + patch.js, core point_of_sale / pos_restaurant / pos_hr sources, cz_cash_control,
    pos_direct_print, cz_pos_whatsapp navbar button, cz_pos_navbar);
  * the real Kakao Hattı panel (build_preview.py: wa_panel.js / .xml / .scss, wa_util.js, wa_order.js) mounted
    next to it, positioned by its own code under the real bar;
  * a controllable window.visualViewport (on-screen keyboard: visible height, pan);
  * the assertions themselves (window.devNav / window.devChat return a list of failures), so the very same
    checks run in every engine. The drivers only resize, evaluate and take pictures.

Engines:  chrome    google-chrome headless (current Chromium), raw DevTools protocol
          chrome100 Electron 18 = Chromium 100 (the oldest WebView an Android 13 terminal can have)
          webkit    WebKitGTK MiniBrowser through WebKitWebDriver (same engine family as iPad Safari)

    CZ_REPO=<checkout with cz_pos_navbar> CZ_WA_MODULE=<.../cz_pos_whatsapp> ODOO18=<odoo 18.0>/addons \
    python3 dev_matrix.py [--engine chrome|chrome100|webkit] [--only nav|chat] [--no-shots]

Output: dev_<device>_nav.png / dev_<device>_chat.png contact sheets (chrome), dev_matrix_<engine>.json, exit 1 on a failure.
"""
import argparse
import base64
import io
import json
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.environ.get("CZ_NAV_OUT", "/home/claude/wa-desk")
os.environ.setdefault("CZ_NAV_OUT", HERE)
# build_preview.py lives in cz_pos_whatsapp/tools, nav_build.py in cz_pos_navbar/tools (each branch has a copy of this file)
_ME = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE,
           os.path.join(os.environ.get("CZ_WA_MODULE", os.path.join(os.environ.get("CZ_REPO", "/home/claude/chocozuma"), "cz_pos_whatsapp")), "tools"),
           os.path.join(os.environ.get("CZ_REPO", "/home/claude/chocozuma"), "cz_pos_navbar", "tools"),
           _ME):
    sys.path.insert(0, _p)
import sass  # noqa: E402

import build_preview  # noqa: E402  (Kakao Hattı panel runtime; reads CZ_WA_MODULE)
import nav_build  # noqa: E402  (navbar harness pieces; reads CZ_REPO / ODOO18)

# (tag, css width, css height, what it stands for)
DEVICES = [
    ("2560x1440", 2560, 1440, "future wide screen"),
    ("1920x1080", 1920, 1080, "iMin Swan 1 Pro main screen at DPR 1"),
    ("1707x960", 1707, 960, "1920 at 112.5 % scaling"),
    ("1440x900", 1440, 900, "laptop / back office"),
    ("1366x1024", 1366, 1024, "iPad Air 13 landscape, home-screen app"),
    ("1366x950", 1366, 950, "iPad Air 13 landscape, Safari chrome"),
    ("1024x1366", 1024, 1366, "iPad Air 13 portrait"),
    ("1280x800", 1280, 800, "Windows tablet / waiter tablet landscape / iMin 2nd screen"),
    ("1280x720", 1280, 720, "iMin Swan main screen at DPR 1.5"),
    ("1180x820", 1180, 820, "iPad 10.9 landscape"),
    ("1133x744", 1133, 744, "iPad mini 8.3 landscape"),
    ("1024x768", 1024, 768, "waiter tablet landscape / old iPad"),
    ("962x601", 962, 601, "small Android tablet landscape (DPR 1.33)"),
    ("800x1280", 800, 1280, "waiter tablet portrait"),
    ("768x1024", 768, 1024, "first width that is NOT ui.isSmall"),
    ("600x960", 600, 960, "narrow tablet portrait (ui.isSmall)"),
    ("414x896", 414, 896, "phone"),
    ("360x740", 360, 740, "small phone"),
    # 200 % browser zoom / large display scaling = half the CSS viewport
    ("683x512", 683, 512, "iPad Air 13 landscape at 200 % zoom"),
    ("640x400", 640, 400, "1280x800 at 200 % zoom"),
]
BREAKPOINT_WIDTHS = [766, 767, 768, 769, 1023, 1024, 1025]

# ----------------------------------------------------------------------------------------------- the page
VV_JS = r"""
// A controllable visualViewport: the "keyboard" is whatever the fake viewport says is not visible.
(() => {
  const real = window.visualViewport;
  const vv = new EventTarget();
  const st = { h: null, top: 0 };
  Object.defineProperty(vv, "height", { get: () => (st.h === null ? window.innerHeight : st.h) });
  Object.defineProperty(vv, "width", { get: () => window.innerWidth });
  Object.defineProperty(vv, "offsetTop", { get: () => st.top });
  vv.offsetLeft = 0; vv.scale = 1; vv.pageTop = 0; vv.pageLeft = 0;
  try { Object.defineProperty(window, "visualViewport", { value: vv, configurable: true }); window.__fakeVV = window.visualViewport === vv; }
  catch (e) { window.__fakeVV = false; }
  window.__realVV = Boolean(real);
  window.addEventListener("resize", () => vv.dispatchEvent(new Event("resize")));
  window.__kb = (h, top) => {
    st.h = h === null || h === undefined ? null : h; st.top = top || 0;
    let k = document.getElementById("fake-kb");
    if (!k) {
      k = document.createElement("div"); k.id = "fake-kb"; document.body.appendChild(k);
      k.style.cssText = "position:fixed;left:0;right:0;bottom:0;z-index:99999;background:repeating-linear-gradient(90deg,#c9ccd3 0,#c9ccd3 58px,#b9bcc4 58px,#b9bcc4 62px);border-top:2px solid #8e929c;font:600 15px Arial;color:#555;display:none;align-items:center;justify-content:center;pointer-events:none";
      k.textContent = "ekran klavyesi";
    }
    const kh = st.h === null ? 0 : window.innerHeight - (st.top + st.h);
    k.style.height = Math.max(0, kh) + "px"; k.style.display = kh > 0 ? "flex" : "none";
    vv.dispatchEvent(new Event("resize")); vv.dispatchEvent(new Event("scroll"));
  };
  // a burst like iOS: the pan slides in over `ms`, one scroll event per frame; counts what the panel writes
  window.__kbBurst = async (h, top, ms) => {
    const root = document.querySelector(".cz-wa-panel");
    const log = { writes: 0, scrollTo: 0, boxes: [] };
    const obs = new MutationObserver((list) => { for (const m of list) { if (m.attributeName === "style") { log.writes += 1; const r = root.getBoundingClientRect(); log.boxes.push(Math.round(r.top) + ":" + Math.round(r.height)); } } });
    obs.observe(root, { attributes: true, attributeFilter: ["style"] });
    const realScrollTo = window.scrollTo; window.scrollTo = function () { log.scrollTo += 1; return realScrollTo.apply(window, arguments); };
    const t0 = performance.now(); st.h = h;
    await new Promise((done) => { const step = () => { const p = Math.min(1, (performance.now() - t0) / ms);
      st.top = Math.round(top * p * 10) / 10 + (p < 1 ? 0.3 : 0); vv.dispatchEvent(new Event("scroll")); if (p === 1) { vv.dispatchEvent(new Event("resize")); done(); } else { requestAnimationFrame(step); } };
      step(); });
    await new Promise((r) => setTimeout(r, 700));
    obs.disconnect(); window.scrollTo = realScrollTo;
    log.distinct = [...new Set(log.boxes)].length;
    return log;
  };
})();
"""

DEV_JS = r"""
// ------------------------------------------------------------------------------------------------ helpers
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const vis = (el) => { if (!el) return false; const r = el.getBoundingClientRect(); const cs = getComputedStyle(el); return r.width > 0 && r.height > 0 && cs.visibility !== "hidden" && cs.display !== "none"; };
const label = (el) => { const c = String(el.className && el.className.baseVal !== undefined ? el.className.baseVal : el.className || "").split(/\s+/).filter(Boolean).slice(0, 3).join("."); return (c || el.tagName.toLowerCase()) + ":" + (el.textContent || "").trim().replace(/\s+/g, " ").slice(0, 16); };
const R = (el) => { const r = el.getBoundingClientRect(); return { l: r.left, r: r.right, t: r.top, b: r.bottom, w: r.width, h: r.height }; };
const visibleBottom = () => (window.visualViewport ? window.visualViewport.offsetTop + window.visualViewport.height : window.innerHeight);
function tap(el) {
  for (const type of ["pointerdown", "mousedown", "touchstart", "pointerup", "mouseup", "touchend", "click"]) {
    let ev;
    if (type.startsWith("touch")) { try { ev = new Event(type, { bubbles: true, cancelable: true }); } catch (e) { continue; } }
    else { ev = new MouseEvent(type, { bubbles: true, cancelable: true, view: window }); }
    el.dispatchEvent(ev);
  }
}
/** Text that is cut off without an ellipsis (only for single-line boxes). */
function clippedText(root) {
  const bad = [];
  for (const el of root.querySelectorAll("*")) {
    if (!vis(el) || el.children.length || !(el.textContent || "").trim()) continue;
    const cs = getComputedStyle(el);
    if (cs.overflowX === "visible") {
      // the text may be clipped by an ancestor instead
      let p = el.parentElement, cut = false; const r = el.getBoundingClientRect();
      for (; p && root.contains(p); p = p.parentElement) {
        const pc = getComputedStyle(p); if (pc.overflowX === "visible") continue;
        const pr = p.getBoundingClientRect();
        if (r.right > pr.right + 1 || r.left < pr.left - 1) { cut = pc.textOverflow !== "ellipsis" && pc.overflowX !== "auto" && pc.overflowX !== "scroll"; }
        break;
      }
      if (cut) bad.push(label(el));
      continue;
    }
    if (el.scrollWidth > el.clientWidth + 1 && cs.textOverflow !== "ellipsis" && cs.overflowX !== "auto" && cs.overflowX !== "scroll" && el.tagName !== "INPUT" && el.tagName !== "TEXTAREA") bad.push(label(el));
  }
  return bad;
}
function scrollbars(root) {
  const bad = [];
  for (const el of [root, ...root.querySelectorAll("*")]) {
    if (!vis(el)) continue; const cs = getComputedStyle(el);
    if ((cs.overflowX === "auto" || cs.overflowX === "scroll") && el.scrollWidth > el.clientWidth + 1) bad.push("x " + label(el));
    if ((cs.overflowY === "auto" || cs.overflowY === "scroll") && el.scrollHeight > el.clientHeight + 1 && !el.classList.contains("cz-nv-pop")) bad.push("y " + label(el));
  }
  return bad;
}
function pageOverflow(fails) {
  const de = document.documentElement;
  if (de.scrollWidth > window.innerWidth + 0.5) fails.push("page scrolls sideways: " + de.scrollWidth + " > " + window.innerWidth);
  if (window.scrollX || window.scrollY) fails.push("page is scrolled " + window.scrollX + "," + window.scrollY);
}

// ------------------------------------------------------------------------------------------------ navbar
const NAV_NAMES = [
  { name: "Zeynep Arslan", total: 870, min: 24, takeaway: true },
  { name: "Abdurrahmanoğulları Şükrü Çağlayangil Öztürkmenoğlu", total: 12345.5, min: 12, takeaway: true },
  { name: "محمد عبد الرحمن الخطيب الدمشقي", total: 1215.5, min: 6, takeaway: true },
  { name: "", total: 123456.78, min: 3, takeaway: false },
  { name: "Ahmet Kılıç", total: 320, min: 2, takeaway: false },
  { name: "", floating: "Kurye Yemeksepeti 4471", total: 690, min: 1, takeaway: true },
  { name: "Elif Şahin", total: 185, min: 0.2, takeaway: false },
  { name: "Burak Öztürk", total: 99, min: 131, takeaway: false },
  { name: "İpek Ünlü", total: 45, min: 9, takeaway: false },
  { name: "Çağrı Işık", total: 2500, min: 15, takeaway: true },
  { name: "سارة", total: 75, min: 4, takeaway: false },
  { name: "Gülşah Yıldırımoğlu", total: 999999.99, min: 40, takeaway: true },
];
const NAV_SCENES = {
  n0: { n: 0, kakao: true, kakaoBadge: 0, screen: "product", current: "table" },
  n1: { n: 1, pick: [1], kakao: true, kakaoBadge: 9, screen: "product", current: 0 },
  n3: { n: 3, pick: [0, 2, 3], kakao: true, kakaoBadge: 9, kakaoLevel: "amber", screen: "floor", current: "table" },
  n4: { n: 4, kakao: true, kakaoBadge: 120, kakaoLevel: "red", screen: "product", current: 1, pending: 3, photo: true },
  n7: { n: 7, kakao: true, kakaoBadge: 99, screen: "product", current: 6, offline: true, cashier: "ilker ışık Abdurrahmanoğulları Çağlayangil" },
  n12: { n: 12, kakao: false, kakaoInstalled: false, screen: "product", current: 11, safe: false, check: false, pending: 12 },
  kasa2: { n: 4, kakao: true, kakaoBadge: 2, screen: "floor", current: "table", safe: false },
  waiter: { n: 3, kakao: false, kakaoInstalled: false, screen: "product", current: 0, cash: false, direct: false, cashier: "Garson Mehmet" },
  waiter_floor: { n: 0, kakao: false, kakaoInstalled: false, screen: "floor", current: "table", cash: false, direct: false, cashier: "Garson Mehmet" },
  dd_more: { n: 12, kakao: true, kakaoBadge: 9, screen: "product", current: 0, open: "more" },
  dd_kasa: { n: 7, kakao: true, kakaoBadge: 9, screen: "product", current: 0, open: "kasa", pending: 3 },
  dd_kasa_floor: { n: 12, kakao: false, kakaoInstalled: false, screen: "floor", current: "table", open: "kasa" },
};
function navOpts(scene, extra) {
  const s = Object.assign({}, NAV_SCENES[scene], extra || {});
  const idx = s.pick || [...Array(s.n).keys()];
  const o = Object.assign({}, s, { sample: idx.map((i) => NAV_NAMES[i]), small: s.small === undefined ? "auto" : s.small });
  delete o.n; delete o.pick; delete o.open;
  return o;
}
async function devNav(scene, extra) {
  const fails = []; const s = Object.assign({}, NAV_SCENES[scene], extra || {});
  window.__kb(null);
  if (window.__panel) { try { window.__panel.app.destroy(); } catch (e) {} window.__panel = null; }
  window.__errors.length = 0; window.__consoleErrors.length = 0;
  if (window.unmountBar) unmountBar();
  await mountBar(navOpts(scene, extra));
  await sleep(90);
  const bar = document.querySelector(".pos-topheader"); const W = window.innerWidth, H = window.innerHeight;
  const small = coreIsSmall(); const on = bar.classList.contains("cz-nav");
  const info = { W, H, small, on, barH: Math.round(bar.getBoundingClientRect().height) };
  if (s.open && on) {
    const btn = bar.querySelector(s.open === "more" ? ".cz-nv-more" : ".cz-nv-kasa");
    if (btn) { tap(btn); await sleep(90); } else if (s.open === "more") { info.noMore = true; } else { fails.push("no Kasa button to open"); }
  }
  if (window.__errors.length || window.__consoleErrors.length) fails.push("errors: " + window.__errors.concat(window.__consoleErrors).join(" | ").slice(0, 300));
  pageOverflow(fails);
  if (small) {
    if (on) fails.push("ui.isSmall but the new bar is on");
    if (bar.querySelector(".cz-nv-mid, .cz-nv-tools, .cz-nv-av")) fails.push("ui.isSmall but new-bar DOM present");
    info.html = bar.outerHTML;
    return { fails, info };
  }
  if (s.flag === false) { if (on) fails.push("flag off but .cz-nav set"); info.html = bar.outerHTML; return { fails, info }; }
  if (!on) { fails.push("new bar expected (not small, flag on) but it is off"); return { fails, info }; }
  const br = bar.getBoundingClientRect();
  if (info.barH !== 61) fails.push("bar height " + info.barH + " != 61");
  // leaves of the bar: every visible control
  const leaves = [];
  for (const el of bar.querySelectorAll(".navbar-menu button, .cz-nv-mid > *, .status-buttons > *")) {
    if (!vis(el)) continue;
    if (el.classList.contains("cz-nv-tools")) { for (const c of el.children) if (vis(c)) leaves.push(c); continue; }
    leaves.push(el);
  }
  const rs = leaves.map((el) => Object.assign(R(el), { n: label(el), el })).sort((a, b) => a.l - b.l);
  for (const r of rs) {
    if (r.l < -0.5 || r.r > W + 0.5) fails.push("outside viewport: " + r.n + " [" + Math.round(r.l) + "," + Math.round(r.r) + "]");
    if (r.t < br.top - 0.5 || r.b > br.bottom + 0.5) fails.push("outside bar: " + r.n);
  }
  for (let i = 0; i + 1 < rs.length; i++) if (rs[i].r > rs[i + 1].l + 0.5) fails.push("overlap: " + rs[i].n + " | " + rs[i + 1].n + " by " + Math.round(rs[i].r - rs[i + 1].l));
  // touch targets: every control of the bar that can be tapped
  for (const r of rs) {
    const el = r.el; const tappable = el.matches("button, a, input, [role=button]") || el.querySelector("button, input");
    if (!tappable || el.classList.contains("cz-nv-lbl") || el.classList.contains("cz-nv-empty")) continue;
    if (r.h < 43.5 || r.w < 43.5) fails.push("small target: " + r.n + " " + Math.round(r.w) + "x" + Math.round(r.h));
  }
  const clip = clippedText(bar); if (clip.length) fails.push("text clipped without ellipsis: " + clip.join(", "));
  const sb = scrollbars(bar); if (sb.length) fails.push("scrollbar in the bar: " + sb.join(", "));
  // chips: text and minutes do not collide
  for (const c of bar.querySelectorAll(".cz-nv-chip")) {
    const t = R(c.querySelector(".cz-nv-txt")), m = R(c.querySelector(".cz-nv-min")), cr = R(c);
    if (t.r > m.l + 0.5 || m.r > cr.r - 3) fails.push("chip text collides: " + label(c));
    if (cr.w < 149.5) fails.push("chip narrower than 150: " + Math.round(cr.w));
  }
  // order of the middle zone: HIZLI · + Hızlı · (empty text | chips) · +N
  const mid = [...bar.querySelectorAll(".cz-nv-mid > *")].filter(vis).map((el) => el.classList.contains("cz-nv-lbl") ? "L" : el.classList.contains("cz-nv-plus") ? "P" : el.classList.contains("cz-nv-chip") ? "C" : el.classList.contains("cz-nv-ddwrap") ? "M" : el.classList.contains("cz-nv-empty") ? "E" : "?").join("");
  if (!/^L?P(E|C*M?)$/.test(mid)) fails.push("middle zone order " + mid);
  const plus = bar.querySelector(".cz-nv-plus");
  Object.assign(info, { mid, chips: bar.querySelectorAll(".cz-nv-chip").length, more: (bar.querySelector(".cz-nv-more") || {}).textContent || "",
    plusLeft: Math.round(plus.getBoundingClientRect().left * 10) / 10, plusSq: plus.classList.contains("cz-nv-plus-sq"), midW: Math.round(bar.querySelector(".cz-nv-mid").getBoundingClientRect().width),
    right: rs.filter((r) => r.l >= bar.querySelector(".pos-rightheader").getBoundingClientRect().left - 1).map((r) => r.n.split(":")[0]) });
  const total = (extra && extra.sample ? extra.sample.length : (s.pick ? s.pick.length : s.n));
  const restN = parseInt((info.more.match(/\d+/) || ["0"])[0], 10);
  if (info.chips + restN !== total) fails.push("chips " + info.chips + " + rest " + restN + " != " + total + " orders");
  if (s.cash === false && bar.querySelector(".cz-nv-kasa, .cz-nv-kasa-one")) fails.push("Kasa shown without cash control");
  if (s.kakao === false && bar.querySelector(".cz-wa-navbtn")) fails.push("Kakao button shown without Kakao Hattı");
  // dropdown: inside the viewport, on top (not covered), rows tall enough
  for (const pop of bar.querySelectorAll(".cz-nv-pop")) {
    const p = R(pop);
    if (p.l < -0.5 || p.r > W + 0.5 || p.t < br.bottom - 1 || p.b > H + 0.5) fails.push("dropdown outside viewport [" + [p.l, p.t, p.r, p.b].map(Math.round) + "] of " + W + "x" + H);
    const rows = [...pop.querySelectorAll(".cz-nv-row")];
    if (!rows.length) fails.push("dropdown without rows");
    for (const row of rows) {
      const r = R(row); if (r.h < 43.5) fails.push("dropdown row " + Math.round(r.h) + " px");
      if (r.b <= p.b && r.t >= p.t) { const hit = document.elementFromPoint(Math.min(W - 1, r.l + r.w / 2), r.t + r.h / 2); if (!hit || !row.contains(hit)) fails.push("dropdown row covered by " + (hit ? label(hit) : "nothing")); }
    }
    const c2 = clippedText(pop); if (c2.length) fails.push("dropdown text clipped: " + c2.join(", "));
    info.pop = [p.l, p.t, p.r, p.b].map(Math.round);
  }
  if (s.open && !info.noMore && !bar.querySelector(".cz-nv-pop")) fails.push("dropdown did not open");
  return { fails, info };
}
window.devNav = devNav;

// ------------------------------------------------------------------------------------------------ chat panel
const LONG = "Merhaba, dün akşam verdiğimiz siparişte iki tane çikolatalı kruvasan eksik çıkmıştı; bugün yeniden sipariş vermek istiyoruz ama önce onun telafisini konuşabilir miyiz? Ayrıca adresimiz değişti: Kayaşehir 14. Bölge, B4 blok, daire 12 yerine artık Metrokent tarafındayız. https://maps.example.com/konum/cok-uzun-bir-baglanti-adresi-kelime-bolunmeden-devam-ediyor-1234567890-abcdefghijklmnopqrstuvwxyz";
const ARABIC = "مرحبا، أريد طلب قطعتين من الكرواسون بالشوكولاتة مع لاتيه بدون سكر، والتوصيل إلى كاياشهير المنطقة ١٤ من فضلكم";
const MIXED = "السلام عليكم\n2 latte lütfen\nشكرا جزيلا";
const LINES30 = Array.from({ length: 30 }, (_, i) => (i + 1) + ". satır: sipariş kalemi").join("\n");
function extraMessages() {
  const M = window.__waM;
  return [
    M(40, 1.9, "in", LONG), M(41, 1.8, "in", ARABIC), M(42, 1.7, "out", "أهلا وسهلا، طلبكم قيد التحضير ✦", { wa_state: "read" }),
    M(43, 1.6, "in", "🙏"), M(44, 1.5, "in", "😍😍😍🍫"), M(45, 1.4, "in", MIXED), M(46, 1.3, "out", LINES30, { wa_state: "delivered" }),
    M(47, 1.2, "in", "ok"), M(48, 1.1, "out", "Tamam", { kind: "phone", label: "Telefondan", wa_state: "sent" }),
  ];
}
async function mountChat(scene, opts) {
  if (window.__panel) { try { window.__panel.app.destroy(); } catch (e) {} window.__panel = null; }
  document.getElementById("wa-app").innerHTML = "";
  opts = Object.assign({ info: { send_mode: "test" } }, opts || {});
  const base = scene === "lightbox" || scene === "rich" ? "chat" : scene;
  const h = await window.mountPanel(document.getElementById("wa-app"), base, opts);
  if (scene === "rich" || opts.rich) { h.pos.extra = extraMessages(); await h.comp.loadMessages(); await sleep(60); h.comp.scrollToBottom(); }
  if (scene === "lightbox") { h.comp.openImage({ url: window.__PHOTO, label: "Fotoğraf" }); }
  await sleep(140);
  window.__panel = h;
  return h;
}
function chatChecks(scene, expect) {
  const fails = []; const W = window.innerWidth, H = window.innerHeight;
  const root = document.querySelector(".cz-wa-panel");
  if (!root) return { fails: ["no panel"], info: {} };
  const q = (s) => root.querySelector(s);
  const rr = R(root); const vb = visibleBottom(); const vt = window.visualViewport ? window.visualViewport.offsetTop : 0;
  const bar = document.querySelector(".pos-topheader");
  const barB = bar && vis(bar) ? Math.round(bar.getBoundingClientRect().bottom) : 0;
  const info = { W, H, root: [rr.l, rr.t, rr.r, rr.b].map(Math.round), cls: root.className.replace(/cz-wa-panel\s*/, ""), barB, vb: Math.round(vb) };
  if (window.__errors.length) fails.push("errors: " + window.__errors.join(" | ").slice(0, 300));
  pageOverflow(fails);
  const drawer = W >= 1024;
  if (drawer) { if (Math.abs(rr.w - 413) > 1.5 && Math.abs(rr.w - 412) > 1.5) fails.push("drawer width " + rr.w); if (Math.abs(rr.r - W) > 0.5) fails.push("drawer not at the right edge"); }
  else if (Math.abs(rr.w - W) > 0.5 || Math.abs(rr.l) > 0.5) fails.push("full-screen panel is " + Math.round(rr.l) + ".." + Math.round(rr.r) + " of " + W);
  if (rr.b > vb + 0.5) fails.push("panel bottom " + Math.round(rr.b) + " under the visible area " + Math.round(vb));
  if (rr.t < vt - 0.5) fails.push("panel top " + Math.round(rr.t) + " above the visible area " + Math.round(vt));
  if (expect && expect.top !== undefined && Math.abs(rr.t - expect.top) > 1) fails.push("panel top " + Math.round(rr.t) + " expected " + expect.top);
  if (expect && expect.bottom !== undefined && Math.abs(rr.b - expect.bottom) > 1) fails.push("panel bottom " + Math.round(rr.b) + " expected " + expect.bottom);
  if (!(expect && expect.kb) && drawer && Math.abs(rr.t - barB) > 1) fails.push("drawer top " + Math.round(rr.t) + " not under the bar " + barB);
  if (expect && expect.kb !== undefined && root.classList.contains("cz-wa-kb") !== expect.kb) fails.push("kb class " + !expect.kb + " expected " + expect.kb);
  // header on top, composer at the bottom, nothing sticking out sideways
  const head = q(".cz-wa-chathead") || q(".cz-wa-head");
  if (head) { const hr = R(head); if (Math.abs(hr.t - rr.t) > 1.5) fails.push("header not pinned on top: " + Math.round(hr.t) + " vs " + Math.round(rr.t)); }
  const foot = q(".cz-wa-foot");
  if (foot) { const fr = R(foot); if (Math.abs(fr.b - rr.b) > 1.5) fails.push("composer not at the panel bottom"); if (fr.b > vb + 0.5) fails.push("composer under the keyboard"); }
  for (const el of root.querySelectorAll("*")) {
    if (!vis(el) || el.closest("svg") && el.tagName !== "svg") continue;
    const r = el.getBoundingClientRect();
    if (r.left < rr.l - 1 || r.right > rr.r + 1) {
      let clipped = false; // inside something that clips or scrolls: fine if THAT box is inside
      for (let p = el.parentElement; p && p !== root; p = p.parentElement) { const cs = getComputedStyle(p); if (cs.overflowX !== "visible") { clipped = true; break; } }
      if (!clipped && !el.classList.contains("cz-wa-bubble") || (el.classList.contains("cz-wa-bubble") && false)) { fails.push("sticks out sideways: " + label(el) + " [" + Math.round(r.left) + "," + Math.round(r.right) + "]"); break; }
    }
  }
  const msgs = q(".cz-wa-msgs");
  if (msgs) {
    if (msgs.scrollWidth > msgs.clientWidth + 1) fails.push("messages scroll sideways " + msgs.scrollWidth + " > " + msgs.clientWidth);
    const mr = R(msgs);
    if (foot && Math.abs(mr.b - R(foot).t) > 1.5 && !q(".cz-wa-sheet")) fails.push("gap between messages and composer");
    if (mr.h < 60 && !q(".cz-wa-draft")) fails.push("messages area only " + Math.round(mr.h) + " px");
    for (const b of msgs.querySelectorAll(".cz-wa-bubble")) {
      const br = R(b); const out = b.parentElement.classList.contains("cz-wa-out");
      if (br.l < mr.l - 0.5 || br.r > mr.r + 0.5) { fails.push("bubble outside the list: " + label(b)); break; }
      if (br.w > mr.w * 0.9) { fails.push("bubble wider than 90 %: " + label(b)); break; }
      // side: guest left, ours right
      if (!out && br.l - mr.l > 40) { fails.push("guest bubble not on the left: " + label(b)); break; }
      if (out && mr.r - br.r > 40) { fails.push("our bubble not on the right: " + label(b)); break; }
      const text = b.querySelector(".cz-wa-text"); const meta = b.querySelector(".cz-wa-meta");
      if (text && meta) {
        const m = R(meta); const range = document.createRange(); range.selectNodeContents(text);
        for (const tr of range.getClientRects()) {
          if (tr.width < 2 || tr.height < 6) continue;
          if (tr.right > br.r + 1 || tr.left < br.l - 1) { fails.push("text leaves its bubble: " + label(b)); break; }
          if (tr.left < m.r - 1 && tr.right > m.l + 1 && tr.top < m.b - 3 && tr.bottom > m.t + 3) { fails.push("time overlaps the text: " + label(b)); break; }
        }
        const rtl = /[֐-ࣿ]/.test((text.textContent || "").trim().charAt(0));
        const dir = getComputedStyle(text).direction;
        if (rtl && dir !== "rtl") fails.push("Arabic text is not rtl: " + label(b));
        if (!rtl && dir !== "ltr" && !/^[֐-ࣿ]/.test(text.textContent.trim())) fails.push("Latin text is rtl: " + label(b));
        if (rtl) { const rights = [...range.getClientRects()].filter((x) => x.width > 2).map((x) => x.right); if (rights.length && br.r - Math.max(...rights) > 24) fails.push("Arabic text not aligned to the right: " + label(b)); }
        if (m.r > br.r + 0.5 || m.b > br.b + 0.5 || m.l < br.l - 0.5) fails.push("time outside its bubble: " + label(b));
      }
    }
  }
  // sheets, menus, photo viewer: inside the panel and inside what is visible
  for (const sel of [".cz-wa-sheet", ".cz-wa-menu", ".cz-wa-lightbox", ".cz-wa-lightbox img", ".cz-wa-draft-actions", ".cz-wa-toast", ".cz-wa-error"]) {
    for (const el of root.querySelectorAll(sel)) { if (!vis(el)) continue; const r = R(el);
      if (r.t < rr.t - 1 || r.b > rr.b + 1 || r.l < rr.l - 1 || r.r > rr.r + 1) fails.push(sel + " outside the panel [" + [r.l, r.t, r.r, r.b].map(Math.round) + "]");
      if (r.b > vb + 0.5) fails.push(sel + " under the keyboard"); }
  }
  // a sheet needs room to be usable; with less than 240 px visible (200 % zoom + keyboard) it only has to stay inside
  const sheet = q(".cz-wa-sheet"); const room = vb - Math.max(vt, rr.t);
  if (sheet && R(sheet).h < (room >= 240 ? 140 : 60)) fails.push("sheet only " + Math.round(R(sheet).h) + " px tall in " + Math.round(room) + " px");
  if (sheet && room < 240) info.tightSheet = Math.round(R(sheet).h) + " of " + Math.round(room);
  // touch targets
  for (const el of root.querySelectorAll("button, a[href], textarea, input")) {
    if (!vis(el) || el.disabled) continue; const r = el.getBoundingClientRect();
    if (r.bottom < rr.t || r.top > rr.b) continue;
    let p = el.parentElement, hidden = false;
    for (; p && p !== root; p = p.parentElement) { const cs = getComputedStyle(p); if (cs.overflowY !== "visible") { const pr = p.getBoundingClientRect(); if (r.bottom < pr.top + 1 || r.top > pr.bottom - 1) hidden = true; } }
    if (hidden) continue;
    const small = r.height < 43.5 || r.width < 43.5;
    if (small && !el.matches(window.__SMALL_OK)) fails.push("small target: " + label(el) + " " + Math.round(r.width) + "x" + Math.round(r.height));
  }
  const inputs = [...root.querySelectorAll("textarea, input[type=text], input:not([type])")].filter(vis);
  for (const el of inputs) if (parseFloat(getComputedStyle(el).fontSize) < 16) fails.push("field font < 16 px (iOS zooms): " + label(el));
  const clip = clippedText(root).filter((x) => !/^cz-wa-(text|sp)/.test(x)); if (clip.length) fails.push("text clipped without ellipsis: " + clip.slice(0, 4).join(", "));
  const a = document.activeElement; if (a && root.contains(a) && a !== root && /INPUT|TEXTAREA/.test(a.tagName)) { const ar = R(a); if (ar.b > vb + 0.5 || ar.t < rr.t - 0.5) fails.push("focused field not visible: " + label(a)); info.focus = label(a); }
  if (msgs && expect && expect.atBottom) { const gap = msgs.scrollHeight - msgs.scrollTop - msgs.clientHeight; if (gap > 1.5) fails.push("newest message not in view (gap " + Math.round(gap) + ")"); }
  return { fails, info };
}
async function devChat(scene, opts) {
  window.__errors.length = 0; window.__kb(null);
  await mountChat(scene, opts);
  return chatChecks(scene, { atBottom: scene === "chat" || scene === "rich" });
}
/** Keyboard: focus the field of the scene, shrink the visible viewport to `frac` of the height, optional pan. */
async function devChatKb(scene, frac, pan) {
  window.__errors.length = 0; window.__kb(null);
  const h = await mountChat(scene === "chat" ? "rich" : scene);
  const root = document.querySelector(".cz-wa-panel");
  const field = scene === "chat" ? root.querySelector("textarea.cz-wa-input") : scene === "quick" ? root.querySelector(".cz-wa-search-sheet input")
    : scene === "cart" ? root.querySelector(".cz-wa-draft-form label:last-child input") : root.querySelector(".cz-wa-search input");
  if (!field) return { fails: ["no field for " + scene], info: {} };
  field.focus(); await sleep(60);
  const H = window.innerHeight; const vh = Math.round(H * frac);
  window.__kb(vh, pan || 0);
  await sleep(620);
  const bar = document.querySelector(".pos-topheader"); const barB = bar && vis(bar) && window.innerWidth >= 1024 ? Math.round(bar.getBoundingClientRect().bottom) : 0;
  const p = pan || 0; let top = Math.max(barB, p); const kb = vh < H * 0.75;
  if (kb && p + vh - top < 380) top = p;
  const out = chatChecks(scene, { top, bottom: p + vh, kb, atBottom: scene === "chat" });
  if (document.activeElement !== field) out.fails.push("focus lost");
  out.info.kbBox = [top, p + vh];
  return out;
}
async function devChatKbClose() {
  const root = document.querySelector(".cz-wa-panel");
  if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
  window.__kb(null); await sleep(420);
  const out = chatChecks("chat", { kb: false, atBottom: true });
  if (root.classList.contains("cz-wa-kb")) out.fails.push("kb class left behind");
  return out;
}
/** The shake: an iOS-like burst of viewport events; the panel box must change at most twice, scrollTo at most twice. */
async function devShake(pan) {
  window.__errors.length = 0; window.__kb(null);
  await mountChat("rich");
  const root = document.querySelector(".cz-wa-panel"); const field = root.querySelector("textarea.cz-wa-input");
  field.focus(); await sleep(260);
  const H = window.innerHeight;
  const log = await window.__kbBurst(Math.round(H * 0.55), pan, 320);
  const fails = [];
  if (log.distinct > 2) fails.push("panel box changed " + log.distinct + " times during one keyboard animation: " + log.boxes.join(" "));
  if (log.scrollTo > 2) fails.push("window.scrollTo called " + log.scrollTo + " times");
  const res = chatChecks("chat", { kb: true, atBottom: true });
  window.__kb(null);
  return { fails: fails.concat(res.fails), info: log };
}
/** Bar + drawer together: the drawer starts under the bar; a tap on Kasa closes the drawer; a tap on ✦ closes the dropdown. */
async function devTogether() {
  const res = await devNav("dd_kasa", { open: undefined });
  const fails = res.fails.slice(); const bar = document.querySelector(".pos-topheader");
  if (!bar.classList.contains("cz-nav")) return { fails, info: { skipped: "bar off" } };
  await mountChat("chat");
  const c = chatChecks("chat", { atBottom: true }); fails.push(...c.fails);
  const root = document.querySelector(".cz-wa-panel"); const rr = R(root); const br = R(bar);
  if (window.innerWidth >= 1024 && rr.t < br.b - 1) fails.push("drawer covers the bar");
  const kasa = bar.querySelector(".cz-nv-kasa");
  if (kasa) {
    tap(kasa); await sleep(260);
    if (!bar.querySelector(".cz-nv-pop-kasa")) fails.push("Kasa did not open with the drawer open");
    if (window.innerWidth >= 1024 && !window.__panel.pos.closed) fails.push("a tap on Kasa left the drawer open over its dropdown");
    const star = bar.querySelector(".cz-wa-navbtn");
    if (star) { tap(star); await sleep(90); if (bar.querySelector(".cz-nv-pop")) fails.push("a tap on Kakao Hattı left the Kasa dropdown open"); }
  }
  return { fails, info: Object.assign({}, c.info) };
}
window.devChat = devChat; window.devChatKb = devChatKb; window.devChatKbClose = devChatKbClose; window.devShake = devShake; window.devTogether = devTogether;
window.devRecheck = (scene, expect) => chatChecks(scene, expect || {});
window.devFeatures = () => ({ ua: navigator.userAgent, realVV: window.__realVV, fakeVV: window.__fakeVV, has: CSS.supports("selector(:has(a))"), inset: CSS.supports("inset", "0"),
  dvh: CSS.supports("height", "1dvh"), gap: CSS.supports("gap", "1px"), env: CSS.supports("padding-bottom", "env(safe-area-inset-bottom, 0px)"), plaintext: CSS.supports("unicode-bidi", "plaintext"),
  start: CSS.supports("text-align", "start"), at: typeof [].at, structuredClone: typeof structuredClone, ro: typeof ResizeObserver, touch: "ontouchstart" in window });
"""
# controls that are deliberately smaller than 44 px (inline affordances inside a 44 px+ row, or mouse-only extras)
SMALL_OK = ".cz-wa-chev, .cz-wa-senderr, .cz-wa-search-x, .cz-wa-search input, .cz-wa-search-sheet input, .cz-wa-modepill, .cz-wa-line-note, .cz-wa-file"


def build_page(with_nav=True):
    parts = nav_build.build(with_nav, as_parts=True)
    panel_css = sass.compile(string=build_preview.PANEL_CSS)  # compiled alone, like the lazy bundle
    # the panel runtime keeps its own names private (both harnesses declare makePos, usePos, M ...)
    runtime = "(function () {\n%s\nwindow.mountPanel = mountPanel; window.__waM = M; window.__PHOTO = %s;\n})();" % (
        build_preview.runtime(), json.dumps(build_preview.PHOTO))
    html = ['<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">',
            "<title>cz device matrix</title>", "<style>%s</style>" % parts["css"], '<style id="nav-css">%s</style>' % parts["nav_css"],
            "<style>%s</style>" % panel_css,
            "<style>*,*::before,*::after{animation:none !important;transition:none !important;caret-color:transparent !important}</style>",
            '</head><body><div id="app"></div><div id="wa-app"></div>',
            "<script>%s</script>" % VV_JS]
    html += [build_preview.script(s) for s in parts["scripts"]]
    html += [build_preview.script(runtime), build_preview.script("window.__SMALL_OK = %s;\n%s" % (json.dumps(SMALL_OK), DEV_JS)), "</body></html>"]
    out = os.path.join(HERE, "dev_harness.html" if with_nav else "dev_harness_base.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(html))
    return out


# ----------------------------------------------------------------------------------------------- drivers
class ViewportError(RuntimeError):
    """The engine cannot be given this viewport: the device is skipped and reported, not failed."""


class Cdp:
    """Raw DevTools protocol: the same client drives current Chrome and Chromium 100 (Electron 18)."""

    def __init__(self, engine, port):
        import websocket
        self.engine = engine
        if engine == "chrome":
            self.proc = subprocess.Popen(["google-chrome", "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                                          "--remote-debugging-port=%d" % port, "--remote-allow-origins=*", "--user-data-dir=/tmp/dev-matrix-chrome-%d" % port,
                                          "--allow-file-access-from-files", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            env = dict(os.environ, CDP_PORT=str(port))
            self.proc = subprocess.Popen(["xvfb-run", "-a", "-s", "-screen 0 2700x1600x24", os.environ.get("ELECTRON18", "/tmp/el18/node_modules/electron/dist/electron"),
                                          "--no-sandbox", os.environ.get("ELECTRON18_MAIN", "/tmp/el18/main.js")], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        target = None
        for _ in range(80):
            time.sleep(0.25)
            try:
                tabs = json.load(urllib.request.urlopen("http://127.0.0.1:%d/json" % port, timeout=2))
                pages = [t for t in tabs if t.get("type") == "page"]
                if pages:
                    target = pages[0]["webSocketDebuggerUrl"]
                    break
            except Exception:  # noqa: BLE001
                continue
        if not target:
            raise RuntimeError("no DevTools page for " + engine)
        self.ws = websocket.create_connection(target, timeout=60, suppress_origin=True)
        self.n = 0
        self.call("Page.enable")
        self.call("Runtime.enable")

    def call(self, method, **params):
        self.n += 1
        mid = self.n
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == mid:
                if "error" in msg:
                    raise RuntimeError("%s: %s" % (method, msg["error"]))
                return msg.get("result", {})

    def viewport(self, w, h):
        self.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
        time.sleep(0.12)

    def goto(self, url):
        self.call("Page.navigate", url=url)
        for _ in range(100):
            time.sleep(0.1)
            if self.eval("document.readyState === 'complete' && typeof window.devNav === 'function'"):
                return
        raise RuntimeError("page did not load: " + str(self.eval("window.__errors")))

    def eval(self, js):
        res = self.call("Runtime.evaluate", expression="(async () => JSON.stringify(await (%s)))()" % js, awaitPromise=True, returnByValue=True)
        if res.get("exceptionDetails"):
            raise RuntimeError("JS: " + json.dumps(res["exceptionDetails"])[:600])
        val = res["result"].get("value")
        return None if val is None else json.loads(val)

    def shot(self):
        from PIL import Image
        data = self.call("Page.captureScreenshot", format="png")["data"]
        return Image.open(io.BytesIO(base64.b64decode(data))).convert("RGB")

    def version(self):
        return self.eval("navigator.userAgent")

    def close(self):
        try:
            self.ws.close()
        finally:
            self.proc.terminate()
            if self.engine != "chrome":
                subprocess.call(["pkill", "-f", "el18/node_modules/electron"], stderr=subprocess.DEVNULL)


class WebKit:
    """WebKitGTK MiniBrowser through WebKitWebDriver (run this script under xvfb-run)."""

    def __init__(self):
        from selenium import webdriver
        from selenium.webdriver.webkitgtk.options import Options
        from selenium.webdriver.webkitgtk.service import Service
        o = Options()
        o.binary_location = "/usr/lib/x86_64-linux-gnu/webkit2gtk-4.1/MiniBrowser"
        o.add_argument("--automation")
        self.d = webdriver.WebKitGTK(options=o, service=Service("/usr/bin/WebKitWebDriver"))
        self.d.set_script_timeout(60)
        self.dw = self.dh = None

    def viewport(self, w, h):
        if self.dw is None:
            self.d.set_window_size(1000, 800)
            time.sleep(0.3)
            iw, ih = self.d.execute_script("return [window.innerWidth, window.innerHeight]")
            self.dw, self.dh = 1000 - iw, 800 - ih
        self.d.set_window_size(w + self.dw, h + self.dh)
        for _ in range(20):
            time.sleep(0.1)
            iw, ih = self.d.execute_script("return [window.innerWidth, window.innerHeight]")
            if (iw, ih) == (w, h):
                return
        raise ViewportError("webkit window is %sx%s, wanted %sx%s (MiniBrowser has a minimum window width)" % (iw, ih, w, h))

    def goto(self, url):
        self.d.get(url)
        for _ in range(100):
            time.sleep(0.1)
            if self.d.execute_script("return document.readyState === 'complete' && typeof window.devNav === 'function'"):
                return
        raise RuntimeError("page did not load")

    def eval(self, js):
        val = self.d.execute_async_script("const done = arguments[arguments.length - 1]; (async () => JSON.stringify(await (%s)))().then(done, (e) => done(JSON.stringify({ __error: String(e && e.stack || e) })));" % js)
        out = None if val is None else json.loads(val)
        if isinstance(out, dict) and "__error" in out:
            raise RuntimeError("JS: " + out["__error"][:600])
        return out

    def shot(self):
        from PIL import Image
        return Image.open(io.BytesIO(self.d.get_screenshot_as_png())).convert("RGB")

    def version(self):
        return self.eval("navigator.userAgent")

    def close(self):
        self.d.quit()


# ----------------------------------------------------------------------------------------------- the run
results = []
skipped = []
shots = {}


def record(engine, device, name, res):
    fails = res.get("fails") or []
    results.append({"engine": engine, "device": device, "check": name, "ok": not fails, "fails": fails, "info": {k: v for k, v in (res.get("info") or {}).items() if k != "html"}})
    if fails:
        print("FAIL %s %s %s\n     %s" % (engine, device, name, "\n     ".join(str(f)[:400] for f in fails[:6])), flush=True)


def keep(device, kind, name, img, crop=None):
    if crop:
        img = img.crop(crop)
    shots.setdefault((device, kind), []).append((name, img))


def sheet(path, items, cols, scale):
    from PIL import Image, ImageDraw
    if not items:
        return
    ims = [(n, im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.LANCZOS) if scale != 1 else im) for n, im in items]
    cw = max(im.width for _, im in ims) + 8
    rows = [ims[i:i + cols] for i in range(0, len(ims), cols)]
    heights = [max(im.height for _, im in row) + 24 for row in rows]
    out = Image.new("RGB", (cw * min(cols, len(ims)), sum(heights)), "#2a211e")
    d = ImageDraw.Draw(out)
    y = 0
    for row, hh in zip(rows, heights):
        for i, (n, im) in enumerate(row):
            d.text((i * cw + 6, y + 6), n, fill="#e8c98a")
            out.paste(im, (i * cw + 4, y + 22))
        y += hh
    out.save(path)


def run_nav(drv, base, engine, tag, w, h, take):
    drv.viewport(w, h)
    for scene in ("n0", "n1", "n3", "n4", "n7", "n12", "kasa2", "waiter", "waiter_floor", "dd_more", "dd_kasa", "dd_kasa_floor"):
        res = drv.eval("devNav(%s)" % json.dumps(scene))
        record(engine, tag, "nav " + scene, res)
        if take:
            crop_h = min(h, 61 + (res["info"].get("pop", [0, 0, 0, 0])[3] - 55 if res["info"].get("pop") else 10))
            keep(tag, "nav", scene, drv.shot(), (0, 0, w, max(72, crop_h)))
    # the "+ Hızlı" button does not move when chips come and go (same screen, same right zone)
    lefts = {}
    for n in (0, 1, 2, 3, 5, 12):
        res = drv.eval("devNav('n4', { sample: %s.slice(0, %d), current: 'table', screen: 'product', pending: 0 })" % ("NAV_NAMES", n))
        if res["info"].get("on"):
            lefts[n] = (res["info"]["plusLeft"], res["info"]["plusSq"], res["info"]["mid"][:1])
    if lefts:
        record(engine, tag, "nav + Hızlı fixed", {"fails": [] if len(set(lefts.values())) == 1 else ["+ Hızlı moves with the number of orders: %s" % lefts], "info": {"plus": str(lefts)}})
    # switch off / small screen: the bar is the bar without the module, byte for byte
    base.viewport(w, h)
    for scene, extra in (("n4", {"flag": False}), ("n7", {"flag": False}), ("n4", {})):
        a = drv.eval("devNav(%s, %s)" % (json.dumps(scene), json.dumps(extra)))
        small = a["info"]["small"]
        if extra.get("flag") is False or small:
            b = base.eval("devNav(%s, %s)" % (json.dumps(scene), json.dumps(dict(extra, flag=False, withNav=False))))
            same = a["info"].get("html") == b["info"].get("html") and a["info"].get("html")
            record(engine, tag, "nav %s %s identical to core" % (scene, "flag off" if extra.get("flag") is False else "small"),
                   {"fails": a["fails"] + ([] if same else ["bar DOM differs from the bar without the module"]), "info": {}})
            if take and extra.get("flag") is False and scene == "n4":
                keep(tag, "nav", "flag off", drv.shot(), (0, 0, w, 72))
            if take and small and not extra:
                keep(tag, "nav", "small = core bar", drv.shot(), (0, 0, w, 72))
    res = drv.eval("devTogether()")
    record(engine, tag, "nav + drawer together", res)
    if take:
        keep(tag, "chat", "bar + panel", drv.shot())


def run_chat(drv, engine, tag, w, h, take):
    drv.viewport(w, h)
    drv.eval("devNav('n4')")  # the real bar above the panel
    for scene in ("list", "chat", "rich", "quick", "cart", "closed", "lightbox"):
        res = drv.eval("devChat(%s)" % json.dumps(scene))
        record(engine, tag, "chat " + scene, res)
        if take:
            keep(tag, "chat", scene, drv.shot())
    for frac in (0.45, 0.55, 0.65):
        for pan in (0, 90):
            for scene in ("chat", "quick", "cart", "list"):
                if scene != "chat" and (frac, pan) not in ((0.45, 0), (0.55, 90)):
                    continue
                res = drv.eval("devChatKb(%s, %s, %s)" % (json.dumps(scene), frac, pan))
                record(engine, tag, "kb %s %d%% pan %d" % (scene, frac * 100, pan), res)
                if take and (frac, pan) in ((0.45, 0), (0.55, 90)):
                    keep(tag, "chat", "kb %s %d%%%s" % (scene, frac * 100, " pan" if pan else ""), drv.shot())
                if scene == "chat" and pan == 0:
                    record(engine, tag, "kb close after %d%%" % (frac * 100), drv.eval("devChatKbClose()"))
    for pan in (0, 120):
        record(engine, tag, "shake pan %d" % pan, drv.eval("devShake(%d)" % pan))
    # rotation while a conversation is open
    drv.eval("devChat('rich')")
    try:
        drv.viewport(h, w)
    except ViewportError as e:
        print("%s %s rotation skipped: %s" % (engine, tag, e), flush=True)
        drv.viewport(w, h)
        return
    drv.eval("(window.dispatchEvent(new Event('orientationchange')), new Promise((r) => setTimeout(r, 420)))")
    res = drv.eval("devRecheck('rich', { atBottom: true })")
    record(engine, tag, "rotate to %dx%d" % (h, w), res)
    if take:
        keep(tag, "chat", "rotated", drv.shot())
    drv.viewport(w, h)
    drv.eval("new Promise((r) => setTimeout(r, 320))")
    record(engine, tag, "rotate back", drv.eval("devRecheck('rich', { atBottom: true })"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="chrome")
    ap.add_argument("--only", default="")
    ap.add_argument("--no-shots", action="store_true")
    ap.add_argument("--devices", default="")
    args = ap.parse_args()
    page, base_page = "file://" + build_page(True), "file://" + build_page(False)
    mk = (lambda port: WebKit()) if args.engine == "webkit" else (lambda port: Cdp(args.engine, port))
    drv, base = mk(9341), mk(9342)
    take = not args.no_shots
    try:
        drv.viewport(1280, 800)
        base.viewport(1280, 800)
        drv.goto(page)
        base.goto(base_page)
        feats = drv.eval("devFeatures()")
        print(args.engine, json.dumps(feats), flush=True)
        if not feats["fakeVV"]:
            raise RuntimeError("could not install the fake visualViewport")
        wanted = [d for d in DEVICES if not args.devices or d[0] in args.devices.split(",")]
        for tag, w, h, _what in wanted:
            t0 = time.time()
            try:
                drv.viewport(w, h)
            except ViewportError as e:
                skipped.append(tag)
                print("%s %s SKIPPED: %s" % (args.engine, tag, e), flush=True)
                continue
            if args.only != "chat":
                run_nav(drv, base, args.engine, tag, w, h, take)
            if args.only != "nav":
                run_chat(drv, args.engine, tag, w, h, take)
            for kind in ("nav", "chat"):
                items = shots.pop((tag, kind), [])
                if items:
                    sheet(os.path.join(HERE, "dev_%s_%s%s.png" % (tag, kind, "" if args.engine == "chrome" else "_" + args.engine)), items,
                          1 if kind == "nav" else 5, 1 if kind == "nav" else min(1.0, 380.0 / w))
            print("%s %s done in %.0fs" % (args.engine, tag, time.time() - t0), flush=True)
        if args.only != "chat" and (not args.devices or "bp" in args.devices.split(",")):
            # exact widths around the two breakpoints: ui.isSmall (core) and drawer / full screen (panel)
            for w in BREAKPOINT_WIDTHS:
                drv.viewport(w, 800)
                base.viewport(w, 800)
                a = drv.eval("devNav('n4')")
                expect_small = w <= 767
                fails = a["fails"][:]
                if a["info"]["small"] != expect_small:
                    fails.append("ui.isSmall is %s at %d px" % (a["info"]["small"], w))
                if a["info"]["on"] == expect_small:
                    fails.append("new bar on=%s at %d px" % (a["info"]["on"], w))
                if expect_small:
                    b = base.eval("devNav('n4', {\"flag\": false, \"withNav\": false})")
                    if a["info"].get("html") != b["info"].get("html"):
                        fails.append("small bar differs from core at %d px" % w)
                record(args.engine, "w%d" % w, "breakpoint nav", {"fails": fails, "info": a["info"]})
                if take:
                    keep("breakpoints", "nav", "%d px: ui.isSmall=%s" % (w, a["info"]["small"]), drv.shot(), (0, 0, w, 72))
                c = drv.eval("devChat('chat')")
                full = c["info"]["root"][2] - c["info"]["root"][0] >= w - 1
                if full != (w < 1024):
                    c["fails"].append("panel full screen=%s at %d px" % (full, w))
                record(args.engine, "w%d" % w, "breakpoint chat", c)
            items = shots.pop(("breakpoints", "nav"), [])
            if items:
                sheet(os.path.join(HERE, "dev_breakpoints_nav%s.png" % ("" if args.engine == "chrome" else "_" + args.engine)), items, 1, 1)
        version = drv.version()
    finally:
        for d in (drv, base):
            try:
                d.close()
            except Exception:  # noqa: BLE001
                pass
    bad = [r for r in results if not r["ok"]]
    with open(os.path.join(HERE, "dev_matrix_%s.json" % args.engine), "w", encoding="utf-8") as fh:
        json.dump({"engine": args.engine, "ua": version, "features": feats, "checks": len(results), "failed": len(bad), "skipped": skipped, "results": results}, fh, ensure_ascii=False, indent=1)
    print("\n%s: %d checks, %d failed, skipped devices: %s  (%s)" % (args.engine, len(results), len(bad), ", ".join(skipped) or "none", version))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
