/** @odoo-module **/

/**
 * Kakao Hattı ✦ — "Sepete Dök": draft cart → a NEW POS order.
 *
 * Rules: the order the cashier had open is never touched; nothing is sent to
 * the kitchen (that stays the cashier's normal button); on any failure the
 * half-built order is removed and the previous order selected again.
 * Odoo 18 POS method names changed between minor versions, so every call is
 * feature-detected (snake_case first, camelCase second).
 */

function call(obj, names, ...args) {
    for (const name of names) {
        if (obj && typeof obj[name] === "function") {
            return { ok: true, value: obj[name](...args) };
        }
    }
    return { ok: false };
}

function setField(record, field, value) {
    try {
        if (typeof record.update === "function") {
            record.update({ [field]: value });
            return true;
        }
    } catch (e) {
        console.warn(`cz_pos_whatsapp: update(${field}) failed, assigning`, e);
    }
    try {
        record[field] = value;
        return true;
    } catch (e) {
        console.warn(`cz_pos_whatsapp: could not set ${field}`, e);
        return false;
    }
}

export function currentOrder(pos) {
    const r = call(pos, ["get_order", "getOrder"]);
    return r.ok ? r.value : pos.selectedOrder || null;
}

export function orderTotal(order) {
    for (const name of ["get_total_with_tax", "getTotalWithTax"]) {
        if (order && typeof order[name] === "function") {
            try {
                return Number(order[name]()) || 0;
            } catch {
                // next
            }
        }
    }
    return Number(order?.amount_total || order?.priceIncl || 0) || 0;
}

export function fmtMoney(value) {
    try {
        return Number(value || 0).toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    } catch {
        return Number(value || 0).toFixed(2);
    }
}

async function ensurePartner(pos, partnerId) {
    const Partner = pos.models["res.partner"];
    let partner = Partner?.get(partnerId);
    if (partner) {
        return partner;
    }
    const fields = pos.data?.fields?.["res.partner"] || [];
    const attempts = [
        () => pos.data.read("res.partner", [partnerId], fields),
        () => pos.data.searchRead("res.partner", [["id", "=", partnerId]], fields),
    ];
    for (const attempt of attempts) {
        try {
            await attempt();
        } catch (e) {
            console.warn("cz_pos_whatsapp: partner load attempt failed", e);
        }
        partner = Partner?.get(partnerId);
        if (partner) {
            return partner;
        }
    }
    return null;
}

function isCombo(product) {
    try {
        if (typeof product.isCombo === "function") {
            return product.isCombo();
        }
    } catch {
        // ignore
    }
    return product?.type === "combo";
}

async function removeOrder(pos, order, previous) {
    try {
        const r = call(pos, ["removeOrder", "remove_order"], order, false);
        if (!r.ok) {
            call(order, ["delete"]);
        }
    } catch (e) {
        console.warn("cz_pos_whatsapp: could not remove the half order", e);
    }
    if (previous) {
        try {
            call(pos, ["set_order", "setOrder"], previous);
        } catch (e) {
            console.warn("cz_pos_whatsapp: could not select the previous order again", e);
        }
    }
}

/**
 * @param pos PosStore
 * @param d {lines: [{productId, qty, note}], partnerId, floatingName, generalNote, pricelistId, fiscalPositionId}
 * @returns {order, added: [{name, qty}], skipped: [name]}
 */
export async function createWaOrder(pos, d) {
    if (typeof navigator !== "undefined" && navigator.onLine === false) {
        throw new Error("Çevrimdışı: sipariş internet gelince oluşturulabilir.");
    }
    const partner = d.partnerId ? await ensurePartner(pos, d.partnerId) : null;
    const previous = currentOrder(pos);
    // A WhatsApp order is never attached to the table the cashier is looking at.
    try {
        if ("selectedTable" in pos && pos.selectedTable) {
            pos.selectedTable = null;
        }
    } catch {
        // read-only in this version
    }
    const created = call(pos, ["add_new_order", "addNewOrder"]);
    const order = created.ok ? created.value : null;
    if (!order) {
        throw new Error("Yeni sipariş açılamadı.");
    }
    const added = [];
    const skipped = [];
    try {
        if (order.table_id) {
            setField(order, "table_id", false);
        }
        if (partner) {
            call(order, ["set_partner", "setPartner"], partner);
        }
        // pricelist and fiscal position after the partner (the partner may bring its own pricelist)
        if (d.pricelistId) {
            const pl = pos.models["product.pricelist"]?.get(d.pricelistId);
            if (pl && !call(order, ["set_pricelist", "setPricelist"], pl).ok) {
                setField(order, "pricelist_id", pl);
            }
        }
        if (d.fiscalPositionId) {
            const fp = pos.models["account.fiscal.position"]?.get(d.fiscalPositionId);
            if (fp && !call(order, ["set_fiscal_position", "setFiscalPosition"], fp).ok) {
                setField(order, "fiscal_position_id", fp);
            }
        }
        if (d.floatingName) {
            if (!call(order, ["setFloatingOrderName", "set_floating_order_name"], d.floatingName).ok) {
                setField(order, "floating_order_name", d.floatingName);
            }
        }
        if (d.generalNote) {
            if (!call(order, ["setGeneralNote", "set_general_note"], d.generalNote).ok) {
                setField(order, "general_note", d.generalNote);
            }
        }
        for (const l of d.lines) {
            const product = pos.models["product.product"]?.get(l.productId);
            if (!product || isCombo(product)) {
                skipped.push(l.name || (product && product.display_name) || "?");
                continue;
            }
            const line = await pos.addLineToOrder({ product_id: product, qty: l.qty || 1 }, order, { merge: false }, false);
            if (!line) {
                skipped.push(l.name || product.display_name);
                continue;
            }
            if (l.note) {
                if (!call(line, ["setNote", "set_note"], l.note).ok) {
                    setField(line, "note", l.note);
                }
            }
            added.push({ name: product.display_name || l.name, qty: l.qty || 1 });
        }
        if (!added.length) {
            throw new Error("Taslaktaki ürünler bu kasada bulunamadı.");
        }
        call(pos, ["set_order", "setOrder"], order);
        try {
            pos.showScreen?.("ProductScreen");
        } catch (e) {
            console.warn("cz_pos_whatsapp: showScreen failed", e);
        }
    } catch (e) {
        await removeOrder(pos, order, previous);
        throw e;
    }
    return { order, added, skipped };
}
