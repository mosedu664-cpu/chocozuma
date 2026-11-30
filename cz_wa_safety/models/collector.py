# -*- coding: utf-8 -*-
"""Request-local record of what went wrong while one webhook delivery was processed.

The vendor code (RC Studio's ``whatsapp_coexistence``) and Odoo's ``whatsapp`` swallow the error of
a single change on purpose (savepoint + ``_logger.exception``) so that one bad change does not
lose the others. That is right for the live delivery, but it also means the failure would be
*silent*: the delivery is answered 200 and Meta never sends it again.

Instead of copying the vendor's loops into this module, a logging handler listens to those two
loggers while a delivery (or a replay) is being processed and records every ERROR they emit into
the collector of the current thread (``contextvars``: one per request / cron job). Warnings are
kept as notes (e.g. "conversation with X skipped"), they do not make the row fail.

Pure python: no Odoo import, so it is unit-tested with plain python too.
"""
import contextvars
import logging

WATCHED_LOGGERS = ("odoo.addons.whatsapp_coexistence", "odoo.addons.whatsapp")

_current = contextvars.ContextVar("cz_wa_safety_collector", default=None)
_formatter = logging.Formatter()


class Collector:
    __slots__ = ("failures", "notes", "field")

    def __init__(self):
        self.failures = []   # list of str (message + traceback tail)
        self.notes = []      # warnings worth keeping on the row
        self.field = None    # change being processed, for labels

    def fail(self, text):
        label = "[%s] " % self.field if self.field else ""
        self.failures.append(label + (text or "error"))

    def note(self, text):
        if len(self.notes) < 50:
            self.notes.append(text)

    @property
    def failed(self):
        return bool(self.failures)


def begin():
    """Start collecting for this thread; returns (collector, token)."""
    collector = Collector()
    return collector, _current.set(collector)


def end(token):
    try:
        _current.reset(token)
    except (ValueError, RuntimeError):  # token from another context: just clear
        _current.set(None)


def current():
    return _current.get()


class _CollectingHandler(logging.Handler):
    def emit(self, record):
        collector = _current.get()
        if collector is None:
            return
        try:
            text = record.getMessage()
            if record.exc_info:
                text = "%s\n%s" % (text, _formatter.formatException(record.exc_info))
            if record.levelno >= logging.ERROR:
                collector.fail("%s: %s" % (record.name, text))
            elif record.levelno >= logging.WARNING:
                collector.note(text[:500])
        except Exception:  # noqa: BLE001 - a log handler must never raise
            pass


_HANDLER = _CollectingHandler(level=logging.WARNING)


def install():
    """Attach the handler once to the watched loggers (idempotent, safe on reload)."""
    for name in WATCHED_LOGGERS:
        logger = logging.getLogger(name)
        if not any(isinstance(h, _CollectingHandler) for h in logger.handlers):
            logger.addHandler(_HANDLER)


def uninstall():
    for name in WATCHED_LOGGERS:
        logger = logging.getLogger(name)
        for handler in [h for h in logger.handlers if isinstance(h, _CollectingHandler)]:
            logger.removeHandler(handler)
