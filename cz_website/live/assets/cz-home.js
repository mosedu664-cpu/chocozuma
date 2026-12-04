(function () {
  "use strict";
  var root = document.getElementById("hp");
  if (!root) return;
  var $ = function (id) { return document.getElementById(id); };
  var UYE = !!document.querySelector('a[href*="/web/session/logout"]');
  var IMG = function (id) { return "/web/image/product.template/" + id + "/image_512"; };
  var KAT = {
    v: [[15529, "Kruvasan Midi", "12'li kutu · 85–95 g"], [15536, "Pain au Chocolat", "12'li kutu · 85–95 g"], [15535, "New York Roll", "12'li kutu · 65–75 g"],
        [15609, "Kruvasan Mini", "18'li kutu · 30–40 g"], [15530, "Peynirli Kruvasan Midi", "12'li kutu · 95–105 g"], [15531, "Zeytinli Kruvasan Midi", "12'li kutu · 95–105 g"]],
    p: [[15612, "Black Forest Cake", "12 dilim"], [15613, "Praline Mousse Cake", "12 dilim"], [15614, "Chocolate Tiramisu", "9 kap"],
        [15616, "Brownie Cake", "16'lı kutu"], [15615, "Cookie", "25'li kutu"], [15540, "Sacher Torte", "Bütün · 8 dilim"]],
    c: [[15544, "Lotus Cheesecake", "Bütün · 8 dilim"], [15545, "San Sebastián Cheesecake", "Bütün · 10 dilim"], [15578, "Mini San Sebastián", "5'li kutu"],
        [15579, "Mini Chocolate San Sebastián", "5'li kutu"], [15733, "Profiterol Kabuğu", "50'li poşet"], [15620, "Granola Parfait", "1 kg kavanoz"]]
  };
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function tl(n) { return Number(n).toLocaleString("tr-TR", { maximumFractionDigits: 2 }) + " ₺"; }
  var fiyatlar = {};
  function fiyat(id) {
    if (fiyatlar[id]) return fiyatlar[id];
    fiyatlar[id] = fetch("/website_sale/get_combination_info", { method: "POST", headers: { "Content-Type": "application/json" }, credentials: "same-origin",
      body: JSON.stringify({ jsonrpc: "2.0", method: "call", params: { product_template_id: id, product_id: false, combination: [], add_qty: 1, parent_combination: [] } }) })
      .then(function (r) { return r.json(); }).then(function (j) { return j && j.result && j.result.price; }).catch(function () { return null; });
    return fiyatlar[id];
  }
  if (UYE) {
    root.classList.add("uye");
    var sw = root.querySelectorAll("[data-m]");
    for (var i = 0; i < sw.length; i++) { sw[i].setAttribute("href", sw[i].getAttribute("data-m")); if (sw[i].getAttribute("data-mt")) sw[i].textContent = sw[i].getAttribute("data-mt"); }
  }
  var grid = $("hpGrid");
  function ciz(t) {
    var h = "";
    KAT[t].forEach(function (p) {
      h += '<a class="hp-pc" href="/shop/p-' + p[0] + '"><span class="ph"><img src="' + IMG(p[0]) + '" alt="' + esc(p[1]) + '" loading="lazy"/></span>' +
        '<span class="bd"><span class="nm">' + esc(p[1]) + '</span><span class="sz">' + esc(p[2]) + '</span>' +
        '<span class="pr' + (UYE ? '' : ' lock') + '" data-id="' + p[0] + '">' + (UYE ? "…" : "Fiyat üyelere özel") + "</span></span></a>";
    });
    grid.innerHTML = h;
    if (UYE) {
      var pr = grid.querySelectorAll(".pr[data-id]");
      for (var k = 0; k < pr.length; k++) {
        (function (el) { fiyat(Number(el.getAttribute("data-id"))).then(function (v) { el.textContent = v ? tl(v) + " · KDV hariç" : "Fiyatı gör →"; }); })(pr[k]);
      }
    }
  }
  var tabs = root.querySelectorAll(".hp-cat .tabs button");
  for (var t = 0; t < tabs.length; t++) {
    tabs[t].addEventListener("click", function () {
      for (var x = 0; x < tabs.length; x++) tabs[x].classList.toggle("on", tabs[x] === this);
      ciz(this.getAttribute("data-t"));
    });
  }
  ciz("v");
  var vids = root.querySelectorAll(".hp-craft video");
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (window.IntersectionObserver && !reduce) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (e) {
        var v = e.target;
        if (e.isIntersecting) { if (!v.getAttribute("src")) v.src = v.getAttribute("data-src"); var p = v.play(); if (p && p.catch) p.catch(function () {}); }
        else if (!v.paused) v.pause();
      });
    }, { threshold: 0.35 });
    for (var vi = 0; vi < vids.length; vi++) io.observe(vids[vi]);
  }
  var ZONES = {
    A: { gun: ["Çarşamba", "Cuma"], kesim: ["Salı 14:00", "Perşembe 14:00"], ilce: ["Başakşehir", "Bağcılar", "Küçükçekmece", "Esenler", "Sultangazi", "Gaziosmanpaşa", "Bayrampaşa", "Arnavutköy"] },
    B: { gun: ["Salı", "Cumartesi"], kesim: ["Pazartesi 14:00", "Cuma 14:00"], ilce: ["Esenyurt", "Beylikdüzü", "Büyükçekmece", "Avcılar"] },
    C: { gun: ["Pazartesi", "Cuma"], kesim: ["Cumartesi 14:00", "Perşembe 14:00"], ilce: ["Şişli", "Beşiktaş", "Kağıthane", "Beyoğlu", "Fatih", "Eyüpsultan", "Sarıyer"] },
    D: { gun: ["Perşembe", "Cumartesi"], kesim: ["Çarşamba 14:00", "Cuma 14:00"], ilce: ["Bakırköy", "Bahçelievler", "Güngören", "Zeytinburnu", "Ataköy", "Yeşilköy", "Florya"] }
  };
  var sel = $("hpSel"), out = $("hpOut"), all = [];
  for (var z in ZONES) { if (ZONES.hasOwnProperty(z)) ZONES[z].ilce.forEach(function (n) { all.push([n, z]); }); }
  all.sort(function (a, b) { return a[0].localeCompare(b[0], "tr"); });
  all.forEach(function (a) { var o = document.createElement("option"); o.value = a[1]; o.textContent = a[0]; sel.appendChild(o); });
  var ox = document.createElement("option"); ox.value = "X"; ox.textContent = "Listede yok / diğer ilçe"; sel.appendChild(ox);
  sel.addEventListener("change", function () {
    var v = sel.value;
    if (!v) { out.innerHTML = ""; return; }
    if (v === "X") { out.innerHTML = '<div class="miss">İlçeniz henüz sabit rotamızda değil. WhatsApp\'tan yazın; size özel bir teslimat günü ayarlayalım.</div>'; return; }
    var Z = ZONES[v];
    out.innerHTML = '<div class="days"><span class="day">' + Z.gun[0] + '</span><span class="day">' + Z.gun[1] + '</span></div>' +
      '<div class="meta">Sipariş kapanışı: <b>' + Z.kesim[0] + "</b> · <b>" + Z.kesim[1] + "</b>. Teslimat açılıştan önce.</div>";
  });
  var st = $("hpSticky"), hero = root.querySelector(".hp-hero"), end = root.querySelector(".hp-end");
  if (window.IntersectionObserver && st && hero) {
    var heroVis = true, endVis = false;
    var upd = function () { st.classList.toggle("on", !heroVis && !endVis); };
    new IntersectionObserver(function (e) { heroVis = e[0].isIntersecting; upd(); }).observe(hero);
    if (end) new IntersectionObserver(function (e) { endVis = e[0].isIntersecting; upd(); }).observe(end);
  }
})();
