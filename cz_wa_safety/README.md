# cz_wa_safety — WhatsApp webhook safety net (18.0.1.0.0)

**Rule: no payload Meta hands us may ever be lost silently.**

On 30 Nov 2026 a history chunk with a contact Odoo could not format (15558151701) aborted the
database transaction of the coexistence webhook; the delivery answered 500 and was rolled back
every hour, and live guest messages in the same delivery were lost with it.
`whatsapp_coexistence` 3.6.3 added savepoints. This module adds a guarantee **on our side**:
every delivery is stored raw before it is processed, failures are visible, replayed and alerted.

RC Studio's `whatsapp_coexistence` files are **not modified**: everything is done by inheriting
its controllers and `whatsapp.account`.

## How it works

```
Meta POST ──► [1] raw body → cz.wa.webhook.log (state=received)   own cursor, committed at once
          ──► [2] original route runs unchanged (vendor + native code)
                  · a log listener records every ERROR the vendor/native code swallows
                  · direct route: statuses (ticks) applied after each "messages" change
          ──► [3] request transaction commits  → row = done   (or failed if a change failed)
              request rolls back / raises    → row = failed (with the traceback)
              worker killed / never closed   → row stays received → cron marks failed after 30 min
cron every 10 min ──► replay failed rows (max 5, backoff 0/10/30/60/180 min) → replayed | failed
                  ──► alert admins (internal Odoo message, never WhatsApp), max 1 per hour
cron daily       ──► retention: processed rows 14 days, failed rows 60 days
```

* **Routes covered**: `/whatsapp/coexistence/webhook/<account_id>/<token>` (direct, the shop number,
  account 3) and `/whatsapp/webhook/` (native, already extended by the vendor for echoes/history).
  Only authenticated deliveries are journaled: a valid URL token (direct), or an `entry.id` that is
  the business account of a configured `whatsapp.account` (native; a delivery whose signature is
  then rejected is kept as `ignored`).
* **Responses are unchanged.** The direct route still answers 200 once the token is right; any
  error inside the journal itself is logged as a warning and the webhook runs as before.
* **"done" means committed**: the row is closed from the request cursor's `postcommit` hook. A
  concurrency retry by Odoo reuses the same row.
