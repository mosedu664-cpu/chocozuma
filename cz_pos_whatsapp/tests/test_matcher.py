# -*- coding: utf-8 -*-
"""Pure tests of the Kakao Hattı text helpers (normaliser, tags, closers, parser, matcher, state).

Run inside Odoo:   odoo-bin -d db -i cz_pos_whatsapp --test-tags cz_pos_whatsapp
Run without Odoo:  python3 cz_pos_whatsapp/tests/test_matcher.py
"""
import importlib.util
import os
import unittest
from datetime import datetime, timedelta

try:  # inside Odoo
    from odoo.addons.cz_pos_whatsapp.models import wa_text
    from odoo.tests import tagged
    from odoo.tests.common import TransactionCase as BaseCase
except ImportError:  # plain python: load the pure module by path, no Odoo needed
    _path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "wa_text.py")
    _spec = importlib.util.spec_from_file_location("wa_text", _path)
    wa_text = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(wa_text)
    BaseCase = unittest.TestCase

    def tagged(*_tags):
        return lambda cls: cls


PRODUCTS = [
    {"id": 1, "names": ["Chocolate Croissant"]},
    {"id": 2, "names": ["Latte"]},
    {"id": 3, "names": ["Iced Latte"]},
    {"id": 4, "names": ["Zuma Roll"]},
    {"id": 5, "names": ["Chocolate Souffle"]},
    {"id": 6, "names": ["Waffle", "Vafıl"]},
    {"id": 7, "names": ["Croissant"]},
    {"id": 8, "names": ["Chocolate Box 11 pcs"]},
    {"id": 9, "names": ["Water"]},
    {"id": 10, "names": ["Turkish Coffee"]},
]


def idx(aliases=()):
    return wa_text.ProductIndex(PRODUCTS, aliases)


@tagged("post_install", "-at_install", "cz_pos_whatsapp")
class TestNormalise(BaseCase):
    def test_turkish_lower_and_fold(self):
        self.assertEqual(wa_text.tr_lower("IŞIK İNCİ"), "ışık inci")
        self.assertEqual(wa_text.fold("ÇİKOLATALI Kruvasan"), "cikolatali kruvasan")
        self.assertEqual(wa_text.fold("Güzel Şöyle Ağaç"), "guzel soyle agac")
        self.assertEqual(wa_text.norm("11'li, gönder!"), "11 li gonder")
        self.assertEqual(wa_text.norm("2×latte"), "2 x latte")


@tagged("post_install", "-at_install", "cz_pos_whatsapp")
class TestTags(BaseCase):
    def test_real_examples(self):
        c = wa_text.classify
        self.assertIn("durum", c("Merhaba kolay gelsin sipariş yola çıktı mı"))
        self.assertEqual(c("Merhaba kolay gelsin sipariş yola çıktı mı")[0], "durum")
        self.assertIn("soru", c("Menü fiyat alabilir miyim"))
        self.assertIn("odeme", c("Kredi kartıyla yapacağım ama"))
        self.assertIn("odeme", c("Merhabalar ödemeyi havale yada nakit yapma şansınız var mı"))
        self.assertEqual(c("Arayabilir misiniz kurye bekliyor")[0], "sikayet")
        self.assertIn("adres", c("A1 134 Gamze ciğerdaş"))
        self.assertIn("siparis", c("11 li gönder"))
        self.assertIn("siparis", c("2 tane çikolatalı kruvasan"))
        self.assertIn("rezervasyon", c("Yarın 4 kişilik masa ayırabilir misiniz"))

    def test_soguk_alone_is_not_a_complaint(self):
        self.assertNotIn("sikayet", wa_text.classify("bir soğuk latte"))
        self.assertIn("sikayet", wa_text.classify("kahve soğuk geldi"))

    def test_primary_tag(self):
        self.assertEqual(wa_text.primary_tag(["soru", "sikayet"]), "sikayet")
        self.assertFalse(wa_text.primary_tag([]))


