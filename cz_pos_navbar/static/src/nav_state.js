/** @odoo-module **/

import { onMounted, onWillUnmount, reactive, useState } from "@odoo/owl";

/**
 * Shared, tiny state of the new top bar (cz_pos_navbar).
 *  - guardDown / crashed: raised (in that order) by the guard when anything in the new bar throws
 *    -> the standard bar comes back for the rest of the page's life (see nav_guard.js);
 *  - open: the one dropdown that is open ("more" | "kasa" | null);
 *  - print*: mirror of the receipt DirectPrinter (pos_direct_print), refreshed by printer_patch.js;
 *  - photo: avatar url -> true (a real picture) | false (generated placeholder / unknown).
 */
export const czNavState = reactive({
    guardDown: false,
    crashed: false,
    open: null,
    printPending: 0,
    printOffline: false,
    printFetched: false,
    photo: {},
});

export const CZ_NAV_TICK_MS = 30000;

/** Runs fn; an exception (sync or async) is logged and swallowed: the cashier is never blocked. */
export function czSafe(fn, label = "cz_pos_navbar") {
    return function (...args) {
        try {
            const res = fn.apply(this, args);
            if (res && typeof res.catch === "function") {
                return res.catch((e) => console.error(label, e));
            }
            return res;
        } catch (e) {
            console.error(label, e);
        }
    };
}

/** True when the new bar must be shown for this component (pos + ui in scope). Never throws. */
export function czNavIsOn(pos, ui) {
    try {
        return Boolean(pos && pos.config && pos.config.cz_nav_enabled && ui && !ui.isSmall && !czNavState.crashed);
    } catch {
        return false;
    }
}

// ---------------------------------------------------------------------------------- one shared clock
const clock = reactive({ now: Date.now() });
let clockUsers = 0;
let clockTimer = null;

/** For tests / diagnostics: is the shared 30 s timer running, and for how many components. */
export function czNavClockInfo() {
    return { users: clockUsers, running: clockTimer !== null };
}

/** Subscribes the component to "now", refreshed every 30 s by ONE interval shared by every user. */
export function useCzNavClock() {
    const state = useState(clock);
    onMounted(() => {
        clockUsers += 1;
        clock.now = Date.now();
        if (clockTimer === null) {
            clockTimer = setInterval(() => {
                clock.now = Date.now();
            }, CZ_NAV_TICK_MS);
        }
    });
    onWillUnmount(() => {
        clockUsers = Math.max(0, clockUsers - 1);
        if (clockUsers === 0 && clockTimer !== null) {
            clearInterval(clockTimer);
            clockTimer = null;
        }
    });
    return state;
}

// ---------------------------------------------------------------------------------- text helpers
/** Turkish-safe upper case (i -> İ, ı -> I), independent of the browser locale data. */
export function czUpperTr(text) {
    return String(text || "").replace(/i/g, "İ").replace(/ı/g, "I").toUpperCase();
}

function words(name) {
    return String(name || "").trim().split(/\s+/).filter(Boolean);
}

/** "Öykü Agocuk" -> "ÖA", "ilker ışık" -> "İI", "Mehmet" -> "M". */
export function czInitials(name) {
    const w = words(name);
    if (!w.length) {
        return "?";
    }
    const first = Array.from(w[0])[0] || "";
    const last = w.length > 1 ? Array.from(w[w.length - 1])[0] || "" : "";
    return czUpperTr(first + last);
}

export function czFirstName(name) {
    return words(name)[0] || "";
}

const AVATAR_COLOURS = ["#318D85", "#8A5A3C", "#1F6F68", "#7A4B63", "#A8552F", "#4E6E8E", "#6B7A3A", "#45312B"];

/** Same name -> same colour, every day, on every till. */
export function czNameColour(name) {
    const s = String(name || "");
    let h = 0;
    for (let i = 0; i < s.length; i++) {
        h = (h * 31 + s.charCodeAt(i)) % 100003;
    }
    return AVATAR_COLOURS[h % AVATAR_COLOURS.length];
}

// ---------------------------------------------------------------------------------- order helpers
/** Creation time of an order in ms. date_order is a UTC "YYYY-MM-DD HH:MM:SS" string in the POS models. */
export function czOrderMs(order) {
    const raw = order && (order.date_order || order.create_date);
    if (!raw) {
        return NaN;
    }
    if (typeof raw === "string") {
        const iso = raw.trim().replace(" ", "T");
        return Date.parse(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : iso + "Z");
    }
    if (typeof raw.toMillis === "function") {
        return raw.toMillis(); // luxon DateTime
    }
    if (raw instanceof Date) {
        return raw.getTime();
    }
    return NaN;
}

