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
    waitProgress,
    windowInfo,
} from "@cz_pos_whatsapp/stub/wa_util";
import { createWaOrder, fmtMoney, orderTotal } from "./wa_order";

/**
 * Kakao Hattı ✦ panel (lazily loaded). One component, three pages:
 * conversation list → conversation → draft cart ("Sepete Dök").
 * Every handler goes through this.guard(): an exception shows a calm line in
 * the panel and never reaches the POS. Render errors are caught by the host.
 */

const PAY = { nakit: "Nakit", kart: "Kapıda kart", havale: "Havale/EFT" };
const ETAS = [15, 25, 35, 45];
const KALAN = [10, 15, 20, 30];
const POLL_MS = 30000;
const LIST_REFRESH_MS = 60000;
const LONG_PRESS_MS = 600;
const NARROW_PX = 1024; // below this the panel is full screen; from here up it is a right-side drawer
const CLOSE_MS = 170;
const OLD_ROWS = 6;
const GROUP_GAP_MS = 5 * 60000;
const MEDIA_ICONS = { "Fotoğraf": "photo", "Video": "video", "Sesli mesaj": "mic", "Dosya": "file", "Çıkartma": "photo" };
const VIA = {
    pos: { icon: "till", label: "Kasadan" },
    phone: { icon: "phone", label: "Telefondan" },
    auto: { icon: "bolt", label: "Otomatik" },
    odoo: { icon: "till", label: "Odoo" },
};
const BAND_LABELS = { green: "Eşleşti", check: "Kontrol edin", grey: "Seçin" };

