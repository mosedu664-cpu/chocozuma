#!/usr/bin/env python3
"""Builds nav_harness.html: the REAL Odoo 18 POS Navbar on a bare page, without Odoo.

Nothing is redrawn by hand: the page loads
  * the real core sources (point_of_sale / pos_restaurant / pos_hr navbar, cashier name, order tabs: JS + XML),
  * the real custom modules that touch the bar (cz_cash_control, pos_direct_print, cz_pos_whatsapp navbar button),
  * the module under test, cz_pos_navbar (JS + XML + SCSS),
and applies the template extensions with Odoo's own web/core/template_inheritance.js and web/core/utils/patch.js,
in module order. Only the POS store, the services and a few leaf components (Dropdown, popups...) are fakes.

    python3 nav_build.py            -> nav_harness.html
The page reads window.__opts (set by the test before load): see makePos() below.
"""
import os
import re
import sys

import sass

# output folder (harness html + screenshots); vendor/owl.iife.min.js (Owl 2.5.1, the build Odoo 18 ships) is read from it
HERE = os.environ.get("CZ_NAV_OUT", "/home/claude/wa-desk")
REPO = os.environ.get("CZ_REPO", "/home/claude/chocozuma")
ODOO = os.environ.get("ODOO18", "/tmp/odoo18/addons")
OUT = os.path.join(HERE, "nav_harness.html")


def read(*parts):
    with open(os.path.join(*parts), encoding="utf-8") as fh:
        return fh.read()


def strip_module(src):
    src = re.sub(r"^import[\s\S]*?;\n", "", src, flags=re.M)
    return re.sub(r"^export ", "", src, flags=re.M)


POS = os.path.join(ODOO, "point_of_sale/static/src/app")
REST = os.path.join(ODOO, "pos_restaurant/static/src/overrides/components/navbar")
HR = os.path.join(ODOO, "pos_hr/static/src/overrides/components")
NAV = os.path.join(REPO, "cz_pos_navbar/static/src")
# cz_pos_whatsapp may be taken from another checkout (its own branch): only its navbar button + stub styles are used
WA = os.environ.get("CZ_WA_MODULE", os.path.join(REPO, "cz_pos_whatsapp"))

# (file, wrap in a block?) - in bundle order. Blocks keep module-private names private.
CORE_JS = [
    os.path.join(ODOO, "web/static/src/core/utils/patch.js"),
    os.path.join(ODOO, "web/static/src/core/template_inheritance.js"),
    os.path.join(POS, "navbar/cashier_name/cashier_name.js"),
    os.path.join(POS, "components/order_tabs/order_tabs.js"),
    os.path.join(POS, "navbar/navbar.js"),
    os.path.join(REST, "navbar.js"),
    os.path.join(HR, "navbar/navbar.js"),
    os.path.join(HR, "cashier_name/cashier_name.js"),
    os.path.join(REPO, "cz_cash_control/static/src/app/navbar/navbar.js"),
    os.path.join(REPO, "pos_direct_print/static/src/app/direct_printer.js"),
    os.path.join(REPO, "pos_direct_print/static/src/overrides/main.js"),
]
NAV_JS = ["nav_state.js", "nav_guard.js", "nav_dropdown.js", "nav_quick.js", "nav_tools.js", "navbar_patch.js", "printer_patch.js"]

# templates in module order; cz_pos_navbar / cz_pos_whatsapp order is chosen by the page (both are tested)
BASE_XML = [
    os.path.join(POS, "navbar/navbar.xml"),
    os.path.join(POS, "navbar/cashier_name/cashier_name.xml"),
    os.path.join(POS, "components/order_tabs/order_tabs.xml"),
    os.path.join(POS, "generic_components/inputs/input/input.xml"),
    os.path.join(REST, "navbar.xml"),
    os.path.join(HR, "navbar/navbar.xml"),
    os.path.join(HR, "cashier_name/cashier_name.xml"),
    os.path.join(REPO, "cz_cash_control/static/src/app/navbar/navbar.xml"),
    os.path.join(REPO, "pos_direct_print/static/src/overrides/navbar.xml"),
]
NAV_XML = [os.path.join(NAV, f) for f in ("nav_quick.xml", "nav_tools.xml", "navbar.xml")]
WA_XML = [os.path.join(WA, "static/src/stub/host.xml")]


