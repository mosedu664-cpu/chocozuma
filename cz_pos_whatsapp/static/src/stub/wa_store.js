/** @odoo-module **/

import { PosStore } from "@point_of_sale/app/store/pos_store";
import { patch } from "@web/core/utils/patch";
import { registry } from "@web/core/registry";
import { loadBundle } from "@web/core/assets";
import { reactive } from "@odoo/owl";
import { displayName, isWaiting, level, waitMinutes } from "./wa_util";

/**
 * Kakao Hattı ✦ — POS store side (always in the main bundle, inert by default).
 *
 * Users without the flag (pos.config.cz_wa_desk is computed per session user on
 * the server): initServerData returns at once — no RPC, no bus subscription,
 * no bundle download, no timer. The heavy panel lives in the lazily loaded
 * bundle cz_pos_whatsapp.assets_panel and registers itself in the
 * "cz_pos_whatsapp" registry.
 */

const BUS_TYPE = "cz_pos_whatsapp/thread";
const PANEL_BUNDLE = "cz_pos_whatsapp.assets_panel";
const COALESCE_MS = 2000;
const CHIME_GAP_MS = 8000;
const KEEP_MS = 12 * 3600 * 1000;
export const czWaRegistry = registry.category("cz_pos_whatsapp");

const COMPACT_SCREENS = ["PaymentScreen", "ReceiptScreen"];
const HIDDEN_SCREENS = ["TicketScreen"];

