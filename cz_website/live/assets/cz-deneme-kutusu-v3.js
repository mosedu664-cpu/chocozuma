(function () {
  "use strict";
  var HEDEF = 7;
  var WA = "{{cz:whatsapp}}";
  var IMG = function (id, s) { return "/web/image/product.template/" + id + "/image_" + (s || 512); };
  var KAT = [
    { k: "v", ad: "Kruvasan", alt: "Fırında 8 dakikada vitrinde" },
    { k: "c", ad: "Cheesecake", alt: "Kesip servis edin" },
    { k: "p", ad: "Pasta & Kek", alt: "Dilim dilim, gösterişli" },
    { k: "k", ad: "Kap & Tatlı", alt: "Kapta servis, tabak derdi yok" }
  ];
  /* ad alanı CRM'deki numune teklifi eşleşmesinde kullanılır (server action 1129/1130 NUMUNE). Yeni ürün: önce Odoo'da "Deneme · ..." kit ürünü + NUMUNE satırı, sonra buraya. v4 · 02.12.2026 · 37 lezzet */
  var URUNLER = [
    { k: "kruv-midi", ad: "Tereyağlı Kruvasan Midi", ds: "%100 tereyağı, çıtır kat kat · 1 adet", kat: "v", img: 15529 },
    { k: "pain-choc", ad: "Pain au Chocolat", ds: "Çikolata çubuklu Fransız klasiği · 1 adet", kat: "v", img: 15536 },
    { k: "ny-roll", ad: "New York Roll", ds: "Spiral katlar, kremalı dolgu · 1 adet", kat: "v", img: 15535 },
    { k: "peyn-midi", ad: "Peynirli Kruvasan Midi", ds: "Erimiş peynir, kahvaltının yıldızı · 1 adet", kat: "v", img: 15530 },
    { k: "zeyt-midi", ad: "Zeytinli Kruvasan Midi", ds: "Zeytinli, tuzlu vitrinin farkı · 1 adet", kat: "v", img: 15531 },
    { k: "kruv-mini", ad: "Kruvasan Mini", ds: "Kahve yanına tek lokma · 1 adet", kat: "v", img: 15609 },
    { k: "peyn-mini", ad: "Peynirli Mini Kruvasan", ds: "Brunch tabağının hızlı satanı · 1 adet", kat: "v", img: 15610 },
    { k: "zeyt-mini", ad: "Zeytinli Mini Kruvasan", ds: "Tuzlu vitrine tek lokma · 1 adet", kat: "v", img: 15611 },
    { k: "kruv-maxi", ad: "Tereyağlı Kruvasan Maxi", ds: "Büyük boy, sandviç için ideal · 1 adet", kat: "v", img: 15529 },
    { k: "peyn-maxi", ad: "Peynirli Kruvasan Maxi", ds: "Büyük boy, bol peynirli · 1 adet", kat: "v", img: 15933 },
    { k: "zeyt-maxi", ad: "Zeytinli Kruvasan Maxi", ds: "Büyük boy, zeytin dolgulu · 1 adet", kat: "v", img: 16145 },
    { k: "lotus-cc", ad: "Lotus Cheesecake", ds: "Lotus Biscoff, kat kat · 1 dilim", kat: "c", img: 15544 },
    { k: "ss-dilim", ad: "San Sebastián Cheesecake", ds: "Yanık yüzey, kremsi iç · 1 dilim", kat: "c", img: 15545 },
    { k: "mini-ss", ad: "Mini San Sebastián", ds: "Tek kişilik, kesmeden servis · 1 adet", kat: "c", img: 15578 },
    { k: "mini-ss-choc", ad: "Mini Chocolate San Sebastián", ds: "Bitter çikolatalı, akışkan iç · 1 adet", kat: "c", img: 15579 },
    { k: "mini-classic", ad: "Mini Classic Cheesecake", ds: "Klasik, kremsi tek kişilik · 1 adet", kat: "c", img: 16178 },
    { k: "mini-blue", ad: "Mini Blueberry Cheesecake", ds: "Yaban mersini soslu · 1 adet", kat: "c", img: 16179 },
    { k: "mini-rasp", ad: "Mini Raspberry Cheesecake", ds: "Ahududu soslu · 1 adet", kat: "c", img: 16180 },
    { k: "mini-oreo", ad: "Mini Oreo Cheesecake", ds: "Oreo kırıntılı, çikolatalı · 1 adet", kat: "c", img: 16181 },
    { k: "black-forest", ad: "Black Forest Cake", ds: "Vişne, çikolata, krema · 1 dilim", kat: "p", img: 15612 },
    { k: "praline", ad: "Praline Mousse Cake", ds: "Fındık pralin, ipeksi mus · 1 dilim", kat: "p", img: 15613 },
    { k: "sacher", ad: "Sacher Torte", ds: "Viyana klasiği, bitter çikolata · 1 dilim", kat: "p", img: 15540 },
    { k: "kalp-pie", ad: "Kalp Cookie Pie", ds: "Kalp şeklinde, ılık servis · 1 dilim", kat: "p", img: 16182 },
    { k: "brownie", ad: "Brownie Cake", ds: "Yoğun çikolata, ılık servis · 1 dilim", kat: "p", img: 15616 },
    { k: "fudgy", ad: "Fudgy Brownie", ds: "Islak doku, yoğun çikolata · 1 adet", kat: "p", img: 16183 },
    { k: "fudgy-visne", ad: "Vişneli Fudgy Brownie", ds: "Vişne parçalı fudgy · 1 adet", kat: "p", img: 16184 },
    { k: "cookie", ad: "Cookie", ds: "Çikolata parçacıklı, büyük boy · 1 adet", kat: "p", img: 15615 },
    { k: "tiramisu", ad: "Chocolate Tiramisu", ds: "Kapta servis, tabak derdi yok · 1 kap", kat: "k", img: 15614 },
    { k: "lotus-cup", ad: "Lotus Cup", ds: "Lotus kreması ve bisküvi · 1 kap", kat: "k", img: 16176 },
    { k: "bm-cup", ad: "Brownie Mousse Cup", ds: "Brownie üstünde çikolata musu · 1 kap", kat: "k", img: 16177 },
    { k: "carrot-cup", ad: "Carrot Cake Cup", ds: "Havuçlu kek, krem peynir · 1 kap", kat: "k", img: 15920 },
    { k: "pist-cup", ad: "Pistachio Cake Cup", ds: "Antep fıstıklı, çikolatalı · 1 kap", kat: "k", img: 15922 },
    { k: "magnolia-c", ad: "Magnolia Çilekli", ds: "Çilek, bisküvi, hafif krema · 1 kap", kat: "k", img: 15622 },
    { k: "magnolia-m", ad: "Magnolia Muzlu", ds: "Muz, bisküvi, vanilyalı krema · 1 kap", kat: "k", img: 15580 },
    { k: "panna", ad: "Panna Cotta", ds: "İtalyan klasiği, kapta servis · 1 kap", kat: "k", img: 15619 },
    { k: "tart", ad: "Vanilyalı Tart", ds: "Tereyağlı tart, vanilyalı krema · 1 adet", kat: "k", img: 15621 },
    { k: "profiterol", ad: "Kremalı Profiterol", ds: "Crème pâtissière dolgulu · 3 adet", kat: "k", img: 15733 }
  ];
  /* tarz seçimi yalnız ÖNERİ işaretler, hiçbir ürünü kendiliğinden seçmez */
  var TARZ = [
    { k: "kahvalti", ad: "Kahvaltı & brunch", t: "Sabah vitrini, tuzlu ağırlıklı", img: 15530, u: ["peyn-midi", "zeyt-midi", "kruv-midi", "peyn-maxi", "peyn-mini", "magnolia-m", "mini-classic"] },
    { k: "kahve", ad: "Kahve yanı", t: "Kasada hızlı satanlar", img: 15536, u: ["pain-choc", "kruv-mini", "ny-roll", "cookie", "fudgy", "lotus-cup", "mini-ss-choc"] },
    { k: "tatli", ad: "Tatlı & pasta", t: "Dilim satışı, tatlı vitrini", img: 15612, u: ["lotus-cc", "ss-dilim", "black-forest", "praline", "sacher", "tiramisu", "pist-cup"] },
    { k: "karisik", ad: "Hepsinden biraz", t: "Dengeli, ilk kez deneyenlere", img: 15544, u: ["kruv-midi", "pain-choc", "peyn-midi", "lotus-cc", "mini-ss", "tiramisu", "fudgy"] }
  ];
  var ZONES = {
    A: { ad: "Yakın Halka", gun: ["Çarşamba", "Cuma"], ilce: ["Başakşehir", "Bağcılar", "Küçükçekmece", "Esenler", "Sultangazi", "Gaziosmanpaşa", "Bayrampaşa", "Arnavutköy"] },
    B: { ad: "Batı Koridoru", gun: ["Salı", "Cumartesi"], ilce: ["Esenyurt", "Beylikdüzü", "Büyükçekmece", "Avcılar"] },
    C: { ad: "Merkez Hattı", gun: ["Pazartesi", "Cuma"], ilce: ["Şişli", "Beşiktaş", "Kağıthane", "Beyoğlu", "Fatih", "Eyüpsultan", "Sarıyer"] },
    D: { ad: "Güney Sahil", gun: ["Perşembe", "Cumartesi"], ilce: ["Bakırköy", "Bahçelievler", "Güngören", "Zeytinburnu", "Ataköy", "Yeşilköy", "Florya"] }
  };
  var root = document.getElementById("dk");
  if (!root) return;
  var $ = function (id) { return document.getElementById(id); };
  var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  var secim = [], tarz = null;
  try { sessionStorage.removeItem("dkSecim"); } catch (e) {}
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }
  function bul(k) { for (var i = 0; i < URUNLER.length; i++) { if (URUNLER[i].k === k) return URUNLER[i]; } return null; }
  function kaydir(id, extra) {
    var t = typeof id === "string" ? $(id) : id; if (!t) return;
    var head = document.querySelector("header");
    var off = head ? head.getBoundingClientRect().height : 0;
    var y = t.getBoundingClientRect().top + window.pageYOffset - off - (extra || 10);
    try { window.scrollTo({ top: y, behavior: reduce ? "auto" : "smooth" }); } catch (e) { window.scrollTo(0, y); }
  }
  var vibe = $("dkVibe");
  TARZ.forEach(function (t) {
    var b = document.createElement("button");
    b.type = "button"; b.className = "dk3-vibe"; b.setAttribute("role", "radio"); b.setAttribute("aria-checked", "false"); b.setAttribute("data-t", t.k);
    b.innerHTML = '<span class="im"><img src="' + IMG(t.img, 256) + '" alt="" loading="lazy"/></span><span class="tx"><b>' + esc(t.ad) + "</b><span>" + esc(t.t) + '</span></span><span class="rd" aria-hidden="true"></span>';
    b.addEventListener("click", function () { tarzSec(t); });
    vibe.appendChild(b);
  });
  function tarzSec(t) {
    tarz = t;
    var vs = vibe.querySelectorAll(".dk3-vibe");
    for (var i = 0; i < vs.length; i++) { var on = vs[i].getAttribute("data-t") === t.k; vs[i].classList.toggle("on", on); vs[i].setAttribute("aria-checked", on ? "true" : "false"); }
    $("dkPickSub").innerHTML = "<b>" + esc(t.ad) + "</b> için önerdiklerimizi ★ ile işaretledik. İstediğiniz 7 lezzeti seçin.";
    rafCiz();
    root.classList.add("dk3-basladi");
    setTimeout(function () { kaydir("dkStepB", 70); }, reduce ? 0 : 220);
  }
  var rows = $("dkRows");
  function kart(u) {
    var b = document.createElement("button");
    b.type = "button"; b.className = "dk3-card";
    b.setAttribute("data-k", u.k); b.setAttribute("aria-pressed", "false");
    b.innerHTML = '<span class="ph"><img src="' + IMG(u.img) + '" alt="' + esc(u.ad) + '" loading="lazy"/><span class="oner">★ Önerilen</span><span class="sira"></span></span>' +
      '<span class="bd"><span class="nm">' + esc(u.ad) + '</span><span class="ds">' + esc(u.ds) + '</span><span class="ek"><i>+</i><em>Kutuya ekle</em></span></span>';
    b.addEventListener("click", function () { sec(u.k, b); });
    return b;
  }
  function rafCiz() {
    var oneri = tarz ? tarz.u : [];
    rows.innerHTML = "";
    KAT.forEach(function (c) {
      var list = URUNLER.filter(function (u) { return u.kat === c.k; });
      list.sort(function (a, b) { return (oneri.indexOf(b.k) > -1) - (oneri.indexOf(a.k) > -1); });
      var r = document.createElement("div"); r.className = "dk3-row";
      r.innerHTML = '<div class="rh"><h3>' + esc(c.ad) + "</h3><span>" + esc(c.alt) + '</span><b class="rc" data-kat="' + c.k + '"></b></div>';
      var rail = document.createElement("div"); rail.className = "dk3-rail";
      list.forEach(function (u) { var k = kart(u); if (oneri.indexOf(u.k) > -1) k.classList.add("rec"); rail.appendChild(k); });
      r.appendChild(rail);
      rows.appendChild(r);
    });
    ciz();
  }
  var tray = document.createElement("div");
  tray.className = "dk3-tray"; tray.id = "dkTray"; tray.setAttribute("aria-live", "polite");
  var sl = "";
  for (var i = 0; i < HEDEF; i++) sl += '<span class="s"><i>' + (i + 1) + "</i></span>";
  tray.innerHTML = '<div class="in"><div class="hd"><span class="lid">CZ</span><div><b>Deneme kutunuz <em id="dkN">0</em>/7</b><span id="dkHint">Lezzet seçtikçe kutunuz dolacak.</span></div></div>' +
    '<div class="sl" id="dkSlots">' + sl + '</div><button type="button" class="go" id="dkGo" disabled="disabled">7 lezzet seçin</button></div>';
  root.appendChild(tray);
  var slots = $("dkSlots");
  function ucur(btn, hedefEl) {
    if (reduce || !btn || !hedefEl) return;
    var img = btn.querySelector(".ph img"); if (!img) return;
    var a = img.getBoundingClientRect(), b = hedefEl.getBoundingClientRect();
    if (!b.width || b.top > window.innerHeight) return;
    var f = document.createElement("img");
    f.src = img.currentSrc || img.src; f.className = "dk2-fly";
    f.style.left = a.left + "px"; f.style.top = a.top + "px"; f.style.width = a.width + "px"; f.style.height = a.height + "px";
    document.body.appendChild(f);
    requestAnimationFrame(function () {
      f.style.transformOrigin = "0 0";
      f.style.transform = "translate(" + (b.left - a.left) + "px," + (b.top - a.top) + "px) scale(" + (b.width / a.width) + "," + (b.height / a.height) + ")";
      f.style.opacity = ".25";
    });
    setTimeout(function () { if (f.parentNode) f.parentNode.removeChild(f); }, 650);
  }
  function sec(k, btn) {
    var idx = secim.indexOf(k);
    if (idx > -1) secim.splice(idx, 1);
    else if (secim.length >= HEDEF) { if (btn) { btn.classList.remove("shake"); void btn.offsetWidth; btn.classList.add("shake"); } $("dkHint").textContent = "Kutunuz dolu. Değiştirmek için kutudan bir lezzeti çıkarın."; return; }
    else { secim.push(k); ucur(btn, slots.children[secim.length - 1]); }
    ciz();
  }
  function denge() {
    var c = { v: 0, c: 0, p: 0, k: 0 }, n = secim.length;
    secim.forEach(function (k) { c[bul(k).kat]++; });
    if (!n) return tarz ? "★ işaretliler size önerilenler." : "Lezzet seçtikçe kutunuz dolacak.";
    if (n === HEDEF) return "Kutunuz hazır! Şimdi kime gönderelim?";
    if (n >= 3 && c.v === 0) return "Bir kruvasan ekleyin — en çok sipariş edilen.";
    if (n >= 3 && c.c + c.p + c.k === 0) return "Bir tatlı ekleyin — Lotus ya da Tiramisu.";
    return (HEDEF - n) + " lezzet daha.";
  }
  function ciz() {
    var n = secim.length, tam = n === HEDEF;
    var cards = rows.querySelectorAll(".dk3-card");
    for (var i = 0; i < cards.length; i++) {
      var k = cards[i].getAttribute("data-k"), sira = secim.indexOf(k), on = sira > -1;
      cards[i].classList.toggle("on", on); cards[i].classList.toggle("off", tam && !on);
      cards[i].setAttribute("aria-pressed", on ? "true" : "false");
      cards[i].querySelector(".sira").textContent = on ? sira + 1 : "";
      cards[i].querySelector(".ek em").textContent = on ? "Kutuda" : "Kutuya ekle";
      cards[i].querySelector(".ek i").textContent = on ? "✓" : "+";
    }
    var rc = rows.querySelectorAll(".rc");
    for (var r = 0; r < rc.length; r++) { var say = secim.filter(function (x) { return bul(x).kat === rc[r].getAttribute("data-kat"); }).length; rc[r].textContent = say ? say + " seçildi" : ""; }
    var s = slots.children;
    for (var j = 0; j < s.length; j++) {
      var u = secim[j] ? bul(secim[j]) : null;
      if (u) {
        if (s[j].getAttribute("data-k") !== u.k) {
          s[j].setAttribute("data-k", u.k); s[j].classList.add("f"); s[j].title = u.ad;
          s[j].innerHTML = '<img src="' + IMG(u.img, 128) + '" alt="' + esc(u.ad) + '"/><button type="button" aria-label="' + esc(u.ad) + ' çıkar">×</button>';
          (function (key, el) { el.querySelector("button").addEventListener("click", function (e) { e.stopPropagation(); sec(key); }); })(u.k, s[j]);
        }
      } else if (s[j].hasAttribute("data-k")) { s[j].removeAttribute("data-k"); s[j].classList.remove("f"); s[j].title = ""; s[j].innerHTML = "<i>" + (j + 1) + "</i>"; }
    }
    $("dkN").textContent = n;
    $("dkHint").textContent = denge();
    tray.classList.toggle("tam", tam);
    var go = $("dkGo"); go.disabled = !tam; go.textContent = tam ? "Devam →" : (HEDEF - n) + " lezzet daha";
    ozet();
  }
  function ozet() {
    var h = "";
    if (!secim.length) h = '<span>Henüz lezzet seçmediniz.</span> <a href="#dk-sec">Kutunuzu kurun →</a>';
    else { var th = ""; secim.forEach(function (k) { var u = bul(k); th += '<img src="' + IMG(u.img, 128) + '" alt="' + esc(u.ad) + '" title="' + esc(u.ad) + '"/>'; }); h = '<span class="dk3-sum"><span class="th">' + th + '</span><span class="tx"><b>' + secim.length + " lezzet kutunuzda</b><span>" + secim.map(function (k) { return esc(bul(k).ad); }).join(" · ") + '</span><a href="#dk-sec">Değiştir</a></span></span>'; }
    $("dkSum").innerHTML = h;
  }
  $("dkGo").addEventListener("click", function () { if (secim.length === HEDEF) kaydir("dk-form"); });
  root.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest('a[href^="#dk-"]');
    if (!a) return;
    e.preventDefault(); kaydir(a.getAttribute("href").slice(1));
  });
  rafCiz();
  var secGor = false, formGor = false;
  function tepsi() { tray.classList.toggle("on", (secGor || secim.length > 0) && !formGor); }
  if (window.IntersectionObserver) {
    new IntersectionObserver(function (es) { secGor = es[0].isIntersecting; tepsi(); }, { threshold: 0.02 }).observe($("dk-sec"));
    new IntersectionObserver(function (es) { formGor = es[0].isIntersecting; tepsi(); }, { threshold: 0.15 }).observe($("dk-form"));
  } else { tray.classList.add("on"); }
  var origTepsi = tepsi;
  
  /* --- form --- */
  var sel = $("dk_ilce"), all = [];
  for (var z in ZONES) { if (ZONES.hasOwnProperty(z)) ZONES[z].ilce.forEach(function (x) { all.push([x, z]); }); }
  all.sort(function (a, b) { return a[0].localeCompare(b[0], "tr"); });
  all.forEach(function (x) { var o = document.createElement("option"); o.value = x[1] + "|" + x[0]; o.textContent = x[0]; sel.appendChild(o); });
  var ox = document.createElement("option"); ox.value = "X|Diğer"; ox.textContent = "Listede yok / diğer ilçe"; sel.appendChild(ox);
  function bolge() {
    var v = sel.value, box = $("dkZone");
    if (!v) { box.className = "dk-zone"; return null; }
    var p = v.split("|");
    if (p[0] === "X") { box.className = "dk-zone on x"; box.textContent = "İlçeniz henüz sabit rotamızda değil. Talebinizi bırakın; bölgenizde rota açıldığında ilk sizinle iletişime geçeceğiz."; return { ilce: "Rota dışı", gun: null }; }
    var Z = ZONES[p[0]];
    box.className = "dk-zone on"; box.textContent = p[1] + " için teslimat günleri: " + Z.gun[0] + " ve " + Z.gun[1] + ".";
    return { ilce: p[1], gun: Z.gun, zone: Z.ad };
  }
  sel.addEventListener("change", bolge);
  var kaynak = "";
  try {
    var q = new URLSearchParams(location.search), parts = [];
    ["k", "utm_source", "utm_medium", "utm_campaign", "t"].forEach(function (n) { var v = q.get(n); if (v) parts.push(n + "=" + v.replace(/[^\w\-.]/g, "").slice(0, 40)); });
    kaynak = parts.join(" · ");
    if (kaynak) sessionStorage.setItem("dkKaynak", kaynak); else kaynak = sessionStorage.getItem("dkKaynak") || "";
  } catch (e) {}
  function val(id) { var e = $(id); return e ? String(e.value).replace(/\s+/g, " ").trim() : ""; }
  function hata(id, on) { var f = $(id); if (f) f.classList[on ? "add" : "remove"]("err"); }
  function tur() { var r = root.querySelector('input[name="dk_tur"]:checked'); return r ? r.value : ""; }
  function dogrula() {
    var ok = true, ilk = null;
    function chk(id, kosul) { hata(id, !kosul); if (!kosul) { ok = false; if (!ilk) ilk = id; } }
    chk("f_isl", val("dk_isl").length >= 2);
    chk("f_ad", val("dk_ad").length >= 3);
    var t = val("dk_tel").replace(/\D/g, "").replace(/^90/, "").replace(/^0/, "");
    chk("f_tel", /^5\d{9}$/.test(t));
    var m = val("dk_mail");
    chk("f_mail", !m || /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(m));
    chk("f_ilce", !!sel.value);
    chk("f_tur", !!tur());
    chk("f_link", val("dk_link").length >= 6);
    var kv = $("dk_kvkk").checked; $("f_kvkk").classList.toggle("err", !kv); if (!kv) { ok = false; if (!ilk) ilk = "f_kvkk"; }
    if (secim.length !== HEDEF) { kaydir("dk-sec"); return false; }
    if (ilk) kaydir(ilk);
    return ok;
  }
  var KOD = "DK-" + Date.now().toString(36).slice(-4).toUpperCase();
  function waMesaj(b) {
    var adlar = secim.map(function (k) { return bul(k).ad; });
    var m = "Merhaba, deneme kutusu talebimi onaylıyorum.\n" + "Kod: " + KOD + "\n" + "İşletme: " + val("dk_isl") + " (" + tur() + ")\n" + "İlçe: " + (b ? b.ilce : "") + "\n" + "Seçimlerim: " + adlar.join(", ");
    return "https://wa.me/" + WA + "?text=" + encodeURIComponent(m);
  }
  function bitti(gonderildi, b) {
    $("dkFormBox").style.display = "none"; $("dkDone").classList.add("on");
    $("dkCode").textContent = KOD; $("dkWa").href = waMesaj(b);
    if (b && b.gun) $("dkDay").innerHTML = "<b>Kutunuz yolda.</b> " + esc(b.ilce) + " teslimat günleri " + esc(b.gun[0]) + " ve " + esc(b.gun[1]) + "; kutunuz bunlardan ilkinde, açılıştan önce gelir.";
    if (!gonderildi) {
      $("dkDone").querySelector("h3").textContent = "Bir adım kaldı";
      $("dkDone").querySelector("p").textContent = "Talebiniz hazır. WhatsApp'tan tek dokunuşla gönderin, ekibimiz 24 saat içinde dönüş yapsın.";
    }
    try { sessionStorage.removeItem("dkSecim"); } catch (e) {}
    $("dkMbar").style.display = "none"; tray.style.display = "none";
    kaydir("dk-form");
  }
  var send = $("dkSend");
  send.addEventListener("click", function () {
    if ($("dk_web").value) return;
    if (!dogrula()) return;
    var b = bolge();
    var adlar = secim.map(function (k) { return "- " + bul(k).ad; }).join("\n");
    var desc = "DENEME KUTUSU TALEBİ · Kod " + KOD + "\n" + "İşletme türü: " + tur() + "\n" +
      "İlçe: " + (b ? b.ilce : "") + (b && b.gun ? " (" + b.zone + " · " + b.gun.join(" / ") + ")" : "") + "\n" +
      "Doğrulama linki: " + val("dk_link") + "\n" + "Seçilen " + HEDEF + " ürün:\n" + adlar + "\n" +
      (kaynak ? "Kaynak: " + kaynak + "\n" : "") + "KVKK onayı: evet · " + new Date().toLocaleString("tr-TR");
    var token = (window.odoo && window.odoo.csrf_token) || "";
    if (!token || !window.fetch) { bitti(false, b); return; }
    var fd = new FormData();
    fd.append("csrf_token", token);
    fd.append("name", "Deneme Kutusu — " + val("dk_isl"));
    fd.append("partner_name", val("dk_isl"));
    fd.append("contact_name", val("dk_ad"));
    fd.append("phone", val("dk_tel"));
    if (val("dk_mail")) fd.append("email_from", val("dk_mail"));
    fd.append("description", desc);
    send.disabled = true; send.textContent = "Gönderiliyor…";
    fetch("/website/form/crm.lead", { method: "POST", body: fd, credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (res) { bitti(!!(res && res.id && !res.error), b); })
      .catch(function () { bitti(false, b); });
  });
})();
