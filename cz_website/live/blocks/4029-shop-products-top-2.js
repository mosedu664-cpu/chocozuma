
(function(){
  "use strict";
  var SPEC = {"15529":["12'li Kutu","85–95 g","D","140°C · 8 dk","Gluten·Süt·Yumurta"],"15530":["12'li Kutu","95–105 g","D","140°C · 8 dk","Gluten·Süt·Yumurta"],"15531":["12'li Kutu","95–105 g","D","140°C · 8 dk","Gluten·Süt·Yumurta"],"15577":["12'li Kutu","120 g","D","140°C · 8 dk","Gluten·Süt·Yumurta"],"15609":["18'li Kutu","30–40 g","D","140°C · 8 dk","Gluten·Süt·Yumurta"],"15610":["18'li Kutu","35–45 g","D","140°C · 8 dk","Gluten·Süt·Yumurta"],"15611":["18'li Kutu","35–45 g","D","140°C · 8 dk","Gluten·Süt·Yumurta"],"15535":["12'li Kutu","65–75 g","D","140°C · 8 dk","Gluten·Süt·Yumurta"],"15536":["12'li Kutu","85–95 g","D","140°C · 8 dk","Gluten·Süt·Yumurta·Soya"],"15612":["12'li Kutu","130 g / dilim","D","Çözülme yeterli","Gluten·Süt·Yumurta·Soya"],"15613":["12'li Kutu","120 g / dilim","D","Çözülme yeterli","Gluten·Süt·Yumurta·Soya·Fındık·Badem·Yer fıstığı"],"15614":["9'lu Kutu","220 g","D","Kaptan servis","Gluten·Süt·Yumurta·Soya"],"15616":["16'lı Kutu","95-100 g","D","Oda / ılık servis","Gluten·Süt·Yumurta·Soya"],"15615":["25'li Kutu","70 g","D","Fırında ısıtma","Gluten·Süt·Yumurta·Soya"],"15540":["Bütün · 8 Dilim","850–900 g","D","Çözülme yeterli","Gluten·Süt·Yumurta·Soya"],"15544":["Bütün · 8 Dilim","1,45–1,55 kg","D","Çözülme yeterli","Gluten·Süt·Yumurta"],"15545":["Bütün · 10 Dilim","1,15–1,25 kg","D","Çözülme yeterli","Süt·Yumurta"],"15578":["5'li Kutu","225 g","D","Çözülme yeterli","Gluten·Süt·Yumurta·Badem"],"15579":["5'li Kutu","225 g","D","Çözülme yeterli","Gluten·Süt·Yumurta·Soya·Badem"],"15617":["5'li Kutu","70 g hamur","D","Çözülme yeterli","Gluten·Süt·Yumurta·Fındık"],"15618":["5'li Kutu","70 g hamur","D","Çözülme yeterli","Gluten·Süt·Yumurta·Antep fıstığı"],"15733":["50'li Poşet","Boş kabuk","D","Kafede doldurulur","Gluten·Süt·Yumurta"],"15619":["5'li Kutu","140–160 g","D","Çözülme yeterli","Süt"],"15622":["9'lu Kutu","200 g","S","Servise hazır","Gluten·Süt·Yumurta"],"15580":["9'lu Kutu","200 g","S","Servise hazır","Gluten·Süt·Yumurta"],"15621":["5'li Kutu","150 g","S","Servise hazır","Gluten·Süt·Yumurta·Badem"],"15548":["1 kg Torba","1000 g","S","Kullanıma hazır","Gluten·Süt·Yumurta"],"15541":["Paket","500 g","D","Oda / ılık servis","Gluten·Süt·Yumurta·Soya"],"15620":["Kavanoz","1 kg","O","Servise hazır","Gluten(Yulaf)·Fındık·Badem·Yer fıstığı·Kaju·Sülfit"],"15935":["9'lu Kutu", "110–130 g", "D", "140°C · 8 dk", "Gluten·Süt·Yumurta"],"15933":["9'lu Kutu", "110–130 g", "D", "140°C · 8 dk", "Gluten·Süt·Yumurta"],"15937":["3 somun", "470–510 g · 36 dilim", "D", "Çözülme yeterli", "Gluten·Süt·Yumurta"],"15734":["500 g Torba", "500 g", "S", "Kullanıma hazır", "Gluten·Süt·Yumurta"],"15920":["9'lu Kutu", "175–195 g", "D", "Çözülme yeterli", "Gluten·Süt·Yumurta·Ceviz"],"15922":["9'lu Kutu", "175–195 g", "D", "Çözülme yeterli", "Gluten·Süt·Yumurta·Soya·Antep fıstığı·Badem"],"15940":["Kap", "1 kg", "S", "Servise hazır", "Yumurta"],"15941":["Kap", "1 kg", "S", "Servise hazır", "Gluten·Yumurta·Soya"],"16145":["9'lu Kutu", "110–130 g", "D", "140°C · 8 dk", "Gluten·Süt·Yumurta"],"15956":["1 kg Poşet", "1 kg", "O", "Kullanıma hazır", "Beklemede"]};
  var TXT = "Ücretsiz tadın →";
  var TEMP = {D:["b","Donuk −18 °C"], S:["c","Soğuk 0–4 °C"], O:["o","Oda 20–25 °C"]};
  /* Birim fiyat: ürün şablon id → [kutudaki birim sayısı, birim adı]
     Odoo'daki base_unit_count / base_unit_id ile birebir aynı (CZ_Odoo_BirimFiyat_IMPORT.csv) */
  var BIRIM = {
    "15529":[12,"adet"],"15530":[12,"adet"],"15531":[12,"adet"],"15535":[12,"adet"],"15536":[12,"adet"],
    "15609":[18,"adet"],"15610":[18,"adet"],"15611":[18,"adet"],
    "15935":[9,"adet"],"15933":[9,"adet"],"16145":[9,"adet"],"15937":[3,"adet"],
    "15612":[12,"dilim"],"15613":[12,"dilim"],"15614":[9,"adet"],"15540":[8,"dilim"],"15541":[0.5,"kg"],
    "15615":[25,"adet"],"15616":[16,"adet"],"15920":[9,"adet"],"15922":[9,"adet"],
    "15621":[5,"adet"],"15622":[9,"adet"],"15580":[9,"adet"],
    "15544":[8,"dilim"],"15545":[10,"dilim"],"15617":[5,"adet"],"15618":[5,"adet"],"15548":[1,"kg"],
    "15734":[0.5,"kg"],"15619":[5,"adet"],"15578":[5,"adet"],"15579":[5,"adet"],"15733":[50,"adet"],
    "15620":[1,"kg"],"15940":[1,"kg"],"15941":[1,"kg"],"15956":[1,"kg"],"16178":[5,"adet"],"16179":[5,"adet"],"16180":[5,"adet"],"16181":[5,"adet"],"16486":[1,"kg"],"16487":[1,"kg"],"16488":[1,"kg"],"16176":[9,"adet"],"16177":[9,"adet"],"16182":[8,"dilim"],"16183":[16,"adet"],"16184":[16,"adet"],"16485":[1,"kg"],"16492":[1,"kg"],"16191":[12,"dilim"],
    "16176":[9,"adet"],"16177":[9,"adet"],"16178":[5,"adet"],"16179":[5,"adet"],"16180":[5,"adet"],"16181":[5,"adet"],"16182":[8,"dilim"],"16183":[16,"adet"],"16184":[16,"adet"],"16191":[12,"dilim"],"16485":[1,"kg"],"16486":[1,"kg"],"16487":[1,"kg"],"16488":[1,"kg"],"16492":[1,"kg"]
  };
  /* Kartta yazan fiyatı oku (1.164,00 / 1,164.00 / 900) — müşterinin kendi fiyat listesi neyse o */
  function parseFiyat(s){
    if(!s) return NaN;
    s=String(s).replace(/\s/g,'').replace(/[^\d.,]/g,'');
    var m=s.match(/[.,](\d{1,2})$/), v;
    if(m) v=parseFloat(s.slice(0,s.length-m[0].length).replace(/[.,]/g,'')+'.'+m[1]);
    else  v=parseFloat(s.replace(/[.,]/g,''));
    return isNaN(v)?NaN:v;
  }
  function tl(n){ return n.toLocaleString('tr-TR',{minimumFractionDigits:2,maximumFractionDigits:2}); }
  function unitPrice(card,id){
    if ((PUBLIC && !ACIK) || !id || !BIRIM[id]) return;
    var pr = card.querySelector('.product_price, .o_wsale_product_price');
    if (!pr || pr.querySelector('.czshop-adet')) return;
    var vals = pr.querySelectorAll('.oe_currency_value'), val=null;
    for (var i=0;i<vals.length;i++){ if(!vals[i].closest('del')){ val=vals[i]; break; } }
    var p = parseFiyat(val ? val.textContent : pr.textContent);
    if (isNaN(p) || p<=0) return;
    var b = BIRIM[id];
    var s = document.createElement('small');
    s.className='czshop-adet';
    s.innerHTML='<b>'+tl(p/b[0])+' ₺</b> / '+b[1]+'<span class="czshop-kdv">'+(PUBLIC?'KDV hariç · toptan fiyat':'KDV hariç')+'</span>';
    pr.appendChild(s);
  }

  function idFromHref(h){
    if(!h) return null;
    var m = h.match(/-(\d+)(?:[?#].*)?$/);
    return m ? m[1] : null;
  }

  var TCODE = {'donuk':'D','soğuk':'S','soguk':'S','oda':'O','d':'D','s':'S','o':'O'};
  function fromDesc(card){
    var els = card.querySelectorAll('.o_wsale_product_information *');
    for (var i=0;i<els.length;i++){
      var el = els[i];
      if (el.children.length) continue;
      if (el.closest('.czshop-spec, .czshop-prep, .czshop-alg, .product_price, h6, .o_wsale_products_item_title')) continue;
      var t = (el.textContent||'').trim();
      if (t.split('|').length < 5) continue;
      var p = t.split('|').map(function(s){ return s.trim(); });
      var code = TCODE[(p[2]||'').toLocaleLowerCase('tr-TR')] || 'D';
      var alg = (p[4]||'').replace(/^alerjen\s*:\s*/i,'');
      var rest = p.slice(5).join(' | ').trim();
      if (rest) el.textContent = rest; else el.style.display='none';
      return [p[0], p[1], code, p[3], alg];
    }
    return null;
  }

  function build(sp){
    var box = document.createElement('div');
    box.className = 'czshop-spec';
    var p1 = document.createElement('span'); p1.className='czshop-pill'; p1.textContent = sp[0];
    box.appendChild(p1);
    if (sp[1]){ var p2=document.createElement('span'); p2.className='czshop-pill'; p2.textContent=sp[1]; box.appendChild(p2); }
    var t = TEMP[sp[2]] || TEMP.D;
    var p3 = document.createElement('span'); p3.className='czshop-pill '+t[0]; p3.textContent=t[1];
    box.appendChild(p3);
    return box;
  }

  var PUBLIC = null;
  /* Fiyatlar herkese açık (Website ayarı): ziyaretçi liste fiyatını görür, sepete ekleyemez. */
  var ACIK = !!(window.CZ && window.CZ.FIYAT_ACIK);

  function isPublic(){
    return !document.querySelector('a[href*="/web/session/logout"]');
  }

  function decorate(){
    var cards = document.querySelectorAll('#wrap .oe_product_cart');
    if (!cards.length) cards = document.querySelectorAll('#wrap .oe_product');
    for (var i=0;i<cards.length;i++){
      var card = cards[i];
      var a = card.querySelector('a[href*="/shop/"]');
      var id = a ? idFromHref(a.getAttribute('href')) : null;
      unitPrice(card, id);
      if (card.getAttribute('data-czshop')) continue;
      if (card.parentNode && card.parentNode.closest && card.parentNode.closest('[data-czshop]')) continue;
      if (card.querySelector('[data-czshop]')) continue;
      /* 1) Once Odoo'daki "Sales Description" alanindan oku:
            Kutu | Gramaj | Donuk/Soğuk/Oda | Hazırlık | Alerjen | Kısa açıklama */
      var sp = fromDesc(card);
      /* 2) Yoksa eski SPEC tablosuna bak */
      if (!sp) sp = id ? SPEC[id] : null;
      if (!sp) continue;
      card.setAttribute('data-czshop','1');

      var title = card.querySelector('h6, .o_wsale_products_item_title');
      var anchor = title ? (title.parentNode || card) : card;
      var after = title || card.firstChild;

      var spec = build(sp);
      if (after && after.nextSibling) anchor.insertBefore(spec, after.nextSibling);
      else anchor.appendChild(spec);

      var prep = document.createElement('small');
      prep.className = 'czshop-prep';
      prep.textContent = sp[3];
      spec.parentNode.insertBefore(prep, spec.nextSibling);

      var alg = document.createElement('small');
      alg.className = 'czshop-alg';
      alg.innerHTML = '<b>Alerjen:</b> ' + sp[4];
      prep.parentNode.insertBefore(alg, prep.nextSibling);
      hideDesc(card);
    }
  }

  /* Standart Sales Description satırı ("12 adet × 85–95 g · Donuk −18 °C · …") kartta chip'lerle
     aynı bilgiyi tekrar eder → yalnızca mağaza ızgarasında gizlenir (ürün sayfası/teklif/fatura etkilenmez). */
  var DESC_RE = /\s·\s(Donuk|Soğuk|Oda sıcaklığı)/;
  function hideDesc(card){
    var els = card.querySelectorAll('.o_wsale_product_information *');
    for (var i=0;i<els.length;i++){
      var el = els[i];
      if (el.children.length) continue;
      if (el.closest('.czshop-spec, .czshop-prep, .czshop-alg, .czshop-adet, .product_price, h6, .o_wsale_products_item_title, a')) continue;
      if (DESC_RE.test(el.textContent||'')) el.style.display='none';
    }
  }

  function badge(){
    var a=document.createElement('a');
    a.className='css_not_available_msg czshop-cta';
    a.setAttribute('href','/deneme-kutusu');
    a.textContent=TXT;
    return a;
  }

  function relabel(){
    var n = document.querySelectorAll('#wrap .oe_product_cart .css_not_available_msg, #wrap .oe_product_cart .o_wsale_product_information span');
    for (var i=0;i<n.length;i++){
      var el=n[i], t=(el.textContent||'').trim();
      if (t==='Not Available For Sale' || t==='Satılık Değil' || t==='Satışa Uygun Değil'){
        el.parentNode.replaceChild(badge(),el);
      } else if (el.classList.contains('css_not_available_msg') && el.tagName==='A' && t!==TXT){
        el.textContent=TXT; el.setAttribute('href','/deneme-kutusu');
      }
    }
  }

  /* Fiyatlar kapalıyken ziyaretçiye fiyat gösterilmez: fiyat bloğu rozetle değiştirilir. */
  function maskPrices(){
    if (!PUBLIC || ACIK) return;
    var p = document.querySelectorAll('#wrap .product_price, #wrap .o_wsale_product_price');
    for (var i=0;i<p.length;i++){
      var el=p[i];
      if (el.getAttribute('data-czmask')) continue;
      el.setAttribute('data-czmask','1');
      el.innerHTML='';
      el.appendChild(badge());
    }
  }

  function run(){ relabel(); maskPrices(); decorate(); }

  function boot(){
    PUBLIC = isPublic();
    run();
    var root = document.getElementById('products_grid') || document.getElementById('wrap');
    if (root && window.MutationObserver){
      var busy=false;
      var mo=new MutationObserver(function(){
        if(busy) return; busy=true;
        window.requestAnimationFrame(function(){ run(); busy=false; });
      });
      mo.observe(root,{childList:true,subtree:true});
    }
  }
  if (document.readyState==='loading') document.addEventListener('DOMContentLoaded',boot);
  else boot();
})();
