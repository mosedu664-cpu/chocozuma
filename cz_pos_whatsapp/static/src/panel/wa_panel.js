/** @odoo-module **/

import { Component, onMounted, onPatched, onWillUnmount, useEffect, useRef, useState } from "@odoo/owl";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { czWaRegistry } from "@cz_pos_whatsapp/stub/wa_store";
import {
    TAGS,
    avatarTone,
    dayInfo,
    displayName,
    firstName,
    fmtClock,
    fmtPhone,
    fmtWait,
    initials,
    isOffHours,
    isStale,
    isToday,
    isWaiting,
    maskPhone,
    parseUtc,
    relTime,
    sortWaiting,
    urgency,
    waitMinutes,
    windowInfo,
} from "@cz_pos_whatsapp/stub/wa_util";
import { createWaOrder, fmtMoney, orderTotal } from "./wa_order";

/**
 * Kakao Hattı ✦ panel (lazily loaded). One component that looks and behaves like the messenger the
 * cashiers already use on the shop phone: chat list → conversation → bottom sheets (quick replies,
 * draft cart "Sepete Dök").
 * Every handler goes through this.guard(): an exception shows a calm line in
 * the panel and never reaches the POS. Render errors are caught by the host.
 */

const PAY = { nakit: "Nakit", kart: "Kapıda kart", havale: "Havale/EFT" };
const ETAS = [15, 25, 35, 45];
const KALAN = [10, 15, 20, 30];
const POLL_MS = 30000;
const LIST_REFRESH_MS = 60000;
const NARROW_PX = 1024; // below this the panel is full screen; from here up it is a right-side drawer
const CLOSE_MS = 170;
const GROUP_GAP_MS = 5 * 60000;
const BOTTOM_SLACK_PX = 80; // closer than this to the end of the conversation = "at the bottom"
const WAVE_BARS = 30;
// on-screen keyboard: the panel follows the VISIBLE viewport (window.visualViewport), like a phone messenger
const KB_RATIO = 0.75; // visible height below 75 % of the full height = the keyboard is open
const KB_MIN_UNDER_NAV_PX = 380; // less room than this under the POS top bar: the panel takes the whole visible height
const KB_SETTLE_MS = 110; // quiet time after the last viewport event = the keyboard animation is over
const KB_MAX_UNDO = 2; // per keyboard transition: how often the browser's own scroll / pan is put back
/** First strong character is Arabic / Hebrew / Syriac / Thaana: the text runs right to left. */
const RTL_RE = /^[^A-Za-z\u00C0-\u024F\u0370-\u03FF\u0400-\u04FF\u0590-\u08FF\uFB1D-\uFDFF\uFE70-\uFEFC]*[\u0590-\u08FF\uFB1D-\uFDFF\uFE70-\uFEFC]/;
/** Server preview label of a media-only message → icon + the word shown in the list. */
const MEDIA = {
    "Fotoğraf": { icon: "photo", label: "Fotoğraf" },
    "Video": { icon: "video", label: "Video" },
    "Sesli mesaj": { icon: "mic", label: "Sesli mesaj" },
    "Dosya": { icon: "file", label: "Belge" },
    "Çıkartma": { icon: "photo", label: "Çıkartma" },
};
const FILTERS = ["all", "waiting", "unread", "order"];
const EMPTY = {
    all: { title: "Henüz konuşma yok", sub: "Yeni mesaj geldiğinde burada, en üstte belirir." },
    waiting: { title: "Her şey cevaplandı", sub: "Bekleyen misafir yok." },
    unread: { title: "Okunmamış mesaj yok", sub: "Yeni mesajlar burada toplanır." },
    order: { title: "Sipariş konuşması yok", sub: "Sipariş yazan misafirler burada görünür." },
    search: { title: "Sonuç yok", sub: "İsim, numara ya da mesajdan bir kelime deneyin." },
};
const BAND_LABELS = { green: "", check: "Kontrol edin", grey: "Ürün seçin" };

/** A live thread payload carries no loyalty beans: keep the ones we already know. */
function mergeThread(prev, next) {
    const out = { ...(prev || {}), ...next };
    if ((next.beans === null || next.beans === undefined) && prev && prev.beans !== undefined) {
        out.beans = prev.beans;
    }
    if (prev && (prev.seen_msg_id || 0) > (out.seen_msg_id || 0)) {
        out.seen_msg_id = prev.seen_msg_id; // mark_seen is still on its way: never show our own chat as unread
    }
    return out;
}

function trFold(s) {
    return String(s || "")
        .replace(/İ/g, "i")
        .replace(/I/g, "ı")
        .toLocaleLowerCase("tr-TR")
        .replace(/ı/g, "i")
        .normalize("NFKD")
        .replace(/[̀-ͯ]/g, "");
}

let uidSeq = 1;

export class CzWaPanel extends Component {
    static template = "cz_pos_whatsapp.Panel";
    static props = {};

    setup() {
        this.pos = usePos();
        this.waState = useState(this.pos.czWa);
        this.root = useRef("root");
        this.scroller = useRef("scroller");
        this.listEl = useRef("list");
        this.input = useRef("input");
        this.state = useState({
            view: "list",
            threads: [],
            hasMore: false,
            loadingList: false,
            search: "",
            filter: "all", // all | waiting | unread | order
            closing: false,
            online: navigator.onLine !== false,
            active: null,
            messages: [],
            hasMoreMsgs: false,
            loadingMsgs: false,
            context: null,
            text: "",
            sending: false,
            error: "",
            collision: null,
            pick: null, // {qr, kind: 'sure'|'kalan', send}
            quick: [],
            draft: null,
            toast: "",
            ctxOpen: false, // guest strip under the chat header
            menuOpen: false, // ⋮ menu of the chat header
            quickOpen: false, // quick replies bottom sheet
            quickSearch: "",
            msgMenu: null, // {id, top, left}: popover of one guest bubble
            atBottom: true,
            newBelow: 0, // guest messages that arrived while the cashier was reading older ones
            enlarged: null, // {url, label}: photo opened full size
            audio: null, // {id, playing, pct, cur, dur}
            lastSummary: null,
            // box of the panel: top / height in px. on = we follow window.visualViewport, kb = keyboard is open
            vv: { top: 56, h: 0, on: false, kb: false },
        });
        this.addressByChannel = {};
        this._stickBottom = true;
        this._forceBottom = false;
        this._slash = false;
        this._waves = new Map();
        this._audioEl = null;
        this._timers = [];
        this._kbRaf = 0;
        this._kbSettle = null;
        this._kbUndo = 0; // times the browser scroll was put back in this keyboard transition
        this._panKept = false; // the browser insists on panning: the panel follows the pan instead of undoing it
        this._touching = false;
        this._vvBox = null; // the box that is in the DOM right now
        this._taKey = "";
        this._fullH = 0;
        this._vvW = 0;
        this._scroll0 = null;
        this._msgsH = 0;
        this._msgsW = 0;
        this._msgsSH = 0;

        // Never block the first render on the network: the host re-renders every few seconds (timers),
        // and a pending onWillStart would be restarted each time, so the panel would never appear.
        onMounted(() => {
            this.guard(async () => {
                const [quick] = await Promise.all([this.rpc("quick_replies"), this.refreshList()]);
                this.state.quick = quick || [];
            });
        });
        onMounted(() => {
            this.guard(() => {
                this.rememberScroll();
                this.applyViewport(this.measureViewport());
                const want = this.wa.activeId;
                if (want) {
                    const t = this.state.threads.find((x) => x.id === want) || this.wa.threads[want];
                    if (t) {
                        this.openThread(t);
                    }
                }
            });
            this._onDocDown = (ev) => this.onDocumentPointer(ev);
            document.addEventListener("pointerdown", this._onDocDown, true);
            this._onNet = () => {
                this.state.online = navigator.onLine !== false;
            };
            window.addEventListener("online", this._onNet);
            window.addEventListener("offline", this._onNet);
            // the visible viewport (on-screen keyboard, rotation, window size); every listener is passive
            this._onVv = () => this.onViewport();
            this._onTouch = (ev) => this.onTouch(ev);
            try {
                for (const type of ["touchstart", "touchend", "touchcancel"]) {
                    this.root.el.addEventListener(type, this._onTouch, { passive: true });
                }
                window.addEventListener("resize", this._onVv);
                window.addEventListener("orientationchange", this._onVv);
                const vv = window.visualViewport;
                if (vv && vv.addEventListener) {
                    vv.addEventListener("resize", this._onVv);
                    vv.addEventListener("scroll", this._onVv);
                }
                const vk = navigator.virtualKeyboard;
                if (vk && vk.addEventListener) {
                    vk.addEventListener("geometrychange", this._onVv); // overlaysContent is never touched
                }
            } catch {
                // the panel then keeps its plain full-height box
            }
            this._timers.push(
                setInterval(() => this.guard(() => this.poll()), POLL_MS),
                setInterval(() => this.guard(() => this.refreshList(true)), LIST_REFRESH_MS)
            );
        });
        onWillUnmount(() => {
            document.removeEventListener("pointerdown", this._onDocDown, true);
            window.removeEventListener("online", this._onNet);
            window.removeEventListener("offline", this._onNet);
            try {
                window.removeEventListener("resize", this._onVv);
                window.removeEventListener("orientationchange", this._onVv);
                window.visualViewport?.removeEventListener?.("resize", this._onVv);
                window.visualViewport?.removeEventListener?.("scroll", this._onVv);
                navigator.virtualKeyboard?.removeEventListener?.("geometrychange", this._onVv);
                clearTimeout(this._kbSettle);
                cancelAnimationFrame(this._kbRaf);
                if (this._kbTouched) {
                    this.restoreScroll(); // never leave the POS page scrolled behind us
                }
            } catch {
                // ignore
            }
            clearTimeout(this._closeTimer);
            this._timers.forEach((t) => clearInterval(t));
            clearTimeout(this._toastTimer);
            clearTimeout(this._searchTimer);
            this.stopAudio();
        });
        onPatched(() => {
            const el = this.scroller.el;
            if (el && this._stickBottom) {
                el.scrollTop = el.scrollHeight;
            }
            if (el) {
                this.noteMsgsSize(el);
            }
            const ta = this.input.el;
            if (ta) {
                // the composer grows with the text (1 → 4 lines); measured only when the text or the width changed
                const key = ta.value.length + ":" + ta.clientWidth + ":" + ta.value.split("\n").length;
                if (key !== this._taKey) {
                    this._taKey = key;
                    ta.style.height = "auto";
                    ta.style.height = Math.min(ta.scrollHeight, 116) + "px";
                }
            } else {
                this._taKey = "";
            }
        });
        // live updates pushed by the store (bus, coalesced every 2 s)
        useEffect(
            () => {
                this.guard(() => this.applyLive());
            },
            () => [this.wa.rev]
        );
    }

