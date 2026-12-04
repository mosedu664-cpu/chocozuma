/** @odoo-module ignore **/
/* Choco Zuma website: the brand homepage works without this file. */
(function () {
    "use strict";
    // Old links to "/#teslimat" (menu, footer) point to the B2B homepage, now at /b2b.
    if (location.pathname === "/" && location.hash === "#teslimat" && document.querySelector(".czw-home")) {
        location.replace("/b2b#teslimat");
    }
})();