patch(PosStore.prototype, {
    async initServerData() {
        const res = await super.initServerData(...arguments);
        if (!this.config?.cz_wa_desk) {
            return res;
        }
        try {
            this.czWaStart();
        } catch (e) {
            console.warn("cz_pos_whatsapp: start failed (sales unaffected)", e);
        }
        return res;
    },

    // ------------------------------------------------------------------ start / bus
    czWaStart() {
        if (this.czWa) {
            return;
        }
        const info = this.config.cz_wa_desk_info || {};
        let muted = false;
        try {
            muted = window.localStorage.getItem("cz_wa_muted") === "1";
        } catch {
            muted = false;
        }
        this.czWa = reactive({
            open: false,
            panelReady: false,
            panelLoading: false,
            crashed: false,
            threads: {},
            counts: { waiting: 0, today: 0 },
            now: Date.now(),
            muted,
            busOk: false,
            rev: 0,
            changed: {},
            activeId: null,
            info,
        });
        this._czWaAccounts = new Set(info.account_ids || []);
        this._czWaQueue = [];
        this._czWaFlushTimer = null;
        this._czWaLastChime = 0;
        this._czWaTick = setInterval(() => {
            try {
                this.czWa.now = Date.now();
            } catch {
                // ignore
            }
        }, 15000);
        this.czWaSubscribe();
        this.czWaSync();
    },

    czWaBus() {
        const candidates = [];
        try {
            candidates.push(this.env?.services?.bus_service);
        } catch {
            // ignore
        }
        candidates.push(this.bus, this.data?.bus);
        return candidates.find((b) => b && typeof b.subscribe === "function" && typeof b.addChannel === "function");
    },

    czWaSubscribe() {
        const handler = (payload) => {
            try {
                this.czWaOnBus(payload);
            } catch (e) {
                console.warn("cz_pos_whatsapp: bus payload ignored", e);
            }
        };
        const bus = this.czWaBus();
        if (bus) {
            bus.subscribe(BUS_TYPE, handler);
            try {
                bus.addEventListener?.("connect", () => (this.czWa.busOk = true));
                bus.addEventListener?.("reconnect", () => {
                    this.czWa.busOk = true;
                    this.czWaSync();
                });
                bus.addEventListener?.("disconnect", () => (this.czWa.busOk = false));
            } catch {
                // optional events
            }
            // No addChannel/start here: the user's partner channel is joined server side for every
            // logged-in user (mail's ir.websocket), and the POS already runs the socket.
        } else if (this.data?.connectWebSocket) {
            this.data.connectWebSocket(BUS_TYPE, handler);
        }
    },

    czWaOnBus(payload) {
        if (!this.czWa || !payload?.thread) {
            return;
        }
        this.czWa.busOk = true;
        this._czWaQueue.push(payload);
        if (!this._czWaFlushTimer) {
            this._czWaFlushTimer = setTimeout(() => {
                this._czWaFlushTimer = null;
                try {
                    this.czWaFlush();
                } catch (e) {
                    console.warn("cz_pos_whatsapp: flush failed", e);
                }
            }, COALESCE_MS);
        }
    },

    czWaFlush() {
        const queue = this._czWaQueue.splice(0);
        const fresh = [];
        for (const p of queue) {
            const t = p.thread;
            if (!this._czWaAccounts.has(t.account_id)) {
                continue;
            }
            const prev = this.czWa.threads[t.id];
            this.czWa.threads[t.id] = t;
            this.czWa.changed[t.id] = (this.czWa.changed[t.id] || 0) + 1;
            if (p.new_wait && isWaiting(t, Date.now()) && !(prev && isWaiting(prev, Date.now())) && !fresh.includes(t)) {
                fresh.push(t);
            }
        }
        this.czWaPrune();
        this.czWa.rev++;
        if (fresh.length) {
            this.czWaAlert(fresh);
        }
    },

    czWaPrune() {
        const now = Date.now();
        for (const [id, t] of Object.entries(this.czWa.threads)) {
            const last = Date.parse(String(t.last_activity_at || "").replace(" ", "T") + "Z") || 0;
            if (!isWaiting(t, now) && now - last > KEEP_MS) {
                delete this.czWa.threads[id];
            }
        }
    },

    czWaAlert(fresh) {
        if (this.czWaCompact()) {
            return; // payment and receipt: no sound, no toast
        }
        this.czWaChime();
        if (!this.czWa.open) {
            const t = fresh[0];
            try {
                this.notification.add((t.preview || "").slice(0, 120) || "Yeni mesaj", {
                    title: `Kakao Hattı ✦ · ${displayName(t)}`,
                    type: "info",
                });
            } catch {
                // toast is optional
            }
        }
    },

    czWaChime() {
        if (this.czWa.muted) {
            return;
        }
        const now = Date.now();
        if (now - this._czWaLastChime < CHIME_GAP_MS) {
            return;
        }
        this._czWaLastChime = now;
        try {
            const Ctx = window.AudioContext || window.webkitAudioContext;
            if (!Ctx) {
                return;
            }
            this._czWaAudio = this._czWaAudio || new Ctx();
            const ctx = this._czWaAudio;
            ctx.resume?.();
            for (const [freq, at] of [
                [660, 0],
                [880, 0.16],
            ]) {
                const osc = ctx.createOscillator();
                const gain = ctx.createGain();
                const t0 = ctx.currentTime + at;
                osc.type = "sine";
                osc.frequency.value = freq;
                gain.gain.setValueAtTime(0.0001, t0);
                gain.gain.exponentialRampToValueAtTime(0.07, t0 + 0.02);
                gain.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.3);
                osc.connect(gain).connect(ctx.destination);
                osc.start(t0);
                osc.stop(t0 + 0.32);
            }
        } catch {
            // no sound on this device
        }
    },

    async czWaRpc(method, ...args) {
        return await this.data.call("cz.pos.wa.desk", method, [this.config.id, ...args]);
    },

    async czWaSync() {
        if (!this.czWa || this._czWaSyncing) {
            return;
        }
        this._czWaSyncing = true;
        try {
            const res = await this.czWaRpc("list_threads", "waiting", "", 0, 100);
            const map = {};
            for (const t of res?.threads || []) {
                map[t.id] = t;
            }
            // keep recently answered rows we already know, replace the waiting set
            for (const [id, t] of Object.entries(this.czWa.threads)) {
                if (!t.unanswered && !map[id]) {
                    map[id] = t;
                }
            }
            this.czWa.threads = map;
            this.czWa.counts = res?.counts || this.czWa.counts;
            this.czWa.rev++;
        } catch (e) {
            console.warn("cz_pos_whatsapp: sync failed (sales unaffected)", e);
        } finally {
            this._czWaSyncing = false;
        }
    },

    // ------------------------------------------------------------------ state for the navbar / edge
    czWaScreen() {
        try {
            return this.mainScreen?.component?.name || this.router?.state?.current || "";
        } catch {
            return "";
        }
    },
    czWaCompact() {
        return COMPACT_SCREENS.includes(this.czWaScreen());
    },
    czWaHidden() {
        return HIDDEN_SCREENS.includes(this.czWaScreen());
    },
    czWaWaiting() {
        if (!this.czWa) {
            return [];
        }
        // only guests who are REALLY waiting now (recent, not a closer) — old threads never count
        const now = this.czWa.now || Date.now();
        return Object.values(this.czWa.threads).filter((t) => isWaiting(t, now));
    },
    czWaBadge() {
        return this.czWaWaiting().length;
    },
    czWaLevel() {
        const now = this.czWa?.now || Date.now();
        let lvl = "none";
        for (const t of this.czWaWaiting()) {
            const l = level(t, now, this.czWa.info);
            if (l === "red") {
                return "red";
            }
            if (l === "amber") {
                lvl = "amber";
            }
        }
        return lvl;
    },
    czWaTooltip() {
        const now = this.czWa?.now || Date.now();
        let worst = null;
        let worstMin = -1;
        for (const t of this.czWaWaiting()) {
            const m = waitMinutes(t, now, this.czWa.info);
            if (m > worstMin) {
                worst = t;
                worstMin = m;
            }
        }
        if (worst && worstMin >= 10) {
            return `${displayName(worst)} ${worstMin} dakikadır bekliyor ✦ Lütfen cevaplayın`;
        }
        if (worst && worstMin >= 5) {
            return `${displayName(worst)} 5 dakikadır cevap bekliyor`;
        }
        return "Kakao Hattı ✦";
    },

    // ------------------------------------------------------------------ open / close (lazy panel)
    async czWaToggle(channelId = null) {
        if (!this.czWa) {
            return;
        }
        try {
            if (this.czWa.open && !channelId) {
                this.czWa.open = false;
                return;
            }
            if (channelId) {
                this.czWa.activeId = channelId;
            }
            this.czWa.crashed = false;
            this.czWa.open = true;
            await this.czWaEnsurePanel();
        } catch (e) {
            console.warn("cz_pos_whatsapp: open failed", e);
            this.czWa.open = false;
        }
    },

    czWaClose() {
        if (this.czWa) {
            this.czWa.open = false;
        }
    },

    async czWaEnsurePanel() {
        if (this.czWa.panelReady || czWaRegistry.get("Panel", null)) {
            this.czWa.panelReady = true;
            return true;
        }
        if (this.czWa.panelLoading) {
            return false;
        }
        this.czWa.panelLoading = true;
        try {
            await loadBundle(PANEL_BUNDLE);
            // module definitions can settle a tick after the script is evaluated
            for (let i = 0; i < 40 && !czWaRegistry.get("Panel", null); i++) {
                await new Promise((r) => setTimeout(r, 75));
            }
            if (!czWaRegistry.get("Panel", null)) {
                throw new Error("panel not registered");
            }
            this.czWa.panelReady = true;
            return true;
        } catch (e) {
            console.warn("cz_pos_whatsapp: panel bundle could not be loaded", e);
            this.czWa.open = false;
            try {
                this.notification.add("Kakao Hattı yüklenemedi. İnterneti kontrol edip tekrar deneyin — satış etkilenmedi.", {
                    type: "warning",
                });
            } catch {
                // ignore
            }
            return false;
        } finally {
            this.czWa.panelLoading = false;
        }
    },

    czWaToggleMute() {
        this.czWa.muted = !this.czWa.muted;
        try {
            window.localStorage.setItem("cz_wa_muted", this.czWa.muted ? "1" : "0");
        } catch {
            // ignore
        }
    },
});