def js_string(text):
    return "`" + text.replace("\\", "\\\\").replace("`", "\\`").replace("${", "\\${") + "`"


def build_css():
    boot = os.path.join(ODOO, "web/static/lib/bootstrap/scss")
    fa = read(ODOO, "web/static/src/libs/fontawesome/css/font-awesome.css").replace(
        "../fonts/", "file://" + os.path.join(ODOO, "web/static/src/libs/fontawesome/fonts/"))
    # Odoo-like bootstrap (POS primary colour) + the real navbar scss files, compiled together like the bundle does
    pos_scss = "\n".join([
        '$primary: #714B67; $navbar-height: 61px; $o-gray-200: #e7e9ed; $enable-smooth-scroll: false;',
        '@import "bootstrap";',
        read(POS, "navbar/navbar.scss"),
        read(POS, "navbar/cashier_name/cashier_name.scss"),
        read(REST, "navbar.scss"),
        read(REPO, "cz_cash_control/static/src/app/navbar/navbar.scss"),
        read(WA, "static/src/stub/stub.scss"),
    ])
    css = sass.compile(string=pos_scss, include_paths=[boot])
    nav = sass.compile(string=read(NAV, "navbar.scss"))
    extra = """
    html,body{margin:0;background:#f3efe8;font-family:Inter,Roboto,"Segoe UI",Arial,sans-serif}
    .pos{display:flex;flex-direction:column;height:100vh;overflow:hidden}
    .pos-content{flex:1;position:relative;background:#f3efe8}
    .btn-lg{font-size:1.125rem}
    """
    return fa + css + extra, nav


