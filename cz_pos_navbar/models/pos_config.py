# -*- coding: utf-8 -*-
import logging
from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

# print.jobs states (wk_odoo_direct_print): Queue, In Progress, Done (= sent to the print host),
# Print Done, Failed. Only these three mean "the paper did not come out (yet)".
PENDING_STATES = ("Queue", "In Progress", "Failed")
PENDING_WINDOW_MIN = 120  # older jobs are history, not something the cashier can act on
PENDING_GRACE_SEC = 20    # a job that was created a moment ago is simply being printed


class PosConfig(models.Model):
    _inherit = "pos.config"

    # pos.config has no field whitelist for the POS loader (pos.load.mixin returns every field),
    # so these three reach the POS without touching any loader.
    cz_nav_enabled = fields.Boolean(
        string="Yeni üst şerit (Hızlı siparişler)", default=False,
        help="Three-zone POS top bar: navigation · open quick orders (Hızlı) · tools. "
             "Off = the standard bar, exactly as before.")
    cz_nav_warn_min = fields.Integer(
        string="Hızlı sipariş: sarı (dk)", default=10,
        help="A quick order that has been open this many minutes turns mustard.")
    cz_nav_late_min = fields.Integer(
        string="Hızlı sipariş: kırmızı (dk)", default=20,
        help="A quick order that has been open this many minutes turns crimson.")

    @api.constrains("cz_nav_warn_min", "cz_nav_late_min")
    def _check_cz_nav_minutes(self):
        for config in self:
            if config.cz_nav_warn_min < 1 or config.cz_nav_late_min <= config.cz_nav_warn_min:
                raise ValidationError(
                    "Hızlı sipariş süreleri: sarı en az 1 dakika, kırmızı sarıdan büyük olmalı.")

    def _cz_nav_pending_print_jobs(self):
        """Print jobs of this POS (receipt printer + its preparation printers) that are really
        waiting or failed, recent enough to matter. One search_count, no write."""
        self.ensure_one()
        printers = self.direct_printer_id
        prep = self.printer_ids
        if "direct_printer_id" in prep._fields:
            printers |= prep.mapped("direct_printer_id")
        if not printers:
            return 0
        now = fields.Datetime.now()
        return self.env["print.jobs"].search_count([
            ("printer_id", "in", printers.ids),
            ("create_date", ">=", now - timedelta(minutes=PENDING_WINDOW_MIN)),
            "|",
            ("state", "=", "Failed"),
            "&", ("state", "in", ("Queue", "In Progress")),
            ("create_date", "<=", now - timedelta(seconds=PENDING_GRACE_SEC)),
        ])

    def get_direct_printer_info(self):
        """pos_direct_print returns 'pending_print_jobs' = every job whose state is not 'Done',
        which also counts the jobs that printed fine ('Print Done') — a number that only grows.
        With the new bar on, the same key carries the jobs that are really waiting / failed."""
        info = super().get_direct_printer_info()
        try:
            if len(self) == 1 and self.cz_nav_enabled and isinstance(info, dict):
                info["pending_print_jobs"] = self._cz_nav_pending_print_jobs()
        except Exception:  # noqa: BLE001 - never break the printer info for a counter
            _logger.warning("cz_pos_navbar: pending print jobs count failed", exc_info=True)
        return info
