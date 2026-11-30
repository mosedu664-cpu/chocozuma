/** @odoo-module **/

/**
 * Kakao Hattı ✦ — small pure helpers shared by the stub (badge, edge colour)
 * and the lazily loaded panel. No Odoo service is touched here.
 */

export const TAGS = {
    sikayet: { label: "Şikayet", weight: 2.0, cls: "crimson", icon: "alert" },
    durum: { label: "Durum", weight: 1.6, cls: "mustard", icon: "clock" },
    siparis: { label: "Sipariş", weight: 1.5, cls: "green", icon: "bag" },
    adres: { label: "Adres", weight: 1.4, cls: "brown", icon: "pin" },
    odeme: { label: "Ödeme", weight: 1.3, cls: "brown-outline", icon: "card" },
    rezervasyon: { label: "Rezervasyon", weight: 1.0, cls: "green-outline", icon: "calendar" },
    soru: { label: "Soru", weight: 1.0, cls: "grey", icon: "help" },
};

export const AMBER_MIN = 5;
export const RED_MIN = 10;
/** WhatsApp free-reply window. An unanswered guest message older than this is "Eski": calm, never counted. */
export const WINDOW_MS = 24 * 3600000;
const DAY_MS = 24 * 3600000;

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

/**
 * Opening hours of the branch (device local time = Istanbul), same rule as wa_text.opening_bounds:
 * {open, openAt: last opening ≤ now, prevClose: the closing before it}. openAt 0 = always open.
 */
export function openState(info, nowMs) {
    const from = Number(info?.open_from || 0);
    const to = Number(info?.open_to || 0);
    if (from === to) {
        return { open: true, openAt: 0, prevClose: 0 };
    }
    const span = ((((to - from) % 24) + 24) % 24) * 3600000;
    let openAt = todayAt(nowMs, from);
    if (openAt > nowMs) {
        openAt -= DAY_MS;
    }
    return { open: nowMs < openAt + span, openAt, prevClose: openAt - (DAY_MS - span) };
}

/**
 * Really waiting for us now: the server says so (last real message is the guest's, not a closer)
 * AND the guest wrote inside the 24 h window. Checked against the clock here too, so a row leaves
 * «Bekleyen» by itself when its window closes.
 */
export function isWaiting(thread, nowMs) {
    if (!thread?.unanswered) {
        return false;
    }
    const lastIn = parseUtc(thread.last_in_at) || parseUtc(thread.wait_since);
    return !lastIn || nowMs - lastIn < WINDOW_MS;
}

/** Old unanswered message, window closed: «Eski · pencere kapandı». Never alarms. */
export function isStale(thread, nowMs) {
    return Boolean(thread && (thread.stale || (thread.unanswered && !isWaiting(thread, nowMs))));
}

/**
 * Where the timer starts: the guest's FIRST unanswered message. Only a message that arrived while the
 * shop was closed (after the last closing, before the last opening) starts at opening time; an older
 * message is never moved forward (that was the «249 dk» on every old thread).
 */
export function waitStart(thread, nowMs, info) {
    const start = parseUtc(thread?.wait_since);
    if (!start) {
        return 0;
    }
    const st = openState(info, nowMs);
    if (st.openAt && start >= st.prevClose && start < st.openAt) {
        return st.openAt;
    }
    return start;
}

/** Minutes the guest has been waiting; 0 while the shop is closed («Açılışta») or when nobody waits. */
export function waitMinutes(thread, nowMs, info) {
    if (!isWaiting(thread, nowMs)) {
        return 0;
    }
    const start = waitStart(thread, nowMs, info);
    if (!start || !openState(info, nowMs).open) {
        return 0;
    }
    return Math.max(0, Math.floor((nowMs - start) / 60000));
}

export function isOffHours(info, nowMs) {
    return !openState(info, nowMs).open;
}

/** "none" | "amber" | "red" — only for real waiting guests; Beklet keeps it neutral for 5 min. */
export function level(thread, nowMs, info) {
    if (!isWaiting(thread, nowMs) || isOffHours(info, nowMs)) {
        return "none";
    }
    if (thread.hold_until && parseUtc(thread.hold_until) > nowMs) {
        return "none";
    }
    const m = waitMinutes(thread, nowMs, info);
    return m >= RED_MIN ? "red" : m >= AMBER_MIN ? "amber" : "none";
}