STUBS = r"""
const { Component, useState, useRef, useEffect, onMounted, onWillUnmount, onPatched, onError, reactive, xml, toRaw, App } = owl;
window.odoo = { debug: "" };
window.__errors = [];
window.addEventListener("error", (e) => window.__errors.push(String(e.message || e)));
window.addEventListener("unhandledrejection", (e) => window.__errors.push("rejection: " + String(e.reason && e.reason.message || e.reason)));
const _consoleError = console.error.bind(console);
window.__consoleErrors = [];
console.error = (...a) => { window.__consoleErrors.push(a.map((x) => String(x && x.message || x)).join(" ")); _consoleError(...a); };

const _t = (s) => s;
const usePos = () => useState(window.__pos);
const useService = (name) => window.__services[name];
const isDisplayStandalone = () => true;
const isMobileOS = () => false;
const isBarcodeScannerSupported = () => false;
const openCustomerDisplay = () => {};
const handleSaleDetails = async () => {};
const getButtons = () => [];
const EMPTY = {}, ZERO = {}, BACKSPACE = {};
const useCashierSelector = () => async (...args) => { window.__pos.calls.push(["selectCashier", ...args]); };
const loadAllImages = async () => {};
const safe = (fn) => fn;
const czWaRegistry = { get: () => null };
class BasePrinter { constructor(opts) { this.receiptQueue = []; this.setup(opts); } setup() {} }
class ProxyStatus extends Component { static template = xml`<span/>`; static props = {}; }
class SyncPopup extends Component { static template = xml`<span/>`; static props = ["*"]; }
class SaleDetailsButton extends Component { static template = xml`<span/>`; static props = ["*"]; }
class TableSelector extends Component { static template = xml`<span/>`; static props = ["*"]; }
class AlertDialog extends Component { static template = xml`<span/>`; static props = ["*"]; }
class ProductScreen extends Component { static template = xml`<span/>`; static props = ["*"]; }
class FloorScreen extends Component { static template = xml`<span/>`; static props = ["*"]; }
class Chrome extends Component { static template = xml`<span/>`; static props = ["*"]; get showCashMoveButton() { return false; } }
class PaymentScreen extends Component { static template = xml`<span/>`; static props = ["*"]; }
class InvoiceButton extends Component { static template = xml`<span/>`; static props = ["*"]; }
class CzWaHostStub extends Component { static template = xml`<span class="cz-wa-host-anchor"/>`; static props = {}; }
/** Dropdown: like the real one, the toggler is the slot's own element and gets the class o-dropdown. */
class Dropdown extends Component {
  static template = xml`<t t-slot="default"/>`; static props = ["*"];
  setup() { onMounted(() => { const el = this.__owl__.bdom && this.__owl__.bdom.firstNode(); if (el && el.classList) el.classList.add("o-dropdown"); }); }
}
class DropdownItem extends Component { static template = xml`<span/>`; static props = ["*"]; }
/** ListContainer: the real template minus the sizing hook (every tab visible). */
class ListContainer extends Component {
  static props = ["*"]; static defaultProps = { class: "" };
  static template = xml`
    <div class="overflow-hidden d-flex flex-grow-1" t-attf-class="{{props.class}}">
      <button t-if="props.onClickPlus" class="list-plus-btn btn btn-secondary btn-lg me-1" t-on-click="props.onClickPlus"><i class="fa fa-fw fa-plus-circle" aria-hidden="true"/></button>
      <div class="overflow-hidden w-100 position-relative"><div class="list-container-items d-flex w-100">
        <div t-foreach="props.items" t-as="item" t-key="item_index"><t t-slot="default" item="item"/></div>
      </div></div>
    </div>`;
}
/** Input: the real template (point_of_sale.input) with a minimal class. */
class Input extends Component {
  static template = "point_of_sale.input"; static props = ["*"];
  static defaultProps = { class: "", isSmall: false, icon: {}, placeholder: "", iconOnLeftSide: true, isValid: () => true };
  setup() { this.state = useState({ isOpen: false }); }
  getValue() { return ""; } setValue() {}
  get margin() { return ""; }
}
"""

