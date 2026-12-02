# -*- coding: utf-8 -*-
"""Pure helpers of the webhook safety net: no Odoo import, unit-tested with plain python.

Everything that decides something (what a payload contains, which messages are new, whether a
status may be written, when to retry, whom to alert) lives here so it can be tested without a
database. The ORM side (cz_wa_safety/models/*.py, controllers/main.py) only applies the answers.
"""
import json
from datetime import timedelta

# Rows that may be replayed by the cron, and how many times.
MAX_ATTEMPTS = 5
# Minutes to wait before attempt n+1, n = attempts already made (0 = never replayed).
BACKOFF_MINUTES = (0, 10, 30, 60, 180, 360)
# A delivery that failed in a collision (two messages of one guest processed at the same time,
# e.g. a burst of stickers) is replayed this many seconds later instead of at the next 10-min run.
FAST_RETRY_SECONDS = 20
# A row still "received" after this long was never confirmed: the worker died or timed out.
STALE_RECEIVED_MINUTES = 30
# Retention (KVKK: payloads carry names, numbers and message texts).
KEEP_DONE_DAYS = 14
KEEP_FAILED_DAYS = 60
# Alerts
ALERT_BURST = 3            # more than this many failures within ALERT_WINDOW -> alert
ALERT_WINDOW_MINUTES = 60
ALERT_MIN_GAP_MINUTES = 60  # at most one alert per hour
# Hard cap on the stored body: a real Meta delivery (even a history chunk) is far below this.
MAX_PAYLOAD_CHARS = 20 * 1024 * 1024


def decode_body(raw):
    """The exact request body as text (bytes -> str), never raising."""
    if raw is None:
        return ""
    if isinstance(raw, bytes):
        return raw.decode("utf-8", errors="replace")
    return str(raw)


def parse_payload(text):
    """dict or None: the JSON body, None if it is not a JSON object."""
    try:
        data = json.loads(text or "")
    except (ValueError, TypeError):
        return None
    return data if isinstance(data, dict) else None


def iter_changes(payload):
    """(entry_id, field, value) for every change of a Meta delivery; tolerant of junk."""
    if not isinstance(payload, dict):
        return
    for entry in payload.get("entry") or []:
        if not isinstance(entry, dict):
            continue
        entry_id = str(entry.get("id") or "")
        for change in entry.get("changes") or []:
            if not isinstance(change, dict):
                continue
            value = change.get("value")
            yield entry_id, change.get("field"), value if isinstance(value, dict) else {}


def summarize(payload):
    """What the journal stores next to the raw body: fields, entry ids, wamids, counts."""
    fields, entry_ids, wamids = [], [], []
    statuses = 0
    for entry_id, field, value in iter_changes(payload):
        if entry_id and entry_id not in entry_ids:
            entry_ids.append(entry_id)
        if field and field not in fields:
            fields.append(str(field))
        for key in ("messages", "message_echoes"):
            for msg in value.get(key) or []:
                if isinstance(msg, dict) and msg.get("id"):
                    wamids.append(str(msg["id"]))
        for packet in value.get("history") or []:
            for thread in (packet or {}).get("threads") or []:
                for msg in (thread or {}).get("messages") or []:
                    if isinstance(msg, dict) and msg.get("id"):
                        wamids.append(str(msg["id"]))
        statuses += len([s for s in value.get("statuses") or [] if isinstance(s, dict)])
    return {
        "fields": fields,
        "entry_ids": entry_ids,
        "wamids": wamids,
        "message_count": len(wamids),
        "status_count": statuses,
    }


def filter_new_messages(value, known_uids):
    """Copy of ``value`` whose ``messages`` only holds wamids not in ``known_uids``.

    Idempotence of a replay: a message already in whatsapp.message (msg_uid) is not processed
    twice. Returns (new_value, skipped_count). Messages without an id are kept (Odoo decides).
    """
    messages = value.get("messages") or []
    known = set(known_uids or ())
    keep = [m for m in messages if not (isinstance(m, dict) and m.get("id") in known)]
    return dict(value, messages=keep), len(messages) - len(keep)


# ---------------------------------------------------------------------------------------------
# Delivery statuses (ticks)
# ---------------------------------------------------------------------------------------------
# Meta status -> whatsapp.message.state
STATUS_TO_STATE = {"failed": "error", "played": "read"}
# Forward order of outgoing states. Anything not listed is not part of the tick ladder.
STATE_RANK = {"outgoing": 0, "sent": 1, "delivered": 2, "read": 3, "replied": 4}
TERMINAL_ERROR_STATES = ("error", "bounced", "cancel")


