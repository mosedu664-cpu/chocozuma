# -*- coding: utf-8 -*-
"""Pure tests of the «Bekleyen» rule: closers, 24 h window, honest timer (owner feedback, 30 Nov 2026).

Run inside Odoo:   odoo-bin -d db -u cz_pos_whatsapp --test-tags cz_pos_whatsapp
Run without Odoo:  python3 cz_pos_whatsapp/tests/test_waiting.py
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


T0 = datetime(2026, 11, 30, 10, 0)


def msg(mid, minutes, direction, text="", kind=None, media=None, base=T0):
    labels = {"image": "Fotoğraf", "video": "Video", "audio": "Sesli mesaj", "sticker": "Çıkartma"}
    return {"id": mid, "date": base + timedelta(minutes=minutes), "dir": direction, "text": text,
            "kind": kind or ("guest" if direction == "in" else "pos"), "label": "x",
            "media_kind": media or False, "media_label": labels.get(media, "")}


def run(*messages):
    st = wa_text.new_state()
    for m in messages:
        st = wa_text.fold_thread_state(st, m)
    return st


@tagged("post_install", "-at_install", "cz_pos_whatsapp")
class TestCloserWords(BaseCase):
    def test_owner_examples_are_closers(self):
        """The exact last messages Mo saw in «Bekleyen» with a red ring."""
        for text in ("Evet", "Hayır", "Tamam dır", "Teşekkür ler", "Rica ederim", "Tamam sorun yok",
                     "5 dakikaya geliyorum"):
            self.assertTrue(wa_text.is_closer(text), text)

    def test_spaces_and_typos(self):
        for text in ("teşekkür ler", "tamam dır", "tmm", "tşk", "tşkler", "eyvallah", "sağ ol", "sağ olun",
                     "sağol", "Sagolun", "saolun", "rica ederim", "peki", "olur", "anlaştık", "görüşürüz",
                     "geliyorum", "10 dk ya geliyorum", "15 dakika sonra geliyoruz", "birazdan geliyorum",
                     "sorun yok", "sorun yok tamam", "kolay gelsin", "TEŞEKKÜRLER", "Teşekkürlerrr",
                     "teşekürler", "tesekkuler", "tamammm", "Tamam.", "tamamdır teşekkürler", "ok", "okey",
                     "Tamam abi sağ ol", "çok teşekkür ederim iyi akşamlar", "Teşekkür ederim, kolay gelsin",
                     "Peki tamam", "Olur teşekkürler", "Hayır teşekkürler", "evet", "hayır", "İyi günler",
                     "Allah razı olsun", "Elinize sağlık", "Görüşmek üzere", "önemli değil"):
            self.assertTrue(wa_text.is_closer(text), text)

    def test_emoji_and_punctuation_only(self):
        for text in ("🙏", "👍👍", "❤️", "👍🏻", "😊🙏", "...", "tamam 👍", "Teşekkürler 🙏🌸"):
            self.assertTrue(wa_text.is_closer(text), text)

    def test_real_requests_are_not_closers(self):
        for text in ("Merhaba", "Merhaba kolay gelsin", "tamam 2 latte", "?", "teşekkürler, ne zaman gelir?",
                     "A1 134", "Evet lütfen gönderin", "Hayır kartla ödeyeceğim", "geliyorum hazır olsun",
                     "5 dakikaya geliyorum sipariş hazır mı", "Menü fiyat alabilir miyim", "11 li gönder",
                     "Arayabilir misiniz kurye bekliyor", "tamam ama adres değişti", "olur mu", "5", "11",
                     "Kredi kartıyla yapacağım ama", "Sipariş yola çıktı mı", "tamamlayın siparişi"):
            self.assertFalse(wa_text.is_closer(text), text)

    def test_evet_hayir_after_a_shop_question(self):
        """«Onaylıyor musunuz?» → «Evet» is an answer the cashier must see."""
        for text in ("Evet", "hayır", "Yok", "aynen"):
            self.assertTrue(wa_text.is_closer(text), text)
            self.assertFalse(wa_text.is_closer(text, after_question=True), text)
        # tamam / ok / thanks stay closers whatever came before (owner's rule: keep it simple)
        for text in ("Tamam", "ok", "Teşekkürler", "Hayır teşekkürler", "Evet tamam"):
            self.assertTrue(wa_text.is_closer(text, after_question=True), text)

    def test_kinds(self):
        self.assertEqual(wa_text.closer_kind("Tamam"), "ack")
        self.assertEqual(wa_text.closer_kind("5 dakikaya geliyorum"), "ack")
        self.assertEqual(wa_text.closer_kind("Teşekkürler"), "thanks")
        self.assertEqual(wa_text.closer_kind("🙏"), "thanks")
        self.assertEqual(wa_text.closer_kind("Tamam teşekkürler"), "ack")
        self.assertIsNone(wa_text.closer_kind("2 latte"))
        self.assertIsNone(wa_text.closer_kind(""))

    def test_is_question(self):
        for text in ("Siparişi onaylıyor musunuz", "Kart mı nakit mi", "Adresiniz nedir?", "Kaç kişi olacaksınız",
                     "Hangi şube"):
            self.assertTrue(wa_text.is_question(text), text)
        for text in ("Siparişiniz yolda ✦", "Afiyet olsun", "Tamamdır hazırlıyoruz", ""):
            self.assertFalse(wa_text.is_question(text), text)


@tagged("post_install", "-at_install", "cz_pos_whatsapp")
class TestWaitingState(BaseCase):
    def test_owner_examples_do_not_wait(self):
        """Shop answered, guest closes with each of the owner's examples → not waiting."""
        for text in ("Evet", "Hayır", "Tamam dır", "Teşekkür ler", "Rica ederim", "Tamam sorun yok",
                     "5 dakikaya geliyorum"):
            st = run(msg(1, 0, "in", "Sipariş yola çıktı mı"), msg(2, 2, "out", "Yolda ✦ 10 dakikaya kapınızda", "phone"),
                     msg(3, 3, "in", text))
            self.assertFalse(st["unanswered"], text)
            self.assertFalse(st["wait_since"], text)
            self.assertEqual(wa_text.wait_status(st, T0 + timedelta(minutes=5)), "answered", text)

    def test_closer_as_only_message_never_starts_a_timer(self):
        for text in ("Evet", "Tamam", "Teşekkürler", "🙏", "Rica ederim"):
            st = run(msg(1, 0, "in", text))
            self.assertFalse(st["unanswered"], text)

    def test_sticker_is_a_closer(self):
        st = run(msg(1, 0, "out", "Afiyet olsun ✦"), msg(2, 1, "in", "", media="sticker"))
        self.assertFalse(st["unanswered"])

    def test_media_only_waits_inside_the_window_only(self):
        """A photo may be a payment receipt: it waits — but only while the 24 h window is open."""
        for media, label in (("image", "Fotoğraf"), ("video", "Video"), ("audio", "Sesli mesaj")):
            st = run(msg(1, 0, "out", "IBAN: TR00 …"), msg(2, 5, "in", "", media=media))
            self.assertTrue(st["unanswered"], media)
            self.assertEqual(st["preview"], label)
            self.assertEqual(st["wait_since"], T0 + timedelta(minutes=5))
            self.assertEqual(wa_text.wait_status(st, T0 + timedelta(hours=2)), "waiting", media)
            self.assertEqual(wa_text.wait_status(st, T0 + timedelta(hours=30)), "stale", media)

    def test_old_unanswered_thread_is_stale_not_waiting(self):
        """03:00 with 74 «waiting»: a real question from three days ago is «Eski», never an alarm."""
        st = run(msg(1, 0, "in", "Menü fiyat alabilir miyim"))
        self.assertTrue(st["unanswered"])
        self.assertEqual(wa_text.wait_status(st, T0 + timedelta(minutes=4)), "waiting")
        self.assertEqual(wa_text.wait_status(st, T0 + timedelta(hours=23, minutes=59)), "waiting")
        self.assertEqual(wa_text.wait_status(st, T0 + timedelta(hours=24)), "stale")
        self.assertEqual(wa_text.wait_status(st, T0 + timedelta(days=3)), "stale")

    def test_window_follows_the_last_guest_message(self):
        st = run(msg(1, 0, "in", "Menü fiyat alabilir miyim"), msg(2, 23 * 60, "in", "Orada mısınız"))
        self.assertEqual(st["wait_since"], T0)  # the timer still counts from the FIRST unanswered message
        self.assertEqual(wa_text.wait_status(st, T0 + timedelta(hours=30)), "waiting")
        self.assertEqual(wa_text.wait_status(st, T0 + timedelta(hours=48)), "stale")

    def test_answered_is_never_stale(self):
        st = run(msg(1, 0, "in", "2 latte"), msg(2, 3, "out", "Hazırlıyoruz ✦"))
        self.assertEqual(wa_text.wait_status(st, T0 + timedelta(days=5)), "answered")

    def test_evet_after_shop_question_waits(self):
        st = run(msg(1, 0, "in", "2 latte"), msg(2, 1, "out", "Kapıda kartla, onaylıyor musunuz?"), msg(3, 2, "in", "Evet"))
        self.assertTrue(st["unanswered"])
        self.assertEqual(st["wait_since"], T0 + timedelta(minutes=2))
        st = run(msg(1, 0, "in", "2 latte"), msg(2, 1, "out", "Siparişiniz hazırlanıyor ✦"), msg(3, 2, "in", "Evet"))
        self.assertFalse(st["unanswered"])

    def test_thanks_right_after_an_unanswered_order_keeps_waiting(self):
        """«2 latte» + «teşekkürler» in the same breath: the order is still unanswered."""
        st = run(msg(1, 0, "in", "2 latte gönderir misiniz"), msg(2, 1, "in", "Teşekkürler 🙏"))
        self.assertTrue(st["unanswered"])
        self.assertEqual(st["wait_since"], T0)
        self.assertEqual(st["preview"], "2 latte gönderir misiniz")
        # an acknowledgement («tamam»), or thanks that come later (answered by a phone call), close it
        st = run(msg(1, 0, "in", "2 latte"), msg(2, 1, "in", "tamam"))
        self.assertFalse(st["unanswered"])
        st = run(msg(1, 0, "in", "Arayabilir misiniz"), msg(2, 9, "in", "Teşekkürler"))
        self.assertFalse(st["unanswered"])

    def test_new_question_after_closer_reopens(self):
        st = run(msg(1, 0, "in", "2 latte"), msg(2, 2, "out", "Hazırlıyoruz"), msg(3, 3, "in", "Tamam"),
                 msg(4, 40, "in", "Sipariş yola çıktı mı"))
        self.assertTrue(st["unanswered"])
        self.assertEqual(st["wait_since"], T0 + timedelta(minutes=40))

    def test_state_keeps_the_question_flag(self):
        st = run(msg(1, 0, "out", "Kaç kişi olacaksınız?"))
        self.assertTrue(st["last_out_question"])
        st = wa_text.fold_thread_state(st, msg(2, 1, "out", "Sizi bekliyoruz ✦"))
        self.assertFalse(st["last_out_question"])


