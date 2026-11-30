# -*- coding: utf-8 -*-
"""Pure tests of the webhook safety net (payload parsing, idempotence, status ordering, backoff,
alerts, log collector).

Run inside Odoo:   odoo-bin -d db -i cz_wa_safety --test-tags cz_wa_safety
Run without Odoo:  python3 cz_wa_safety/tests/test_logic.py
"""
import importlib.util
import logging
import os
import unittest
from datetime import datetime, timedelta

try:  # inside Odoo
    from odoo.addons.cz_wa_safety.models import collector, wa_safety_logic as logic
    from odoo.tests import tagged
    from odoo.tests.common import TransactionCase as BaseCase
except ImportError:  # plain python: load the pure modules by path
    _dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")

    def _load(name):
        spec = importlib.util.spec_from_file_location(name, os.path.join(_dir, name + ".py"))
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod

    logic = _load("wa_safety_logic")
    collector = _load("collector")
    BaseCase = unittest.TestCase

    def tagged(*_tags):
        return lambda cls: cls

KNOWN = {"outgoing", "sent", "delivered", "read", "replied", "received", "error", "bounced", "cancel"}

DIRECT = {
    "object": "whatsapp_business_account",
    "entry": [{
        "id": "WABA1",
        "changes": [
            {"field": "messages", "value": {
                "metadata": {"phone_number_id": "P1"},
                "contacts": [{"wa_id": "905551112233", "profile": {"name": "Ayşe"}}],
                "messages": [{"id": "wamid.A", "from": "905551112233", "type": "text",
                              "text": {"body": "Merhaba"}},
                             {"id": "wamid.B", "from": "905551112233", "type": "text",
                              "text": {"body": "2 latte"}}],
                "statuses": [{"id": "wamid.OUT1", "status": "delivered"}],
            }},
            {"field": "history", "value": {
                "metadata": {"phone_number_id": "P1"},
                "history": [{"threads": [{"id": "15558151701", "messages": [{"id": "wamid.H1"}]}]}],
            }},
            {"field": "smb_message_echoes", "value": {
                "message_echoes": [{"id": "wamid.E1", "to": "905551112233"}]}},
        ],
    }],
}


@tagged("post_install", "-at_install", "cz_wa_safety")
class TestPayload(BaseCase):

    def test_decode_and_parse(self):
        self.assertEqual(logic.decode_body(b'{"a": "\xc5\x9f"}'), '{"a": "ş"}')
        self.assertEqual(logic.decode_body(b"\xff\xfe"), "��")  # never raises
        self.assertEqual(logic.decode_body(None), "")
        self.assertIsNone(logic.parse_payload("not json"))
        self.assertIsNone(logic.parse_payload("[1, 2]"))
        self.assertEqual(logic.parse_payload('{"x": 1}'), {"x": 1})

    def test_summarize(self):
        info = logic.summarize(DIRECT)
        self.assertEqual(info["fields"], ["messages", "history", "smb_message_echoes"])
        self.assertEqual(info["entry_ids"], ["WABA1"])
        self.assertEqual(info["wamids"], ["wamid.A", "wamid.B", "wamid.H1", "wamid.E1"])
        self.assertEqual(info["message_count"], 4)
        self.assertEqual(info["status_count"], 1)

    def test_summarize_junk(self):
        junk = {"entry": [None, "x", {"id": 5, "changes": [None, {"field": "messages", "value": "bad"}]}]}
        info = logic.summarize(junk)
        self.assertEqual(info["fields"], ["messages"])
        self.assertEqual(info["entry_ids"], ["5"])
        self.assertEqual(info["message_count"], 0)
        self.assertEqual(logic.summarize({})["fields"], [])

    def test_filter_new_messages_idempotent(self):
        value = DIRECT["entry"][0]["changes"][0]["value"]
        new, skipped = logic.filter_new_messages(value, ["wamid.A"])
        self.assertEqual([m["id"] for m in new["messages"]], ["wamid.B"])
        self.assertEqual(skipped, 1)
        self.assertEqual(new["contacts"], value["contacts"])          # rest of the value kept
        self.assertEqual(len(value["messages"]), 2)                     # original untouched
        new, skipped = logic.filter_new_messages(value, ["wamid.A", "wamid.B"])
        self.assertEqual(new["messages"], [])
        self.assertEqual(skipped, 2)
        new, skipped = logic.filter_new_messages({"messages": [{"type": "x"}]}, ["wamid.A"])
        self.assertEqual(len(new["messages"]), 1)  # no id: kept, Odoo decides