    // ------------------------------------------------------------------ plumbing
    get wa() {
        return this.waState || this.pos.czWa;
    }
    get info() {
        return this.wa.info || {};
    }
    get now() {
        return this.wa.now;
    }

    async rpc(method, ...args) {
        try {
            const res = await this.pos.czWaRpc(method, ...args);
            if (!this.state.online && navigator.onLine !== false) {
                this.state.online = true;
            }
            return res;
        } catch (e) {
            if (navigator.onLine === false || /ConnectionLost|NetworkError|Failed to fetch/i.test(`${e?.name} ${e?.message}`)) {
                this.state.online = false;
            }
            throw e;
        }
    }

    // ------------------------------------------------------------------ header
    get online() {
        return this.state.online && navigator.onLine !== false;
    }
    get branchName() {
        return this.info.branch || this.pos.config?.name || "";
    }
    get offHours() {
        return isOffHours(this.info, this.now);
    }
    get waitingCount() {
        return this.pos.czWaBadge();
    }
    get headLevel() {
        if (!this.waitingCount) {
            return "calm";
        }
        const lvl = this.pos.czWaLevel();
        return lvl === "none" ? "fresh" : lvl;
    }
    get sendModeShort() {
        return { off: "Yalnız okuma", test: "Test modu" }[this.info.send_mode] || "";
    }
    /** Second line of the list header: branch, then at most one calm status word. */
    get headSub() {
        const bits = [this.branchName];
        if (!this.online) {
            bits.push("bağlantı yok");
        } else if (this.offHours) {
            bits.push("Kapalı");
        } else if (this.sendModeShort) {
            bits.push(this.sendModeShort);
        }
        return bits.filter(Boolean).join(" · ");
    }

    async guard(fn) {
        try {
            return await fn();
        } catch (e) {
            console.warn("cz_pos_whatsapp", e);
            const msg = e?.data?.message || e?.message || "";
            this.state.error = navigator.onLine === false
                ? "İnternet bağlantısı yok. Satış etkilenmedi; bağlantı gelince tekrar deneyin."
                : `Bir sorun oldu, satış etkilenmedi.${msg ? " (" + String(msg).slice(0, 140) + ")" : ""}`;
            return undefined;
        }
    }

    h(fn) {
        // template helper: () => this.h(() => ...) — keeps every click inside the guard
        return this.guard(fn);
    }

    toast(text) {
        this.state.toast = text;
        clearTimeout(this._toastTimer);
        this._toastTimer = setTimeout(() => (this.state.toast = ""), 1800);
    }

