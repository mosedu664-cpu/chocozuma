
(function(){
  /* Günlük 14:00 geri sayımı kaldırıldı (4.12.2026): mutfak sipariş kapanışından teslimata 3 gün ister;
     kesin teslim tarihi ilçeye göre gösterilecek (Batch 2, teslimat kararı). */
  function ac(){ var ds=document.querySelectorAll(".czf-grid details"); var gen=window.innerWidth>760;
    for(var i=0;ds.length>i;i++){ if(gen){ds[i].setAttribute("open","open");} else if(!ds[i].getAttribute("data-k")){ds[i].removeAttribute("open");} ds[i].setAttribute("data-k","1"); } }
  ac();
})();