@tagged("post_install", "-at_install", "cz_pos_whatsapp")
class TestClosers(BaseCase):
    def test_closers(self):
        for text in ("Teşekkürler", "tamam 👍", "🙏", "Çok teşekkür ederim", "Sağolun iyi akşamlar", "ok", "👍👍"):
            self.assertTrue(wa_text.is_closer(text), text)

    def test_not_closers(self):
        for text in ("tamam 2 latte", "Merhaba", "?", "teşekkürler, ne zaman gelir?", "A1 134"):
            self.assertFalse(wa_text.is_closer(text), text)


@tagged("post_install", "-at_install", "cz_pos_whatsapp")
class TestParser(BaseCase):
    def test_quantities(self):
        it = wa_text.parse_segment("2 tane çikolatalı kruvasan")[0]
        self.assertEqual(it["qty"], 2)
        self.assertEqual(it["words"], ["cikolatali", "kruvasan"])
        self.assertEqual(wa_text.parse_segment("x2 latte")[0]["qty"], 2)
        self.assertEqual(wa_text.parse_segment("latte x3")[0]["qty"], 3)
        self.assertEqual(wa_text.parse_segment("iki latte")[0]["qty"], 2)
        self.assertEqual(wa_text.parse_segment("3 adet waffle")[0]["qty"], 3)
        self.assertEqual(wa_text.parse_segment("yarım porsiyon waffle")[0]["qty"], 0.5)

    def test_pack_size_is_not_a_quantity(self):
        for text in ("11 li gönder", "11'li gönder", "11li gönder"):
            it = wa_text.parse_segment(text)[0]
            self.assertEqual(it["size"], "11 li", text)
            self.assertIsNone(it["qty"], text)
            self.assertEqual(it["words"], [], text)

    def test_two_items_in_one_segment(self):
        items = wa_text.parse_segment("2 latte 1 waffle")
        self.assertEqual([(i["qty"], i["words"]) for i in items], [(2, ["latte"]), (1, ["waffle"])])

    def test_modifiers(self):
        it = wa_text.parse_segment("1 latte şekersiz bol köpük")[0]
        self.assertEqual(it["words"], ["latte"])
        self.assertIn("sekersiz", it["mods"])
        self.assertIn("bol kopuk", it["mods"])

    def test_full_message(self):
        res = wa_text.analyse("Merhaba kolay gelsin\n2 tane çikolatalı kruvasan, 11 li gönder, şekersiz\n"
                              "bir de latte\nA1 134 Gamze ciğerdaş\nkapıda kartla")
        keys = [wa_text.item_key(i) for i in res["items"]]
        self.assertEqual(keys, ["cikolatali kruvasan", "11li", "latte"])
        self.assertIn("sekersiz", res["items"][1]["mods"])  # "şekersiz" attaches to the item before it
        self.assertEqual(res["address"], "A1 134 Gamze ciğerdaş")
        self.assertEqual(res["payment"], "kart")

    def test_bir_de_splits(self):
        segs = wa_text.split_segments("11 li gönder bir de latte")
        self.assertEqual(segs, ["11 li gönder", "latte"])

    def test_payment(self):
        self.assertEqual(wa_text.detect_payment("kapıda kartla"), "kart")
        self.assertEqual(wa_text.detect_payment("Nakit ödeyeceğim"), "nakit")
        self.assertEqual(wa_text.detect_payment("IBAN atar mısınız havale yapacağım"), "havale")
        self.assertIsNone(wa_text.detect_payment("havale yada nakit yapma şansınız var mı"))

    def test_questions_are_not_products(self):
        res = wa_text.parse_order("Menü fiyat alabilir miyim", idx())
        self.assertEqual(res["lines"], [])


