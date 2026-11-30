# -*- coding: utf-8 -*-
"""Quick replies per POS (18.0.1.1.3): empty «Şubeler» = every POS; a branch reply hides the general reply with
the same code on that POS only. Needs Odoo:  odoo-bin -d db -u cz_pos_whatsapp --test-tags cz_pos_whatsapp
"""
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install", "cz_pos_whatsapp")
class TestQuickReplyPerPos(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        Config = cls.env["pos.config"]
        cls.pos_a = Config.create({"name": "CZ test A"})
        cls.pos_b = Config.create({"name": "CZ test B"})
        Reply = cls.env["cz.pos.wa.quick.reply"]
        cls.general = Reply.create({"name": "Havale", "code": "cz_test_havale", "body": "genel"})
        cls.only_a = Reply.create({"name": "Havale A", "code": "cz_test_havale", "body": "yalnız A",
                                   "config_ids": [(6, 0, cls.pos_a.ids)]})
        cls.free = Reply.create({"name": "Serbest", "body": "kodsuz"})

    def _codes(self, config):
        return self.env["cz.pos.wa.quick.reply"]._cz_for_config(config)

    def test_branch_reply_replaces_general_on_its_pos(self):
        got = self._codes(self.pos_a)
        self.assertIn(self.only_a, got)
        self.assertNotIn(self.general, got)
        self.assertIn(self.free, got)

    def test_other_pos_keeps_general(self):
        got = self._codes(self.pos_b)
        self.assertIn(self.general, got)
        self.assertNotIn(self.only_a, got)
        self.assertIn(self.free, got)

    def test_existing_records_stay_global(self):
        """Every reply that existed before the field was added has no «Şubeler»: visible on every POS."""
        shipped = self.env.ref("cz_pos_whatsapp.qr_beklet")
        self.assertFalse(shipped.config_ids)
        self.assertIn(shipped, self._codes(self.pos_a))
        self.assertIn(shipped, self._codes(self.pos_b))

    def test_shipped_texts_name_no_branch(self):
        for xmlid in ("qr_selam", "qr_menu", "qr_odeme", "qr_kakao"):
            body = self.env.ref("cz_pos_whatsapp." + xmlid).body.lower()
            self.assertNotIn("kayaşehir", body)
            self.assertNotIn("metrokent", body)
