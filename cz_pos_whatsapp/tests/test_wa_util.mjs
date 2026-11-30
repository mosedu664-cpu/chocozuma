// Plain-node check of the client timer rules (mirror of tests/test_waiting.py::TestHonestTimer).
//   node cz_pos_whatsapp/tests/test_wa_util.mjs          (TZ=Europe/Istanbul is set below)
// Not loaded by Odoo: static/src/stub/wa_util.js has no Odoo import, so node can run it as it is.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

process.env.TZ = "Europe/Istanbul";
const here = dirname(fileURLToPath(import.meta.url));
const tmp = join(mkdtempSync(join(tmpdir(), "czwa-")), "wa_util.mjs");
writeFileSync(tmp, readFileSync(join(here, "..", "static", "src", "stub", "wa_util.js"), "utf8"));
const u = await import(pathToFileURL(tmp).href);

const INFO = { open_from: 8.0, open_to: 23.5 };
const local = (s) => new Date(s + "+03:00").getTime(); // Istanbul wall clock → ms
const utc = (ms) => new Date(ms).toISOString().slice(0, 19).replace("T", " ");
const thread = (since, extra = {}) => ({ unanswered: true, wait_since: utc(since), last_in_at: utc(since), ...extra });

// during the day: counts from the message
let now = local("2026-11-30T12:07:00");
assert.equal(u.waitMinutes(thread(local("2026-11-30T12:00:00")), now, INFO), 7);
assert.equal(u.urgency(thread(local("2026-11-30T12:00:00")), now, INFO), "amber");
assert.equal(u.urgency(thread(local("2026-11-30T12:05:00")), now, INFO), "fresh");
assert.equal(u.urgency(thread(local("2026-11-30T11:50:00")), now, INFO), "red");

// after-hours message (01:30, after the 23:30 closing) counts from 08:00
now = local("2026-11-30T08:06:00");
assert.equal(u.waitMinutes(thread(local("2026-11-30T01:30:00")), now, INFO), 6);
assert.equal(u.waitMinutes(thread(local("2026-11-29T23:45:00")), now, INFO), 6);

// the «249 dk» bug: a message from before the last closing is never moved to opening time
now = local("2026-11-30T12:09:00");
const y2200 = thread(local("2026-11-29T22:00:00"));
assert.equal(u.waitMinutes(y2200, now, INFO), 14 * 60 + 9);
assert.equal(u.fmtWait(u.waitMinutes(y2200, now, INFO)), "14 sa 9 dk");

// older than 24 h: not waiting at all (no timer, no level, no badge) → «Eski»
const old = thread(local("2026-11-27T15:00:00"));
assert.equal(u.isWaiting(old, now), false);
assert.equal(u.isStale(old, now), true);
assert.equal(u.waitMinutes(old, now, INFO), 0);
assert.equal(u.level(old, now, INFO), "none");
assert.equal(u.urgency(old, now, INFO), "");
// a server-side stale flag is enough too
assert.equal(u.isStale({ unanswered: false, stale: true }, now), true);
// answered: neither
assert.equal(u.isWaiting({ unanswered: false }, now), false);
assert.equal(u.isStale({ unanswered: false }, now), false);

// closed hours (03:00): paused, calm
now = local("2026-11-30T03:00:00");
const night = thread(local("2026-11-30T02:00:00"));
assert.equal(u.isOffHours(INFO, now), true);
assert.equal(u.waitMinutes(night, now, INFO), 0);
assert.equal(u.level(night, now, INFO), "none");
assert.equal(u.urgency(night, now, INFO), "off");

// always open (same hours) and after-midnight closing (10:00–02:00)
assert.equal(u.waitMinutes(night, now, { open_from: 0, open_to: 0 }), 60);
assert.equal(u.isOffHours({ open_from: 10, open_to: 2 }, local("2026-11-30T01:00:00")), false);
assert.equal(u.isOffHours({ open_from: 10, open_to: 2 }, local("2026-11-30T03:00:00")), true);
assert.equal(u.waitMinutes(thread(local("2026-11-30T03:00:00")), local("2026-11-30T10:04:00"), { open_from: 10, open_to: 2 }), 4);

// Beklet keeps the colour neutral
now = local("2026-11-30T12:20:00");
assert.equal(u.urgency(thread(local("2026-11-30T12:00:00"), { hold_until: utc(now + 120000) }), now, INFO), "hold");

// small formatters
assert.equal(u.fmtWait(0), "şimdi");
assert.equal(u.fmtWait(7), "7 dk");
assert.equal(u.fmtWait(120), "2 sa");
assert.equal(u.relTime(utc(now - 20000), now), "şimdi");
assert.equal(u.relTime(utc(now - 5 * 60000), now), "5 dk");
assert.equal(u.relTime(utc(local("2026-11-30T09:15:00")), now), "09:15");
assert.equal(u.relTime(utc(local("2026-11-29T22:00:00")), now), "Dün");
assert.equal(u.dayInfo(utc(local("2026-11-30T00:10:00")), now).label, "Bugün");
assert.equal(u.dayInfo(utc(local("2026-11-28T10:00:00")), now).label, "28 Kasım");
assert.equal(u.avatarTone({ name: "Elif Şahin" }), u.avatarTone({ name: "elif şahin" }));
assert.equal(u.avatarTone({ name: "" }), "x");
assert.equal(u.avatarTone({ name: "905321234567" }), "x");
console.log("wa_util: all timer checks passed");