@tagged("post_install", "-at_install", "cz_pos_whatsapp")
class TestMatcher(BaseCase):
    def top(self, text, aliases=()):
        res = wa_text.parse_order(text, idx(aliases))
        line = res["lines"][0]
        return line["candidates"][0]["product_id"] if line["candidates"] else None, line["band"], line

    def test_turkish_to_english_names(self):
        self.assertEqual(self.top("2 tane çikolatalı kruvasan")[:2], (1, "green"))
        self.assertEqual(self.top("1 kruvasan")[:2], (7, "green"))
        self.assertEqual(self.top("2 vafıl")[:2], (6, "green"))
        self.assertEqual(self.top("1 türk kahvesi")[:2], (10, "green"))

    def test_fuzzy(self):
        pid, b, _line = self.top("2 zuma rol")
        self.assertEqual(pid, 4)
        self.assertIn(b, ("green", "check"))
        pid, b, _line = self.top("1 çikolatalı sufle")
        self.assertEqual(pid, 5)

    def test_modifier_inside_product_name(self):
        self.assertEqual(self.top("1 buzlu latte")[0], 3)
        self.assertEqual(self.top("1 latte")[0], 2)

    def test_pack_size_never_green(self):
        pid, b, _line = self.top("11 li gönder")
        self.assertEqual(pid, 8)
        self.assertEqual(b, "check")

    def test_unknown_with_quantity_is_grey(self):
        _pid, b, line = self.top("2 tane mantı")
        self.assertEqual(b, "grey")
        self.assertEqual(line["qty"], 2)

    def test_learned_alias(self):
        aliases = [{"key": "zumacik", "product_id": 4, "confirmed": True}]
        self.assertEqual(self.top("2 zumacık", aliases)[:2], (4, "green"))
        aliases = [{"key": "zumacik", "product_id": 4, "confirmed": False}]
        self.assertEqual(self.top("2 zumacık", aliases)[:2], (4, "check"))
        aliases = [{"key": "11li", "product_id": 8, "confirmed": True}]
        self.assertEqual(self.top("11'li gönder", aliases)[:2], (8, "green"))

    def test_water_alone(self):
        self.assertEqual(self.top("2 su")[0], 9)

    def test_placeholders(self):
        self.assertEqual(wa_text.unresolved_placeholders("Yaklaşık {süre} dakika {ad}"), ["{süre}", "{ad}"])
        self.assertEqual(wa_text.unresolved_placeholders("Hazır ✦"), [])


@tagged("post_install", "-at_install", "cz_pos_whatsapp")
class TestThreadState(BaseCase):
    def msg(self, mid, minutes, direction, text, kind=None):
        return {"id": mid, "date": datetime(2026, 11, 30, 10, 0) + timedelta(minutes=minutes),
                "dir": direction, "text": text, "kind": kind or ("guest" if direction == "in" else "phone")}

    def test_timer_counts_from_first_unanswered(self):
        st = wa_text.new_state()
        st = wa_text.fold_thread_state(st, self.msg(1, 0, "in", "Merhaba"))
        st = wa_text.fold_thread_state(st, self.msg(2, 3, "in", "2 latte"))
        self.assertTrue(st["unanswered"])
        self.assertEqual(st["wait_since"], datetime(2026, 11, 30, 10, 0))
        self.assertEqual(st["preview"], "2 latte")

    def test_echo_answers_and_closer_does_not_reopen(self):
        st = wa_text.new_state()
        st = wa_text.fold_thread_state(st, self.msg(1, 0, "in", "Sipariş yola çıktı mı"))
        st = wa_text.fold_thread_state(st, self.msg(2, 4, "out", "Yolda ✦", "phone"))
        self.assertFalse(st["unanswered"])
        self.assertEqual(st["reply_delay_sec"], 240)
        self.assertEqual(st["last_out_kind"], "phone")
        st = wa_text.fold_thread_state(st, self.msg(3, 5, "in", "Teşekkürler 🙏"))
        self.assertFalse(st["unanswered"])

    def test_closer_while_waiting_moves_to_answered(self):
        st = wa_text.new_state()
        st = wa_text.fold_thread_state(st, self.msg(1, 0, "in", "2 latte"))
        st = wa_text.fold_thread_state(st, self.msg(2, 1, "in", "tamam"))
        self.assertFalse(st["unanswered"])

    def test_idempotent(self):
        st = wa_text.fold_thread_state(wa_text.new_state(), self.msg(5, 0, "in", "Merhaba"))
        again = wa_text.fold_thread_state(st, self.msg(5, 0, "in", "Merhaba"))
        self.assertEqual(st, again)
        older = wa_text.fold_thread_state(st, self.msg(4, 0, "out", "x"))
        self.assertTrue(older["unanswered"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
