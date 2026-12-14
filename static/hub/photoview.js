/* Photo viewer for the Site Visit gallery (MW 2026-12-01: "it should be possible to scroll left or right once the
   photo opens"). A click on a photograph opens it large on the page. Arrows, the arrow keys, and a swipe move to the
   previous or next photograph. Escape, the close button, or a click outside the photograph closes it.

   Names on the photographs (MW 2026-12-14). Members put their own name on a photograph: "This is me", then a tap
   where they stand (or the arrow keys and Enter). Each name is a dot at that spot. Hovering, focusing, or tapping a dot
   shows the name, and "Show names" shows them all at once. Under the photograph, "In this photo, left to right" lists
   the names. Hovering or focusing a name there lights up its dot, and a name links to the person's member page when
   there is one. Only the person can add, move, or remove their own name. The server checks that too. The page's
   names come from the json_script block "pv-names". Without it the viewer works as before, with no names.
   A link to #sv-03 opens that photograph, so the CNAP team's list and shared links land on it. */
(function(){
  var links=[].slice.call(document.querySelectorAll('.pg-grid .pg-real a'));
  if(!links.length)return;
  var dataEl=document.getElementById('pv-names'),D=null;
  try{D=dataEl?JSON.parse(dataEl.textContent):null;}catch(e){D=null;}
  var keyOf=function(a){var m=a.getAttribute('href').match(/\/(sv-\d+)-full[^\/]*$/);return m?m[1]:'';};
  var keys=links.map(keyOf);
  var SHOW='cnap.pv.showNames',showAll=false;
  try{showAll=localStorage.getItem(SHOW)==='1';}catch(e){}

  var i=0,box=document.createElement('div');
  box.className='pv';box.hidden=true;box.setAttribute('role','dialog');box.setAttribute('aria-modal','true');box.setAttribute('aria-label','Photograph');
  box.innerHTML='<button type="button" class="pv-x" aria-label="Close">×</button>'+
    '<button type="button" class="pv-p" aria-label="Previous photograph">‹</button>'+
    '<figure class="pv-f"><div class="pv-stage"><img alt=""><div class="pv-pins"></div></div>'+
    '<figcaption><div class="pv-meta"><span class="pv-c"></span><span class="pv-n"></span></div>'+
    (D?'<div class="pv-who"><p class="pv-wl"></p><ul class="pv-names"></ul></div>'+
      '<div class="pv-acts"><button type="button" class="pv-btn pv-me"></button>'+
      '<button type="button" class="pv-btn pv-rm" hidden>Take my name off</button>'+
      '<button type="button" class="pv-btn pv-all" aria-pressed="false">Show names</button></div>'+
      '<p class="pv-hint" role="status" aria-live="polite"></p>':'')+
    '</figcaption></figure>'+
    '<button type="button" class="pv-nx" aria-label="Next photograph">›</button>';
  document.body.appendChild(box);
  var img=box.querySelector('img'),cap=box.querySelector('.pv-c'),num=box.querySelector('.pv-n'),stage=box.querySelector('.pv-stage'),
      pins=box.querySelector('.pv-pins'),last=null;
  var wl=box.querySelector('.pv-wl'),names=box.querySelector('.pv-names'),meBtn=box.querySelector('.pv-me'),rmBtn=box.querySelector('.pv-rm'),
      allBtn=box.querySelector('.pv-all'),hint=box.querySelector('.pv-hint');

  /* ---------- names ---------- */
  var placing=false,ghost=null,gx=.5,gy=.5,busy=false;
  function tagsFor(k){return (D&&D.tags[k])||[];}
  function mine(k){var t=tagsFor(k);for(var j=0;j<t.length;j++)if(t[j].me)return t[j];return null;}
  function say(t){if(hint)hint.textContent=t||'';}
  function esc(s){return String(s).replace(/[&<>"']/g,function(c){return{'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c];});}
  function place(el,x,y){el.style.left=(x*100)+'%';el.style.top=(y*100)+'%';
    el.classList.toggle('pv-l',x<.18);el.classList.toggle('pv-r',x>.82);el.classList.toggle('pv-b',y<.14);}
  function light(pid,on){var p=pins.querySelector('[data-pid="'+pid+'"]');if(p)p.classList.toggle('on',on);
    var n=names&&names.querySelector('[data-pid="'+pid+'"]');if(n)n.classList.toggle('on',on);}
  function drawNames(){
    if(!D)return;
    var k=keys[i],t=tagsFor(k),me=mine(k);
    pins.innerHTML=t.map(function(r){return '<button type="button" class="pv-pin'+(r.me?' pv-mine':'')+'" data-pid="'+r.pid+'" aria-label="'+esc(r.name)+'">'+
      '<span class="pv-dot" aria-hidden="true"></span><span class="pv-lab" aria-hidden="true">'+esc(r.name)+'</span></button>';}).join('');
    [].forEach.call(pins.children,function(el,j){place(el,t[j].x,t[j].y);});
    wl.textContent=t.length?(t.length>1?'In this photo, left to right:':'In this photo:'):'No names on this photograph yet.';
    names.innerHTML=t.map(function(r){var label=esc(r.name)+(r.me?' <span class="pv-you">(you)</span>':'');
      return '<li>'+(r.url?'<a href="'+esc(r.url)+'" data-pid="'+r.pid+'" title="Opens '+esc(r.name)+'’s member page.">'+label+'</a>':'<span data-pid="'+r.pid+'" tabindex="0">'+label+'</span>')+'</li>';}).join('');
    names.hidden=!t.length;
    var can=D.me!==null;
    meBtn.hidden=!can;rmBtn.hidden=!can||!me;
    meBtn.textContent=me?'Move my name':'This is me';
    allBtn.hidden=!t.length;allBtn.setAttribute('aria-pressed',showAll?'true':'false');allBtn.textContent=showAll?'Hide names':'Show names';
    box.classList.toggle('pv-showall',showAll);
  }
  function badge(){ /* a small "2 names" chip on each thumbnail that has names */
    if(!D)return;
    links.forEach(function(a,k){var n=tagsFor(keys[k]).length,b=a.querySelector('.pv-badge');
      if(!n){if(b)b.remove();return;}
      if(!b){b=document.createElement('span');b.className='pv-badge';b.setAttribute('aria-hidden','true');a.appendChild(b);}
      b.textContent=n+(n>1?' names':' name');});
  }
  function startPlacing(){
    var me=mine(keys[i]);placing=true;gx=me?me.x:.5;gy=me?me.y:.5;
    box.classList.add('pv-placing');
    ghost=document.createElement('span');ghost.className='pv-ghost';ghost.setAttribute('aria-hidden','true');ghost.innerHTML='<span class="pv-dot"></span><span class="pv-lab">You</span>';
    pins.appendChild(ghost);place(ghost,gx,gy);
    meBtn.textContent='Cancel';rmBtn.hidden=true;
    say('Tap or click where you are in the photograph. With a keyboard, move the marker with the arrow keys and press Enter. Escape cancels.');
    stage.focus();
  }
  function stopPlacing(msg){placing=false;box.classList.remove('pv-placing');if(ghost){ghost.remove();ghost=null;}drawNames();say(msg||'');}
  function post(url,body,done){
    if(busy)return;busy=true;box.classList.add('pv-busy');
    var f=new URLSearchParams(body);
    fetch(url,{method:'POST',credentials:'same-origin',headers:{'X-CSRFToken':D.csrf,'X-Requested-With':'fetch','Content-Type':'application/x-www-form-urlencoded'},body:f.toString()})
      .then(function(r){return r.json().then(function(j){return{ok:r.ok,j:j};},function(){return{ok:false,j:{}};});})
      .then(function(res){busy=false;box.classList.remove('pv-busy');
        if(!res.ok){stopPlacing(res.j.error||'That did not save. Check your connection and try again.');return;}
        if(res.j.tags.length)D.tags[res.j.photo]=res.j.tags;else delete D.tags[res.j.photo];
        badge();done();})
      .catch(function(){busy=false;box.classList.remove('pv-busy');stopPlacing('That did not save. Check your connection and try again.');});
  }
  function saveAt(x,y){
    x=Math.min(1,Math.max(0,x));y=Math.min(1,Math.max(0,y));
    var had=!!mine(keys[i]);
    post(D.save,{photo:keys[i],x:x.toFixed(4),y:y.toFixed(4)},function(){
      stopPlacing(had?'Your name has moved.':'Your name is on this photograph. Signed-in members can see it.');
      var me=mine(keys[i]);if(me)light(me.pid,true);meBtn.focus();});
  }
  if(D){
    meBtn.onclick=function(){if(placing)stopPlacing('');else startPlacing();};
    rmBtn.onclick=function(){post(D.remove,{photo:keys[i]},function(){drawNames();say('Your name is off this photograph.');meBtn.focus();});};
    allBtn.onclick=function(){showAll=!showAll;try{localStorage.setItem(SHOW,showAll?'1':'0');}catch(e){}drawNames();};
    stage.setAttribute('tabindex','-1');
    stage.addEventListener('click',function(e){
      if(placing){var r=img.getBoundingClientRect();saveAt((e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height);return;}
      /* A tap or click keeps one name showing ("tap"), apart from the hover and focus highlight ("on"). */
      var p=e.target.closest('.pv-pin'),was=p&&p.classList.contains('tap');
      [].forEach.call(pins.children,function(el){el.classList.remove('tap');});
      if(p&&!was)p.classList.add('tap');
    });
    stage.addEventListener('mousemove',function(e){if(!placing||!ghost)return;var r=img.getBoundingClientRect();
      gx=Math.min(1,Math.max(0,(e.clientX-r.left)/r.width));gy=Math.min(1,Math.max(0,(e.clientY-r.top)/r.height));place(ghost,gx,gy);});
    ['mouseover','focusin'].forEach(function(ev){
      names.addEventListener(ev,function(e){var n=e.target.closest('[data-pid]');if(n)light(n.dataset.pid,true);});
      pins.addEventListener(ev,function(e){var n=e.target.closest('[data-pid]');if(n)light(n.dataset.pid,true);});});
    ['mouseout','focusout'].forEach(function(ev){
      names.addEventListener(ev,function(e){var n=e.target.closest('[data-pid]');if(n)light(n.dataset.pid,false);});
      pins.addEventListener(ev,function(e){var n=e.target.closest('[data-pid]');if(n)light(n.dataset.pid,false);});});
  }

  /* ---------- viewer ---------- */
  function show(k){
    if(placing)stopPlacing('');
    i=(k+links.length)%links.length;var a=links[i],t=a.querySelector('img');img.src=a.href;img.alt=t?t.alt:'';cap.textContent=t?t.alt:'';num.textContent=(i+1)+' of '+links.length;
    say('');drawNames();
    if(!box.hidden&&history.replaceState)history.replaceState(null,'','#'+keys[i]);
    [-1,1].forEach(function(d){var n=new Image();n.src=links[(i+d+links.length)%links.length].href;});}
  function open(k){last=document.activeElement;box.hidden=false;show(k);document.documentElement.style.overflow='hidden';box.querySelector('.pv-nx').focus();}
  function close(){if(placing)stopPlacing('');box.hidden=true;document.documentElement.style.overflow='';
    if(history.replaceState)history.replaceState(null,'',location.pathname+location.search);if(last)last.focus();}
  links.forEach(function(a,k){a.addEventListener('click',function(e){if(e.metaKey||e.ctrlKey||e.shiftKey)return;e.preventDefault();open(k);});});
  box.querySelector('.pv-x').onclick=close;box.querySelector('.pv-p').onclick=function(){show(i-1);};box.querySelector('.pv-nx').onclick=function(){show(i+1);};
  box.addEventListener('click',function(e){if(e.target===box)close();});
  document.addEventListener('keydown',function(e){if(box.hidden)return;
    if(placing){
      var step=e.shiftKey?.05:.015,moved=true;
      if(e.key==='ArrowLeft')gx-=step;else if(e.key==='ArrowRight')gx+=step;else if(e.key==='ArrowUp')gy-=step;else if(e.key==='ArrowDown')gy+=step;else moved=false;
      if(moved){e.preventDefault();gx=Math.min(1,Math.max(0,gx));gy=Math.min(1,Math.max(0,gy));place(ghost,gx,gy);return;}
      if(e.key==='Enter'){e.preventDefault();saveAt(gx,gy);return;}
      if(e.key==='Escape'){e.preventDefault();stopPlacing('');meBtn.focus();return;}
      return;}
    if(e.key==='Escape')close();
    else if(e.key==='ArrowLeft')show(i-1);else if(e.key==='ArrowRight')show(i+1);});
  var x0=null;box.addEventListener('touchstart',function(e){x0=placing?null:e.touches[0].clientX;},{passive:true});
  box.addEventListener('touchend',function(e){if(x0===null)return;var dx=e.changedTouches[0].clientX-x0;if(Math.abs(dx)>40)show(i+(dx<0?1:-1));x0=null;});

  badge();
  var h=location.hash.slice(1),at=keys.indexOf(h);
  if(at>-1)open(at);
})();