PAGE_JS = r"""
// ui.isSmall exactly as web/static/src/core/ui/ui_service.js computes it (MEDIAS_BREAKPOINTS is read from the
// core file when the page is built): size = index of the matching media query, small = size <= SIZES.SM (2).
function coreIsSmall() {
  const size = CORE_MEDIAS.findIndex(({ minWidth, maxWidth }) => window.matchMedia(
    !maxWidth ? `(min-width: ${minWidth}px)` : !minWidth ? `(max-width: ${maxWidth}px)` : `(min-width: ${minWidth}px) and (max-width: ${maxWidth}px)`).matches);
  return size <= 2;
}
window.coreIsSmall = coreIsSmall;
// ------------------------------------------------------------------------------------------ fake POS
const utcString = (minAgo) => new Date(Date.now() - minAgo * 60000).toISOString().slice(0, 19).replace("T", " ");
const SAMPLE = [
  { name: "Zeynep Arslan", total: 870, min: 24, takeaway: true },
  { name: "Mert Kaya", total: 445, min: 12, takeaway: true },
  { name: "", total: 160, min: 3, takeaway: false },
  { name: "Selin Demir Yılmazoğlu Karahan", total: 1215.5, min: 6, takeaway: true },
  { name: "Ahmet Kılıç", total: 320, min: 2, takeaway: false },
  { name: "", total: 690, min: 1, takeaway: true },
  { name: "Elif Şahin", total: 185, min: 0.2, takeaway: false },
  { name: "Burak Öztürk", total: 99, min: 131, takeaway: false },
];
let seq = 22;
function makeOrder(o) {
  seq += 1;
  return {
    id: seq, uuid: "u" + seq, table_id: o.table || null, lines: new Array(o.lines === undefined ? 2 : o.lines).fill({}),
    partner_id: o.name ? { id: seq, name: o.name } : null, floating_order_name: o.floating || "", tracking_number: String(500 + seq),
    date_order: utcString(o.min || 0), takeaway: Boolean(o.takeaway), finalized: false, uiState: { displayed: true, screen_data: {} },
    payment_ids: [], _total: o.total || 0,
    get_total_with_tax() { return this._total; },
    getFloatingOrderName() { return this.floating_order_name || this.tracking_number.toString() || ""; },
    getName() { return this.table_id ? String(this.table_id.table_number) : this.getFloatingOrderName(); },
    get_screen_data() { return this.uiState.screen_data; },
    is_empty() { return this.lines.length === 0; },
    updateSavedQuantity() {},
  };
}
function makePos(opts) {
  seq = 22;
  const orders = (opts.sample || SAMPLE.slice(0, opts.orders || 0)).map(makeOrder);
  const tableOrder = makeOrder({ table: { id: 7, table_number: 7 }, total: 300, min: 40 });
  orders.push(tableOrder);
  const pos = {
    calls: [],
    config: { id: 6, display_name: "Choco Zuma kayaşehir", cz_nav_enabled: opts.flag !== false, cz_nav_warn_min: 10, cz_nav_late_min: 20,
      module_pos_restaurant: true, module_pos_hr: true, floor_ids: [1], takeaway: opts.takeaway !== false,
      cz_cash_control: opts.cash !== false, cash_control: opts.cash !== false, use_direct_print: opts.direct !== false,
      cz_wa_desk: Boolean(opts.kakao), customer_display_type: "none", raw: {} },
    session: { id: 1, _has_cash_move_perm: true },
    user: { id: 2 },
    orders,
    selectedOrderUuid: opts.current === undefined ? null : (opts.current === "table" ? tableOrder.uuid : (orders[opts.current] || {}).uuid),
    selectedTable: opts.current === "table" ? tableOrder.table_id : null,
    mainScreen: { component: opts.screen === "floor" ? FloorScreen : ProductScreen },
    searchProductWord: "", scanning: false, isOrderTransferMode: false, floorPlanStyle: "default",
    data: { network: { offline: false, loading: false, unsyncData: [] },
      async call(model, method) { pos.calls.push(["rpc", model, method]);
        if (method === "get_direct_printer_info") return { is_hostmachine_online: opts.offline ? false : true, pos_cashdrawer: true, pending_print_jobs: pos.serverPending };
        return true; } },
    serverPending: opts.pending || 0,
    hasProductCreationAccess: false,
    cashier: { id: 11, name: opts.cashier || "Öykü Agocuk", user_id: 5, _role: "cashier" },
    czSafe: opts.safe !== false, czCheck: opts.check !== false,
    get czShowDrawerCheck() { return Boolean(this.config.cz_cash_control && this.config.cash_control && this.czCheck); },
    get czShowSafe() { return Boolean(this.config.cz_cash_control && this.czSafe); },
    async cashMove() { this.calls.push(["cashMove"]); },
    async czDrawerCheck() { this.calls.push(["czDrawerCheck"]); },
    async czOpenSafe() { this.calls.push(["czOpenSafe"]); },
    get_order() { return this.orders.find((o) => o.uuid === this.selectedOrderUuid); },
    get_open_orders() { return this.orders.filter((o) => !o.finalized && o.uiState.displayed); },
    set_order(order) { this.calls.push(["set_order", order && order.uuid]); this.selectedOrderUuid = order && order.uuid; },
    add_new_order() { this.calls.push(["add_new_order"]); const o = makeOrder({ lines: 0, min: 0 }); this.orders.push(o); this.selectedOrderUuid = o.uuid; return o; },
    showScreen(name, props) { this.calls.push(["showScreen", name]); this.mainScreen = { component: name === "FloorScreen" ? FloorScreen : ProductScreen }; if (name === "FloorScreen") { this.selectedOrderUuid = null; } },
    getTableOrders() { return []; },
    showSearchButton() { return this.mainScreen.component === ProductScreen; },
    useProxy() { return false; },
    get_cashier() { return this.cashier; },
    get_cashier_user_id() { return this.cashier.user_id; },
    set_cashier(e) { this.cashier = e; },
    showLoginScreen() { this.calls.push(["showLoginScreen"]); },
    async syncAllOrders() {},
    async refresh_printer_info() { this.calls.push(["refresh_printer_info"]); if (this.config.use_direct_print && this.direct_printer) { return await this.direct_printer.refresh_printer_info(); } return false; },
    // Kakao Hattı ✦ surface used by its navbar button
    czWa: opts.kakao ? { open: false } : null,
    czWaLevel() { return opts.kakaoLevel || "none"; }, czWaCompact() { return false; }, czWaBadge() { return opts.kakaoBadge === undefined ? 2 : opts.kakaoBadge; },
    czWaTooltip() { return "Kakao Hattı"; }, czWaToggle() { this.calls.push(["czWaToggle"]); }, czWaHidden() { return false; },
    env: { services: { renderer: {} } },
  };
  return pos;
}

// ------------------------------------------------------------------------------------------ templates
function registerAll(opts) {
  const templates = {};
  const parser = new DOMParser();
  const files = opts.withNav === false ? BASE_XML.concat(opts.kakaoInstalled === false ? [] : WA_XML)
    : opts.navFirst ? BASE_XML.concat(NAV_XML, opts.kakaoInstalled === false ? [] : WA_XML)
    : BASE_XML.concat(opts.kakaoInstalled === false ? [] : WA_XML, NAV_XML);
  for (const text of files) {
    const doc = parser.parseFromString(text, "text/xml");
    if (doc.querySelector("parsererror")) { throw new Error("XML parse error"); }
    for (const el of [...doc.documentElement.children]) {
      const name = el.getAttribute("t-name");
      const inherit = el.getAttribute("t-inherit");
      if (inherit) {
        if (el.getAttribute("t-inherit-mode") !== "extension") { throw new Error("primary inheritance not supported here: " + name); }
        if (!templates[inherit]) { throw new Error("unknown parent template " + inherit); }
        templates[inherit] = applyInheritance(templates[inherit], el, name);   // Odoo's own function
      } else {
        el.removeAttribute("t-name");
        templates[name] = el;
      }
    }
  }
  return templates;
}

async function mountBar(opts) {
  opts = opts || {};
  window.__opts = opts;
  const HAS_NAV = typeof czNavState !== "undefined";
  if (HAS_NAV) {
    czNavState.crashed = false; czNavState.guardDown = false; czNavState.open = null; czNavState.printPending = 0; czNavState.printOffline = false; czNavState.printFetched = false;
    for (const k of Object.keys(czNavState.photo)) { delete czNavState.photo[k]; }
  }
  const pos = reactive(makePos(opts));
  window.__pos = pos;
  window.__services = {
    ui: reactive({ isSmall: opts.small === "auto" ? coreIsSmall() : Boolean(opts.small) }),
    debug: { toggleWidget() {} }, dialog: { add() {}, closeAll() { pos.calls.push(["dialog.closeAll"]); } },
    notification: { add() {} }, hardware_proxy: { printer: false },
  };
  if (opts.direct !== false) {
    pos.direct_printer = new DirectPrinter({ direct_printer_id: 3, pos });
    await pos.refresh_printer_info();
  }
  // avatar: a real photo (png) or Odoo's generated SVG letter
  const PNG = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAgAAAAICAYAAADED76LAAAAFklEQVQYV2NkYGD4z4AHMI4qGFQKACXnAgHjF3YvAAAAAElFTkSuQmCC";
  window.__realFetch = window.__realFetch || window.fetch;
  window.fetch = async (url) => ({ ok: true, headers: { get: () => (opts.photo ? "image/png" : "image/svg+xml; charset=utf-8") } });
  const proto = CashierName.prototype;
  if (!window.__avatarPatched) {
    window.__avatarPatched = true;
    const desc = Object.getOwnPropertyDescriptor(proto, "avatar");
    Object.defineProperty(proto, "avatar", { configurable: true, get() { const o = window.__opts || {};
      return o.photo ? "data:image/svg+xml," + encodeURIComponent("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 40 40'><rect width='40' height='40' fill='#d8b89a'/><circle cx='20' cy='15' r='8' fill='#7a4b33'/><rect x='6' y='26' width='28' height='18' rx='9' fill='#318D85'/></svg>") : desc.get.call(this); } });
  }
  const templates = registerAll(opts);
  const xmlDoc = document.implementation.createDocument(null, "templates");
  for (const [name, el] of Object.entries(templates)) { el.setAttribute("t-name", name); xmlDoc.documentElement.appendChild(xmlDoc.importNode(el, true)); }
  class Root extends Component {
    static template = xml`<div class="pos"><Navbar/><div class="pos-content"/></div>`;
    static components = { Navbar };
  }
  const target = document.getElementById("app");
  target.innerHTML = "";
  const app = new App(Root, { templates: xmlDoc, env: { utils: { formatCurrency: (v) => new Intl.NumberFormat("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(v) + " ₺" }, debug: "" }, warnIfNoStaticProps: false, test: false });
  window.__app = app;
  await app.mount(target);
  await new Promise((r) => setTimeout(r, 60));
  return true;
}
window.mountBar = mountBar;
window.navClock = () => czNavClockInfo();
window.navState = () => czNavState;
window.unmountBar = () => { if (window.__app) { window.__app.destroy(); window.__app = null; } };
"""


