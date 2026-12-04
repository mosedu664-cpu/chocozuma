
(function(){
"use strict";

/* ====== AYARLAR ====== */
var ETIKET = "Sepete Ekle";
var MIKTAR = 1;
/* ===================== */

var IKON='<svg viewBox="0 0 24 24"><circle cx="9" cy="20" r="1.4"/><circle cx="18" cy="20" r="1.4"/>'+
         '<path d="M2 3h3l2.6 12.4a1.6 1.6 0 0 0 1.6 1.3h8.4a1.6 1.6 0 0 0 1.6-1.3L21 7H6"/></svg>';
var varyant = {};   /* url -> product.product id */

function qA(sel){ try{ return document.querySelectorAll(sel); }catch(e){ return []; } }
function q1(sel,root){ try{ return (root||document).querySelector(sel); }catch(e){ return null; } }

function ziyaretci(){
  var h=q1('header')||q1('#top');
  if(!h) return false;
  return !document.querySelector('a[href*="/web/session/logout"]');
}
function token(){ return (window.odoo&&window.odoo.csrf_token)?window.odoo.csrf_token:''; }

/* urun sayfasindan gercek varyant numarasini oku */
function varyantAl(url){
  if(varyant[url]) return Promise.resolve(varyant[url]);
  return fetch(url,{credentials:'same-origin'})
    .then(function(r){ return r.text(); })
    .then(function(html){
      var doc=new DOMParser().parseFromString(html,'text/html');
      var el=doc.querySelector('input[name="product_id"]')
          || doc.querySelector('#product_id')
          || doc.querySelector('[data-product-id]');
      var v = el ? (el.value || el.getAttribute('data-product-id')) : null;
      if(v){ varyant[url]=v; }
      return v;
    });
}

function ekleSepete(url,btn){
  var t=token();
  if(!t){ window.location.href=url; return; }
  btn.disabled=true;
  var eski=btn.innerHTML;
  btn.innerHTML='<span>Ekleniyor…</span>';

  varyantAl(url).then(function(pid){
    if(!pid) throw new Error('no variant');
    var fd=new FormData();
    fd.append('csrf_token',t);
    fd.append('product_id',pid);
    fd.append('add_qty',String(MIKTAR));
    return fetch('/shop/cart/update',{method:'POST',body:fd,credentials:'same-origin'});
  }).then(function(){
    btn.classList.add('ok');
    btn.innerHTML='<span>Eklendi \u2713</span>';
    try{ window.dispatchEvent(new CustomEvent('czsepetguncel')); }catch(e){}
    setTimeout(function(){
      btn.classList.remove('ok'); btn.innerHTML=eski; btn.disabled=false;
    },1600);
  }).catch(function(){
    btn.classList.add('hata');
    btn.innerHTML='<span>Tekrar deneyin</span>';
    setTimeout(function(){
      btn.classList.remove('hata'); btn.innerHTML=eski; btn.disabled=false;
    },2000);
  });
}

function ciz(){
  if(ziyaretci()) return;
  var cards=qA('#products_grid .oe_product, #wrap .oe_product');
  for(var i=0;i<cards.length;i++){
    var card=cards[i];
    if(card.getAttribute('data-czsep')) continue;
    var a=q1('a[href*="/shop/"]',card);
    if(!a) continue;
    var url=a.getAttribute('href');
    if(!url || url.indexOf('/shop/')!==0) continue;
    card.setAttribute('data-czsep','1');

    var b=document.createElement('button');
    b.type='button';
    b.className='czsep-btn';
    b.innerHTML=IKON+'<span>'+ETIKET+'</span>';
    (function(u,btn){
      btn.addEventListener('click',function(ev){
        ev.preventDefault(); ev.stopPropagation();
        ekleSepete(u,btn);
      });
    })(url,b);

    var yer=q1('.o_wsale_product_information',card)||q1('.oe_product_cart',card)||card;
    yer.appendChild(b);
  }
}

function boot(){
  ciz();
  var t0=Date.now();
  (function tick(){
    ciz();
    if(Date.now()-t0<4000) window.requestAnimationFrame(function(){ setTimeout(tick,200); });
  })();
  var root=document.getElementById('products_grid')||document.getElementById('wrap');
  if(root&&window.MutationObserver){
    var busy=false;
    new MutationObserver(function(){
      if(busy) return; busy=true;
      window.requestAnimationFrame(function(){ ciz(); busy=false; });
    }).observe(root,{childList:true,subtree:true});
  }
}
if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',boot);
else boot();
})();
