/** @odoo-module **/

import { Component, onMounted, onWillUnmount, useRef, useState } from "@odoo/owl";
import { usePos } from "@point_of_sale/app/store/pos_hook";
import { useService } from "@web/core/utils/hooks";
import { OrderTabs } from "@point_of_sale/app/components/order_tabs/order_tabs";
import {
    czAgeLabel,
    czAgeLevel,
    czAgeMinutes,
    czNavState,
    czOrderTitle,
    czQuickLayout,
    czQuickOrders,
    czSafe,
    czThresholds,
    useCzNavClock,
} from "@cz_pos_navbar/nav_state";
import { useCzNavDropdown } from "@cz_pos_navbar/nav_dropdown";

/**
 * Middle zone: the open quick ("Hızlı") orders of this POS as chips, the rest under "+N", and "+ Hızlı".
 * Read-only on the POS state; selecting / creating goes through the core OrderTabs methods.
 */
export class CzNavQuick extends Component {
    static template = "cz_pos_navbar.Quick";
    static props = {};

    setup() {
        this.pos = usePos();
        this.ui = useState(useService("ui"));
        this.dialog = useService("dialog");
        this.nav = useState(czNavState);
        this.clock = useCzNavClock();
        this.root = useRef("root");
        this.moreRef = useRef("more");
        this.state = useState({ width: Math.round((window.innerWidth || 1280) * 0.35), popRight: false });
        this.dropdown = useCzNavDropdown("more", () => this.moreRef.el);

        this.onChip = czSafe((order) => this.selectOrder(order));
        this.onPlus = czSafe(() => this.newOrder());
        this.onMore = czSafe(() => this.toggleMore());

        let observer = null;
        const measure = () => {
            const el = this.root.el;
            if (el) {
                const width = Math.floor(el.clientWidth);
                if (width !== this.state.width) {
                    this.state.width = width;
                }
            }
        };
        onMounted(() => {
            measure();
            if (typeof ResizeObserver !== "undefined") {
                observer = new ResizeObserver(() => measure());
                observer.observe(this.root.el);
            }
            window.addEventListener("resize", measure);
        });
        onWillUnmount(() => {
            if (observer) {
                observer.disconnect();
                observer = null;
            }
            window.removeEventListener("resize", measure);
        });
    }

    money(order) {
        try {
            return this.env.utils.formatCurrency(order.get_total_with_tax());
        } catch {
            return "";
        }
    }

    /** The only order type Odoo 18 really stores: pos.config.takeaway + order.takeaway (core "Take Out"). */
    typeLabel(order) {
        return this.pos.config.takeaway && order.takeaway ? "Gel-al" : "";
    }

    chip(order, current, thresholds) {
        const minutes = czAgeMinutes(order, this.clock.now);
        const title = czOrderTitle(order);
        const type = this.typeLabel(order);
        const total = this.money(order);
        return {
            key: order.uuid,
            order,
            title,
            sub: type && total ? `${total} · ${type}` : total || type,
            age: czAgeLabel(minutes),
            level: czAgeLevel(minutes, thresholds),
            active: Boolean(current && current.uuid === order.uuid),
            tip: `${title} · #${order.tracking_number}`,
        };
    }

    get view() {
        const orders = czQuickOrders(this.pos);
        const current = this.pos.get_order();
        const thresholds = czThresholds(this.pos.config);
        const layout = czQuickLayout(this.state.width, orders.length);
        const chips = orders.map((order) => this.chip(order, current, thresholds));
        // the order on screen is always one of the visible chips: it takes the last slot if it would be hidden
        const at = chips.findIndex((c) => c.active);
        if (layout.visible > 0 && at >= layout.visible) {
            chips.splice(layout.visible - 1, 0, chips.splice(at, 1)[0]);
        }
        const rest = chips.slice(layout.visible);
        const worst = rest.some((c) => c.level === "late") ? "late" : rest.some((c) => c.level === "warn") ? "warn" : "ok";
        return {
            total: orders.length,
            label: layout.label,
            compactPlus: layout.compactPlus,
            chips: chips.slice(0, layout.visible),
            rest,
            restLevel: worst,
            restActive: rest.some((c) => c.active),
        };
    }

    /** `this` for the core OrderTabs methods: they only use pos, dialog (and ui / props in the template). */
    get coreTabs() {
        return { pos: this.pos, dialog: this.dialog, ui: this.ui, env: this.env, props: { orders: [], class: "" } };
    }

    /** Same call as a tap on a core order tab (OrderTabs.selectFloatingOrder). */
    selectOrder(order) {
        this.dropdown.close();
        try {
            OrderTabs.prototype.selectFloatingOrder.call(this.coreTabs, order);
        } catch (e) {
            console.error("cz_pos_navbar: core selectFloatingOrder failed, using the plain calls", e);
            this.pos.set_order(order);
            this.pos.selectedTable = null;
            this.pos.showScreen("ProductScreen");
        }
    }

    /** Same call as the core "+" of the order tabs (OrderTabs.newFloatingOrder). */
    newOrder() {
        this.dropdown.close();
        const before = this.pos.get_open_orders().length;
        try {
            OrderTabs.prototype.newFloatingOrder.call(this.coreTabs);
        } catch (e) {
            console.error("cz_pos_navbar: core newFloatingOrder failed, using the plain calls", e);
            if (this.pos.get_open_orders().length === before) {
                this.pos.selectedTable = null;
                this.pos.add_new_order();
            }
            this.pos.showScreen("ProductScreen");
        }
    }

    toggleMore() {
        const el = this.moreRef.el;
        if (el && this.nav.open !== "more") {
            // keep the 300 px list on screen: hang it from the right edge of the button when needed
            this.state.popRight = el.getBoundingClientRect().left + 316 > (window.innerWidth || 0);
        }
        this.dropdown.toggle();
    }
}
