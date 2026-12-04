
(function(){
"use strict";

/* ====== AYARLAR ====== */
var IBAN  = "{{cz:iban}}";
var UNVAN = "CHOCO ZUMA GIDA SANAY\u0130 T\u0130CARET L\u0130M\u0130TED \u015E\u0130RKET\u0130";
var WA    = "{{cz:whatsapp}}";
/* ===================== */

var root=document.getElementById('c4-onay'); if(!root) return;
var $=function(id){return document.getElementById(id)};

/* sipariş numarasını sayfadan oku */
function sipNo(){
  var t=(document.body.innerText||'');
  var m=t.match(/\bS\d{4,7}\b/);
  return m?m[0]:'';
}
var no=sipNo();
$('czonSip').textContent=no||'—';
$('czonSip2').textContent=no||'sipari\u015f numaran\u0131z\u0131';
$('czonNo').textContent=IBAN;
$('czonUnvan').textContent=UNVAN;

var msg='Merhaba, '+(no?no+' numaral\u0131 ':'')+'sipari\u015fimin dekontunu g\u00f6nderiyorum.';
$('czonWa').href='https://wa.me/'+WA+'?text='+encodeURIComponent(msg);

/* anlaşmalı (cari) müşteri: havale beklenmez */
var S=window.odoo&&window.odoo.__session_info__;
var U=S?Number(S.uid!==undefined?S.uid:S.user_id):0;
if(U&&((window.CZ&&window.CZ.ANLASMALI)||[]).indexOf(U)>-1){
  var h3=root.querySelector('.ust h3'); if(h3) h3.textContent='Siparişiniz üretim planına alındı';
  var gv=root.querySelector('.govde'); if(gv) gv.innerHTML='<p class="ipucu">Anlaşmalı (cari hesap) müşterimiz olduğunuz için ödeme beklenmez. Tutar cari hesabınıza işlenir ve anlaşmadaki vadede ödenir.</p><p class="ipucu">Sipariş numaranız: <b>'+(no||'—')+'</b></p>';
  var ad=root.querySelectorAll('.adimlar .ad');
  if(ad[1]){ ad[1].classList.add('on'); ad[1].innerHTML='<i>2</i><b>Cari hesap</b><span>Hesabınıza işlendi</span>'; }
  if(ad[2]){ ad[2].innerHTML='<i>3</i><b>Üretim</b><span>Planlandı</span>'; }
  return;
}
var btn=$('czonKopya');
btn.addEventListener('click',function(){
  var t=IBAN.replace(/\s/g,'');
  function ok(){
    btn.textContent='Kopyaland\u0131 \u2713'; btn.classList.add('ok');
    setTimeout(function(){ btn.textContent="IBAN'\u0131 Kopyala"; btn.classList.remove('ok'); },2200);
  }
  function fb(){
    try{
      var ta=document.createElement('textarea');
      ta.value=t; ta.style.position='fixed'; ta.style.opacity='0';
      document.body.appendChild(ta); ta.select(); document.execCommand('copy');
      document.body.removeChild(ta); ok();
    }catch(e){}
  }
  if(navigator.clipboard&&navigator.clipboard.writeText){
    navigator.clipboard.writeText(t).then(ok,fb);
  }else{ fb(); }
});
})();