@tagged("post_install", "-at_install", "cz_pos_whatsapp")
class TestHonestTimer(BaseCase):
    OPEN, CLOSE = 8.0, 23.5

    def minutes(self, since, now):
        return wa_text.wait_minutes(since, now, self.OPEN, self.CLOSE)

    def test_counts_from_the_message_during_the_day(self):
        self.assertEqual(self.minutes(datetime(2026, 11, 30, 12, 0), datetime(2026, 11, 30, 12, 7)), 7)

    def test_after_hours_message_counts_from_opening(self):
        # 01:30 at night (after the 23:30 closing) → the timer starts at 08:00
        self.assertEqual(self.minutes(datetime(2026, 11, 30, 1, 30), datetime(2026, 11, 30, 8, 6)), 6)
        # 23:45 the evening before, also after closing
        self.assertEqual(self.minutes(datetime(2026, 11, 29, 23, 45), datetime(2026, 11, 30, 8, 6)), 6)

    def test_message_before_last_closing_is_never_moved_to_opening(self):
        """The «249 dk» bug: every old thread counted from 08:00. A message from yesterday 22:00 that nobody
        answered has really been waiting since 22:00."""
        since = datetime(2026, 11, 29, 22, 0)
        now = datetime(2026, 11, 30, 12, 9)
        self.assertEqual(wa_text.effective_wait_start(since, now, self.OPEN, self.CLOSE), since)
        self.assertEqual(self.minutes(since, now), 14 * 60 + 9)
        old = datetime(2026, 11, 27, 15, 0)
        self.assertEqual(wa_text.effective_wait_start(old, now, self.OPEN, self.CLOSE), old)
        self.assertNotEqual(self.minutes(old, now), 249)

    def test_paused_while_closed(self):
        self.assertEqual(self.minutes(datetime(2026, 11, 30, 2, 0), datetime(2026, 11, 30, 3, 0)), 0)
        self.assertEqual(self.minutes(datetime(2026, 11, 29, 22, 0), datetime(2026, 11, 30, 3, 0)), 0)
        is_open, _o, _c = wa_text.opening_bounds(datetime(2026, 11, 30, 3, 0), self.OPEN, self.CLOSE)
        self.assertFalse(is_open)

    def test_always_open_and_overnight_hours(self):
        self.assertEqual(wa_text.wait_minutes(datetime(2026, 11, 30, 2, 0), datetime(2026, 11, 30, 3, 0), 0, 0), 60)
        # 10:00–02:00: 01:00 is still open, 03:00 is closed, a 03:00 message counts from 10:00
        self.assertTrue(wa_text.opening_bounds(datetime(2026, 11, 30, 1, 0), 10.0, 2.0)[0])
        self.assertFalse(wa_text.opening_bounds(datetime(2026, 11, 30, 3, 0), 10.0, 2.0)[0])
        self.assertEqual(wa_text.wait_minutes(datetime(2026, 11, 30, 3, 0), datetime(2026, 11, 30, 10, 4), 10.0, 2.0), 4)
        self.assertEqual(wa_text.wait_minutes(datetime(2026, 11, 30, 0, 30), datetime(2026, 11, 30, 1, 0), 10.0, 2.0), 30)