@tagged("post_install", "-at_install", "cz_wa_safety")
class TestStatuses(BaseCase):

    def test_target_state(self):
        self.assertEqual(logic.target_state("failed", KNOWN), "error")
        self.assertEqual(logic.target_state("played", KNOWN), "read")
        self.assertEqual(logic.target_state("delivered", KNOWN), "delivered")
        self.assertIsNone(logic.target_state("warning", KNOWN))
        self.assertIsNone(logic.target_state("read", {"sent", "delivered"}))  # tolerant of selection
        self.assertIsNone(logic.target_state(None, KNOWN))

    def test_forward_only(self):
        ok = logic.status_allowed
        self.assertTrue(ok("outgoing", "sent", KNOWN))
        self.assertTrue(ok("sent", "delivered", KNOWN))
        self.assertTrue(ok("sent", "read", KNOWN))           # skipping a step is fine
        self.assertTrue(ok("delivered", "read", KNOWN))
        self.assertFalse(ok("read", "delivered", KNOWN))     # never downgrade
        self.assertFalse(ok("delivered", "sent", KNOWN))
        self.assertFalse(ok("read", "read", KNOWN))          # no rewrite of the same value
        self.assertFalse(ok("replied", "read", KNOWN))
        self.assertFalse(ok("received", "read", KNOWN))      # inbound never takes statuses
        self.assertFalse(ok(None, "read", KNOWN))            # unknown message

    def test_error(self):
        ok = logic.status_allowed
        self.assertTrue(ok("sent", "error", KNOWN))
        self.assertTrue(ok("outgoing", "error", KNOWN))
        self.assertFalse(ok("delivered", "error", KNOWN))
        self.assertFalse(ok("read", "error", KNOWN))
        self.assertFalse(ok("error", "error", KNOWN))
        self.assertTrue(ok("error", "delivered", KNOWN))    # Meta says it reached the phone

    def test_filter_statuses_sequence(self):
        statuses = [
            {"id": "w1", "status": "delivered"},
            {"id": "w1", "status": "sent"},      # late, out of order: dropped
            {"id": "w1", "status": "read"},
            {"id": "w2", "status": "failed", "errors": [{"code": 131047, "title": "Re-engagement"}]},
            {"id": "w3", "status": "read"},      # unknown message: dropped
            {"id": "w4", "status": "played"},
            "junk",
        ]
        current = {"w1": "sent", "w2": "sent", "w4": "delivered"}
        out = logic.filter_statuses(statuses, current, KNOWN)
        self.assertEqual([(e["id"], s) for e, s in out],
                         [("w1", "delivered"), ("w1", "read"), ("w2", "error"), ("w4", "read")])
        self.assertEqual(current["w1"], "sent")  # input not mutated
        # replaying the same statuses on the result changes nothing (idempotent)
        after = {"w1": "read", "w2": "error", "w4": "read"}
        self.assertEqual(logic.filter_statuses(statuses, after, KNOWN), [])

    def test_failure_reason(self):
        self.assertEqual(logic.failure_reason(
            {"errors": [{"code": 131047, "title": "Re-engagement message", "message": "More than 24h",
                         "error_data": {"details": "window closed"}}]}),
            "131047 : Re-engagement message : More than 24h : window closed")
        self.assertEqual(logic.failure_reason({}), "WhatsApp: failed")


