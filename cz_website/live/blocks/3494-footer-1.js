
(function(){
  var t=document.getElementById("czfClockT"), box=document.getElementById("czfClock");
  if(!t){return;}
  function yaz(){
    var d=new Date(), u=d.getTime()+d.getTimezoneOffset()*60000+3*3600000, n=new Date(u);
    var g=n.getDay(), dk=n.getHours()*60+n.getMinutes(), kapan=14*60;
    var gun=["Pazar","Pazartesi","Salı","Çarşamba","Perşembe","Cuma","Cumartesi"];
    if(g===0){ t.innerHTML="Bugün Pazar · sıradaki sipariş kapanışı <b>yarın 14:00</b>"; box.className="czf-clock off"; return; }
    if(kapan>dk){ var k=kapan-dk, s=Math.floor(k/60), m=k%60;
      t.innerHTML="Sıradaki teslimatınız için sipariş kapanışı <b>bugün 14:00</b> · kalan <b>"+(s?s+" sa ":"")+m+" dk</b>";
      box.className="czf-clock"+(60>k?" acil":""); }
    else {
      t.innerHTML="Bugünkü kapanış geçti · sıradaki kapanış <b>"+(g===6?"Pazartesi":"yarın")+" 14:00</b>";
      box.className="czf-clock off"; }
  }
  yaz(); setInterval(yaz,60000);
  function ac(){ var ds=document.querySelectorAll(".czf-grid details"); var gen=window.innerWidth>760;
    for(var i=0;ds.length>i;i++){ if(gen){ds[i].setAttribute("open","open");} else if(!ds[i].getAttribute("data-k")){ds[i].removeAttribute("open");} ds[i].setAttribute("data-k","1"); } }
  ac();
})();
