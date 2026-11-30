#!/usr/bin/env python3
"""Builds preview.html: the Kakao Hattı ✦ panel on a mock POS, without Odoo.

Nothing is redrawn by hand here: the page mounts the REAL panel (wa_panel.js + wa_panel.xml + wa_panel.scss
+ wa_util.js + wa_order.js, read from the module) with Owl and a fake store, so the preview always shows
exactly what the POS will show. Sample guests and messages are invented.

    python3 build_preview.py                 -> preview.html   (six scenes, open it in any browser)
    python3 build_preview.py --harness FILE  -> one live panel on a bare page (used by the screenshot tests)

Owl itself is the library Odoo ships (vendor/owl.iife.min.js, LGPL).
"""
import json
import os
import re
import sys

# output folder; vendor/owl.iife.min.js (Owl 2.5.1, the build Odoo 18 ships) is read from it
HERE = os.environ.get("CZ_NAV_OUT", "/home/claude/wa-desk")
MODULE = os.environ.get("CZ_WA_MODULE", os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(MODULE, "static", "src")


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as fh:
        return fh.read()


def strip_module(src):
    """An Odoo ES module → plain script text (imports dropped, exports kept as plain declarations)."""
    src = re.sub(r"^import[\s\S]*?;\n", "", src, flags=re.M)
    return re.sub(r"^export ", "", src, flags=re.M)


OWL = read(HERE, "vendor", "owl.iife.min.js")
UTIL = strip_module(read(SRC, "stub", "wa_util.js"))
ORDER = strip_module(read(SRC, "panel", "wa_order.js"))
PANEL = strip_module(read(SRC, "panel", "wa_panel.js"))
TEMPLATES = read(SRC, "panel", "wa_panel.xml")
PANEL_CSS = read(SRC, "panel", "wa_panel.scss")

# ---------------------------------------------------------------------------------------------- sample data
# (JavaScript: times are relative to "now", so the preview never gets old)
PHOTO = ("data:image/svg+xml," "%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 252 180'%3E"
         "%3Crect width='252' height='180' fill='%23E9DCC6'/%3E%3Crect x='76' y='22' width='100' height='136' rx='6' fill='%23FFFFFF'/%3E"
         "%3Crect x='88' y='38' width='56' height='7' rx='3' fill='%2345312B' opacity='.75'/%3E"
         "%3Crect x='88' y='56' width='76' height='5' rx='2' fill='%2345312B' opacity='.28'/%3E"
         "%3Crect x='88' y='68' width='66' height='5' rx='2' fill='%2345312B' opacity='.28'/%3E"
         "%3Crect x='88' y='80' width='72' height='5' rx='2' fill='%2345312B' opacity='.28'/%3E"
         "%3Crect x='88' y='92' width='50' height='5' rx='2' fill='%2345312B' opacity='.28'/%3E"
         "%3Crect x='88' y='126' width='44' height='12' rx='3' fill='%23318D85'/%3E%3C/svg%3E")

SAMPLE_JS = r"""
const iso = (minAgo) => new Date(Date.now() - minAgo * 60000).toISOString().slice(0, 19).replace("T", " ");
const T = (id, o) => Object.assign({ id, thread_id: id, account_id: 8, name: "", phone: "+905324182647", partner_id: false,
  unanswered: false, stale: false, wait_since: false, hold_until: false, hold_used: false, last_activity_at: iso(1),
  last_in_at: iso(1), last_out_at: false, last_out_kind: "", last_out_label: "", last_out_state: "", last_dir: "in",
  last_in_msg_id: 100, preview: "", out_preview: "", unread: 0, tags: [], intent: "", valid_until: iso(-1380), stage: "yeni",
  last_msg_id: 100, seen_msg_id: 0, order_ref: "", beans: null }, o);
const OUT = (min, state, text, kind, label) => ({ last_dir: "out", last_activity_at: iso(min), last_in_at: iso(min + 4),
  last_out_at: iso(min), last_out_kind: kind || "pos", last_out_label: label || "Ayşe", last_out_state: state, out_preview: text,
  last_msg_id: 101, last_in_msg_id: 100, seen_msg_id: 100 });
const SAMPLE_THREADS = () => [
  T(1, { name: "Zeynep Arslan", phone: "+905331247781", unanswered: true, wait_since: iso(12.4), last_in_at: iso(11), last_activity_at: iso(11),
         preview: "Kurye kapıda bekliyor ama sipariş hâlâ gelmedi, arar mısınız?", unread: 3, tags: ["sikayet", "durum"], beans: 7 }),
  T(2, { name: "Mert Kaya", phone: "+905324182647", unanswered: true, wait_since: iso(6.4), last_in_at: iso(2), last_activity_at: iso(2),
         preview: "kapıda kartla ödeyeceğim", unread: 5, tags: ["siparis", "adres", "odeme"], intent: "siparis", beans: 3 }),
  T(3, { phone: "+905446103912", unanswered: true, wait_since: iso(2.3), last_in_at: iso(2.3), last_activity_at: iso(2.3),
         preview: "Fotoğraf", unread: 1 }),
  T(4, { name: "Ahmet Kılıç", phone: "+905057731150", unanswered: true, wait_since: iso(0.4), last_in_at: iso(0.4), last_activity_at: iso(0.4),
         preview: "Menü ve fiyat alabilir miyim?", unread: 1, tags: ["soru"] }),
  T(5, Object.assign({ name: "Elif Şahin", phone: "+905352208814", preview: "Tamam teşekkürler 🙏", beans: 11 },
         OUT(24, "read", "Afiyet olsun ✦ Yine bekleriz."))),
  T(6, { name: "Burak Öztürk", phone: "+905369904127", last_activity_at: iso(47), last_in_at: iso(47), preview: "5 dakikaya geliyorum",
         seen_msg_id: 100, stage: "sipariste", tags: ["siparis"] }),
  T(7, Object.assign({ name: "Deniz Aydın", phone: "+905413317260", preview: "Cumartesi 4 kişilik masa", tags: ["rezervasyon"] },
         OUT(95, "delivered", "Cumartesi 19:00 için 4 kişilik masanız ayrıldı ✦", "phone", "Telefondan"))),
  T(8, Object.assign({ name: "Selin Demir", phone: "+905558120946", preview: "Adresi sesli anlatır mısınız" },
         OUT(150, "sent", "Sesli mesaj", "phone", "Telefondan"))),
  T(9, { name: "Gizem Yıldırım", phone: "+905067450023", last_activity_at: iso(1500), last_in_at: iso(1500), preview: "Video",
         seen_msg_id: 100, valid_until: iso(-30) }),
  T(10, Object.assign({ name: "Hakan Polat", phone: "+905422269951", preview: "Evet", valid_until: false },
         OUT(1560, "read", "Menümüzü gönderdim, buyurun.", "pos", "Emre"))),
  T(11, { phone: "+905459033712", stale: true, last_activity_at: iso(4300), last_in_at: iso(4300), preview: "Yarın sabah kaçta açıyorsunuz?",
         tags: ["soru"], valid_until: false }),
  T(12, Object.assign({ name: "Okan Tekin", phone: "+905301186625", preview: "Fatura lazım", valid_until: false },
         OUT(5800, "read", "Dosya", "pos", "Ayşe"))),
];
const M = (id, min, dir, text, o) => Object.assign({ id, date: iso(min), dir, kind: dir === "in" ? "guest" : "pos",
  label: dir === "in" ? "Misafir" : "Ayşe", text, attachments: [], wa_state: dir === "in" ? "received" : "read", wa_error: "", tags: [], closer: false }, o);
const SAMPLE_MESSAGES = {
  2: () => [
    M(1, 1505, "in", "Merhaba, cumartesi açık mısınız?", { tags: ["soru"] }),
    M(2, 1503, "out", "Merhaba, Choco Zuma Kayaşehir'e hoş geldiniz ✦ Her gün 08:00–23:30 arası açığız.", { kind: "phone", label: "Telefondan" }),
    M(3, 1502, "out", "", { kind: "phone", label: "Telefondan", attachments: [{ id: 91, kind: "audio", label: "Sesli mesaj", name: "ses.ogg", url: "about:blank" }] }),
    M(4, 1500, "in", "Tamam teşekkürler 🙏", { closer: true }),
    M(5, 12, "in", "Merhaba kolay gelsin"),
    M(6, 10, "out", "Merhaba Mert Bey, hoş geldiniz ✦ Buyurun, sizi dinliyoruz.", { wa_state: "read" }),
    M(7, 6.4, "in", "2 tane çikolatalı kruvasan", { tags: ["siparis"] }),
    M(8, 6.1, "in", "11'li kutu da gönderin bir de latte, şekersiz olsun", { tags: ["siparis"] }),
    M(9, 5, "in", "Kayaşehir 14. Bölge B4 blok daire 12", { tags: ["adres"] }),
    M(10, 4.6, "in", "", { attachments: [{ id: 92, kind: "image", label: "Fotoğraf", name: "konum.jpg", url: "__PHOTO__" }] }),
    M(11, 2, "in", "kapıda kartla ödeyeceğim", { tags: ["odeme"] }),
  ],
  11: () => [
    M(21, 4320, "in", "Merhaba"),
    M(22, 4300, "in", "Yarın sabah kaçta açıyorsunuz?", { tags: ["soru"] }),
  ],
};
const SAMPLE_QUICK = [
  { id: 1, name: "Selam", code: "selam", kind: "chip", tags: [], body: "Merhaba, Choco Zuma Kayaşehir'e hoş geldiniz ✦ Size nasıl yardımcı olabiliriz?" },
  { id: 2, name: "Menü", code: "menu", kind: "chip", tags: ["soru"], body: "Güncel menümüz ve fiyatlarımız burada: {menü_linki} ✦ Beğendiğiniz ürünleri buraya yazmanız yeterli, siparişinizi hemen hazırlayalım." },
  { id: 3, name: "Ödeme", code: "odeme", kind: "chip", tags: ["odeme"], body: "Kapıda nakit ya da kredi kartıyla ödeyebilirsiniz; dilerseniz havale/EFT de yapabilirsiniz. Size hangisi uygunsa not alalım ✦" },
  { id: 4, name: "Adres iste", code: "adres", kind: "chip", tags: ["siparis", "adres"], body: "Siparişinizi nereye gönderelim? Mahalle, sokak, bina/blok ve daire numarasını, varsa kısa bir tarifle yazarsanız kuryemiz sizi kolayca bulur ✦" },
  { id: 5, name: "Hazırlanıyor", code: "hazirlaniyor", kind: "chip", tags: ["siparis", "durum"], body: "Siparişiniz hazırlanıyor ✦ Taze taze, özenle." },
  { id: 6, name: "Süre", code: "sure", kind: "chip", tags: ["siparis", "durum"], body: "Siparişiniz yaklaşık {süre} dakika içinde yanınızda olacak ✦" },
  { id: 7, name: "Rezervasyon", code: "rezervasyon", kind: "chip", tags: ["rezervasyon"], body: "Memnuniyetle ✦ Kaç kişi, hangi gün ve saat için düşünüyorsunuz?" },
  { id: 8, name: "Teşekkür", code: "tesekkur", kind: "chip", tags: [], body: "Bizi tercih ettiğiniz için teşekkür ederiz ✦ Afiyet olsun." },
  { id: 20, name: "Beklet", code: "beklet", kind: "system", tags: [], body: "Mesajınızı aldık ✦ Birkaç dakika içinde dönüyoruz." },
  { id: 21, name: "Alındı", code: "alindi", kind: "system", tags: [], body: "✦ Siparişiniz mutfağımıza ulaştı ve hazırlanmaya başladı. Tahmini süre: {süre} dakika." },
  { id: 22, name: "Sipariş özeti", code: "ozet", kind: "system", tags: [], body: "Siparişinizi aldık ✦\n{ürünler}\nToplam: {toplam} ₺\nÖdeme: {ödeme}\n{teslim}" },
  { id: 23, name: "Programı anlat", code: "kakao", kind: "system", tags: [], body: "Choco Zuma'da her ziyaretinizle Kakao Hazinesi'nde kakao tanesi biriktirirsiniz ✦" },
  { id: 24, name: "Hediye hatırlat", code: "hediye", kind: "system", tags: [], body: "{ad}, Kakao Hazinesi'nde sizi bekleyen bir hediyeniz var: {hediye} ✦" },
];
const SAMPLE_PRODUCTS = { 1: ["Chocolate Croissant", 185], 8: ["Chocolate Box 11 pcs", 690], 9: ["Chocolate Box 22 pcs", 1290], 10: ["Mini Box 6 pcs", 390], 4: ["Latte", 140] };
const SAMPLE_PARSE = { lines: [
    { key: "cikolatali kruvasan", raw: "2 tane çikolatalı kruvasan", qty: 2, mods: [], band: "green", candidates: [{ product_id: 1, score: 0.93, name: "Chocolate Croissant", price: 185 }] },
    { key: "11 li kutu", raw: "11'li kutu", qty: 1, mods: [], band: "check", candidates: [{ product_id: 8, score: 0.71, name: "Chocolate Box 11 pcs", price: 690 },
      { product_id: 9, score: 0.64, name: "Chocolate Box 22 pcs", price: 1290 }, { product_id: 10, score: 0.61, name: "Mini Box 6 pcs", price: 390 }] },
    { key: "latte", raw: "latte, şekersiz olsun", qty: 1, mods: ["şekersiz"], band: "green", candidates: [{ product_id: 4, score: 0.97, name: "Latte", price: 140 }] },
  ], address: "Kayaşehir 14. Bölge B4 blok daire 12", payment: "kart", notes: [], ignored: [] };

/** A fake POS store: the same surface the panel uses on the real one (pos.czWa + a few methods). */
function makePos(opts) {
  opts = opts || {};
  const threads = opts.empty ? [] : (opts.threads || SAMPLE_THREADS)();
  const pos = {
    calls: [],
    config: { id: 6, name: "Choco Zuma Kayaşehir" },
    czWa: owl.reactive({ open: true, panelReady: true, threads: {}, counts: { waiting: 4, today: 41 }, now: Date.now(), muted: false,
      busOk: true, rev: 0, changed: {}, activeId: null,
      info: Object.assign({ account_ids: [8], send_mode: "live", menu_url: "chocozuma.com/menu", open_from: 0, open_to: 0, branch: "Choco Zuma Kayaşehir" }, opts.info || {}) }),
    async czWaRpc(method, ...args) {
      pos.calls.push([method, ...args]);
      await new Promise((r) => setTimeout(r, opts.delay === undefined ? 20 : opts.delay));
      if (method === "list_threads") {
        const q = (args[1] || "").toLocaleLowerCase("tr-TR");
        const rows = JSON.parse(JSON.stringify(threads)).filter((t) => !q || (t.name + " " + t.preview + " " + t.phone).toLocaleLowerCase("tr-TR").includes(q));
        return { threads: rows, has_more: Boolean(opts.hasMore), counts: { waiting: 4, today: 41 } };
      }
      if (method === "quick_replies") return SAMPLE_QUICK;
      if (method === "read_messages") {
        const build = SAMPLE_MESSAGES[args[0]];
        const t = threads.find((x) => x.id === args[0]);
        return { messages: args[1] ? [] : (pos.extra || []).concat(build ? build() : []).sort((a, b) => a.id - b.id), has_more: Boolean(opts.older) && !args[1], thread: t };
      }
      if (method === "guest_context") {
        if (args[0] !== 2) return { member: false, orders: [], partner: false };
        return { member: { name: "Mert Kaya", beans: 3, left: 1, next_dish: "Mini Zuma Roll", rewards: [] },
                 orders: [{ ref: "Order 00214-038-0007", days: 3, items: "2× Zuma Roll, 1× Latte", amount: 620 }], partner: false };
      }
      if (method === "parse_order") return JSON.parse(JSON.stringify(SAMPLE_PARSE));
      if (method === "post_reply") {
        pos.extra = (pos.extra || []).concat([M(900 + pos.calls.length, 0, "out", args[1], { wa_state: "sent" })]);
        return { ok: true, message_id: 900, thread: Object.assign({}, threads.find((x) => x.id === args[0]), { unanswered: false, wait_since: false, last_dir: "out" }) };
      }
      if (method === "set_stage") return Object.assign({}, threads.find((x) => x.id === args[0]), { stage: args[1], unanswered: false });
      return true;
    },
    czWaBadge() { return Object.values(this.czWa.threads).filter((t) => isWaiting(t, Date.now())).length; },
    czWaLevel() { return "red"; },
    czWaClose() { pos.closed = true; if (pos.comp) { pos.comp.state.closing = false; } },
    czWaToggleMute() { this.czWa.muted = !this.czWa.muted; },
    async czWaSync() {},
    get_cashier() { return { name: "Ayşe" }; },
    models: { "product.product": {
      get: (id) => (SAMPLE_PRODUCTS[id] ? { id, display_name: SAMPLE_PRODUCTS[id][0], lst_price: SAMPLE_PRODUCTS[id][1] } : null),
      getAll: () => Object.entries(SAMPLE_PRODUCTS).map(([id, v]) => ({ id: Number(id), display_name: v[0], lst_price: v[1] })) } },
  };
  return pos;
}

/** Mount the real panel into `target` and bring it to a scene. */
async function mountPanel(target, scene, opts) {
  const pos = makePos(opts);
  const app = new owl.App(window.__CzWaPanel, { env: { pos }, templates: window.__CZ_WA_TEMPLATES, warnIfNoStaticProps: false,
                                              dev: Boolean(window.__CZ_WA_DEV) });
  const comp = await app.mount(target);
  pos.comp = comp;
  if (opts && opts.embedded) {
    // several panels live on the preview page: a tap in one must not count as "outside" for the others
    document.removeEventListener("pointerdown", comp._onDocDown, true);
  }
  const settle = (ms) => new Promise((r) => setTimeout(r, ms || 120));
  await settle();
  const open = async (id) => { await comp.openThread(comp.state.threads.find((t) => t.id === id)); await settle(); };
  if (scene === "chat" || scene === "quick" || scene === "cart") {
    await open(2);
    if (scene === "quick") { comp.openQuick(); }
    if (scene === "cart") { await comp.openDraft(); }
  } else if (scene === "closed") {
    await open(11);
  }
  await settle();
  if (comp.scroller.el) { comp.scroller.el.scrollTop = comp.scroller.el.scrollHeight; }
  return { pos, comp, app };
}
""".replace("__PHOTO__", PHOTO)

RUNTIME_JS = """
window.__errors = [];
window.addEventListener("error", (e) => window.__errors.push(String(e.message)));
window.addEventListener("unhandledrejection", (e) => window.__errors.push("rej " + String((e.reason && e.reason.message) || e.reason)));
const { Component, onMounted, onPatched, onWillUnmount, useEffect, useRef, useState, useEnv, reactive } = owl;
const czWaRegistry = { add(name, C) { window.__CzWaPanel = C; } };
function usePos() { return useEnv().pos; }
window.__CZ_WA_TEMPLATES = %s;
%s
%s
%s
%s
"""


def runtime():
    return RUNTIME_JS % (json.dumps(TEMPLATES), UTIL, ORDER, PANEL, SAMPLE_JS)


def script(text):
    return "<script>%s</script>" % text.replace("</script", "<\\/script")


# ---------------------------------------------------------------------------------------------- mock POS
PRODUCTS = [("Chocolate Croissant", "185"), ("Zuma Roll", "240"), ("Chocolate Volcano", "320"), ("Latte", "140"),
            ("Iced Latte", "155"), ("Turkish Coffee", "110"), ("Waffle", "290"), ("Chocolate Souffle", "310"),
            ("Brunch Plate", "520"), ("Hot Chocolate", "165"), ("Chocolate Box 11 pcs", "690"), ("Mini Zuma Roll", "130")]
ORDER_LINES = [("Brunch Plate", "1 ×", "520,00"), ("Latte", "2 ×", "280,00"), ("Zuma Roll", "1 ×", "240,00")]


def pos_frame(scene, frame_id):
    cards = "".join('<div class="pv-card"><div class="pv-pic pv-pic-%s"></div><b>%s</b><span>%s ₺</span></div>' % (i % 6, n, p)
                    for i, (n, p) in enumerate(PRODUCTS))
    lines = "".join('<div class="pv-ol"><b>%s</b><span>%s</span><em>%s</em></div>' % l for l in ORDER_LINES)
    pad = "".join("<span>%s</span>" % k for k in "1 2 3 Adet 4 5 6 % 7 8 9 Fiyat +/- 0 , ⌫".split())
    return '''
<div class="pv-frame" id="%s" data-scene="%s">
  <div class="pv-nav"><span class="pv-logo">Choco Zuma</span><span class="pv-tab pv-tab-on">Masalar</span><span class="pv-tab">Kayıt</span><span class="pv-tab">Siparişler</span>
    <span class="pv-sp"></span>
    <span class="pv-navbtn"><span class="pv-star">✦</span> Kakao Hattı <span class="pv-badge">4</span></span>
    <span class="pv-user">Ayşe</span></div>
  <div class="pv-body">
    <div class="pv-cart"><div class="pv-carthead">Masa 7 · 2 kişi</div>%s<div class="pv-total"><span>Toplam</span><b>1.040,00 ₺</b></div>
      <div class="pv-pad">%s</div><div class="pv-pay">Ödeme</div></div>
    <div class="pv-grid"><div class="pv-cats"><span class="pv-cat pv-cat-on">Tümü</span><span class="pv-cat">Çikolata</span><span class="pv-cat">Brunch</span><span class="pv-cat">Kahve</span><span class="pv-cat">Tatlı</span></div>
      <div class="pv-cards">%s</div></div>
  </div>
  <div class="pv-mount"></div>
</div>''' % (frame_id, scene, lines, pad, cards)


PREVIEW_CSS = '''
* { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; padding: 28px 0 60px; background: #2b2320; color: #f4ead6;
       font-family: Roboto, -apple-system, "Segoe UI", "Helvetica Neue", Arial, sans-serif; }
.pv-title { width: 1280px; margin: 0 auto 6px; font-size: 22px; font-weight: 700; }
.pv-note { width: 1280px; margin: 0 auto 22px; font-size: 14px; opacity: .8; line-height: 1.5; }
.pv-cap { width: 1280px; margin: 34px auto 10px; font-size: 15px; font-weight: 700; letter-spacing: .04em; text-transform: uppercase; color: #9FD8D2; }
.pv-frame { position: relative; width: 1280px; height: 800px; margin: 0 auto; overflow: hidden; border-radius: 10px; background: #F3F1EE;
            color: #2b2b33; box-shadow: 0 30px 80px rgba(0,0,0,.5); transform: translateZ(0); font-size: 15px; }
.pv-frame .cz-wa-panel { position: absolute; top: 56px !important; bottom: 0 !important; height: auto !important; }
.pv-nav { height: 56px; display: flex; align-items: center; gap: 8px; padding: 0 12px; background: #fff; border-bottom: 1px solid #dcdcdc; }
.pv-logo { font-weight: 800; margin-right: 10px; color: #45312B; }
.pv-tab { padding: 8px 14px; border-radius: 8px; border: 1px solid #dcdcdc; font-weight: 600; background: #fff; }
.pv-tab-on { background: #e9e4f0; border-color: #c9bfdc; }
.pv-sp { flex: 1; }
.pv-user { padding: 8px 12px; font-weight: 600; }
.pv-navbtn { padding: 8px 14px; border-radius: 8px; border: 1px solid #dcdcdc; background: #FFFAEE; color: #45312B; font-weight: 700; box-shadow: inset 0 -3px 0 #C11A36; }
.pv-star { color: #C78A1A; }
.pv-badge { display: inline-block; min-width: 1.4em; padding: 0 .35em; margin-left: .35em; border-radius: 999px; background: #C11A36; color: #fff; font-size: .8em; line-height: 1.4em; text-align: center; }
.pv-body { display: flex; height: 744px; }
.pv-cart { width: 430px; background: #fff; border-right: 1px solid #dcdcdc; display: flex; flex-direction: column; }
.pv-carthead { padding: 12px 16px; font-weight: 700; border-bottom: 1px solid #eee; }
.pv-ol { display: flex; gap: 8px; padding: 12px 16px; border-bottom: 1px solid #f0f0f0; }
.pv-ol b { flex: 1; font-weight: 600; } .pv-ol span { color: #777; } .pv-ol em { font-style: normal; font-weight: 700; min-width: 70px; text-align: right; }
.pv-total { margin-top: auto; display: flex; justify-content: space-between; padding: 14px 16px; font-size: 20px; border-top: 1px solid #e5e5e5; }
.pv-pad { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1px; background: #e2e2e2; border-top: 1px solid #e2e2e2; }
.pv-pad span { background: #fafafa; padding: 15px 0; text-align: center; font-weight: 600; font-size: 16px; }
.pv-pay { background: #714B67; color: #fff; text-align: center; padding: 16px; font-weight: 700; font-size: 18px; }
.pv-grid { flex: 1; padding: 12px; overflow: hidden; }
.pv-cats { display: flex; gap: 8px; margin-bottom: 12px; }
.pv-cat { padding: 10px 16px; border-radius: 8px; background: #fff; border: 1px solid #dcdcdc; font-weight: 600; }
.pv-cat-on { background: #45312B; color: #FFFAEE; border-color: #45312B; }
.pv-cards { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; }
.pv-card { background: #fff; border-radius: 10px; border: 1px solid #e3e3e3; overflow: hidden; display: flex; flex-direction: column; }
.pv-pic { height: 92px; background: #D9C3A5; }
.pv-pic-1 { background: #C9A27A; } .pv-pic-2 { background: #B98B6A; } .pv-pic-3 { background: #E2D2B8; } .pv-pic-4 { background: #A9805F; } .pv-pic-5 { background: #CDB391; }
.pv-card b { padding: 8px 10px 0; font-size: 14px; } .pv-card span { padding: 2px 10px 10px; color: #666; font-size: 13px; }
.pv-strip { width: 1280px; margin: 0 auto; display: flex; gap: 40px; align-items: flex-start; }
.pv-phone { position: relative; width: 414px; height: 800px; border-radius: 34px; overflow: hidden; border: 9px solid #15100e; background: #fff; transform: translateZ(0); flex: none; }
.pv-phone .cz-wa-panel { position: absolute; top: 0 !important; bottom: 0 !important; height: auto !important; width: 100%; border-left: none; box-shadow: none; }
.pv-legend { flex: 1; font-size: 15px; line-height: 1.6; padding-top: 6px; }
.pv-legend h3 { margin: 0 0 8px; color: #9FD8D2; } .pv-legend li { margin-bottom: 8px; }
'''

LEGEND = '''
<div class="pv-legend"><h3>Nasıl okunur?</h3>
<ul>
<li><b>Liste telefondaki gibi:</b> isim, saat, son mesaj, yeşil okunmamış sayısı. Kendi mesajımızın başında tik: tek gri = gitti, çift gri = iletildi, çift mavi = okundu.</li>
<li><b>Bekleyen misafir</b> en üste sabitlenir; saat yerine kaç dakikadır beklediği yazar (küçük saat işareti). 5 dakikadan sonra hardal, 10 dakikadan sonra kırmızı olur ve satırın solunda ince bir çizgi belirir. Başka hiçbir şey yanıp sönmez.</li>
<li><b>«Tamam», «Teşekkürler», «5 dakikaya geliyorum»</b> ya da penceresi kapanmış eski mesajlar normal, okunmuş sohbet gibi görünür: alarm yok.</li>
<li><b>Filtreler:</b> Tümü · Bekleyen · Okunmamış · Sipariş.</li>
<li><b>Sohbet:</b> gelen beyaz, giden açık yeşil balon; saat ve tikler balonun içinde. Dükkân telefonundan yazılan mesajın saatinin yanında küçük telefon işareti durur; kasadan yazılınca ortada «Kasadan yanıtlandı · Ayşe» notu çıkar.</li>
<li><b>⚡ Hızlı cevaplar:</b> soldaki düğme ya da «/» yazmak listeyi açar; dokununca metin kutuya gelir, gönder'e basılır.</li>
<li><b>✦ Sepete Dök:</b> yalnız misafir sipariş yazdığında, mesaj kutusunun hemen üstünde görünür. Tek bir balon için: balona dokunun → «Sepete ekle» / «Adres olarak kaydet».</li>
<li><b>Dar ekranda</b> (telefon, solda) panel tam ekran açılır; geniş ekranda sağda telefon genişliğinde durur, sepet açık kalır.</li>
</ul></div>'''

SCENES = [
    ("f-list", "list", "1 · Sohbet listesi — bekleyenler üstte, okunmamış sayıları, tikler"),
    ("f-chat", "chat", "2 · Sohbet — balonlar, gün etiketi, sesli mesaj, fotoğraf, Sepete Dök ✦"),
    ("f-quick", "quick", "3 · Hızlı cevaplar — ⚡ ya da «/» ile açılan alt sayfa"),
    ("f-cart", "cart", "4 · Sipariş taslağı — Sepete Dök ✦ sonrası alt sayfa"),
    ("f-closed", "closed", "5 · 24 saat penceresi kapanmış sohbet — yazma alanı kilitli"),
]


def build_preview():
    body = ['<div class="pv-title">Kakao Hattı ✦ — telefon gibi (önizleme, 1280×800)</div>',
            '<div class="pv-note">Bu sayfa Odoo olmadan açılır ve kasadaki panelin kendisini çalıştırır (aynı şablon, aynı kod, aynı stil): '
            'satırlara, düğmelere dokunabilirsiniz. İsimler ve mesajlar örnektir, hiçbir şey gönderilmez. Arkadaki kasa ekranı yalnız yer tutucudur.</div>']
    for frame_id, scene, cap in SCENES:
        body.append('<div class="pv-cap">%s</div>%s' % (cap, pos_frame(scene, frame_id)))
    body.append('<div class="pv-cap">6 · Telefon / dar ekran — tam ekran</div>')
    body.append('<div class="pv-strip"><div class="pv-phone" id="f-phone"><div class="pv-mount"></div></div>'
                '<div class="pv-phone" id="f-phone-chat"><div class="pv-mount"></div></div>%s</div>' % LEGEND)
    boot = """
window.__ready = (async () => {
  window.__scenes = {};
  for (const el of document.querySelectorAll(".pv-frame")) {
    window.__scenes[el.id] = await mountPanel(el.querySelector(".pv-mount"), el.dataset.scene, { embedded: true });
  }
  window.__scenes["f-phone"] = await mountPanel(document.querySelector("#f-phone .pv-mount"), "list", { embedded: true });
  window.__scenes["f-phone-chat"] = await mountPanel(document.querySelector("#f-phone-chat .pv-mount"), "chat", { embedded: true });
  return true;
})();
"""
    return '''<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=1320">
<title>Kakao Hattı ✦ — önizleme</title>
<style>%s</style>
<style>/* ===== cz_pos_whatsapp/static/src/panel/wa_panel.scss (verbatim) ===== */
%s</style></head><body>
%s
%s
%s
%s
</body></html>''' % (PREVIEW_CSS, PANEL_CSS, "\n".join(body), script(OWL), script(runtime()), script(boot))


def build_harness():
    """One live panel on a bare page with a POS top bar: real position: fixed, real breakpoints."""
    return '''<!DOCTYPE html>
<html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<style>body{margin:0;background:#E9E7E4;font-family:Roboto,Arial,sans-serif;font-size:14px}
.pos-topheader{height:56px;background:#fff;border-bottom:1px solid #dcdcdc}</style>
<style>%s</style></head><body>
<div class="pos-topheader"></div><div id="app"></div>
%s
%s
<script>window.__CZ_WA_DEV = true; window.__opts = JSON.parse(decodeURIComponent(location.hash.slice(1) || "%%7B%%7D"));
window.__ready = mountPanel(document.getElementById("app"), window.__opts.scene || "list", window.__opts).then((r) => { window.__h = r; return true; })
  .catch((e) => { window.__errors.push("mount " + e.message + (e.cause ? " / " + e.cause.message : "")); return false; });</script>
</body></html>''' % (PANEL_CSS, script(OWL), script(runtime()))


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--harness":
        out, html = sys.argv[2], build_harness()
    else:
        out, html = os.path.join(HERE, "preview.html"), build_preview()
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(html)
    print(out, len(html))
