/** @odoo-module **/

import { Component, useEffect, useRef, useState } from "@odoo/owl";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { czNavState, czSafe, useCzNavClock } from "@cz_pos_navbar/nav_state";
import { useCzNavDropdown } from "@cz_pos_navbar/nav_dropdown";

/**
 * Right zone, our part: "Kasa" (Masraf / Sayım / Küçük Kasa from cz_cash_control, same handlers and the
 * same visibility conditions as its three buttons) and the printer pill (only when something waits).
 */
export class CzNavTools extends Component {
    static template = "cz_pos_navbar.Tools";
    static props = {};

    setup() {
        this.pos = usePos();
        this.nav = useState(czNavState);
        this.clock = useCzNavClock();
        this.kasaRef = useRef("kasa");
        this.dropdown = useCzNavDropdown("kasa", () => this.kasaRef.el);
        this.state = useState({ refreshing: false });

        this.onKasa = czSafe(() => this.dropdown.toggle());
        this.onItem = czSafe((item) => {
            this.dropdown.close();
            return item.run();
        });
        this.onPrinter = czSafe(() => this.refreshPrinter());

        // While the pill is showing, ask again on every tick of the shared clock so it clears by itself.
        let first = true;
        useEffect(
            () => {
                if (first) {
                    first = false;
                    return;
                }
                if (this.printer.show) {
                    this.onPrinter();
                }
            },
            () => [this.clock.now]
        );
    }

    /** Conditions copied from cz_cash_control/static/src/app/navbar/navbar.xml (cz-nav-buttons). */
    get items() {
        const pos = this.pos;
        const config = pos.config;
        if (!config.cz_cash_control) {
            return [];
        }
        const items = [];
        if (config.cash_control) {
            items.push({
                id: "masraf",
                label: "Masraf",
                hint: "Gider veya küçük kasaya aktarım",
                icon: "fa-money",
                run: () => pos.cashMove(),
            });
        }
        if (pos.czShowDrawerCheck) {
            items.push({
                id: "sayim",
                label: "Sayım",
                hint: "Kapatmadan kasa sayımı · PIN",
                icon: "fa-calculator",
                run: () => pos.czDrawerCheck(),
            });
        }
        if (pos.czShowSafe) {
            items.push({
                id: "safe",
                label: "Küçük Kasa",
                hint: "Bakiye ve kasadan ödeme · PIN",
                icon: "fa-lock",
                run: () => pos.czOpenSafe(),
            });
        }
        return items;
    }

    get printer() {
        const on = Boolean(this.pos.config.use_direct_print && this.pos.direct_printer);
        const pending = on ? this.nav.printPending : 0;
        const offline = on && this.nav.printFetched && this.nav.printOffline;
        return {
            show: pending > 0 || offline,
            pending,
            text: pending > 0 ? `${pending} bekliyor` : "Yazıcı kapalı",
            title: pending > 0
                ? `${pending} yazdırma işi bekliyor veya başarısız — yenilemek için dokunun`
                : "Yazıcı bilgisayarı çevrimdışı — yenilemek için dokunun",
        };
    }

    /** Same action as a tap on the old counter: pos.refresh_printer_info() (pos_direct_print). */
    async refreshPrinter() {
        if (this.state.refreshing) {
            return;
        }
        this.state.refreshing = true;
        try {
            await this.pos.refresh_printer_info();
        } finally {
            this.state.refreshing = false;
        }
    }
}
