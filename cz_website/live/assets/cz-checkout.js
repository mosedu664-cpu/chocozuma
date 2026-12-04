/* CHOCO ZUMA · sepet → teslimat → onay → teşekkür  v1 */
(function () {
  "use strict";
  var P = location.pathname.replace(/\/+$/, "");
  var ADIM = /^\/shop\/cart$/.test(P) ? 1 : /^\/shop\/(checkout|address|extra_info)$/.test(P) ? 2 : /^\/shop\/payment$/.test(P) ? 3 : /^\/shop\/confirmation$/.test(P) ? 4 : 0;
  /* müşteri portalı: sipariş/teklif/fatura detayları */
  if (/^\/my\/(orders|quotes|invoices)(\/|$)/.test(P)) {
    var portal = function () {
      var main = document.querySelector("main") || document.body;
      /* 1,00000 → 1 · 0,50000 → 0,5 */
      var w = document.createTreeWalker(main, NodeFilter.SHOW_TEXT, null), n, list = [];
      while ((n = w.nextNode())) list.push(n);
      var bekleyen = /Ödemenizi tamamlayın|Ödeme bekleniyor|Havale/.test(main.textContent) && /\/my\/orders\/\d+/.test(P);
      list.forEach(function (t) {
        var v = t.nodeValue, y = v.replace(/\b(\d+),(\d{3,})\b(?=\s|$)/g, function (m, a, b) { b = b.replace(/0+$/, ""); return b ? a + "," + b : a; });
        if (bekleyen) y = y.replace(/\bTeklifler\b/g, "Siparişler").replace(/\bTeklif\b/g, "Sipariş").replace(/^\s*İletişim:\s*$/, "Havale açıklaması:");
        if (y !== v) t.nodeValue = y;
      });
      if (bekleyen) {
        var th = main.querySelectorAll("strong, th, td, span, div");
        for (var i = 0; i < th.length; i++) { if (/^\s*Geçerlilik Tarihi:?\s*$/.test(th[i].textContent) && th[i].children.length === 0) { var row = th[i].closest("tr, .row, li, div"); if (row) row.style.display = "none"; } }
      }
    };
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", portal); else portal();
  }
  if (!ADIM) return;
  document.documentElement.classList.add("cz-co");

  var ZONES = {
    A: { gun: [3, 5], ilce: ["Başakşehir", "Bağcılar", "Küçükçekmece", "Esenler", "Sultangazi", "Gaziosmanpaşa", "Bayrampaşa", "Arnavutköy"] },
    B: { gun: [2, 6], ilce: ["Esenyurt", "Beylikdüzü", "Büyükçekmece", "Avcılar"] },
    C: { gun: [1, 5], ilce: ["Şişli", "Beşiktaş", "Kağıthane", "Beyoğlu", "Fatih", "Eyüpsultan", "Eyüp", "Sarıyer"] },
    D: { gun: [4, 6], ilce: ["Bakırköy", "Bahçelievler", "Güngören", "Zeytinburnu", "Ataköy", "Yeşilköy", "Florya"] }
  };
  var GUN = ["Pazar", "Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi"];
  var AY = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"];
  function low(s) { return String(s || "").toLocaleLowerCase("tr-TR"); }

  /* İstanbul saatine göre şimdi (UTC+3, yaz saati yok) */
  function simdi() { var d = new Date(); return new Date(d.getTime() + d.getTimezoneOffset() * 60000 + 3 * 3600000); }
  function sonrakiTeslimat(z) {
    var n = simdi();
    for (var i = 1; i <= 14; i++) {
      var t = new Date(n.getFullYear(), n.getMonth(), n.getDate() + i);
      if (z.gun.indexOf(t.getDay()) < 0) continue;
      /* kapanış: teslimattan önceki gün 14:00; Pazar kapalı → Cumartesi */
      var k = new Date(t.getFullYear(), t.getMonth(), t.getDate() - 1, 14, 0, 0);
      if (k.getDay() === 0) k.setDate(k.getDate() - 1);
      if (n < k) return { t: t, k: k };
    }
    return null;
  }
  function tarih(d) { return GUN[d.getDay()] + ", " + d.getDate() + " " + AY[d.getMonth()]; }
  function bolgeBul(metin) {
    var m = low(metin);
    for (var z in ZONES) {
      if (!ZONES.hasOwnProperty(z)) continue;
      for (var i = 0; i < ZONES[z].ilce.length; i++) { if (m.indexOf(low(ZONES[z].ilce[i])) > -1) return { z: ZONES[z], ad: ZONES[z].ilce[i] }; }
    }
    return null;
  }
  function anlasmali() {
    try {
      var ids = (window.CZ && window.CZ.ANLASMALI) || [], S = window.odoo && window.odoo.__session_info__;
      var U = S ? Number(S.uid !== undefined ? S.uid : S.user_id) : 0;
      return !!U && ids.indexOf(U) > -1;
    } catch (e) { return false; }
  }

  function el(tag, cls, html) { var e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; return e; }

  /* 1) adım çubuğu */
  function adimlar() {
    if (document.querySelector(".cz-steps")) return;
    var host = document.querySelector(".o_wizard") || null;
    var kap = host ? host.parentNode : document.querySelector(".o_website_sale_checkout .row > .col-12, .oe_website_sale");
    if (!kap) return;
    var L = [["Sepet", "/shop/cart"], ["Teslimat", "/shop/checkout"], ["Onay", null]];
    var ul = el("ol", "cz-steps");
    ul.setAttribute("aria-label", "Sipariş adımları");
    L.forEach(function (s, i) {
      var no = i + 1, cls = no < ADIM ? "ok" : no === ADIM ? "on" : "";
      if (ADIM === 4) cls = "ok";
      var ic = '<span class="d">' + (cls === "ok" ? "✓" : no) + "</span>" + s[0];
      var li = el("li", cls, (cls === "ok" && s[1] && ADIM < 4) ? '<a href="' + s[1] + '">' + ic + "</a>" : ic);
      if (cls === "on") li.setAttribute("aria-current", "step");
      ul.appendChild(li);
      if (i < L.length - 1) ul.appendChild(el("li", "ln" + (no < ADIM || ADIM === 4 ? " ok" : ""), ""));
    });
    if (host) host.parentNode.insertBefore(ul, host); else kap.insertBefore(ul, kap.firstChild);
  }

  /* 2) buton metinleri */
  function butonlar() {
    var b = document.querySelector('a[name="website_sale_main_button"]');
    if (b && !b.getAttribute("data-cz")) {
      b.setAttribute("data-cz", "1");
      if (ADIM === 1) b.innerHTML = "Teslimat bilgilerine geç →";
      else if (ADIM === 2) b.innerHTML = "Son adım: siparişi gözden geçir →";
    }
    if (ADIM === 3) {
      var s = document.querySelector('button[name="o_payment_submit_button"]');
      if (s && !s.getAttribute("data-cz")) { s.setAttribute("data-cz", "1"); s.textContent = "Siparişi Onayla"; }
    }
  }

  /* 3) indirim kodu: bağlantının arkasında */
  function kod() {
    var f = document.querySelector('form[name="coupon_code"]');
    if (!f || f.getAttribute("data-cz")) return;
    f.setAttribute("data-cz", "1");
    var hata = f.parentNode && f.parentNode.querySelector(".alert, .text-danger");
    var inp = f.querySelector('input[name="promo"]');
    if (hata || (inp && inp.value)) return;
    f.classList.add("cz-kapali");
    var a = el("button", "cz-kod", "+ İndirim kodu ekle");
    a.type = "button";
    a.addEventListener("click", function () { f.classList.remove("cz-kapali"); a.remove(); if (inp) inp.focus(); });
    f.parentNode.insertBefore(a, f);
  }

  /* 4) teslimat günü kartı */
  function gunKarti() {
    if (ADIM < 2 || document.querySelector(".cz-gun")) return;
    var adres = document.querySelector("#delivery_and_billing, #address_on_payment, .o_wsale_address_fill, #shipping_and_billing, [name='address_card'], .card.border-primary, .o_portal_address");
    var metin = adres ? adres.textContent : "";
    if (!metin) { var c = document.querySelectorAll(".o_website_sale_checkout .card"); for (var i = 0; i < c.length; i++) metin += " " + c[i].textContent; }
    var hedef = document.querySelector(".oe_cart");
    if (!hedef) return;
    var kart;
    if (anlasmali()) {
      kart = el("div", "cz-gun", '<span class="i">🚚</span><div><b>Sabit teslimat gününüzde</b><span>Siparişiniz anlaşmalı teslimat planınıza göre, açılıştan önce teslim edilir.</span></div>');
    } else {
      var bul = bolgeBul(metin), s = bul && sonrakiTeslimat(bul.z);
      if (s) {
        var ks = s.k.getDate() !== s.t.getDate() - 1 || s.k.getMonth() !== s.t.getMonth() ? tarih(s.k) : GUN[s.k.getDay()];
        kart = el("div", "cz-gun", '<span class="i">🚚</span><div><b>' + (ADIM === 4 ? "Teslimat: " : "Tahmini teslimat: ") + tarih(s.t) + "</b><span>" + bul.ad + " rotası · işletmeniz açılmadan önce, soğuk zincirle." + (ADIM < 4 ? " Bu tarih için sipariş kapanışı: " + ks + " 14:00." : "") + "</span></div>");
      } else {
        kart = el("div", "cz-gun x", '<span class="i">🚚</span><div><b>Teslimat gününüz ilçenize göre belirlenir</b><span>Haftada 2 sabit teslimat günü var. Siparişinizden sonra 24 saat içinde WhatsApp\'tan teslimat gününüzü teyit ederiz.</span></div>');
      }
    }
    var ilk = hedef.querySelector("h3, h4");
    if (ADIM === 4) { var ok4 = document.getElementById("oe_structure_website_sale_confirmation_1"); if (ok4 && ok4.parentNode) ok4.parentNode.insertBefore(kart, ok4.nextSibling); else hedef.insertBefore(kart, hedef.firstChild); }
    else if (ilk && ilk.parentNode) ilk.parentNode.insertBefore(kart, ilk.nextSibling); else hedef.insertBefore(kart, hedef.firstChild);
  }

  /* 5) güven satırı (ana butonun altında) */
  function guven() {
    if (document.querySelector(".cz-guven") || ADIM === 4) return;
    var b = document.querySelector('button[name="o_payment_submit_button"]') || document.querySelector('a[name="website_sale_main_button"]');
    if (!b) return;
    var g = el("div", "cz-guven", "<span>e-Fatura</span><span>Lot + SKT her kutuda</span><span>Soğuk zincir</span>");
    var kap = b.closest(".o_cta_navigation_container, .d-flex.flex-column") || b.parentNode;
    kap.appendChild(g);
  }

  /* 6) boş sepet */
  function bosSepet() {
    if (ADIM !== 1 || document.querySelector(".cz-bos")) return;
    var a = document.querySelector(".oe_cart .alert-info");
    if (!a || document.querySelector(".o_cart_product")) return;
    a.classList.add("cz-gizle");
    a.parentNode.insertBefore(el("div", "cz-bos", '<div class="e">🥐</div><b>Sepetiniz şu an boş</b><p>Katalogdan ürün ekleyin; teslimat gününüz ve tutarınız burada görünsün.</p><a href="/shop">Kataloğa git →</a>'), a);
  }

  /* 7) teşekkür sayfası: tek kart, ödeme türüne göre metin (Havale / kartla ödeme — PayTR) */
  function onay() {
    if (ADIM !== 4 || document.documentElement.classList.contains("cz-co4")) return;
    var kok = document.getElementById("c4-onay");
    document.documentElement.classList.add("cz-co4");
    if (!kok) return;
    var tx = document.querySelector(".oe_website_sale_tx_status .card");
    var odemeTablo = document.querySelector(".oe_cart > table.table");
    var yontem = odemeTablo ? low(odemeTablo.textContent) : "";
    var havale = /havale|eft|transfer/.test(yontem);
    var basarili = tx && /bg-success/.test(tx.className);
    var hata = tx && /bg-danger|bg-warning/.test(tx.className);
    var ad = kok.querySelectorAll(".adimlar .ad");
    if (ad[0]) { var i0 = ad[0].querySelector("i"); if (i0) i0.textContent = "✓"; }
    if (anlasmali()) { document.documentElement.classList.add("cz-gizle-tx"); return; }
    if (havale) {
      document.documentElement.classList.add("cz-gizle-tx");
    } else if (basarili || !hata) {
      /* kartla ödeme (PayTR vb.) */
      var h3 = kok.querySelector(".ust h3");
      if (h3) h3.textContent = basarili ? "Ödemeniz alındı — siparişiniz üretim planında" : "Ödemeniz doğrulanıyor";
      var gv = kok.querySelector(".govde");
      if (gv) gv.innerHTML = '<p class="ipucu">' + (basarili ? "Kartla ödemeniz onaylandı. Ek bir işlem yapmanıza gerek yok; sipariş özetiniz e-postanıza gönderildi." : "Bankanızdan onay bekleniyor; bu sayfa birkaç saniye içinde güncellenir. Sorun olursa WhatsApp'tan yazın.") + "</p>";
      if (ad[1]) { ad[1].classList.toggle("on", !!basarili); ad[1].innerHTML = "<i>" + (basarili ? "✓" : "2") + "</i><b>Ödeme</b><span>" + (basarili ? "Kartla ödendi" : "Doğrulanıyor") + "</span>"; }
      if (ad[2] && basarili) ad[2].innerHTML = "<i>3</i><b>Üretim</b><span>Planlandı</span>";
      if (basarili) document.documentElement.classList.add("cz-gizle-tx");
    }
    /* ödeme başarısız / iptal: Odoo'nun durum kutusu görünür kalır, CZ kartı gizlenir */
    if (hata && !havale) kok.style.display = "none";
    /* sonraki adım butonları */
    var adr = document.querySelector(".oe_cart > .card.mt-3") || document.querySelector(".oe_cart");
    if (adr && !document.querySelector(".cz-son")) {
      var s = el("div", "cz-son", '<a class="a" href="/my/orders">Siparişlerimi gör</a><a class="b" href="/shop">Kataloğa dön</a>');
      adr.parentNode.insertBefore(s, adr.nextSibling);
    }
  }

  function hepsi() { try { adimlar(); butonlar(); kod(); bosSepet(); onay(); gunKarti(); guven(); } catch (e) { if (window.console) console.warn("cz-checkout", e); } }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", hepsi); else hepsi();
  /* Odoo sepeti AJAX ile yeniden çizer → tekrar uygula */
  if (window.MutationObserver) {
    var bekle = false;
    new MutationObserver(function () { if (bekle) return; bekle = true; setTimeout(function () { bekle = false; hepsi(); }, 120); })
      .observe(document.getElementById("wrap") || document.body, { childList: true, subtree: true });
  }
})();
