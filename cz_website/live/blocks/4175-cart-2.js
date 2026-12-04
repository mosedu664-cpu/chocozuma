
(function(){
"use strict";
/* Ayarlar <head> içindeki window.CZ'den okunur — burada değişiklik YOK */
var CZ = window.CZ || {};
var MIN      = CZ.MIN      || 5000;
var BEDAVA   = 0; /* teslimat her zaman ücretsiz */
var TESLIMAT = 0;
var MUAF_UID = CZ.ANLASMALI || [];

var box=document.getElementById('czminBox'),
    txt=document.getElementById('czminTxt'),
    bar=document.getElementById('czminBar');
if(!box) return;

var son = NaN;

function muaf(){
  try{
    var s = window.odoo && window.odoo.__session_info__;
    if(!s) return false;
    var u = (s.uid !== undefined) ? s.uid : s.user_id;
    if(Array.isArray(u)) u = u[0];
    u = Number(u);
    return !!u && MUAF_UID.indexOf(u) > -1;
  }catch(e){ return false; }
}
var MUAF = muaf();

function tl(n){ return Math.round(n).toLocaleString('tr-TR'); }

/* Dil bagimsiz sayi okuma: 5.100,00 · 5,100.00 · 5100 · 306,00 */
function parseTR(s){
  if(!s) return NaN;
  s=String(s).replace(/\s/g,'').replace(/[^\d.,]/g,'');
  if(!s) return NaN;
  var m=s.match(/[.,](\d{1,2})$/), v;
  if(m){
    var head=s.slice(0,s.length-m[0].length).replace(/[.,]/g,'');
    v=parseFloat((head||'0')+'.'+m[1]);
  }else{
    v=parseFloat(s.replace(/[.,]/g,''));
  }
  return isNaN(v)?NaN:v;
}

function q1(sel){ try{ return document.querySelector(sel); }catch(e){ return null; } }
function qA(sel){ try{ return document.querySelectorAll(sel); }catch(e){ return []; } }

/* KDV haric ara toplam */
function total(){
  var sel=['#order_total_untaxed .oe_currency_value',
           '#cart_total_untaxed .oe_currency_value',
           '#order_total_untaxed',
           '#cart_total .oe_currency_value',
           '#order_total .oe_currency_value'];
  for(var i=0;i<sel.length;i++){
    var el=q1(sel[i]);
    if(el){
      var v=parseTR(el.textContent);
      if(!isNaN(v)&&v>0){ var dl=q1('#order_delivery .oe_currency_value'); var dv=dl?parseTR(dl.textContent):0; return (!isNaN(dv)&&dv>0&&dv<v)?v-dv:v; }
    }
  }
  var rows=qA('#cart_products .oe_currency_value, .o_cart_product .oe_currency_value');
  if(rows.length){
    var s=0,k=0;
    for(var j=0;j<rows.length;j++){
      var x=parseTR(rows[j].textContent);
      if(!isNaN(x)){ s+=x; k++; }
    }
    if(k) return s;
  }
  return NaN;
}

function isCheckout(el){
  while(el && el!==document.body){
    if(el.classList && el.classList.contains('czmin-root')) return false;
    var h = el.getAttribute && (el.getAttribute('href')||'');
    if(h && (h.indexOf('/shop/checkout')>-1 || h.indexOf('/shop/confirm_order')>-1 ||
             h.indexOf('/shop/payment')>-1 || h.indexOf('/shop/address')>-1)) return true;
    if(el.classList && (el.classList.contains('btn_cart_checkout') ||
                        el.classList.contains('o_wsale_checkout_btn'))) return true;
    if(el.tagName==='FORM'){
      var a=el.getAttribute('action')||'';
      if(a.indexOf('/shop/checkout')>-1||a.indexOf('/shop/confirm_order')>-1) return true;
    }
    el=el.parentNode;
  }
  return false;
}

var bas=document.getElementById('czminBas');

function paint(){
  var btns=qA('a[href*="/shop/checkout"], a[href*="/shop/confirm_order"], .btn_cart_checkout, .o_wsale_checkout_btn');
  var i;

  if(MUAF){
    /* 0 · anlaşmalı müşteri — kilit yok, uyarı yok */
    son = Infinity;
    box.classList.remove('on','bilgi','tamam');
    for(i=0;i<btns.length;i++){ btns[i].classList.remove('czmin-kilit'); }
    return;
  }

  var t=total();
  if(isNaN(t)) return;
  son=t;

  box.classList.remove('bilgi','tamam');

  if(t < MIN){
    /* 1 · minimum alti — kilit */
    bas.textContent='Minimum sipariş tutarı '+tl(MIN)+' ₺';
    txt.innerHTML='Sepetiniz <i>'+tl(t)+' ₺</i> — siparişi tamamlamak için <i>'+
                  tl(MIN-t)+' ₺</i> daha eklemeniz gerekiyor.';
    bar.style.width=Math.max(3,(t/MIN)*100)+'%';
    box.classList.add('on');
    for(i=0;i<btns.length;i++){ btns[i].classList.add('czmin-kilit'); }

  }else if(t < BEDAVA){
    /* 2 · minimum ustu ama ucretsiz teslimat esiginin altinda */
    bas.textContent='Teslimat ücreti: '+tl(TESLIMAT)+' ₺';
    txt.innerHTML='Sepetiniz <i>'+tl(t)+' ₺</i> — <i>'+tl(BEDAVA-t)+
                  ' ₺</i> daha ekleyin, teslimat <i>ücretsiz</i> olsun.';
    bar.style.width=Math.max(3,(t/BEDAVA)*100)+'%';
    box.classList.add('on','bilgi');
    for(i=0;i<btns.length;i++){ btns[i].classList.remove('czmin-kilit'); }

  }else{
    /* 3 · ucretsiz teslimat kazanildi */
    bas.textContent='Siparişiniz hazır ✓';
    txt.innerHTML='Sepetiniz <i>'+tl(t)+' ₺</i> — minimum tutarı geçtiniz. Teslimat ücretsiz.';
    bar.style.width='100%';
    box.classList.add('on','tamam');
    for(i=0;i<btns.length;i++){ btns[i].classList.remove('czmin-kilit'); }
  }
}

/* GERCEK engelleme: yakalama fazinda tiklamayi durdur */
document.addEventListener('click',function(ev){
  if(MUAF) return;
  if(isNaN(son)) paint();
  if(!isNaN(son) && son<MIN && isCheckout(ev.target)){
    ev.preventDefault();
    ev.stopPropagation();
    if(ev.stopImmediatePropagation) ev.stopImmediatePropagation();
    box.classList.add('on');
    box.classList.remove('czmin-flash');
    void box.offsetWidth;
    box.classList.add('czmin-flash');
    if(box.scrollIntoView) box.scrollIntoView({behavior:'smooth',block:'center'});
  }
},true);

document.addEventListener('submit',function(ev){
  if(MUAF) return;
  if(!isNaN(son) && son<MIN && isCheckout(ev.target)){
    ev.preventDefault();
    ev.stopPropagation();
    box.classList.add('on');
  }
},true);

/* hizli baslangic: ilk 4 saniye surekli kontrol */
function boot(){
  paint();
  if(MUAF) return;
  var t0=Date.now();
  (function tick(){
    paint();
    if(Date.now()-t0 < 4000) window.requestAnimationFrame(function(){ setTimeout(tick,150); });
  })();
  var root=document.getElementById('wrap')||document.body;
  if(root&&window.MutationObserver){
    var busy=false;
    new MutationObserver(function(){
      if(busy) return; busy=true;
      window.requestAnimationFrame(function(){ paint(); busy=false; });
    }).observe(root,{childList:true,subtree:true,characterData:true});
  }
}
if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',boot);
else boot();
})();
