# -*- coding: utf-8 -*-
"""Journal every WhatsApp webhook delivery before it is processed.

Both routes are inherited, not edited (RC Studio's files stay untouched):

* ``/whatsapp/coexistence/webhook/<account_id>/<token>`` (direct, coexistence): ``deliver`` and
  ``_process_change`` of ``WhatsAppCoexDirectWebhook``.
* ``/whatsapp/webhook/`` (native, already extended by ``WhatsAppCoexWebhook``): ``webhookpost``.

For each POST:
1. the raw body is written to ``cz.wa.webhook.log`` in a separate transaction, committed at once;
2. the original route runs, unchanged, with a request-local collector listening to the errors the
   vendor/native code logs and swallows (see models/collector.py);
3. the row is closed from cursor hooks of the request's own transaction: ``postcommit`` -> done
   (or failed if a change failed), ``postrollback`` -> failed (Odoo rolls back before retrying a
   concurrency error). So "done" means "committed". An unhandled exception closes the row as
   failed immediately (Odoo closes that cursor without running rollback hooks). A row that is
   never closed (worker killed, commit error) is turned into failed by the cron after 30 min.

Any problem inside the journal is logged as a warning and ignored: the webhook answers exactly as
before. Responses are not changed.
"""
import json
import logging
import traceback

from odoo import http
from odoo.http import request

from odoo.addons.whatsapp_coexistence.controllers.main import (
    WhatsAppCoexDirectWebhook,
    WhatsAppCoexWebhook,
)

from ..models import collector as wa_collector
from ..models import wa_safety_logic as logic
from ..models.webhook_log import journal_close, journal_open, outcome

_logger = logging.getLogger(__name__)


def _hook_close(log_id, coll, extra_errors, status_code=None):
    """Register postcommit/postrollback hooks that close the journal row. Never raises."""
    if not log_id:
        return
    try:
        registry = request.env.registry
        cr = request.env.cr

        def _committed():
            state, error = outcome(coll, "\n\n".join(extra_errors) if extra_errors else None)
            if state == "done" and status_code and status_code >= 400:
                state = "ignored"
                error = "HTTP %s answered by the route (nothing processed)" % status_code
            # committed but a change failed (vendor/native code logged and swallowed the error):
            # typically a collision with a parallel delivery of the same guest -> retry in seconds
            journal_close(registry, log_id, state, error, coll.notes if coll else None,
                          fast_retry=(state == "failed"))

        def _rolled_back():
            state, error = outcome(coll, "\n\n".join(extra_errors) if extra_errors else None)
            journal_close(registry, log_id, "failed",
                          "Request transaction rolled back.\n\n%s" % (error or ""),
                          coll.notes if coll else None)

        cr.postcommit.add(_committed)
        cr.postrollback.add(_rolled_back)
    except Exception:  # noqa: BLE001
        _logger.warning("cz_wa_safety: could not register the journal hooks", exc_info=True)


def _fail_now(log_id, coll, tb_text):
    try:
        _state, error = outcome(coll, logic.tail(tb_text))
        journal_close(request.env.registry, log_id, "failed", error, coll.notes if coll else None)
    except Exception:  # noqa: BLE001
        _logger.warning("cz_wa_safety: could not mark row %s failed", log_id, exc_info=True)


def _open_once(route, raw_text, account_id):
    """One row per HTTP request, even when Odoo retries the request after a serialization error."""
    existing = getattr(request, "_cz_wa_log_id", None)
    if existing:
        return existing
    log_id = journal_open(request.env.registry, route, raw_text, account_id)  # never raises
    try:
        request._cz_wa_log_id = log_id
    except Exception:  # noqa: BLE001 - only the retry de-duplication is lost
        pass
    return log_id


class CzSafeDirectWebhook(WhatsAppCoexDirectWebhook):

    @http.route()
    def deliver(self, account_id, token, **kw):
        log_id = None
        try:
            account = request.env["whatsapp.account"]._wacoex_find_by_webhook_token(account_id, token)
            if account:  # never journal unauthenticated junk
                raw_text = logic.decode_body(request.httprequest.get_data())
                log_id = _open_once("direct", raw_text, account.id)
        except Exception:  # noqa: BLE001
            _logger.warning("cz_wa_safety: direct pre-journal failed", exc_info=True)
        if not log_id:
            return super().deliver(account_id, token, **kw)

        coll, ctx_token = wa_collector.begin()
        try:
            res = super().deliver(account_id, token, **kw)
        except Exception:
            # Odoo closes (not rolls back) the cursor after an unhandled error, so rollback hooks
            # would not run: close the row as failed right now, from our own transaction.
            _fail_now(log_id, coll, traceback.format_exc())
            raise
        finally:
            wa_collector.end(ctx_token)
        _hook_close(log_id, coll, [], getattr(res, "status_code", None))
        return res

    def _process_change(self, siblings, change):
        coll = wa_collector.current()
        value = change.get("value") if isinstance(change, dict) else None
        field = change.get("field") if isinstance(change, dict) else None
        if coll:
            coll.field = field
        try:
            # Staging test hook (inert unless the system parameter is set): fail this change.
            marker = request.env["ir.config_parameter"].sudo().get_param(
                "cz_wa_safety.simulate_failure_marker")
            if marker and isinstance(value, dict) and logic.matches_marker(
                    marker, json.dumps(value, ensure_ascii=False)):
                _logger.error("cz_wa_safety: simulated failure of a %s change (marker found)", field)
                if coll:
                    coll.fail("simulated failure (cz_wa_safety.simulate_failure_marker)")
                return None

            res = super()._process_change(siblings, change)

            # Delivery ticks: the vendor's direct route ignores value['statuses'].
            if field == "messages" and isinstance(value, dict) and value.get("statuses"):
                target = siblings._cz_target(value)
                if target:
                    try:
                        with request.env.cr.savepoint():
                            target._cz_process_statuses(value)
                    except Exception:  # noqa: BLE001
                        _logger.warning("cz_wa_safety: statuses failed on account %s", target.id,
                                        exc_info=True)
                        if coll:
                            coll.fail("statuses: %s" % logic.tail(traceback.format_exc()))
            return res
        finally:
            if coll:
                coll.field = None


class CzSafeNativeWebhook(WhatsAppCoexWebhook):

    @http.route()
    def webhookpost(self):
        log_id = None
        try:
            raw_text = logic.decode_body(request.httprequest.data)
            payload = logic.parse_payload(raw_text)
            entry_ids = logic.summarize(payload)["entry_ids"] if payload else []
            if entry_ids:
                # only deliveries for a business account configured here (keeps internet junk out)
                account = request.env["whatsapp.account"].sudo().search(
                    [("account_uid", "in", entry_ids)], limit=1)
                if account:
                    log_id = _open_once("native", raw_text, account.id)
        except Exception:  # noqa: BLE001
            _logger.warning("cz_wa_safety: native pre-journal failed", exc_info=True)
        if not log_id:
            return super().webhookpost()

        coll, ctx_token = wa_collector.begin()
        try:
            res = super().webhookpost()
        except Exception as exc:
            if getattr(exc, "code", None) == 403:  # werkzeug Forbidden: bad signature
                try:
                    journal_close(request.env.registry, log_id, "ignored",
                                  "Signature rejected (403): not processed.")
                except Exception:  # noqa: BLE001
                    pass
            else:
                _fail_now(log_id, coll, traceback.format_exc())
            raise
        finally:
            wa_collector.end(ctx_token)
        _hook_close(log_id, coll, [])
        return res