def target_state(meta_status, known_states):
    """The state a Meta status maps to, or None when this Odoo cannot store it."""
    if not meta_status:
        return None
    state = STATUS_TO_STATE.get(meta_status, meta_status)
    return state if state in known_states else None


def status_allowed(current, new, known_states):
    """True if a message in state ``current`` may move to ``new`` (both Odoo states).

    Forward only: sent < delivered < read < replied, never downgraded, never rewritten to the
    same value. ``error`` only from a state before delivery (outgoing/sent). Inbound messages
    (``received``) never take statuses. From an error state a later positive status from Meta
    is accepted (Meta is the authority on what reached the phone), a second error is not.
    """
    if new is None or new not in known_states or current is None:
        return False
    if current == new or current == "received":
        return False
    if new == "error":
        return current in ("outgoing", "sent")
    if new not in STATE_RANK:
        return False
    if current in TERMINAL_ERROR_STATES:
        return True
    if current not in STATE_RANK:
        return False
    return STATE_RANK[new] > STATE_RANK[current]


def filter_statuses(statuses, current_states, known_states):
    """Entries of ``value['statuses']`` worth applying, in order, simulating each write.

    ``current_states``: {wamid: state} of the messages that exist in Odoo. Unknown wamids are
    dropped (nothing to update). Returns [(status_entry, new_state)].
    """
    current = dict(current_states or {})
    out = []
    for entry in statuses or []:
        if not isinstance(entry, dict):
            continue
        uid = entry.get("id")
        if uid not in current:
            continue
        new = target_state(entry.get("status"), known_states)
        if status_allowed(current[uid], new, known_states):
            out.append((entry, new))
            current[uid] = new
    return out


def failure_reason(entry):
    """Human text of a failed status: errors[0].title / message / code."""
    errors = (entry or {}).get("errors") or []
    if not errors or not isinstance(errors[0], dict):
        return "WhatsApp: failed"
    err = errors[0]
    parts = [str(err[k]) for k in ("code", "title", "message") if err.get(k)]
    details = (err.get("error_data") or {}).get("details") if isinstance(err.get("error_data"), dict) else None
    if details:
        parts.append(str(details))
    return " : ".join(parts) or "WhatsApp: failed"


# ---------------------------------------------------------------------------------------------
# Replay scheduling, alerts, misc.
# ---------------------------------------------------------------------------------------------
def next_attempt_delay(attempts):
    """timedelta to wait after ``attempts`` replays, None when no automatic retry is left."""
    if attempts >= MAX_ATTEMPTS:
        return None
    return timedelta(minutes=BACKOFF_MINUTES[min(attempts, len(BACKOFF_MINUTES) - 1)])


def should_alert(failed_after_replay, failures_last_window, last_alert_at, now):
    """One alert per hour max, when a row is still failed after a replay or failures burst."""
    if not failed_after_replay and failures_last_window <= ALERT_BURST:
        return False
    if last_alert_at and now - last_alert_at < timedelta(minutes=ALERT_MIN_GAP_MINUTES):
        return False
    return True


def parse_ids(text):
    """'3, 7,x,9' -> [3, 7, 9]"""
    out = []
    for part in (text or "").replace(";", ",").split(","):
        part = part.strip()
        if part.isdigit() and int(part) not in out:
            out.append(int(part))
    return out


def first_line(text, limit=200):
    """One readable line for list views and alerts: the first line, or for a traceback its
    prefix (``[field]``) and the exception itself (the last line), not "Traceback (...)"."""
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    if not lines:
        return ""
    first = lines[0]
    if "Traceback (most recent call last)" in first and len(lines) > 1:
        prefix = first.split("Traceback")[0].strip()
        return ("%s %s" % (prefix, lines[-1])).strip()[:limit]
    return first[:limit]


def tail(text, max_lines=40, max_chars=8000):
    """Last lines of a traceback: enough to diagnose, bounded in size."""
    lines = (text or "").rstrip().splitlines()[-max_lines:]
    return "\n".join(lines)[-max_chars:]


def matches_marker(marker, text):
    """Staging test hook: a non-empty marker found in the text."""
    return bool(marker) and marker in (text or "")