    // ------------------------------------------------------------------ on-screen keyboard / visible viewport
    /**
     * Where the panel may sit: the part of the screen that is really visible. With an on-screen keyboard the
     * browser shrinks and/or pans window.visualViewport and scrolls the page to show the focused field; a
     * position: fixed box does not follow by itself (header and messages end up off-screen). So the panel is
     * given top + height of the visible area, and the page scroll is put back.
     * Returns {top, h, on, kb}. Without visualViewport: on = false and the old box (top … bottom: 0) is kept.
     */
    measureViewport() {
        const inner = window.innerHeight || document.documentElement.clientHeight || 0;
        const width = window.innerWidth || 0;
        let base = 0;
        if (width >= NARROW_PX) {
            const bar = document.querySelector(".pos-topheader");
            base = bar ? Math.max(0, Math.round(bar.getBoundingClientRect().bottom)) : 0;
        }
        const vv = window.visualViewport;
        const scale = vv && typeof vv.scale === "number" ? vv.scale : 1;
        const on = Boolean(vv && vv.height > 0 && Math.abs(scale - 1) < 0.02);
        let vvTop = 0;
        let vvH = inner;
        if (on) {
            vvTop = Math.max(0, vv.offsetTop || 0);
            vvH = vv.height;
        }
        // Chromium VirtualKeyboard API: only when the keyboard overlays the page without shrinking the viewport
        let inset = 0;
        try {
            const kbH = navigator.virtualKeyboard?.boundingRect?.height || 0;
            if (kbH > 0 && vvTop + vvH > inner - kbH + 1) {
                inset = Math.min(kbH, vvTop + vvH - (inner - kbH));
            }
        } catch {
            inset = 0;
        }
        // full height to compare with: old Android shrinks the whole layout, so remember it while typing
        if (width !== this._vvW) {
            this._vvW = width; // rotation or another window size: start again
            this._fullH = 0;
        }
        const editing = this.isEditable(document.activeElement);
        this._fullH = editing ? Math.max(this._fullH, inner) : inner;
        const visible = vvH - inset;
        const kb = inset > 0 || (this._fullH > 0 && visible < this._fullH * KB_RATIO);
        // A pan (iOS: visualViewport.offsetTop > 0) is normally undone by us, so the box is computed as if it
        // were already gone; only when the browser insists (this._panKept) does the box follow the pan.
        const pan = this._panKept ? vvTop : 0;
        let top = Math.max(base, pan);
        const bottom = pan + visible;
        if (kb && bottom - top < KB_MIN_UNDER_NAV_PX) {
            top = pan; // very little room: cover the POS top bar while typing
        }
        return { top: Math.round(top), h: Math.max(120, Math.floor(bottom - Math.round(top))), on, kb, w: width };
    }
    /**
     * Put a box in the DOM, now. The two CSS variables and the two classes are written on the element in the
     * same frame as the measurement (an Owl re-render would only reach the DOM one frame later, i.e. after the
     * browser has already drawn the keyboard over the composer); the state gets the same values, so the next
     * render writes nothing new. Returns true when the keyboard state changed.
     */
    applyViewport(next) {
        const cur = this._vvBox || this.state.vv;
        const kbChanged = next.kb !== cur.kb;
        const same = this._vvBox && next.top === cur.top && next.h === cur.h && next.on === cur.on && !kbChanged;
        this._vvBox = next;
        if (same) {
            if (next.w !== cur.w && !this._touching) {
                this.pinBottom(); // another width re-wraps every bubble
            }
            return false;
        }
        const el = this.root.el;
        if (el) {
            el.style.setProperty("--czwa-vv-top", next.top + "px");
            if (next.on && next.h) {
                el.style.setProperty("--czwa-vv-h", next.h + "px");
            } else {
                el.style.removeProperty("--czwa-vv-h");
            }
            el.classList.toggle("cz-wa-vv", next.on);
            el.classList.toggle("cz-wa-kb", next.kb);
        }
        const st = this.state.vv;
        if (next.top !== st.top || next.h !== st.h || next.on !== st.on || next.kb !== st.kb) {
            this.state.vv = { top: next.top, h: next.h, on: next.on, kb: next.kb };
        }
        if (!this._touching) {
            this.pinBottom(); // same frame: the list got shorter, the newest message stays in view
        }
        return kbChanged;
    }
    get rootStyle() {
        const v = this.state.vv;
        return `--czwa-vv-top:${v.top}px;` + (v.on && v.h ? `--czwa-vv-h:${v.h}px;` : "");
    }
    isEditable(el) {
        if (!el || !el.tagName) {
            return false;
        }
        return el.tagName === "TEXTAREA" || el.isContentEditable === true ||
            (el.tagName === "INPUT" && !/^(button|checkbox|radio|range|file|submit|reset|color|image)$/i.test(el.type || ""));
    }
    /** true while the cashier types in one of OUR fields */
    get typingHere() {
        const el = document.activeElement;
        return Boolean(this.root.el && el && this.root.el.contains(el) && this.isEditable(el));
    }
    /** Scroll positions of the page and of our ancestors before any keyboard came up. */
    rememberScroll() {
        const els = [];
        try {
            for (let el = this.root.el?.parentElement; el; el = el.parentElement) {
                els.push([el, el.scrollTop, el.scrollLeft]);
            }
        } catch {
            // ignore
        }
        this._scroll0 = { x: window.scrollX || 0, y: window.scrollY || 0, els };
    }
    /** Did the browser scroll the page or pan the visible viewport to reveal the focused field? */
    browserMoved() {
        const s = this._scroll0;
        if (!s) {
            return false;
        }
        try {
            if (!this._panKept && (window.visualViewport?.offsetTop || 0) > 0.5) {
                return true; // iOS pans without a page scroll
            }
            if (Math.abs((window.scrollX || 0) - s.x) > 0.5 || Math.abs((window.scrollY || 0) - s.y) > 0.5) {
                return true;
            }
            return s.els.some(([el, top, left]) => el.scrollTop !== top || el.scrollLeft !== left);
        } catch {
            return false;
        }
    }
    /** Undo the scroll the browser did to reveal the focused field: the panel already sits in the visible area. */
    restoreScroll() {
        const s = this._scroll0;
        if (!s) {
            return;
        }
        try {
            const panned = (window.visualViewport?.offsetTop || 0) > 0.5; // iOS pans without a page scroll
            if (panned || (window.scrollX || 0) !== s.x || (window.scrollY || 0) !== s.y) {
                window.scrollTo(s.x, s.y);
            }
            for (const [el, top, left] of s.els) {
                if (el.scrollTop !== top) {
                    el.scrollTop = top;
                }
                if (el.scrollLeft !== left) {
                    el.scrollLeft = left;
                }
            }
        } catch {
            // ignore
        }
    }
    /** The focused field of a bottom sheet / the list stays inside its own scrolling area. */
    revealFocused() {
        try {
            const el = document.activeElement;
            if (!this.typingHere || el === this.input.el) {
                return;
            }
            const box = el.closest(".cz-wa-sheet-body");
            if (!box) {
                return;
            }
            const r = el.getBoundingClientRect();
            const b = box.getBoundingClientRect();
            if (r.bottom > b.bottom - 8) {
                box.scrollTop += r.bottom - b.bottom + 8;
            } else if (r.top < b.top + 8) {
                box.scrollTop -= b.top + 8 - r.top;
            }
        } catch {
            // ignore
        }
    }
    pinBottom() {
        const el = this.scroller.el;
        if (el && this._stickBottom && el.scrollHeight - el.scrollTop - el.clientHeight > 0.5) {
            el.scrollTop = el.scrollHeight;
        }
        if (el) {
            this.noteMsgsSize(el);
        }
    }
    /**
     * Viewport events (visualViewport resize / scroll, window resize, rotation, virtualKeyboard geometry,
     * focus in / out of one of our fields) only ASK for work; the work is done
     *   - at most once per animation frame (viewportFrame): a smaller visible area or another screen width is
     *     applied at once, so the composer is never under the keyboard;
     *   - once the events have stopped for KB_SETTLE_MS (viewportSettled): everything else — a larger visible
     *     area (keyboard closing), the browser's own scroll / pan, the focused field of a sheet.
     * iOS sends a burst of visualViewport `scroll` events while it slides the keyboard in and pans the page.
     * Answering each of them with a new box and a window.scrollTo (as 18.0.1.1.2 did) made the panel shake.
     */
    scheduleViewport() {
        if (!this._kbRaf) {
            this._kbRaf = requestAnimationFrame(() => {
                this._kbRaf = 0;
                this.viewportFrame();
            });
        }
        clearTimeout(this._kbSettle);
        this._kbSettle = setTimeout(() => this.viewportSettled(), KB_SETTLE_MS);
    }
    viewportFrame() {
        try {
            const next = this.measureViewport();
            const cur = this._vvBox;
            const urgent = !cur || next.w !== cur.w || next.on !== cur.on || next.top + next.h < cur.top + cur.h - 0.5;
            if (!urgent) {
                return;
            }
            const kbChanged = this.applyViewport(next);
            if (kbChanged) {
                this._kbUndo = 0;
            }
            // Geometry first, THEN the page: the field is now above the keyboard, so the browser has no reason
            // left to scroll or pan again (the other order is what started the tug of war).
            this.undoBrowserMove();
        } catch (e) {
            console.warn("cz_pos_whatsapp: viewport", e);
        }
    }
    /** Put the page back where it was; a bounded number of times, then the pan is accepted and followed. */
    undoBrowserMove() {
        if (!(this.typingHere || this._kbTouched || (this._vvBox && this._vvBox.kb))) {
            return;
        }
        if (!this.browserMoved()) {
            return;
        }
        this._kbTouched = true;
        if (this._kbUndo < KB_MAX_UNDO) {
            this._kbUndo += 1;
            this.restoreScroll();
            this.scheduleViewport(); // look once more when things are quiet: did the browser accept it?
        } else if (!this._panKept && (window.visualViewport?.offsetTop || 0) > 0.5) {
            this._panKept = true; // the browser wants its pan: sit inside the panned area instead of fighting
            this.applyViewport(this.measureViewport());
        }
    }
    viewportSettled() {
        try {
            this._kbSettle = null;
            if (this._panKept && (window.visualViewport?.offsetTop || 0) <= 0.5) {
                this._panKept = false;
            }
            const kbChanged = this.applyViewport(this.measureViewport());
            const typing = this.typingHere;
            if (kbChanged) {
                this._kbUndo = 0;
            }
            if (typing || this._kbTouched || this._vvBox.kb) {
                this._kbTouched = true;
                this.undoBrowserMove();
            }
            if (!this._vvBox.kb && !typing) {
                if (this._kbTouched && this.browserMoved()) {
                    this.restoreScroll(); // the keyboard is gone: never leave the POS page scrolled behind us
                }
                this._kbTouched = false;
                this._kbUndo = 0;
            }
            if (this._touching) {
                this._pinLater = true; // never move the list under the cashier's finger
            } else {
                this.pinBottom();
                this.revealFocused();
            }
        } catch (e) {
            console.warn("cz_pos_whatsapp: viewport", e);
        }
    }
    onViewport() {
        this.scheduleViewport();
    }
    onTouch(ev) {
        try {
            this._touching = ev.type === "touchstart" || (ev.touches && ev.touches.length > 0);
            if (!this._touching && this._pinLater) {
                this._pinLater = false;
                this.scheduleViewport();
            }
        } catch {
            this._touching = false;
        }
    }
    onFocusIn(ev) {
        try {
            if (this.isEditable(ev.target)) {
                this._kbUndo = 0;
                this.scheduleViewport();
            }
        } catch {
            // ignore
        }
    }
    onFocusOut(ev) {
        try {
            if (this.isEditable(ev.target)) {
                this._kbUndo = 0;
                this.scheduleViewport(); // the keyboard goes away: the page must not stay scrolled
            }
        } catch {
            // ignore
        }
    }
    /**
     * Tapping the send button (or the rim of the message row) must not take the focus out of the message box:
     * the keyboard stays open between messages, like on the phone. ⚡ is left alone (its sheet wants the room).
     */
    keepFocus(ev) {
        try {
            const t = ev.target;
            if (document.activeElement === this.input.el && t !== this.input.el && !t.closest?.(".cz-wa-quickbtn")) {
                ev.preventDefault();
            }
        } catch {
            // ignore
        }
    }
    showModeHint() {
        if (this.sendModeLine) {
            this.toast(this.sendModeLine);
        }
    }

    stopKeys(ev) {
        // keystrokes typed in the panel must never reach the POS numpad, barcode reader or hotkeys
        ev.stopPropagation();
    }

