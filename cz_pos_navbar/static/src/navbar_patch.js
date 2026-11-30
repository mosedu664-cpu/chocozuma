/** @odoo-module **/

import { useEffect, useState } from "@odoo/owl";
import { patch } from "@web/core/utils/patch";
import { Navbar } from "@point_of_sale/app/navbar/navbar";
import { CashierName } from "@point_of_sale/app/navbar/cashier_name/cashier_name";
import { czFirstName, czInitials, czNameColour, czNavIsOn, czNavState } from "@cz_pos_navbar/nav_state";
import { CzNavGuard } from "@cz_pos_navbar/nav_guard";
import { CzNavQuick } from "@cz_pos_navbar/nav_quick";
import { CzNavTools } from "@cz_pos_navbar/nav_tools";

/**
 * The Navbar itself only gets one getter (czNavOn) and three child components behind it.
 * czNavOn is false when: the POS setting is off, the screen is small (ui.isSmall: the core handheld
 * layout stays as it is), or the new bar crashed once in this page (the guard raised `crashed`).
 */
patch(Navbar.prototype, {
    setup() {
        super.setup(...arguments);
        this.czNav = useState(czNavState);
    },
    get czNavOn() {
        return czNavIsOn(this.pos, this.ui) && !(this.czNav && this.czNav.crashed);
    },
});

Navbar.components = { ...Navbar.components, CzNavGuard, CzNavQuick, CzNavTools };

/**
 * Is the avatar a real picture? /web/image/.../avatar_128 always answers: with the photo, or with a
 * generated SVG letter when there is none. One GET of the very URL the <img> uses (browser cache),
 * never awaited by the UI; unknown or offline = initials.
 */
function probeAvatar(url) {
    if (!url || url in czNavState.photo) {
        return;
    }
    czNavState.photo[url] = false;
    try {
        fetch(url, { credentials: "same-origin" })
            .then((response) => {
                const type = (response.headers.get("content-type") || "").toLowerCase();
                czNavState.photo[url] = Boolean(response.ok && type.startsWith("image/") && !type.includes("svg"));
            })
            .catch(() => {});
    } catch {
        // no fetch: initials
    }
}

/**
 * Cashier button: the core component, its click (pos_hr cashier switch) and its hooks are untouched.
 * Only what is drawn inside changes: photo or initials in a circle + first name.
 */
patch(CashierName.prototype, {
    setup() {
        super.setup(...arguments);
        this.czNav = useState(czNavState);
        useEffect(
            (url) => {
                if (url) {
                    probeAvatar(url);
                }
            },
            () => [this.czNavOn ? this.czNavAvatarUrl : ""]
        );
    },
    get czNavOn() {
        return czNavIsOn(this.pos, this.ui) && !(this.czNav && this.czNav.crashed);
    },
    get czNavAvatarUrl() {
        try {
            return this.avatar || "";
        } catch {
            return "";
        }
    },
    get czNavHasPhoto() {
        const url = this.czNavAvatarUrl;
        return Boolean(url && this.czNav.photo[url]);
    },
    get czNavName() {
        try {
            return this.username || "";
        } catch {
            return "";
        }
    },
    get czNavInitials() {
        return czInitials(this.czNavName);
    },
    get czNavFirstName() {
        return czFirstName(this.czNavName);
    },
    get czNavAvatarStyle() {
        return `background-color:${czNameColour(this.czNavName)}`;
    },
    get cssClass() {
        const base = super.cssClass;
        if (!this.czNavOn) {
            return base;
        }
        return { ...base, "cz-nv-cashier": true };
    },
});