@tagged("post_install", "-at_install", "cz_wa_safety")
class TestSchedulingAndAlerts(BaseCase):

    def test_backoff(self):
        self.assertEqual(logic.next_attempt_delay(0), timedelta(0))
        self.assertEqual(logic.next_attempt_delay(1), timedelta(minutes=10))
        self.assertEqual(logic.next_attempt_delay(4), timedelta(minutes=180))
        self.assertIsNone(logic.next_attempt_delay(5))
        self.assertIsNone(logic.next_attempt_delay(9))

    def test_should_alert(self):
        now = datetime(2026, 12, 1, 12, 0)
        self.assertFalse(logic.should_alert(False, 3, None, now))
        self.assertTrue(logic.should_alert(False, 4, None, now))
        self.assertTrue(logic.should_alert(True, 0, None, now))
        self.assertFalse(logic.should_alert(True, 9, now - timedelta(minutes=59), now))  # 1/hour
        self.assertTrue(logic.should_alert(True, 0, now - timedelta(minutes=61), now))

    def test_misc(self):
        self.assertEqual(logic.parse_ids(" 3, 7,x,9;3 "), [3, 7, 9])
        self.assertEqual(logic.parse_ids(""), [])
        self.assertEqual(logic.first_line("\n  Traceback (x)\nline2"), "Traceback (x)")
        self.assertEqual(logic.tail("\n".join(str(i) for i in range(100)), max_lines=3), "97\n98\n99")
        self.assertTrue(logic.matches_marker("CZTEST", '{"body": "CZTEST 1"}'))
        self.assertFalse(logic.matches_marker("", "anything"))
        self.assertFalse(logic.matches_marker(None, "anything"))


@tagged("post_install", "-at_install", "cz_wa_safety")
class TestCollector(BaseCase):

    @staticmethod
    def _emit(name, level, msg, exc=None):
        """Hand a record straight to the collecting handler: no propagation, so the Odoo test
        runner does not see real ERROR logs."""
        exc_info = None
        if exc is not None:
            try:
                raise exc
            except type(exc):
                import sys
                exc_info = sys.exc_info()
        record = logging.getLogger(name).makeRecord(name, level, __file__, 0, msg, (), exc_info)
        collector._HANDLER.handle(record)

    def test_install_idempotent(self):
        collector.install()
        collector.install()
        for name in collector.WATCHED_LOGGERS:
            handlers = [h for h in logging.getLogger(name).handlers
                        if type(h).__name__ == "_CollectingHandler"]
            self.assertEqual(len(handlers), 1)

    def test_collects_only_inside_a_delivery(self):
        vendor = "odoo.addons.whatsapp_coexistence.controllers.main"
        self._emit(vendor, logging.ERROR, "outside any delivery")  # no collector: ignored
        coll, token = collector.begin()
        try:
            coll.field = "history"
            self._emit(vendor, logging.ERROR, "history failed on account 3",
                       ValueError("unformattable number 15558151701"))
            self._emit(vendor, logging.WARNING, "conversation with 15558151701 skipped")
            self._emit("odoo.addons.whatsapp.models.whatsapp_message", logging.ERROR, "native failure")
            self._emit(vendor, logging.INFO, "info is not kept")
        finally:
            collector.end(token)
        self.assertIsNone(collector.current())
        self.assertTrue(coll.failed)
        self.assertEqual(len(coll.failures), 2)
        self.assertIn("[history]", coll.failures[0])
        self.assertIn("ValueError: unformattable number", coll.failures[0])
        self.assertEqual(coll.notes, ["conversation with 15558151701 skipped"])

    def test_handler_routing_through_logger_hierarchy(self):
        """Records of a child logger reach the handler attached to the module logger."""
        collector.install()
        child = logging.getLogger("odoo.addons.whatsapp_coexistence.models.whatsapp_account")
        parent_handlers = logging.getLogger("odoo.addons.whatsapp_coexistence").handlers
        self.assertTrue(child.propagate)
        self.assertIn(collector._HANDLER, parent_handlers)
        # a sibling module whose name only starts the same is NOT watched
        self.assertNotIn(collector._HANDLER, logging.getLogger("odoo.addons.whatsapp_coexistence_x").handlers)


if __name__ == "__main__":
    unittest.main()