    onKeydown(ev) {
        ev.stopPropagation();
        // Enter sends (Shift+Enter = new line); never while an IME / word suggestion is being composed
        if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing && ev.keyCode !== 229 && ev.target === this.input.el) {
            ev.preventDefault();
            this.h(() => {
                if (this._slash && this.state.quickOpen) {
                    const first = this.quickRows[0];
                    return first ? this.pickQuick(first) : undefined;
                }
                return this.sendText();
            });
        }
        if (ev.key === "Escape") {
            this.h(() => {
                if (!this.closeOverlay() && !this.state.draft) {
                    this.close();
                }
            });
        }
    }

    /** Close the topmost small overlay (photo, menus, quick replies). true = something was closed. */
    closeOverlay() {
        const st = this.state;
        if (st.enlarged) {
            st.enlarged = null;
            return true;
        }
        if (st.msgMenu || st.menuOpen) {
            st.msgMenu = null;
            st.menuOpen = false;
            return true;
        }
        if (st.quickOpen) {
            this.closeQuick();
            return true;
        }
        return false;
    }

    onDocumentPointer(ev) {
        try {
            const t = ev.target;
            if (!this.root.el || this.root.el.contains(t) || window.innerWidth < NARROW_PX) {
                return;
            }
            if (t.closest?.(".cz-wa-navbtn, .cz-wa-fab, .cz-wa-edge, .modal, .o_dialog, .o_notification_manager, .o-dropdown--menu, .popover")) {
                return;
            }
            this.close();
        } catch {
            // ignore
        }
    }

    close() {
        if (this.state.closing) {
            return;
        }
        let reduce = false;
        try {
            reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
        } catch {
            reduce = false;
        }
        if (reduce) {
            this.pos.czWaClose();
            return;
        }
        // let the drawer slide out, then unmount
        this.state.closing = true;
        this._closeTimer = setTimeout(() => this.pos.czWaClose(), CLOSE_MS);
    }

    // ------------------------------------------------------------------ list
    async refreshList(silent = false) {
        if (!silent) {
            this.state.loadingList = true;
        }
        try {
            const res = await this.rpc("list_threads", this.state.search ? "all" : "active", this.state.search, 0, 80);
            this.state.threads = res?.threads || [];
            this.state.hasMore = Boolean(res?.has_more);
            if (res?.counts) {
                this.wa.counts = res.counts;
            }
            const now = Date.now();
            for (const t of this.state.threads) {
                if (isWaiting(t, now)) {
                    this.wa.threads[t.id] = t;
                } else if (this.wa.threads[t.id]) {
                    this.wa.threads[t.id] = t; // answered / window closed meanwhile: the badge follows
                }
            }
        } finally {
            this.state.loadingList = false;
        }
    }

    applyLive() {
        const changed = this.wa.changed || {};
        const ids = Object.keys(changed).map(Number);
        if (!ids.length) {
            return;
        }
        for (const id of ids) {
            const t = this.wa.threads[id];
            if (!t) {
                continue;
            }
            const i = this.state.threads.findIndex((x) => x.id === id);
            if (i >= 0) {
                this.state.threads[i] = mergeThread(this.state.threads[i], t);
            } else if (!this.state.search) {
                this.state.threads.unshift(t);
            }
            if (this.state.active && this.state.active.id === id) {
                this.state.active = mergeThread(this.state.active, t);
                this.loadMessages(true);
            }
            delete changed[id];
        }
    }

    async poll() {
        // only when the bus seems down (the store gets live pushes otherwise)
        if (this.wa.busOk) {
            return;
        }
        await this.pos.czWaSync();
        await this.refreshList(true);
        if (this.state.view === "chat" && this.state.active) {
            await this.loadMessages(true);
        }
    }

    onSearch(ev) {
        this.state.search = ev.target.value;
        clearTimeout(this._searchTimer);
        this._searchTimer = setTimeout(() => this.guard(() => this.refreshList()), 350);
    }
    clearSearch() {
        this.state.search = "";
        clearTimeout(this._searchTimer);
        return this.refreshList();
    }
    setFilter(code) {
        this.state.filter = FILTERS.includes(code) ? code : "all";
        try {
            if (this.listEl.el) {
                this.listEl.el.scrollTop = 0;
            }
        } catch {
            // ignore
        }
    }

    /** «Bekleyen»: only guests who are really waiting now (recent, not a closer), most urgent first. */
    get waiting() {
        const now = this.now;
        return sortWaiting(
            this.state.threads.filter((t) => isWaiting(t, now)),
            now,
            this.info
        );
    }
    /** Everybody else, newest first — answered, closed and old threads look like ordinary read chats. */
    get restRows() {
        const now = this.now;
        return this.state.threads
            .filter((t) => !isWaiting(t, now))
            .sort((a, b) => parseUtc(b.last_activity_at) - parseUtc(a.last_activity_at));
    }
    /** One list like a messenger: waiting guests pinned on top, then newest first; the pill only filters it. */
    get rows() {
        const f = this.state.filter;
        if (f === "waiting") {
            return this.waiting;
        }
        const all = [...this.waiting, ...this.restRows];
        if (f === "unread") {
            return all.filter((t) => this.rowUnread(t));
        }
        if (f === "order") {
            return all.filter((t) => this.rowIsOrder(t));
        }
        return all;
    }
    get pills() {
        const n = this.waiting.length;
        return [
            { code: "all", label: "Tümü", count: 0, level: "" },
            { code: "waiting", label: "Bekleyen", count: n, level: n ? this.headLevel : "" },
            { code: "unread", label: "Okunmamış", count: 0, level: "" },
            { code: "order", label: "Sipariş", count: 0, level: "" },
        ];
    }
    get emptyState() {
        return this.state.search ? EMPTY.search : EMPTY[this.state.filter] || EMPTY.all;
    }

    // per-row view helpers
    rowName(t) {
        return displayName(t);
    }
    rowInitials(t) {
        return initials(t);
    }
    rowTone(t) {
        return avatarTone(t);
    }
    /** "" | off | hold | fresh | amber | red */
    rowUrgency(t) {
        return urgency(t, this.now, this.info);
    }
    rowIsStale(t) {
        return isStale(t, this.now);
    }
    rowIsOrder(t) {
        return Boolean(t && ((t.tags || []).includes("siparis") || t.intent === "siparis" || t.stage === "sipariste"));
    }
    rowUnread(t) {
        return Boolean(
            t && t.last_dir === "in" && (t.last_in_msg_id || 0) > (t.seen_msg_id || 0) && !isStale(t, this.now) &&
                isToday(t.last_in_at, this.now)
        );
    }
    /** Number in the round badge: guest messages not opened at this desk yet (at least 1 when unread). */
    rowBadge(t) {
        if (!this.rowUnread(t)) {
            return "";
        }
        return String(Math.max(1, Math.min(99, Number(t.unread) || 0)));
    }
    rowClass(t, urg) {
        const cls = [];
        if (urg) {
            cls.push("cz-wa-row-wait", `cz-wa-lvl-${urg}`);
        }
        if (this.rowUnread(t)) {
            cls.push("cz-wa-row-unread");
        }
        return cls.join(" ");
    }
    rowTimer(t) {
        if (!isWaiting(t, this.now)) {
            return "";
        }
        if (isOffHours(this.info, this.now)) {
            return "Açılışta";
        }
        return fmtWait(waitMinutes(t, this.now, this.info));
    }
    /** The time slot of a row: how long the guest has been waiting, else the time of the last message. */
    rowTime(t, urg) {
        if (urg) {
            return this.rowTimer(t);
        }
        // never «24 dk» here: minutes in this slot always mean "waiting"
        return isToday(t.last_activity_at, this.now) ? fmtClock(t.last_activity_at) : relTime(t.last_activity_at, this.now);
    }
    /** Second line: our last message with its tick, or the guest's (a media word gets its small icon). */
    rowPreview(t) {
        const ours = t.last_dir === "out" && Boolean(t.out_preview);
        const text = ours ? t.out_preview : t.preview || "";
        const media = MEDIA[text];
        return {
            tick: ours ? this.stateTick(t.last_out_state) : null,
            icon: media ? media.icon : "",
            text: media ? media.label : text,
        };
    }
    /** {icon, cls} of a delivery state: one grey tick = sent, two grey = delivered, two blue = read. */
    stateTick(state) {
        if (state === "read" || state === "replied") {
            return { icon: "tick2", cls: "cz-wa-tick-read", label: "Okundu" };
        }
        if (state === "delivered" || state === "received") {
            return { icon: "tick2", cls: "", label: "İletildi" };
        }
        if (state === "error" || state === "bounced" || state === "cancel") {
            return { icon: "alert", cls: "cz-wa-tick-err", label: "Gönderilemedi" };
        }
        if (state === "outgoing") {
            return { icon: "clock", cls: "", label: "Gönderiliyor" };
        }
        return { icon: "tick1", cls: "", label: "Gönderildi" };
    }

    // ------------------------------------------------------------------ conversation
    async openThread(t) {
        this.stopAudio();
        this.state.view = "chat";
        this.state.active = { ...t };
        this.state.messages = [];
        this.state.context = null;
        this.state.draft = null;
        this.state.text = "";
        this.state.error = "";
        this.state.collision = null;
        this.state.pick = null;
        this.state.ctxOpen = false;
        this.state.menuOpen = false;
        this.state.quickOpen = false;
        this.state.quickSearch = "";
        this.state.msgMenu = null;
        this.state.atBottom = true;
        this.state.newBelow = 0;
        this.state.enlarged = null;
        this.state.lastSummary = null;
        this.wa.activeId = t.id;
        this._chipId = false;
        this._slash = false;
        this._stickBottom = true;
        this._animAfter = Infinity; // history never animates; only messages that arrive while open do
        await Promise.all([this.loadMessages(), this.loadContext()]);
    }

    backToList() {
        this.stopAudio();
        this.state.view = "list";
        this.state.active = null;
        this.state.draft = null;
        this.state.menuOpen = false;
        this.state.quickOpen = false;
        this.state.msgMenu = null;
        this.state.enlarged = null;
        this.state.pick = null;
        this.wa.activeId = null;
        this.refreshList(true).catch(() => {});
    }

    async loadMessages(newOnly = false) {
        const active = this.state.active;
        if (!active) {
            return;
        }
        this.state.loadingMsgs = !newOnly;
        try {
            const res = await this.rpc("read_messages", active.id, 0, 40);
            if (!this.state.active || this.state.active.id !== active.id) {
                return;
            }
            const el = this.scroller.el;
            this._stickBottom =
                this._forceBottom || !el || el.scrollHeight - el.scrollTop - el.clientHeight < BOTTOM_SLACK_PX;
            this._forceBottom = false;
            const byId = new Map(this.state.messages.map((m) => [m.id, m]));
            let fresh = 0;
            for (const m of res.messages || []) {
                if (newOnly && m.dir === "in" && !byId.has(m.id)) {
                    fresh++;
                }
                byId.set(m.id, m);
            }
            // the phone's real order (WhatsApp time), not arrival order: a reply typed on the phone can arrive first
            this.state.messages = [...byId.values()].sort(
                (a, b) => parseUtc(a.date) - parseUtc(b.date) || a.id - b.id
            );
            if (fresh && !this._stickBottom) {
                this.state.newBelow += fresh; // the cashier is reading older messages: do not move, show «↓ n»
            }
            if (!newOnly) {
                this.state.hasMoreMsgs = Boolean(res.has_more);
            }
            if (this._animAfter === Infinity) {
                const lastMsg = this.state.messages[this.state.messages.length - 1];
                this._animAfter = lastMsg ? lastMsg.id : 0;
            }
            if (res.thread) {
                this.state.active = mergeThread(this.state.active, res.thread);
                this.wa.threads[res.thread.id] = res.thread;
                const i = this.state.threads.findIndex((x) => x.id === res.thread.id);
                if (i >= 0) {
                    this.state.threads[i] = mergeThread(this.state.threads[i], res.thread);
                }
            }
            const last = this.state.messages[this.state.messages.length - 1];
            if (last) {
                this.rpc("mark_seen", active.id, last.id).catch(() => {});
                // the unread badge goes away at once, without waiting for the next list refresh
                this.state.active.seen_msg_id = Math.max(this.state.active.seen_msg_id || 0, last.id);
                this.state.active.unread = 0;
                const row = this.state.threads.find((x) => x.id === active.id);
                if (row) {
                    row.seen_msg_id = Math.max(row.seen_msg_id || 0, last.id);
                    row.unread = 0;
                }
            }
        } finally {
            this.state.loadingMsgs = false;
        }
    }

    async loadOlder() {
        const first = this.state.messages[0];
        if (!first || !this.state.active) {
            return;
        }
        this._stickBottom = false;
        const res = await this.rpc("read_messages", this.state.active.id, first.id, 40);
        this.state.messages = [...(res.messages || []), ...this.state.messages];
        this.state.hasMoreMsgs = Boolean(res.has_more);
    }

    async loadContext() {
        const active = this.state.active;
        if (!active) {
            return;
        }
        try {
            const ctx = await this.rpc("guest_context", active.id);
            if (this.state.active && this.state.active.id === active.id) {
                this.state.context = ctx;
            }
        } catch {
            this.state.context = { member: false, orders: [] };
        }
    }

    async setStage(stage) {
        this.state.menuOpen = false;
        const t = await this.rpc("set_stage", this.state.active.id, stage);
        if (t) {
            this.state.active = mergeThread(this.state.active, t);
            this.wa.threads[t.id] = t;
            this.toast(stage === "tamam" ? "Çözüldü ✦" : "Listeden çıkarıldı");
            this.backToList();
        }
    }

    toggleMenu() {
        this.state.msgMenu = null;
        this.state.menuOpen = !this.state.menuOpen;
    }
    toggleCtx() {
        this.state.ctxOpen = !this.state.ctxOpen;
    }

    /** Chat header: the name, or the full number when we have no name (then the sub-line does not repeat it). */
    get hasName() {
        return Boolean(firstName(this.state.active));
    }
    get headerName() {
        return this.hasName ? displayName(this.state.active) : fmtPhone(this.state.active?.phone) || displayName(this.state.active);
    }
    get headerPhone() {
        return fmtPhone(this.state.active?.phone);
    }
    get activeWindow() {
        return windowInfo(this.state.active?.valid_until, this.now);
    }
    /** Sub-line of the chat header, after the phone: «pencere açık 23 sa» / «pencere kapanıyor · 40 dk» / «pencere kapandı». */
    get windowLine() {
        const w = this.activeWindow;
        if (w.closed) {
            return "pencere kapandı";
        }
        if (w.cls === "closing") {
            return `pencere kapanıyor · ${w.label.replace(/^Pencere\s+/, "")}`;
        }
        return `pencere açık ${w.label}`;
    }
    get activeTags() {
        return (this.state.active?.tags || []).filter((code) => TAGS[code]).map((code) => ({ code, ...TAGS[code] }));
    }
    /** {beans, text} for the Kakao Hazinesi line, or null when the guest is not a member. */
    get loyalty() {
        const m = this.state.context?.member;
        if (!m) {
            return null;
        }
        if (m.rewards?.length) {
            const r = m.rewards[0];
            return { beans: m.beans, text: `${m.rewards.length} açık hediye: ${r.dish || r.gift} (…${r.last4})` };
        }
        return { beans: m.beans, text: `${m.next_dish ? m.next_dish + " için " : "Sıradaki hediyeye "}${m.left} kaldı` };
    }
    get lastOrder() {
        const o = this.state.context?.orders?.[0];
        if (!o) {
            return null;
        }
        const when = o.days === 0 ? "bugün" : o.days === 1 ? "dün" : `${o.days} gün önce`;
        return { when, items: o.items || "" };
    }
    /** The one slim strip under the chat header: «✦ 3 tane · Son sipariş 3 gün önce · Sipariş». "" = hidden. */
    get ctxSummary() {
        const bits = [];
        const l = this.loyalty;
        if (l) {
            bits.push(`✦ ${l.beans} tane`);
            if (this.gift) {
                bits.push("hediyesi var");
            }
        }
        const o = this.lastOrder;
        if (o) {
            bits.push(`Son sipariş ${o.when}`);
        }
        if (this.state.active?.stage === "sipariste") {
            bits.push("Siparişte");
        } else if (this.activeTags.length) {
            bits.push(bits.length ? this.activeTags[0].label : `Konu: ${this.activeTags.map((t) => t.label).join(", ")}`);
        }
        return bits.join(" · ");
    }
    get canExplain() {
        return Boolean(this.state.context && !this.state.context.member && this.systemReply("kakao"));
    }
    /** Small pill in the chat header instead of a whole row above the message box. */
    get modePill() {
        return { off: "SALT OKUNUR", test: "TEST" }[this.info.send_mode] || "";
    }
    get sendModeLine() {
        const mode = this.info.send_mode;
        if (mode === "off") {
            return "Yalnız okuma: gönderim kapalı.";
        }
        if (mode === "test") {
            return "Test modu: cevaplar yalnız test numaralarına gider.";
        }
        return "";
    }

    /**
     * The conversation as the phone shows it: day pills («Bugün», «Dün», «28 Kasım»), small centred notes
     * when somebody else starts answering («Kasadan yanıtlandı · Ayşe») and grouped bubbles
     * (first = first bubble of a run, it gets the tail; last = last one, more room under it).
     */
    get chatItems() {
        const out = [];
        const msgs = this.state.messages;
        const now = this.now;
        let prev = null;
        let prevDay = "";
        let prevOut = "";
        for (let i = 0; i < msgs.length; i++) {
            const m = msgs[i];
            const day = dayInfo(m.date, now);
            const newDay = day.key !== prevDay;
            if (newDay && day.key) {
                out.push({ key: `d-${day.key}`, day: day.label });
                prevDay = day.key;
                prevOut = "";
            }
            const same = (a, b) =>
                a && b && a.dir === b.dir && a.kind === b.kind && (a.label || "") === (b.label || "") &&
                Math.abs(parseUtc(b.date) - parseUtc(a.date)) < GROUP_GAP_MS;
            const next = msgs[i + 1];
            const nextSameDay = next && dayInfo(next.date, now).key === day.key;
            const first = newDay || !same(prev, m);
            if (m.dir !== "in") {
                const who = `${m.kind}|${m.label || ""}`;
                const note = who !== prevOut ? this.outNote(m) : "";
                if (note) {
                    out.push({ key: `n-${m.id}`, note });
                }
                prevOut = who;
            }
            out.push({ key: m.id, m, first, last: !(nextSameDay && same(m, next)) });
            prev = m;
        }
        return out;
    }
    /** Centred note above our bubbles when the sender changes. The shop phone gets only a tiny glyph. */
    outNote(m) {
        if (m.kind === "pos") {
            return `Kasadan yanıtlandı${m.label ? " · " + m.label : ""}`;
        }
        if (m.kind === "auto") {
            return "Otomatik mesaj";
        }
        if (m.kind === "odoo") {
            return `Odoo'dan yanıtlandı${m.label ? " · " + m.label : ""}`;
        }
        return "";
    }
    msgClass(m, it) {
        const cls = [m.dir === "in" ? "cz-wa-in" : "cz-wa-out"];
        if (it?.first) {
            cls.push("cz-wa-first");
        }
        if (it?.last) {
            cls.push("cz-wa-last");
        }
        if (m.id > (this._animAfter ?? Infinity)) {
            cls.push("cz-wa-new");
        }
        if (m.wa_state === "error") {
            cls.push("cz-wa-failed");
        }
        if (this.mediaOnly(m)) {
            cls.push("cz-wa-mediaonly");
        }
        if (this.isRtl(m.text)) {
            cls.push("cz-wa-rtl"); // Arabic / Hebrew guest text: the time gets its own line under it
        }
        if (this.state.msgMenu && this.state.msgMenu.id === m.id) {
            cls.push("cz-wa-picked");
        }
        return cls.join(" ");
    }
    mediaOnly(m) {
        const atts = m.attachments || [];
        return !m.text && atts.length > 0 && atts.every((a) => a.kind === "image" || a.kind === "video" || a.kind === "sticker");
    }
    msgTime(m) {
        return fmtClock(m.date);
    }
    /** Room kept at the end of the last text line for the time (+ phone glyph, + tick). */
    /** Right-to-left text (first strong character is Arabic / Hebrew…)? Same rule as the browser's dir="auto". */
    isRtl(text) {
        return RTL_RE.test(String(text || ""));
    }
    spClass(m) {
        if (m.dir === "in") {
            return "cz-wa-sp-in";
        }
        return m.kind === "phone" ? "cz-wa-sp-phone" : "cz-wa-sp-out";
    }
    msgTick(m) {
        return m.dir === "in" ? null : this.stateTick(m.wa_state);
    }
    fileLabel(att) {
        const label = att.label === "Dosya" ? "Belge" : att.label || "Belge";
        return att.name ? `${label} · ${att.name}` : label;
    }
    bandLabel(band) {
        return BAND_LABELS[band] ?? BAND_LABELS.grey;
    }

    // --- bubble menu («Sepete ekle», «Adres olarak kaydet»): tap, long press or the small arrow
    canMsgMenu(m) {
        return Boolean(m && m.dir === "in" && m.text);
    }
    onBubbleTap(m, ev) {
        if (this.state.msgMenu) {
            this.state.msgMenu = null;
            return;
        }
        if (this.canMsgMenu(m)) {
            this.openMsgMenu(m, ev);
        }
    }
    onBubbleMenu(m, ev) {
        // long press on a touch screen / right click with a mouse
        if (this.canMsgMenu(m)) {
            ev.preventDefault();
            this.openMsgMenu(m, ev);
        }
    }
    openMsgMenu(m, ev) {
        const MENU_W = 236;
        const MENU_H = 112;
        let top = 120;
        let left = 12;
        try {
            const bubble = ev.currentTarget.closest(".cz-wa-bubble") || ev.currentTarget;
            const b = bubble.getBoundingClientRect();
            const r = this.root.el.getBoundingClientRect();
            top = b.bottom - r.top + 6;
            if (top + MENU_H > r.height - 8) {
                top = Math.max(8, b.top - r.top - MENU_H - 6);
            }
            left = Math.max(8, Math.min(b.left - r.left, r.width - MENU_W - 8));
        } catch {
            // keep the default position
        }
        this.state.menuOpen = false;
        this.state.msgMenu = { id: m.id, top: Math.round(top), left: Math.round(left) };
    }
    get menuMsg() {
        const id = this.state.msgMenu?.id;
        return id ? this.state.messages.find((m) => m.id === id) : null;
    }

    saveAddress(m) {
        this.state.msgMenu = null;
        if (!this.state.active || !m) {
            return;
        }
        this.addressByChannel[this.state.active.id] = m.text;
        if (this.state.draft) {
            this.state.draft.address = m.text;
        }
        this.toast("Adres not alındı ✦");
    }

    retry(m) {
        this.state.text = m.text || "";
        this.focusInput();
    }

    // --- scrolling: stay at the newest message; «↓ n» when the cashier reads older ones
    onMsgsScroll() {
        try {
            const el = this.scroller.el;
            if (!el) {
                return;
            }
            let atBottom = el.scrollHeight - el.scrollTop - el.clientHeight < BOTTOM_SLACK_PX;
            // the box or its content changed size (keyboard, rotation, drawer ↔ full screen re-wrapping the text):
            // a scroll event that comes with it is the browser re-anchoring, not the cashier scrolling up
            const resized = Boolean(this._msgsH) &&
                (el.clientHeight !== this._msgsH || el.clientWidth !== this._msgsW || el.scrollHeight !== this._msgsSH);
            this.noteMsgsSize(el);
            if (resized && this._stickBottom && !atBottom) {
                // not the cashier scrolling up: stay at the newest message
                el.scrollTop = el.scrollHeight;
                atBottom = true;
            }
            this._stickBottom = atBottom;
            if (atBottom !== this.state.atBottom) {
                this.state.atBottom = atBottom;
            }
            if (atBottom && this.state.newBelow) {
                this.state.newBelow = 0;
            }
            if (this.state.msgMenu) {
                this.state.msgMenu = null;
            }
        } catch {
            // ignore
        }
    }
    noteMsgsSize(el) {
        this._msgsH = el.clientHeight;
        this._msgsW = el.clientWidth;
        this._msgsSH = el.scrollHeight;
    }
    scrollToBottom() {
        this._stickBottom = true;
        this.state.newBelow = 0;
        this.state.atBottom = true;
        const el = this.scroller.el;
        if (el) {
            el.scrollTop = el.scrollHeight;
        }
    }

    onMediaLoad() {
        // a photo gets its height only once it is loaded: stay at the newest message
        try {
            const el = this.scroller.el;
            if (el && this._stickBottom) {
                el.scrollTop = el.scrollHeight;
            }
        } catch {
            // ignore
        }
    }

    openImage(att) {
        this.state.msgMenu = null;
        this.state.enlarged = { url: att.url, label: att.label || "Fotoğraf" };
    }

    // --- voice notes: our own small player (play button + bars) on top of a hidden <audio>
    waveBars(id) {
        let bars = this._waves.get(id);
        if (!bars) {
            bars = [];
            let seed = (Number(id) || 1) * 9301 + 49297;
            for (let i = 0; i < WAVE_BARS; i++) {
                seed = (seed * 9301 + 49297) % 233280;
                bars.push(24 + Math.round((seed / 233280) * 76));
            }
            this._waves.set(id, bars);
        }
        return bars;
    }
    audioOn(att) {
        return Boolean(this.state.audio && this.state.audio.id === att.id);
    }
    audioPlaying(att) {
        return this.audioOn(att) && this.state.audio.playing;
    }
    barOn(att, index) {
        return this.audioOn(att) && (index / WAVE_BARS) * 100 < this.state.audio.pct;
    }
    audioLabel(att) {
        const a = this.audioOn(att) ? this.state.audio : null;
        const mmss = (sec) => `${Math.floor(sec / 60)}:${String(Math.floor(sec % 60)).padStart(2, "0")}`;
        if (a && a.failed) {
            return "Dosyayı aç";
        }
        if (a && (a.playing || a.cur > 0)) {
            return a.dur ? `${mmss(a.cur)} / ${mmss(a.dur)}` : mmss(a.cur);
        }
        return a && a.dur ? mmss(a.dur) : "Sesli mesaj";
    }
    stopAudio() {
        try {
            if (this._audioEl) {
                this._audioEl.pause();
            }
        } catch {
            // ignore
        }
        this._audioEl = null;
        if (this.state?.audio) {
            this.state.audio = null;
        }
    }
    async toggleAudio(att, ev) {
        const el = ev.currentTarget.closest(".cz-wa-voice")?.querySelector("audio");
        if (!el) {
            return;
        }
        if (this._audioEl === el && !el.paused) {
            el.pause();
            this.state.audio = { ...(this.state.audio || { id: att.id, pct: 0, cur: 0, dur: 0 }), playing: false };
            return;
        }
        if (this._audioEl && this._audioEl !== el) {
            this.stopAudio();
        }
        this._audioEl = el;
        const keep = this.audioOn(att) ? this.state.audio : { id: att.id, pct: 0, cur: 0, dur: 0 };
        this.state.audio = { ...keep, playing: true, failed: false };
        try {
            await el.play();
        } catch {
            this.audioFailed(att);
        }
    }
    audioFailed(att) {
        if (this.audioOn(att)) {
            this.state.audio = { ...this.state.audio, playing: false, failed: true };
            this.toast("Bu cihaz sesli mesajı çalamadı");
        }
    }
    onAudio(att, ev) {
        try {
            if (!this.audioOn(att)) {
                return;
            }
            const el = ev.target;
            const dur = Number.isFinite(el.duration) ? el.duration : 0;
            const cur = el.currentTime || 0;
            if (ev.type === "error") {
                this.audioFailed(att);
            } else if (ev.type === "ended") {
                this.state.audio = { id: att.id, playing: false, pct: 0, cur: 0, dur };
            } else {
                this.state.audio = { ...this.state.audio, playing: !el.paused, pct: dur ? (cur / dur) * 100 : 0, cur, dur };
            }
        } catch {
            // ignore
        }
    }

    /** guest messages since our last reply (by author, as on the server) */
    get guestSince() {
        const out = [];
        for (const m of this.state.messages) {
            if (m.dir === "in") {
                out.push(m);
            } else {
                out.length = 0;
            }
        }
        return out;
    }
    get showPour() {
        if (this.state.draft) {
            return false;
        }
        const since = this.guestSince;
        return since.length > 0 && since.some((m) => (m.tags || []).includes("siparis"));
    }

    // ------------------------------------------------------------------ composer
    get collisionLine() {
        const a = this.state.active;
        if (this.state.collision) {
            return this.state.collision.error;
        }
        if (!a?.last_out_at || a.last_out_kind === "pos") {
            return "";
        }
        const sec = Math.floor((this.now - parseUtc(a.last_out_at)) / 1000);
        return sec >= 0 && sec < 60 ? `Telefondan ${sec} sn önce cevap verildi` : "";
    }

    get chips() {
        const tags = this.state.active?.tags || [];
        const chips = this.state.quick.filter((q) => q.kind === "chip");
        const score = (q) => {
            let best = 0;
            for (const t of q.tags || []) {
                if (tags.includes(t)) {
                    best = Math.max(best, (TAGS[t]?.weight || 1) * (tags[0] === t ? 2 : 1));
                }
            }
            return best;
        };
        return [...chips].sort((a, b) => score(b) - score(a));
    }
    systemReply(code) {
        return this.state.quick.find((q) => q.code === code);
    }
    get canBeklet() {
        const a = this.state.active;
        return Boolean(a && a.unanswered && !a.hold_used && this.systemReply("beklet"));
    }
    get canAlindi() {
        const a = this.state.active;
        return Boolean(a && (a.stage === "sipariste" || this.state.lastSummary) && this.systemReply("alindi"));
    }
    get gift() {
        return this.state.context?.member?.rewards?.[0] || null;
    }

    fill(body, values = {}) {
        const a = this.state.active;
        const name = firstName(a);
        const s = this.state.lastSummary;
        const map = {
            "{ad}": name || "Merhaba",
            "{menü_linki}": this.info.menu_url || "",
            "{toplam}": s ? s.total : "",
            "{ürünler}": s ? s.items : "",
            "{ödeme}": s ? s.payment : "",
            "{teslim}": s ? s.delivery : "",
            "{hediye}": this.gift ? this.gift.dish || this.gift.gift : "",
            "{durum}": "hazırlanıyor",
            ...values,
        };
        let text = body || "";
        for (const [k, v] of Object.entries(map)) {
            if (v) {
                text = text.split(k).join(v);
            }
        }
        return text;
    }

    focusInput() {
        setTimeout(() => {
            try {
                const el = this.input.el;
                if (el && document.activeElement !== el) {
                    el.focus({ preventScroll: true }); // the panel follows the visible area itself
                }
            } catch {
                // ignore
            }
        }, 0);
    }

    // --- quick replies: a bottom sheet (⚡ button or typing «/»), tap = put the text in the box
    get quickRows() {
        const q = trFold(this.state.quickSearch).trim();
        const rows = this.chips;
        if (!q) {
            return rows;
        }
        return rows.filter((r) => trFold(r.name).includes(q) || trFold(r.body).includes(q));
    }
    /** Ready-made actions on top of the sheet. They SEND at once, so each one says so. */
    get quickActions() {
        if (this.state.quickSearch) {
            return [];
        }
        const out = [];
        if (this.canAlindi) {
            out.push({ code: "alindi", title: "Alındı ✦", body: "Sipariş alındı mesajı — süreyi seçin, hemen gider." });
        }
        if (this.canBeklet) {
            out.push({ code: "beklet", title: "Beklet", body: this.fill(this.systemReply("beklet").body) + " — hemen gider." });
        }
        return out;
    }
    quickPreview(q) {
        return this.fill(q.body).replace(/\{[^{}\s]{1,20}\}/g, "…");
    }
    openQuick(search = "") {
        this.state.msgMenu = null;
        this.state.menuOpen = false;
        this.state.pick = null;
        this.state.quickSearch = search;
        this.state.quickOpen = true;
    }
    closeQuick() {
        this.state.quickOpen = false;
        this.state.quickSearch = "";
        this.state.pick = null;
        if (this._slash) {
            this._slash = false;
            this.state.text = "";
        }
    }
    toggleQuick() {
        if (this.state.quickOpen) {
            this.closeQuick();
        } else {
            this.openQuick();
        }
    }
    onQuickSearch(ev) {
        this.state.quickSearch = ev.target.value;
    }
    async pickQuick(q) {
        this._slash = false;
        await this.useChip(q, false);
        if (!this.state.pick) {
            this.state.quickOpen = false;
            this.state.quickSearch = "";
        }
    }
    async runQuickAction(code) {
        if (code === "alindi") {
            this.alindi();
        } else if (code === "beklet") {
            this.state.quickOpen = false;
            await this.beklet();
        }
    }
    cancelPick() {
        this.state.pick = null;
    }
    /** Typing in the message box; a leading «/» opens the quick replies and filters them, like on the phone. */
    onInput(ev) {
        const value = ev.target.value;
        this.state.text = value;
        if (this._chipId && !value.trim()) {
            this._chipId = false;
        }
        if (value.startsWith("/") && !value.includes("\n")) {
            this._slash = true;
            this.state.pick = null;
            this.state.quickSearch = value.slice(1);
            this.state.quickOpen = true;
        } else if (this._slash) {
            this._slash = false;
            this.state.quickOpen = false;
            this.state.quickSearch = "";
        }
    }

    async useChip(q, sendNow) {
        if (!q) {
            return;
        }
        if ((q.body || "").includes("{süre}")) {
            this.state.pick = { qr: q, kind: "sure", send: sendNow, options: ETAS };
            return;
        }
        if ((q.body || "").includes("{kalan}")) {
            this.state.pick = { qr: q, kind: "kalan", send: sendNow, options: KALAN };
            return;
        }
        const text = this.fill(q.body);
        if (sendNow && !/\{[^{}\s]{1,20}\}/.test(text)) {
            await this.send(text, { quickReplyId: q.id, kind: q.code === "beklet" ? "beklet" : "chip" });
        } else {
            this.state.text = text;
            this._chipId = q.id;
            this.focusInput();
        }
    }

    async pickValue(minutes) {
        const p = this.state.pick;
        this.state.pick = null;
        this.state.quickOpen = false;
        this.state.quickSearch = "";
        if (!p) {
            return;
        }
        const text = this.fill(p.qr.body, p.kind === "sure" ? { "{süre}": String(minutes) } : { "{kalan}": String(minutes) });
        if (p.send) {
            await this.send(text, { quickReplyId: p.qr.id, kind: p.qr.code === "alindi" ? "alindi" : "chip" });
        } else {
            this.state.text = text;
            this._chipId = p.qr.id;
            this.focusInput();
        }
    }

    async beklet() {
        const q = this.systemReply("beklet");
        if (q && this.canBeklet) {
            await this.send(this.fill(q.body), { quickReplyId: q.id, kind: "beklet" });
        }
    }

    alindi() {
        const q = this.systemReply("alindi");
        if (q) {
            this.state.quickSearch = "";
            this.state.quickOpen = true; // the minutes are chosen in the sheet
            this.state.pick = { qr: q, kind: "sure", send: true, options: ETAS };
        }
    }

    explainProgram() {
        this.state.menuOpen = false;
        const q = this.systemReply("kakao");
        if (q) {
            this.state.text = this.fill(q.body);
            this.focusInput();
        }
    }
    remindGift() {
        const q = this.systemReply("hediye");
        if (q) {
            this.state.text = this.fill(q.body);
            this.focusInput();
        }
    }

    get canSend() {
        return Boolean(this.state.text.trim()) && !this.state.sending && !this._slash;
    }
    async sendText() {
        if (this._slash) {
            return; // «/…» is a search in the quick replies, never a message
        }
        const typing = document.activeElement === this.input.el;
        await this.send(this.state.text, { quickReplyId: this._chipId || false, kind: this._chipId ? "chip" : "free" });
        if (typing) {
            this.focusInput(); // keep typing the next message; never pop a closed keyboard open
        }
    }

    async send(text, { quickReplyId = false, kind = "free" } = {}) {
        const a = this.state.active;
        text = (text || "").trim();
        if (!a || !text || this.state.sending) {
            return;
        }
        const left = text.match(/\{[^{}\s]{1,20}\}/g);
        if (left) {
            this.state.error = `Mesajda doldurulmamış alan var: ${left.join(", ")}`;
            this.state.text = text;
            return;
        }
        this.state.sending = true;
        this.state.error = "";
        try {
            const cashier = this.pos.get_cashier?.() || this.pos.getCashier?.() || this.pos.cashier || {};
            const force = Boolean(this.state.collision);
            const res = await this.rpc("post_reply", a.id, text, quickReplyId, cashier.name || "", kind, force);
            if (res?.collision) {
                this.state.collision = res;
                this.state.text = text;
                return;
            }
            this.state.collision = null;
            if (res?.thread) {
                this.state.active = mergeThread(this.state.active, res.thread);
                this.wa.threads[res.thread.id] = res.thread;
            }
            if (!res?.ok) {
                this.state.error = res?.error || "Gönderilemedi · Tekrar dene";
                if (!res?.message_id) {
                    this.state.text = text;
                }
            } else {
                this.state.text = "";
                this._chipId = false;
            }
            this._forceBottom = true; // our own message: always jump to it
            this.state.newBelow = 0;
            await this.loadMessages(true);
        } finally {
            this.state.sending = false;
        }
    }

    // ------------------------------------------------------------------ Sepete Dök (draft cart)
    async openDraft(messageIds = null) {
        const a = this.state.active;
        if (!a) {
            return;
        }
        this.state.msgMenu = null;
        this.state.quickOpen = false;
        this.state.pick = null;
        this.state.draft = { loading: true, lines: [], address: "", payment: null, notes: "", busy: false, error: "", openUid: null };
        const res = await this.rpc("parse_order", a.id, messageIds);
        if (!this.state.active || this.state.active.id !== a.id) {
            return;
        }
        const lines = (res.lines || []).map((l) => {
            const top = l.candidates?.[0];
            const productId = l.band !== "grey" && top ? top.product_id : null;
            return {
                uid: uidSeq++,
                key: l.key,
                raw: l.raw,
                qty: l.qty || 1,
                note: (l.mods || []).join(", "),
                candidates: l.candidates || [],
                band: l.band,
                productId,
                originalId: productId,
                search: "",
            };
        });
        this.state.draft = {
            loading: false,
            lines,
            address: res.address || this.addressByChannel[a.id] || res.address_saved || "",
            payment: res.payment || null,
            notes: (res.notes || []).join(" · "),
            busy: false,
            openUid: null,
            error: lines.length ? "" : "Mesajda ürün bulamadım. «Ürün ekle» ile seçebilirsiniz.",
        };
    }

    closeDraft() {
        this.state.draft = null;
    }

    product(id) {
        try {
            return id ? this.pos.models["product.product"].get(id) : null;
        } catch {
            return null;
        }
    }
    productName(id, line) {
        const p = this.product(id);
        if (p) {
            return p.display_name || p.name;
        }
        const c = line?.candidates?.find((x) => x.product_id === id);
        return c ? c.name : "";
    }
    productPrice(id, line) {
        const p = this.product(id);
        const c = line?.candidates?.find((x) => x.product_id === id);
        return Number(p?.lst_price ?? c?.price ?? 0) || 0;
    }
    lineBand(line) {
        if (!line.productId) {
            return "grey";
        }
        if (line.productId !== line.originalId) {
            return "green"; // chosen by the cashier
        }
        return line.band;
    }
    altCandidates(line) {
        return (line.candidates || []).filter((c) => c.product_id !== line.productId).slice(0, 2);
    }
    /** A row shows its details (search, note, delete) when tapped, and by itself while it has no product. */
    lineOpen(line) {
        return !line.productId || this.state.draft?.openUid === line.uid;
    }
    toggleLine(line) {
        this.state.draft.openUid = this.state.draft.openUid === line.uid ? null : line.uid;
    }
    lineSub(line) {
        return line.raw ? `«${line.raw}»` : "";
    }
    choose(line, productId) {
        line.productId = productId;
        line.search = "";
    }
    qty(line, delta) {
        const q = Math.round(((Number(line.qty) || 1) + delta) * 2) / 2;
        line.qty = Math.max(0.5, Math.min(50, q));
    }
    removeLine(line) {
        this.state.draft.lines = this.state.draft.lines.filter((l) => l.uid !== line.uid);
    }
    addLine() {
        this.state.draft.lines.push({
            uid: uidSeq++, key: "", raw: "", qty: 1, note: "", candidates: [], band: "grey",
            productId: null, originalId: null, search: "",
        });
        this.state.draft.openUid = null;
    }
    onLineSearch(line, ev) {
        line.search = ev.target.value;
    }
    searchResults(line) {
        const q = trFold(line.search).trim();
        if (q.length < 2) {
            return [];
        }
        const words = q.split(/\s+/);
        const out = [];
        try {
            for (const p of this.pos.models["product.product"].getAll()) {
                if (p.available_in_pos === false) {
                    continue;
                }
                const name = trFold(p.display_name || p.name);
                if (words.every((w) => name.includes(w))) {
                    out.push({ product_id: p.id, name: p.display_name || p.name });
                    if (out.length >= 8) {
                        break;
                    }
                }
            }
        } catch (e) {
            console.warn("cz_pos_whatsapp: product search", e);
        }
        return out;
    }
    setPayment(code) {
        this.state.draft.payment = this.state.draft.payment === code ? null : code;
    }
    onAddress(ev) {
        this.state.draft.address = ev.target.value;
        if (this.state.active) {
            this.addressByChannel[this.state.active.id] = ev.target.value;
        }
    }
    onNotes(ev) {
        this.state.draft.notes = ev.target.value;
    }
    onLineNote(line, ev) {
        line.note = ev.target.value;
    }
    get draftTotal() {
        const d = this.state.draft;
        if (!d) {
            return "0,00";
        }
        let sum = 0;
        for (const l of d.lines) {
            if (l.productId) {
                sum += this.productPrice(l.productId, l) * (Number(l.qty) || 1);
            }
        }
        return fmtMoney(sum);
    }
    get draftReady() {
        const d = this.state.draft;
        return Boolean(d && !d.busy && !d.loading && d.lines.some((l) => l.productId) && navigator.onLine !== false);
    }
    get payEntries() {
        return Object.entries(PAY);
    }

    async createOrder(type) {
        const d = this.state.draft;
        const a = this.state.active;
        if (!d || !a || !this.draftReady) {
            return;
        }
        d.busy = true;
        d.error = "";
        try {
            const prep = await this.rpc("prepare_order_partner", a.id, type === "kurye" ? d.address : "");
            const tail = (a.phone || "").slice(-2);
            const nameBit = firstName(a) || maskPhone(a.phone);
            const note = [
                `WA ✦ ${type === "kurye" ? "Kurye" : "Paket"}`,
                maskPhone(a.phone),
                type === "kurye" && d.address ? d.address : "",
                d.payment ? PAY[d.payment] : "",
                d.notes,
            ].filter(Boolean).join(" · ");
            const lines = d.lines
                .filter((l) => l.productId)
                .map((l) => ({ productId: l.productId, qty: Number(l.qty) || 1, note: l.note, name: this.productName(l.productId, l) }));
            const res = await createWaOrder(this.pos, {
                lines,
                partnerId: prep?.partner_id,
                floatingName: `WA · ${nameBit}${tail && !nameBit.endsWith(tail) ? " " + tail : ""}`.slice(0, 40),
                generalNote: note,
                pricelistId: this.info.pricelist_id,
                fiscalPositionId: this.info.fiscal_position_id,
            });
            // learn from the cashier's corrections (fire and forget)
            for (const l of d.lines) {
                if (l.productId && l.key && l.productId !== l.originalId) {
                    this.rpc("learn_alias", l.key, l.productId)
                        .then((r) => r?.ok && this.toast(`Öğrendim ✦ "${l.key}" artık ${r.product_name}`))
                        .catch(() => {});
                }
            }
            const ref = res.order?.pos_reference || res.order?.name || "";
            this.rpc("log_order", a.id, ref, (this.pos.get_cashier?.() || {}).name || "")
                .then((t) => t && this.state.active && (this.state.active = mergeThread(this.state.active, t)))
                .catch(() => {});
            const items = res.added.map((x) => `${x.qty}× ${x.name}`).join("\n");
            this.state.lastSummary = {
                items,
                total: fmtMoney(orderTotal(res.order)),
                payment: d.payment ? PAY[d.payment] : "Kapıda ödeme",
                delivery: type === "kurye" ? `Adres: ${d.address || "—"}` : "Hazır olduğunda size haber vereceğiz.",
            };
            const ozet = this.systemReply("ozet");
            if (ozet) {
                this.state.text = this.fill(ozet.body);
                this._chipId = ozet.id;
            }
            this.state.draft = null;
            const skipped = res.skipped.length ? ` · Eklenemedi: ${res.skipped.join(", ")}` : "";
            this.toast(`Sipariş açıldı ✦${skipped}`);
            if (skipped) {
                this.state.error = `Bazı ürünler eklenemedi (kombo ya da kasada yok): ${res.skipped.join(", ")}`;
            }
        } catch (e) {
            console.warn("cz_pos_whatsapp: order", e);
            if (this.state.draft) {
                this.state.draft.error = `Sipariş oluşturulamadı — açık sipariş etkilenmedi. ${e?.message || ""}`.trim();
            }
        } finally {
            if (this.state.draft) {
                this.state.draft.busy = false;
            }
        }
    }
}

czWaRegistry.add("Panel", CzWaPanel);