/** A live thread payload carries no loyalty beans: keep the ones we already know. */
function mergeThread(prev, next) {
    const out = { ...(prev || {}), ...next };
    if ((next.beans === null || next.beans === undefined) && prev && prev.beans !== undefined) {
        out.beans = prev.beans;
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
        this.input = useRef("input");
        this.state = useState({
            view: "list",
            threads: [],
            hasMore: false,
            loadingList: false,
            search: "",
            showAllOld: false,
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
            selectedMsgId: null,
            enlarged: null,
            lastSummary: null,
            top: 56,
        });
        this.addressByChannel = {};
        this._stickBottom = true;
        this._timers = [];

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
                const bar = document.querySelector(".pos-topheader");
                const bottom = bar ? Math.round(bar.getBoundingClientRect().bottom) : 0;
                this.state.top = window.innerWidth < NARROW_PX ? 0 : Math.max(0, bottom);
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
            this._timers.push(
                setInterval(() => this.guard(() => this.poll()), POLL_MS),
                setInterval(() => this.guard(() => this.refreshList(true)), LIST_REFRESH_MS)
            );
        });
        onWillUnmount(() => {
            document.removeEventListener("pointerdown", this._onDocDown, true);
            window.removeEventListener("online", this._onNet);
            window.removeEventListener("offline", this._onNet);
            clearTimeout(this._closeTimer);
            this._timers.forEach((t) => clearInterval(t));
            clearTimeout(this._toastTimer);
            clearTimeout(this._pressTimer);
        });
        onPatched(() => {
            const el = this.scroller.el;
            if (el && this._stickBottom) {
                el.scrollTop = el.scrollHeight;
            }
            const ta = this.input.el;
            if (ta) {
                // the composer grows with the text (1 → 4 lines)
                ta.style.height = "auto";
                ta.style.height = Math.min(ta.scrollHeight + 2, 118) + "px";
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

    stopKeys(ev) {
        // keystrokes typed in the panel must never reach the POS numpad, barcode reader or hotkeys
        ev.stopPropagation();
    }

    onKeydown(ev) {
        ev.stopPropagation();
        if (ev.key === "Enter" && !ev.shiftKey && ev.target === this.input.el) {
            ev.preventDefault();
            this.h(() => this.sendText());
        }
        if (ev.key === "Escape") {
            this.h(() => this.close());
        }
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

    /** «Bekleyen»: only guests who are really waiting now (recent, not a closer), most urgent first. */
    get waiting() {
        const now = this.now;
        return sortWaiting(
            this.state.threads.filter((t) => isWaiting(t, now)),
            now,
            this.info
        );
    }
    get restRows() {
        const now = this.now;
        return this.state.threads
            .filter((t) => !isWaiting(t, now))
            .sort((a, b) => parseUtc(b.last_activity_at) - parseUtc(a.last_activity_at));
    }
    /** «Bugün»: answered or closed today. */
    get todayRows() {
        const now = this.now;
        return this.restRows.filter((t) => !isStale(t, now) && isToday(t.last_activity_at, now));
    }
    /** «Eski»: before today, and old unanswered messages whose window has closed. Calm, never counted. */
    get oldAll() {
        const now = this.now;
        return this.restRows.filter((t) => isStale(t, now) || !isToday(t.last_activity_at, now));
    }
    get oldRows() {
        const rows = this.oldAll;
        return this.state.showAllOld || this.state.search ? rows : rows.slice(0, OLD_ROWS);
    }
    get oldTotal() {
        return this.oldAll.length;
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
    rowProgress(t) {
        return waitProgress(t, this.now, this.info);
    }
    rowIsStale(t) {
        return isStale(t, this.now);
    }
    rowUnread(t) {
        return Boolean(
            t && t.last_dir === "in" && (t.last_in_msg_id || 0) > (t.seen_msg_id || 0) && !isStale(t, this.now) &&
                isToday(t.last_in_at, this.now)
        );
    }
    rowClass(t, urg) {
        const cls = [];
        if (urg) {
            cls.push("cz-wa-row-wait", `cz-wa-lvl-${urg}`);
        } else {
            cls.push(this.rowIsStale(t) ? "cz-wa-row-stale" : "cz-wa-row-done");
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
    rowTime(t) {
        return relTime(t.last_activity_at, this.now);
    }
    rowMediaIcon(t) {
        return MEDIA_ICONS[t.preview] || "";
    }
    rowTags(t) {
        return (t?.tags || [])
            .filter((code) => TAGS[code])
            .slice(0, 2)
            .map((code) => ({ code, ...TAGS[code] }));
    }
    rowWindow(t) {
        return windowInfo(t.valid_until, this.now);
    }
    /** Our last answer on the row: who (Telefondan / Kasadan · Elif) and its ticks. Not for waiting rows. */
    rowVia(t) {
        if (!t.last_out_at || isWaiting(t, this.now) || isStale(t, this.now)) {
            return null;
        }
        const base = VIA[t.last_out_kind] || VIA.odoo;
        let label = base.label;
        if (t.last_out_kind === "pos" && t.last_out_label) {
            label = `Kasadan · ${t.last_out_label}`;
        } else if (t.last_out_kind === "odoo" && t.last_out_label) {
            label = t.last_out_label;
        }
        return { kind: t.last_out_kind || "odoo", icon: base.icon, label, tickCls: this.stateTick(t.last_out_state, true) };
    }
    stateTick(state, lenient = false) {
        if (state === "read") {
            return "cz-wa-ico-tick2 cz-wa-tick-read";
        }
        if (state === "delivered" || state === "received") {
            return "cz-wa-ico-tick2";
        }
        if (state === "sent") {
            return "cz-wa-ico-tick1";
        }
        if (state === "error") {
            return lenient ? "cz-wa-ico-alert cz-wa-tick-err" : "";
        }
        return "cz-wa-ico-tick1 cz-wa-tick-pending";
    }

    // ------------------------------------------------------------------ conversation
    async openThread(t) {
        this.state.view = "chat";
        this.state.active = { ...t };
        this.state.messages = [];
        this.state.context = null;
        this.state.draft = null;
        this.state.text = "";
        this.state.error = "";
        this.state.collision = null;
        this.state.pick = null;
        this.state.selectedMsgId = null;
        this.state.lastSummary = null;
        this.wa.activeId = t.id;
        this._stickBottom = true;
        this._animAfter = Infinity; // history never animates; only messages that arrive while open do
        await Promise.all([this.loadMessages(), this.loadContext()]);
    }

    backToList() {
        this.state.view = "list";
        this.state.active = null;
        this.state.draft = null;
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
            this._stickBottom = !el || el.scrollHeight - el.scrollTop - el.clientHeight < 80;
            const byId = new Map(this.state.messages.map((m) => [m.id, m]));
            for (const m of res.messages || []) {
                byId.set(m.id, m);
            }
            this.state.messages = [...byId.values()].sort((a, b) => a.id - b.id);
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
                // the unread dot goes away at once, without waiting for the next list refresh
                this.state.active.seen_msg_id = Math.max(this.state.active.seen_msg_id || 0, last.id);
                const row = this.state.threads.find((x) => x.id === active.id);
                if (row) {
                    row.seen_msg_id = Math.max(row.seen_msg_id || 0, last.id);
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
        const t = await this.rpc("set_stage", this.state.active.id, stage);
        if (t) {
            this.state.active = mergeThread(this.state.active, t);
            this.wa.threads[t.id] = t;
            this.toast(stage === "tamam" ? "Tamamlandı ✦" : "Listeden çıkarıldı");
            this.backToList();
        }
    }

    get headerName() {
        return displayName(this.state.active);
    }
    get headerPhone() {
        return fmtPhone(this.state.active?.phone);
    }
    get activeWindow() {
        return windowInfo(this.state.active?.valid_until, this.now);
    }
    get activeWindowLabel() {
        const w = this.activeWindow;
        return w.cls === "open" ? `Pencere açık · ${w.label}` : w.label;
    }
    get activeTags() {
        return this.rowTags(this.state.active);
    }
    /** {beans, text} for the Kakao Hazinesi strip, or null when the guest is not a member. */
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
    get lastOrderLine() {
        const o = this.state.context?.orders?.[0];
        if (!o) {
            return "";
        }
        const when = o.days === 0 ? "bugün" : o.days === 1 ? "dün" : `${o.days} gün önce`;
        return `Son sipariş: ${when} · ${o.items}`;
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
     * Messages with day separators («Bugün», «Dün», «28 Kasım») and bubble grouping:
     * first = first bubble of a run (shows «Telefondan» / «Kasadan · Elif»), tail = last one (gets the tail).
     */
    get chatItems() {
        const out = [];
        const msgs = this.state.messages;
        const now = this.now;
        let prev = null;
        let prevDay = "";
        for (let i = 0; i < msgs.length; i++) {
            const m = msgs[i];
            const day = dayInfo(m.date, now);
            const newDay = day.key !== prevDay;
            if (newDay && day.key) {
                out.push({ key: `d-${day.key}`, day: day.label });
                prevDay = day.key;
            }
            const same = (a, b) =>
                a && b && a.dir === b.dir && a.kind === b.kind && (a.label || "") === (b.label || "") &&
                Math.abs(parseUtc(b.date) - parseUtc(a.date)) < GROUP_GAP_MS;
            const next = msgs[i + 1];
            const nextSameDay = next && dayInfo(next.date, now).key === day.key;
            out.push({ key: m.id, m, first: newDay || !same(prev, m), tail: !(nextSameDay && same(m, next)) });
            prev = m;
        }
        return out;
    }
    msgClass(m, it) {
        const cls = [m.dir === "in" ? "cz-wa-in" : "cz-wa-out"];
        if (it?.tail) {
            cls.push("cz-wa-tail");
        }
        if (it?.first) {
            cls.push("cz-wa-first");
        }
        if (m.id > (this._animAfter ?? Infinity)) {
            cls.push("cz-wa-new");
        }
        if (m.wa_state === "error") {
            cls.push("cz-wa-failed");
        }
        if (!m.text && (m.attachments || []).some((a) => a.kind === "image" || a.kind === "video" || a.kind === "sticker")) {
            cls.push("cz-wa-mediaonly");
        }
        if (m.id === this.state.selectedMsgId) {
            cls.push("cz-wa-selected");
        }
        return cls.join(" ");
    }
    msgTime(m) {
        return fmtClock(m.date);
    }
    /** Who wrote our bubble: {kind, icon, label} — «Kasadan · Elif», «Telefondan», «Otomatik». */
    msgVia(m) {
        if (m.dir === "in") {
            return null;
        }
        const base = VIA[m.kind] || VIA.odoo;
        let label = base.label;
        if (m.kind === "pos" && m.label) {
            label = `Kasadan · ${m.label}`;
        } else if (m.kind === "odoo" && m.label) {
            label = m.label;
        }
        return { kind: m.kind || "odoo", icon: base.icon, label };
    }
    tickCls(m) {
        return m.dir === "in" ? "" : this.stateTick(m.wa_state);
    }
    bandLabel(band) {
        return BAND_LABELS[band] || BAND_LABELS.grey;
    }

    selectMsg(m) {
        this.state.selectedMsgId = this.state.selectedMsgId === m.id || m.dir !== "in" ? null : m.id;
    }

    saveAddress(m) {
        if (!this.state.active) {
            return;
        }
        this.addressByChannel[this.state.active.id] = m.text;
        if (this.state.draft) {
            this.state.draft.address = m.text;
        }
        this.state.selectedMsgId = null;
        this.toast("Adres not alındı ✦");
    }

    retry(m) {
        this.state.text = m.text || "";
        this.focusInput();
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

    toggleImage(att) {
        this.state.enlarged = this.state.enlarged === att.id ? null : att.id;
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
                this.input.el?.focus();
            } catch {
                // ignore
            }
        }, 0);
    }

    onChipDown(q) {
        clearTimeout(this._pressTimer);
        this._pressed = false;
        this._pressTimer = setTimeout(() => {
            this._pressed = true;
            this.guard(() => this.useChip(q, true));
        }, LONG_PRESS_MS);
    }
    onChipUp(q) {
        clearTimeout(this._pressTimer);
        if (!this._pressed) {
            this.guard(() => this.useChip(q, false));
        }
        this._pressed = false;
    }
    onChipCancel() {
        clearTimeout(this._pressTimer);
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
            this.state.pick = { qr: q, kind: "sure", send: true, options: ETAS };
        }
    }

    explainProgram() {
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

    async sendText() {
        await this.send(this.state.text, { quickReplyId: this._chipId || false, kind: this._chipId ? "chip" : "free" });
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
            this._stickBottom = true;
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
        this.state.selectedMsgId = null;
        this.state.draft = { loading: true, lines: [], address: "", payment: null, notes: "", busy: false, error: "" };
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
            error: lines.length ? "" : "Mesajda ürün bulamadım. «+ Ürün ekle» ile seçebilirsiniz.",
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
    noop() {}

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