@tagged("post_install", "-at_install", "cz_pos_whatsapp")
class TestLateDelivery(BaseCase):
    """3 Dec 2026: a guest's question replayed after a collision was stored after the phone reply.
    The question keeps its WhatsApp time; folded late, it must not reopen the conversation."""

    def test_question_delivered_after_our_reply_does_not_wait(self):
        # question written at 0, our reply at 1, but the question is stored last (id 3)
        st = run(msg(1, -5, "in", "Merhaba"), msg(2, 1, "out", "Buyurun"), msg(3, 0, "in", "Waffle var mı?"))
        self.assertFalse(st["unanswered"])
        self.assertFalse(st["wait_since"])

    def test_reply_delivered_after_new_question_does_not_close(self):
        # our late echo was written before the guest's new question: the question still waits
        st = run(msg(1, 0, "in", "Merhaba"), msg(2, 5, "out", "Buyurun"), msg(3, 10, "in", "Paket var mı?"),
                 msg(4, 8, "out", "Menümüz burada"))
        self.assertTrue(st["unanswered"])
        self.assertEqual(st["wait_since"], T0 + timedelta(minutes=10))

    def test_in_order_still_works(self):
        st = run(msg(1, 0, "in", "Waffle var mı?"), msg(2, 1, "out", "Evet var"))
        self.assertFalse(st["unanswered"])
        st = run(msg(1, 0, "in", "Merhaba"), msg(2, 1, "out", "Buyurun"), msg(3, 2, "in", "Waffle var mı?"))
        self.assertTrue(st["unanswered"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
