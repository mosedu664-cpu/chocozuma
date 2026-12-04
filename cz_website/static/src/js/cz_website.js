/** @odoo-module ignore **/
/* Choco Zuma website: small progressive enhancements. Every page works without it. */
(function () {
    "use strict";

    // Old links to "/#teslimat" moved to the B2B page.
    if (location.pathname === "/" && location.hash === "#teslimat" && document.querySelector(".czw-home")) {
        location.replace("/b2b#teslimat");
        return;
    }

    var root = document.getElementById("hp");
    if (!root) {
        return;
    }

    // Category tabs: panels are server-rendered; tabs only filter them.
    var tablist = root.querySelector(".hp-cat .tabs");
    var tabs = tablist ? tablist.querySelectorAll("[role=tab]") : [];
    if (tabs.length > 1) {
        var show = function (tab) {
            tabs.forEach(function (t) {
                var on = t === tab;
                t.classList.toggle("on", on);
                t.setAttribute("aria-selected", on ? "true" : "false");
                var panel = document.getElementById(t.getAttribute("aria-controls"));
                if (panel) {
                    panel.hidden = !on;
                }
            });
        };
        tabs.forEach(function (t) {
            t.addEventListener("click", function () { show(t); });
        });
        tablist.hidden = false;
        root.classList.add("hp-tabbed");
        show(tabs[0]);
    }

    // Delivery days per district.
    var sel = document.getElementById("hpSel");
    var out = document.getElementById("hpOut");
    if (sel && out) {
        sel.addEventListener("change", function () {
            var src = sel.value && root.querySelector('.hp-zones [data-zone="' + sel.value + '"]');
            out.innerHTML = src ? src.innerHTML : "";
        });
    }

    // Craft videos: load and play only when visible.
    var vids = root.querySelectorAll(".hp-craft video[data-src]");
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (window.IntersectionObserver && !reduce && vids.length) {
        var io = new IntersectionObserver(function (entries) {
            entries.forEach(function (e) {
                var v = e.target;
                if (e.isIntersecting) {
                    if (!v.getAttribute("src")) {
                        v.src = v.getAttribute("data-src");
                    }
                    var p = v.play();
                    if (p && p.catch) {
                        p.catch(function () {});
                    }
                } else if (!v.paused) {
                    v.pause();
                }
            });
        }, { threshold: 0.35 });
        vids.forEach(function (v) { io.observe(v); });
    }

    // Sticky call to action between the hero and the closing section.
    var st = document.getElementById("hpSticky");
    var hero = root.querySelector(".hp-hero");
    var end = root.querySelector(".hp-end");
    var form = root.querySelector("#deneme");
    if (window.IntersectionObserver && st && hero) {
        var vis = { hero: true, end: false, form: false };
        var upd = function () { st.classList.toggle("on", !vis.hero && !vis.end && !vis.form); };
        var watch = function (el, key) {
            if (el) {
                new IntersectionObserver(function (e) { vis[key] = e[0].isIntersecting; upd(); }).observe(el);
            }
        };
        watch(hero, "hero");
        watch(end, "end");
        watch(form, "form");
    }
})();
