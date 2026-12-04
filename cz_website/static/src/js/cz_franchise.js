/* Franchise application (/franchise): one CRM lead through Odoo's website form route,
   the same way the tasting box form sends its request. */
(function () {
  "use strict";
  var f = document.getElementById("czFrForm");
  if (!f) return;
  var err = document.getElementById("czFrErr"), btn = document.getElementById("czFrBtn");
  function v(n) { var e = f.elements[n]; return e ? String(e.value || "").trim() : ""; }
  function hata(m) { err.textContent = m; err.hidden = false; }
  f.addEventListener("submit", function (e) {
    e.preventDefault();
    err.hidden = true;
    if (!f.checkValidity()) { hata("Lütfen yıldızlı (*) alanların hepsini doldurun ve KVKK onayını işaretleyin."); return; }
    var desc = "Franchise başvurusu (web sitesi)\n" +
      "Bütçe: " + v("fr_butce") + "\n" +
      "Konum durumu: " + v("fr_konum") + "\n" +
      "Adres detayı: " + v("fr_adres") + "\n" +
      "Yatırım lokasyonu: " + v("fr_lok") + "\n" +
      "Ek notlar: " + (v("fr_not") || "-") + "\n" +
      "KVKK onayı: Evet (Aydınlatma Metni ve Açık Rıza Onay Metni, " + new Date().toISOString() + ")";
    var fd = new FormData();
    fd.append("csrf_token", (window.odoo && window.odoo.csrf_token) || "");
    fd.append("name", "Franchise başvurusu — " + v("fr_lok"));
    fd.append("contact_name", v("fr_ad"));
    fd.append("email_from", v("fr_mail"));
    fd.append("phone", v("fr_tel"));
    fd.append("description", desc);
    btn.disabled = true;
    fetch("/website/form/crm.lead", { method: "POST", body: fd, credentials: "same-origin" })
      .then(function (r) { return r.json(); })
      .then(function (j) {
        if (!j || !j.id) throw new Error("no id");
        f.hidden = true;
        var ok = document.getElementById("czFrOk");
        ok.hidden = false;
        ok.focus();
      })
      .catch(function () { btn.disabled = false; hata("Başvurunuz gönderilemedi. Lütfen tekrar deneyin veya WhatsApp'tan yazın."); });
  });
})();
