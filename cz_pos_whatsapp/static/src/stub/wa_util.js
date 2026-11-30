/** @odoo-module **/

/**
 * Kakao Hattı ✦ — small pure helpers shared by the stub (badge, edge colour)
 * and the lazily loaded panel. No Odoo service is touched here.
 */

export const TAGS = {
    sikayet: { label: "Şikayet", weight: 2.0, cls: "crimson" },
    durum: { label: "Durum", weight: 1.6, cls: "mustard" },
    siparis: { label: "Sipariş", weight: 1.5, cls: "green" },
    adres: { label: "Adres", weight: 1.4, cls: "brown" },
    odeme: { label: "Ödeme", weight: 1.3, cls: "brown-outline" },
    rezervasyon: { label: "Rezervasyon", weight: 1.0, cls: "green-outline" },
    soru: { label: "Soru", weight: 1.0, cls: "grey" },
};

export const AMBER_MIN = 5;
export const RED_MIN = 10;

/** "2026-11-30 10:00:00" (UTC, Odoo) → epoch ms; false → 0 */
export function parseUtc(value) {
    if (!value) {
        return 0;
    }
    const ms = Date.parse(String(value).replace(" ", "T") + "Z");
    return Number.isNaN(ms) ? 0 : ms;
}

function todayAt(nowMs, hours) {
    const d = new Date(nowMs);
    d.setHours(0, 0, 0, 0);
    return d.getTime() + Math.round((hours || 0) * 3600000);
}

/** {open: bool, openAt: ms} — opening hours of the branch (device local time = Istanbul). */
export function openState(info, nowMs) {
    const from = Number(info?.open_from || 0);
    const to = Number(info?.open_to || 0);
    if (from === to) {
        return { open: true, openAt: 0 };
    }
    const openAt = todayAt(nowMs, from);
    const closeAt = todayAt(nowMs, to);
    const open = closeAt > openAt ? nowMs >= openAt && nowMs < closeAt : nowMs >= openAt || nowMs < closeAt;
    return { open, openAt };
}

/** Minutes the guest has been waiting (from the FIRST unanswered message), opening hours respected. */
export function waitMinutes(thread, nowMs, info) {
    if (!thread?.unanswered) {
        return 0;
    }
    let start = parseUtc(thread.wait_since);
    if (!start) {
        return 0;
    }
    const st = openState(info, nowMs);
    if (!st.open) {
        return 0;
    }
    if (st.openAt && start < st.openAt && nowMs >= st.openAt) {
        start = st.openAt;
    }
    return Math.max(0, Math.floor((nowMs - start) / 60000));
}

export function isOffHours(info, nowMs) {
    return !openState(info, nowMs).open;
}

/** "none" | "amber" | "red" — only for real waiting guests; Beklet keeps it neutral for 5 min. */
export function level(thread, nowMs, info) {
    if (!thread?.unanswered || isOffHours(info, nowMs)) {
        return "none";
    }
    if (thread.hold_until && parseUtc(thread.hold_until) > nowMs) {
        return "none";
    }
    const m = waitMinutes(thread, nowMs, info);
    return m >= RED_MIN ? "red" : m >= AMBER_MIN ? "amber" : "none";
}

export function tagWeight(tags) {
    let w = 1.0;
    for (const t of tags || []) {
        w = Math.max(w, TAGS[t]?.weight || 1.0);
    }
    return w;
}

/** Urgency = waiting minutes × tag weight; inside the same band the oldest goes first. */
export function sortWaiting(threads, nowMs, info) {
    const band = (t) => ({ red: 2, amber: 1, none: 0 })[level(t, nowMs, info)];
    return [...threads].sort((a, b) => {
        const ua = waitMinutes(a, nowMs, info) * tagWeight(a.tags) + band(a) * 1000;
        const ub = waitMinutes(b, nowMs, info) * tagWeight(b.tags) + band(b) * 1000;
        if (band(a) === band(b) && band(a) > 0) {
            return parseUtc(a.wait_since) - parseUtc(b.wait_since);
        }
        return ub - ua;
    });
}

export function maskPhone(phone) {
    const p = String(phone || "");
    if (p.length < 8) {
        return p;
    }
    return `${p.slice(0, 3)} ${p.slice(3, 6)} … ${p.slice(-2)}`;
}

export function fmtPhone(phone) {
    const p = String(phone || "");
    const m = p.match(/^\+90(\d{3})(\d{3})(\d{2})(\d{2})$/);
    return m ? `+90 ${m[1]} ${m[2]} ${m[3]} ${m[4]}` : p;
}

export function displayName(thread) {
    return (thread?.name || "").trim() || maskPhone(thread?.phone) || "Misafir";
}

export function firstName(thread) {
    const n = (thread?.name || "").trim();
    if (!n || /\d{4,}/.test(n)) {
        return "";
    }
    return n.split(/\s+/)[0];
}

export function initials(thread) {
    const n = (thread?.name || "").trim();
    if (!n || /\d{4,}/.test(n)) {
        return "✦";
    }
    const parts = n.split(/\s+/);
    return ((parts[0]?.[0] || "") + (parts[1]?.[0] || "")).toLocaleUpperCase("tr-TR");
}

/** 24 h window: {label, cls, pct} */
export function windowInfo(validUntil, nowMs) {
    const end = parseUtc(validUntil);
    if (!end || end <= nowMs) {
        return { label: "Pencere kapandı", cls: "closed", pct: 0, closed: true };
    }
    const left = end - nowMs;
    const h = Math.floor(left / 3600000);
    const m = Math.floor((left % 3600000) / 60000);
    const pct = Math.max(0, Math.min(100, Math.round((left / 86400000) * 100)));
    if (left < 2 * 3600000) {
        return { label: `Pencere ${h ? h + " sa " : ""}${m} dk`, cls: "closing", pct, closed: false };
    }
    return { label: `${h} sa`, cls: "open", pct, closed: false };
}

export function fmtClock(utc) {
    const ms = parseUtc(utc);
    if (!ms) {
        return "";
    }
    const d = new Date(ms);
    return `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
}

/** Wrap a handler: never let an exception escape into the POS. */
export function safe(fn, label = "cz_pos_whatsapp") {
    return function (...args) {
        try {
            const res = fn.apply(this, args);
            if (res && typeof res.catch === "function") {
                return res.catch((e) => console.warn(label, e));
            }
            return res;
        } catch (e) {
            console.warn(label, e);
        }
    };
}