export function czAgeMinutes(order, now) {
    const ms = czOrderMs(order);
    if (isNaN(ms)) {
        return 0;
    }
    return Math.max(0, Math.floor((now - ms) / 60000));
}

/** "şimdi", "3 dk", "24 dk", "2 sa". */
export function czAgeLabel(minutes) {
    if (minutes < 1) {
        return "şimdi";
    }
    if (minutes < 100) {
        return `${minutes} dk`;
    }
    return `${Math.floor(minutes / 60)} sa`;
}

/** Thresholds from the POS settings, repaired if someone saved nonsense. */
export function czThresholds(config) {
    let warn = parseInt(config && config.cz_nav_warn_min, 10);
    let late = parseInt(config && config.cz_nav_late_min, 10);
    if (!(warn >= 1)) {
        warn = 10;
    }
    if (!(late > warn)) {
        late = warn * 2;
    }
    return { warn, late };
}

export function czAgeLevel(minutes, thresholds) {
    if (minutes >= thresholds.late) {
        return "late";
    }
    return minutes >= thresholds.warn ? "warn" : "ok";
}

/**
 * The quick ("Hızlı") orders: exactly what the core order tabs list
 * (Navbar.getOrderTabs: pos.get_open_orders() without a table), minus the blank orders the POS creates
 * by itself (no line, no customer, no typed name) unless that blank order is the one on screen.
 * Oldest first.
 */
export function czQuickOrders(pos) {
    const current = pos.get_order();
    const list = pos.get_open_orders().filter((order) => {
        if (order.table_id) {
            return false;
        }
        if (current && order.uuid === current.uuid) {
            return true;
        }
        return order.lines.length > 0 || Boolean(order.partner_id) || Boolean(order.floating_order_name);
    });
    const key = (order) => {
        const ms = czOrderMs(order);
        return isNaN(ms) ? Infinity : ms;
    };
    return list.sort((a, b) => key(a) - key(b) || String(a.tracking_number).localeCompare(String(b.tracking_number)));
}

/** Customer name, else the name typed in the table selector, else "#" + the number printed on the ticket. */
export function czOrderTitle(order) {
    const partner = order.partner_id && order.partner_id.name;
    if (partner) {
        return partner;
    }
    if (order.floating_order_name) {
        return String(order.floating_order_name);
    }
    return `#${order.tracking_number}`;
}

/**
 * How much fits in `width` px of the middle zone. Returns { label, compactPlus, visible }.
 * Chips keep at least CHIP px each; the richest layout that shows the most chips wins.
 */
export const CZ_NAV_SIZES = { CHIP: 150, GAP: 8, LABEL: 46, PLUS: 104, PLUS_SQ: 48, MORE: 70, PAD: 20, MAX_CHIPS: 4 };
// PAD is the widest horizontal padding of .cz-nv-mid (navbar.scss); a narrower one only leaves spare room.

export function czQuickLayout(width, count, sizes = CZ_NAV_SIZES) {
    const { CHIP, GAP, LABEL, PLUS, PLUS_SQ, MORE, PAD, MAX_CHIPS } = sizes;
    // how many chips fit with this label / plus variant; -1 = not even the bare buttons
    const fit = (label, compactPlus) => {
        const free = width - PAD - (compactPlus ? PLUS_SQ : PLUS) - (label ? LABEL + GAP : 0);
        let visible = Math.min(count, MAX_CHIPS);
        for (; visible >= 0; visible--) {
            const more = count > visible ? MORE + GAP : 0;
            if (visible * (CHIP + GAP) + more <= free) {
                break;
            }
        }
        return { label, compactPlus, visible };
    };
    const pick = (options) => {
        let best = options[0];
        for (const option of options) {
            if (option.visible > best.visible) {
                best = option;
            }
        }
        return best;
    };
    const compact = [fit(true, true), fit(false, true)];
    let best = pick([fit(true, false), fit(false, false), ...compact]);
    if (best.visible < count) {
        // some orders live under "+N": the plus is a square, as in the approved mock-up
        best = pick(compact);
    }
    if (best.visible < 0) {
        return { label: false, compactPlus: true, visible: 0 };
    }
    return best;
}
