/** @odoo-module **/

import { Component, onError, useState } from "@odoo/owl";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { useService } from "@web/core/utils/hooks";
import { Navbar } from "@point_of_sale/app/navbar/navbar";
import { czWaRegistry } from "./wa_store";
import { safe } from "./wa_util";

/**
 * Kakao Hattı ✦ host: rendered only when pos.config.cz_wa_desk is true (t-if in the navbar).
 * Holds the right-edge alert strip, the phone-width floating button and the lazily loaded panel.
 * Any error inside the panel is caught here: the panel closes, the sale goes on.
 */
export class CzWaHost extends Component {
    static template = "cz_pos_whatsapp.Host";
    static props = {};

    setup() {
        this.pos = usePos();
        this.ui = useState(useService("ui"));
        // Subscribe this component to the Kakao Hattı state, so it re-renders when the panel finishes loading.
        this.waState = useState(this.pos.czWa);
        onError((error) => {
            console.error("cz_pos_whatsapp: panel crashed (sales unaffected)", error);
            try {
                this.pos.czWa.crashed = true;
                this.pos.czWa.open = false;
                this.pos.notification.add("WhatsApp paneli kapandı — satış etkilenmedi.", { type: "warning" });
            } catch {
                // nothing else to do
            }
        });
        this.onEdge = safe(() => this.pos.czWaToggle());
        this.onFab = safe(() => this.pos.czWaToggle());
    }

    get wa() {
        return this.waState || this.pos.czWa;
    }
    get Panel() {
        return czWaRegistry.get("Panel", null);
    }
    get showPanel() {
        const wa = this.wa;
        return Boolean(wa && wa.open && wa.panelReady && !wa.crashed && this.Panel);
    }
    get compact() {
        return this.pos.czWaCompact();
    }
    get hidden() {
        return this.pos.czWaHidden();
    }
    get badge() {
        return this.pos.czWaBadge();
    }
    get edgeClass() {
        const lvl = this.pos.czWaLevel();
        if (this.compact) {
            return this.badge ? `cz-wa-edge cz-wa-edge-compact cz-wa-edge-${lvl === "none" ? "calm" : lvl}` : "";
        }
        if (this.hidden || this.wa.open || lvl === "none") {
            return "";
        }
        return `cz-wa-edge cz-wa-edge-${lvl}`;
    }
}

// The host is mounted from the navbar extension (cz_pos_whatsapp.Navbar), behind the flag.
Navbar.components = { ...Navbar.components, CzWaHost };