def build(with_nav=True, out=OUT, as_parts=False):
    css, nav_css = build_css()
    core = "\n".join("// ---- %s\n%s" % (os.path.relpath(p, "/"), strip_module(read(p))) for p in CORE_JS)
    # cz_pos_whatsapp: only its navbar button template is exercised; its host component is a stub
    wa = "Navbar.components = { ...Navbar.components, CzWaHost: CzWaHostStub };"
    nav = "\n".join("// ---- cz_pos_navbar/%s\n%s" % (f, strip_module(read(NAV, f))) for f in NAV_JS)
    medias = re.search(r"export const MEDIAS_BREAKPOINTS = (\[[\s\S]*?\]);", read(ODOO, "web/static/src/core/ui/ui_service.js")).group(1)
    lists = "const CORE_MEDIAS = %s;\n" % medias + "const BASE_XML = [%s];\nconst NAV_XML = [%s];\nconst WA_XML = [%s];\n" % (
        ",".join(js_string(read(p)) for p in BASE_XML),
        ",".join(js_string(read(p)) for p in NAV_XML) if with_nav else "",
        ",".join(js_string(re.sub(r'<t t-name="cz_pos_whatsapp.Host">[\s\S]*?</t>\s*</templates>', "</templates>", read(p))) for p in WA_XML),
    )
    if as_parts:
        return {"css": css, "nav_css": nav_css if with_nav else "", "scripts": [
            read(HERE, "vendor", "owl.iife.min.js"), "%s\n%s\n%s" % (STUBS, core, wa),
            nav if with_nav else "/* cz_pos_navbar not installed */", "%s\n%s" % (lists, PAGE_JS)]}
    parts = [
        '<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><title>cz_pos_navbar harness</title>',
        "<style>%s</style>" % css,
        '<style id="nav-css">%s</style>' % (nav_css if with_nav else ""),
        '</head><body><div id="app"></div>',
        "<script>%s</script>" % read(HERE, "vendor", "owl.iife.min.js"),
        "<script>%s\n%s\n%s</script>" % (STUBS, core, wa),
        "<script>%s</script>" % (nav if with_nav else "/* cz_pos_navbar not installed */"),
        "<script>%s\n%s</script>" % (lists, PAGE_JS),
        "</body></html>",
    ]
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(parts))
    return out


if __name__ == "__main__":
    print(build())
    print(build(False, os.path.join(HERE, "nav_harness_base.html")))