* **Per-change failures**: the vendor deliberately catches the error of one change
  (`_logger.exception` in `_process_change`, in the native override loop and inside
  `_process_history` per message). A logging handler on `odoo.addons.whatsapp_coexistence` and
  `odoo.addons.whatsapp`, active only while a delivery/replay is being processed in that thread
  (`contextvars`), turns each such ERROR into a failure of the row. WARNINGs (e.g. *"conversation
  with 15558151701 skipped (no channel could be created)"*) are kept as notes and do **not** fail
  the row: that contact can never be stored, replaying would not help.
* **Replay is idempotent**:
  * `messages`: wamids already in `whatsapp.message.msg_uid` are removed before
    `account._process_messages(value)` (the same call the direct route makes);
  * `smb_message_echoes`: `_process_message_echoes` skips known wamids (vendor code,
    `search_count msg_uid`);
  * `history`: `_wacoex_import_history_message` skips known wamids, `_wacoex_history_media` only
    completes a placeholder that has no file yet (vendor code, verified);
  * statuses: forward-only (below), so applying them twice changes nothing.
  Each change is replayed in its own savepoint. "Yeniden işle" (button on the form, action on the
  list) replays now, ignoring backoff and the 5-attempt limit.
* **Delivery ticks (direct route)**: the vendor's direct route ignored `value['statuses']`. After
  each `messages` change the statuses are filtered forward-only (outgoing < sent < delivered <
  read < replied; `failed` → `error` only from outgoing/sent; `played` → `read`; values not in
  the field's selection at runtime are dropped; unknown wamids are skipped) and handed to the
  native `whatsapp.message._process_statuses` — the helper Odoo's own webhook uses, already
  overridden by the vendor to tolerate unknown statuses — so failed messages get Odoo's own error
  handling. Kill switch: system parameter `cz_wa_safety.statuses_enabled = 0`.
* **Alerts**: when a row is still failed after its first replay, or more than 3 rows failed within
  an hour. A chatter message on the WhatsApp account, sent to the partners in system parameter
  `cz_wa_safety.alert_partner_ids` (comma-separated partner ids; create it in Settings > Technical >
  System Parameters) or, if missing/empty, to the partners of the active admins (Settings group).
  One alert per hour max (`cz_wa_safety.last_alert_at`).
* **Menu**: WhatsApp > Configuration > **Webhook günlüğü** (admins only). The enterprise menu xmlid
  is not in this repo, so the parent is found at install/update time: the parent of the menu that
  opens the WhatsApp accounts (fallback: Settings > Technical).

## Privacy / retention (KVKK)

Payloads contain names, phone numbers and message texts. Access: Settings group (admins) only —
read/write/delete, no create; nobody else can see the model. Retention cron (daily): `done`,
`replayed`, `ignored` rows are deleted after **14 days**; `failed` (and never-confirmed) rows
after **60 days**. Bodies over 20 MB would be truncated and marked not replayable (a real Meta
delivery is far smaller).

## Tests

```
python3 cz_wa_safety/tests/test_logic.py            # pure, no Odoo (payload parsing, idempotence
                                                    # filter, status ordering, backoff, alerts, log collector)
odoo-bin -d <db> -i cz_wa_safety --test-tags cz_wa_safety   # same tests inside Odoo
```

The separate-cursor / postcommit behaviour cannot be simulated without Odoo: verify it on staging.

## Staging checklist (must pass before production)

Install `cz_wa_safety` on the staging branch. Values in `<...>` are placeholders: take them from the
staging account form (field *Direct Webhook URL*), never paste real tokens in chats or tickets.

**(a) A delivery is journaled and closed**

```bash
curl -sS -i -X POST 'https://<staging-host>/whatsapp/coexistence/webhook/<account_id>/<token>' \
  -H 'Content-Type: application/json' \
  --data '{"object":"whatsapp_business_account","entry":[{"id":"<WABA_ID of the account>","changes":[{"field":"messages","value":{"messaging_product":"whatsapp","metadata":{"display_phone_number":"<business number>","phone_number_id":"<phone_uid of the account>"},"contacts":[{"wa_id":"<test customer number, digits>","profile":{"name":"CZ Test"}}],"messages":[{"from":"<test customer number, digits>","id":"wamid.CZTEST-0001","timestamp":"<unix now>","type":"text","text":{"body":"CZ safety test 1"}}]}}]}]}'
```

Expect `HTTP 200 OK`; in *Webhook günlüğü* a row `messages`, state **İşlendi** (done), 1 message;
the text appears in the customer's Discuss channel. Open the row and press *Yeniden işle*: state
*Yeniden işlendi*, notes empty, and **no duplicate** message in Discuss (our wamid filter). With a
wrong token: `403`, **no** row.

**(b) A failing change is kept, then replayed**

1. Settings > Technical > System Parameters: create `cz_wa_safety.simulate_failure_marker` =
   `CZFAIL`.
2. Send the curl of (a) with a new id `wamid.CZTEST-0002` and body `CZFAIL 2`. Expect 200, the row
   **Hatalı** (failed) with error "simulated failure", the message **not** in Discuss.
3. Run the cron *WhatsApp safety net: replay failed webhook deliveries* (Run Manually): attempts 1,
   still failed (marker present), *Sonraki deneme* ~10 min later.
4. Delete the system parameter, press *Yeniden işle*: state *Yeniden işlendi*, the message appears
   in Discuss once.
5. Optional, real data path: post a `history` change whose thread id is `15558151701`: the row is
   done with the note *"conversation with 15558151701 skipped"* (expected: that contact cannot be
   stored, the rest of the chunk is imported).

**(c) Alert received**

After step (b)3 (a row still failed after one replay), the cron posts on the WhatsApp account's
chatter a message *"WhatsApp webhook: işlenemeyen teslimatlar"* to the admins (or to
`cz_wa_safety.alert_partner_ids`); check the Discuss inbox of an admin. Running the cron again
within the hour sends **no** second alert.

**(d) Ticks update**

Send a template/message from Odoo to a test phone on the coexistence account; read it on the phone.
The row `messages` with *Durum bildirimi* > 0 is done, and the message in Odoo moves sent →
delivered → read (blue ticks in Discuss / Kakao Hattı). Re-posting an older `delivered` status for
that wamid (curl with `"statuses":[{"id":"<wamid>","status":"delivered","timestamp":"<unix>","recipient_id":"<number>"}]`)
must **not** move it back from read.

**(e) Load / safety**: watch the Odoo.sh logs during a normal hour: no `cz_wa_safety:` warnings;
webhook response times unchanged.

## Rollback

Uninstall `cz_wa_safety`: the routes go back to the vendor's code (restart of the workers on
Odoo.sh after uninstall), the journal table, crons and menu are removed. Uninstalling has **no
effect on the webhooks** themselves (same URLs, same answers). Ticks only: set
`cz_wa_safety.statuses_enabled = 0` without uninstalling.

## Files

```
cz_wa_safety/
├── __manifest__.py
├── controllers/main.py          journal around both routes; statuses on the direct route; test hook
├── models/wa_safety_logic.py    pure decisions (parsing, idempotence, tick ordering, backoff, alerts)
├── models/collector.py          request-local failure collector (logging handler, contextvars)
├── models/webhook_log.py        cz.wa.webhook.log, separate-cursor writes, replay, crons, alert, menu
├── models/whatsapp_account.py   replay dispatch (idempotent), forward-only statuses
├── data/{config_data,cron}.xml  statuses switch; replay cron (10 min), retention cron (daily)
├── views/webhook_log_views.xml  list/form/search, "Yeniden işle", menu (placed at runtime)
├── security/ir.model.access.csv admins only
└── tests/test_logic.py          pure tests, also run by Odoo
```
