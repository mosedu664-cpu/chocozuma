/** @odoo-module **/

import { patch } from "@web/core/utils/patch";
import { DirectPrinter } from "@pos_direct_print/app/direct_printer";
import { czNavState } from "@cz_pos_navbar/nav_state";

const REFRESH_AFTER_PRINT_MS = 6000;
let refreshTimer = null;

/** Copies what pos_direct_print knows about the receipt printer into the bar state (no RPC). */
function mirror(printer, ok) {
    const queue = printer.receiptQueue ? printer.receiptQueue.length : 0;
    czNavState.printPending = (parseInt(printer.pending_print_jobs, 10) || 0) + queue;
    if (ok) {
        czNavState.printFetched = true;
    }
    czNavState.printOffline = !printer.is_hostmachine_online;
}

patch(DirectPrinter.prototype, {
    /** Whoever asks (POS load, payment, a tap): the bar follows. The original result is returned as is. */
    async refresh_printer_info() {
        const res = await super.refresh_printer_info(...arguments);
        try {
            if (this.pos && this.pos.config && this.pos.config.cz_nav_enabled) {
                mirror(this, res === true);
            }
        } catch (e) {
            console.error("cz_pos_navbar: printer mirror", e);
        }
        return res;
    },
    /** A few seconds after a job is handed to the print host, look once whether it is still waiting. */
    async sendPrintingJob() {
        const res = await super.sendPrintingJob(...arguments);
        try {
            const pos = this.pos;
            if (pos && pos.config && pos.config.cz_nav_enabled && pos.direct_printer) {
                clearTimeout(refreshTimer);
                refreshTimer = setTimeout(() => {
                    refreshTimer = null;
                    Promise.resolve()
                        .then(() => pos.refresh_printer_info())
                        .catch((e) => console.error("cz_pos_navbar: printer refresh", e));
                }, REFRESH_AFTER_PRINT_MS);
            }
        } catch (e) {
            console.error("cz_pos_navbar: printer refresh schedule", e);
        }
        return res;
    },
});
