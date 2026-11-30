/** @odoo-module **/

import { onMounted, onWillUnmount } from "@odoo/owl";
import { czNavState } from "@cz_pos_navbar/nav_state";

/**
 * One dropdown open at a time, inside the navbar (no portal). `name` is this component's dropdown,
 * `getRoot()` the element that contains both its button and its list: a tap anywhere else, or Escape,
 * closes it.
 */
export function useCzNavDropdown(name, getRoot) {
    const onOutside = (ev) => {
        if (czNavState.open !== name) {
            return;
        }
        const root = getRoot();
        if (root && ev.target && root.contains(ev.target)) {
            return;
        }
        czNavState.open = null;
    };
    const onKey = (ev) => {
        if (czNavState.open === name && (ev.key === "Escape" || ev.key === "Esc")) {
            czNavState.open = null;
        }
    };
    onMounted(() => {
        document.addEventListener("mousedown", onOutside, true);
        document.addEventListener("touchstart", onOutside, true);
        document.addEventListener("keydown", onKey, true);
    });
    onWillUnmount(() => {
        document.removeEventListener("mousedown", onOutside, true);
        document.removeEventListener("touchstart", onOutside, true);
        document.removeEventListener("keydown", onKey, true);
        if (czNavState.open === name) {
            czNavState.open = null;
        }
    });
    return {
        toggle() {
            czNavState.open = czNavState.open === name ? null : name;
        },
        close() {
            if (czNavState.open === name) {
                czNavState.open = null;
            }
        },
    };
}
