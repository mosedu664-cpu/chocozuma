/** @odoo-module **/

import { Component, onError, useState, xml } from "@odoo/owl";
import { czNavState } from "@cz_pos_navbar/nav_state";

/**
 * Error boundary of the new top bar. Anything that throws below it (render, hooks, lifecycle) is
 * logged and the standard bar comes back: sales go on.
 *
 * Two steps, on purpose (Owl 2 internals, owl.js `handleError` / `ComponentNode.render`):
 *  1. `guardDown`: THIS component re-renders without its content. Only a re-render of the component
 *     that caught the error clears Owl's "fiber in error" mark; if the Navbar re-rendered first it would
 *     cancel this guard and, during the very first rendering of the POS, the screen would never appear.
 *  2. one macrotask later, `crashed`: the Navbar re-renders as the standard bar (czNavOn = false).
 */
export class CzNavGuard extends Component {
    static template = xml`<t t-if="!nav.guardDown" t-slot="default"/>`;
    static props = { slots: { type: Object, optional: true } };

    setup() {
        this.nav = useState(czNavState);
        onError((error) => {
            console.error("cz_pos_navbar: the new top bar crashed, standard bar restored (sales unaffected)", error);
            czNavState.open = null;
            czNavState.guardDown = true;
            setTimeout(() => {
                czNavState.crashed = true;
            }, 0);
        });
    }
}