/**
 * Look of a row: "" (nobody waits) | "off" (closed hours) | "hold" (Beklet) | "fresh" (green) |
 * "amber" (5 min) | "red" (10 min).
 */
export function urgency(thread, nowMs, info) {
    if (!isWaiting(thread, nowMs)) {
        return "";
    }
    if (isOffHours(info, nowMs)) {
        return "off";
    }
    if (thread.hold_until && parseUtc(thread.hold_until) > nowMs) {
        return "hold";
    }
    const lvl = level(thread, nowMs, info);
    return lvl === "none" ? "fresh" : lvl;
}

/** 0–100: how far the wait is on its way to the crimson limit (ring around the avatar). */
export function waitProgress(thread, nowMs, info) {
    const m = waitMinutes(thread, nowMs, info);
    return Math.max(6, Math.min(100, Math.round((m / RED_MIN) * 100)));
}

/** 0 → "şimdi", 7 → "7 dk", 75 → "1 sa 15 dk" */
export function fmtWait(minutes) {
    const m = Math.max(0, Math.floor(minutes || 0));
    if (m < 1) {
        return "şimdi";
    }
    if (m < 60) {
        return `${m} dk`;
    }
    const h = Math.floor(m / 60);
    return m % 60 ? `${h} sa ${m % 60} dk` : `${h} sa`;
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
        return ub - ua || parseUtc(a.wait_since) - parseUtc(b.wait_since);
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

/** Avatar colour 0–7, always the same for the same guest (name, else phone); "x" = unknown number. */
export function avatarTone(thread) {
    const n = (thread?.name || "").trim();
    if (!n || /\d{4,}/.test(n)) {
        return "x";
    }
    let h = 0;
    for (const ch of n.toLocaleLowerCase("tr-TR")) {
        h = (h * 31 + ch.codePointAt(0)) % 9973;
    }
    return String(h % 8);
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

const MONTHS = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];
const WEEKDAYS = ["Paz", "Pzt", "Sal", "Çar", "Per", "Cum", "Cmt"];

function dayDiff(ms, nowMs) {
    return Math.round((todayAt(nowMs, 0) - todayAt(ms, 0)) / DAY_MS);
}

/** Relative time of a row, recomputed on every tick: "şimdi", "3 dk", "14:02", "Dün", "Cum", "21.11" */
export function relTime(utc, nowMs) {
    const ms = parseUtc(utc);
    if (!ms) {
        return "";
    }
    const diff = nowMs - ms;
    if (diff < 60000) {
        return "şimdi";
    }
    if (diff < 3600000) {
        return `${Math.floor(diff / 60000)} dk`;
    }
    const days = dayDiff(ms, nowMs);
    if (days <= 0) {
        return fmtClock(utc);
    }
    if (days === 1) {
        return "Dün";
    }
    const d = new Date(ms);
    if (days < 7) {
        return WEEKDAYS[d.getDay()];
    }
    return `${String(d.getDate()).padStart(2, "0")}.${String(d.getMonth() + 1).padStart(2, "0")}`;
}

/** Local calendar day of a message: {key: "2026-11-30", label: "Bugün" | "Dün" | "28 Kasım"} */
export function dayInfo(utc, nowMs) {
    const ms = parseUtc(utc);
    if (!ms) {
        return { key: "", label: "" };
    }
    const d = new Date(ms);
    const key = `${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`;
    const days = dayDiff(ms, nowMs);
    let label = `${d.getDate()} ${MONTHS[d.getMonth()]}`;
    if (days <= 0) {
        label = "Bugün";
    } else if (days === 1) {
        label = "Dün";
    } else if (d.getFullYear() !== new Date(nowMs).getFullYear()) {
        label += ` ${d.getFullYear()}`;
    }
    return { key, label };
}

/** Is this timestamp on today's local calendar day? */
export function isToday(utc, nowMs) {
    const ms = parseUtc(utc);
    return Boolean(ms) && dayDiff(ms, nowMs) <= 0;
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
