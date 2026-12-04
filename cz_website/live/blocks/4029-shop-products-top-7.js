
(function(){
"use strict";

/* ====== EŞİKLER (KDV hariç) ====== */
var ESIKLER = [
  {t:5000,  msg:'sipari\u015fi tamamlamak i\u00e7in',      son:'minimum tutara ula\u015ft\u0131n\u0131z'},
  {t:10000, msg:'2.500 \u20ba indirim i\u00e7in',          son:'2.500 \u20ba indirim aktif'},
  {t:20000, msg:'6.000 \u20ba indirime ge\u00e7mek i\u00e7in', son:'en y\u00fcksek avantaj \u2014 6.000 \u20ba indirim'}
];
/* ================================= */

var bar=document.getElementById('czmerBar');
if(!bar) return;
var elTut=document.getElementById('czmerTut'),
    elMsg=document.getElementById('czmerMsg'),
    elDol=document.getElementById('czmerDolu');
var MAX=ESIKLER[ESIKLER.length-1].t;
(function(){var x=document.getElementById('czmerN'+ESIKLER.length);if(x)x.style.display='none';})();
var toplam=0, mesgul=false;

function q1(sel,root){ try{ return (root||document).querySelector(sel); }catch(e){ return null; } }

function ziyaretci(){
  var h=q1('header')||q1('#top');
  if(!h) return false;
  return !document.querySelector('a[href*="/web/session/logout"]');
}

function tl(n){ return Math.round(n).toLocaleString('tr-TR'); }

/* dil bagimsiz sayi okuma */
function pars(s){
  if(!s) return NaN;
  s=String(s).replace(/\s/g,'').replace(/[^\d.,]/g,'');
  if(!s) return NaN;
  var m=s.match(/[.,](\d{1,2})$/), v;
  if(m){
    var head=s.slice(0,s.length-m[0].length).replace(/[.,]/g,'');
    v=parseFloat((head||'0')+'.'+m[1]);
  }else{ v=parseFloat(s.replace(/[.,]/g,'')); }
  return isNaN(v)?NaN:v;
}

/* noktalarin yerini esiklere gore koy */
(function noktalar(){
  for(var i=0;i<ESIKLER.length;i++){
    var n=document.getElementById('czmerN'+i);
    if(n) n.style.left=Math.min(100,(ESIKLER[i].t/MAX)*100)+'%';
  }
})();

function ciz(){
  elTut.textContent=tl(toplam)+' \u20ba';
  var pct=Math.max(0,Math.min(100,(toplam/MAX)*100));
  elDol.style.width=pct+'%';

  for(var i=0;i<ESIKLER.length;i++){
    var n=document.getElementById('czmerN'+i);
    if(n) n.classList[toplam>=ESIKLER[i].t?'add':'remove']('gecti');
  }

  var hedef=null;
  for(var j=0;j<ESIKLER.length;j++){
    if(toplam<ESIKLER[j].t){ hedef=ESIKLER[j]; break; }
  }
  if(hedef){
    elMsg.className='czmer-msg';
    elMsg.innerHTML='<b>'+tl(hedef.t-toplam)+' \u20ba</b> daha \u2014 '+hedef.msg;
  }else{
    elMsg.className='czmer-msg tamam';
    elMsg.innerHTML='<b>'+ESIKLER[ESIKLER.length-1].son+'</b>';
  }
  bar.classList.add('on');
}

/* sepet toplamini /shop/cart sayfasindan oku */
function oku(){
  if(mesgul) return;
  mesgul=true;
  bar.classList.add('czmer-yuk');
  fetch('/shop/cart',{credentials:'same-origin'})
    .then(function(r){ return r.text(); })
    .then(function(html){
      var doc=new DOMParser().parseFromString(html,'text/html');
      var sel=['#order_total_untaxed .oe_currency_value',
               '#cart_total_untaxed .oe_currency_value',
               '#order_total_untaxed',
               '#cart_total .oe_currency_value'];
      var v=NaN;
      for(var i=0;i<sel.length;i++){
        var el=doc.querySelector(sel[i]);
        if(el){ var x=pars(el.textContent); if(!isNaN(x)&&x>0){ v=x; break; } }
      }
      toplam=isNaN(v)?0:v;
      ciz();
    })
    .catch(function(){})
    .then(function(){
      mesgul=false;
      bar.classList.remove('czmer-yuk');
    });
}

/* C1 v2 sepete ekledikce sinyal gonderir; seridi tazele */
window.addEventListener('czsepetguncel',function(){ setTimeout(oku,150); });

function boot(){
  if(ziyaretci()) return;   /* ziyaretciye gosterme */
  oku();
}
if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',boot);
else boot();
})();
