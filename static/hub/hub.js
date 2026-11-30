/* CNAP Member Hub homepage (MW 2026-11-13). Behaviour only: every date, name, and number on the page comes from the server. */

(function(){
  function words(h){var t=h.textContent;h.textContent='';t.split(' ').forEach(function(w,i){var s=document.createElement('span');s.className='w';s.style.setProperty('--i',i);s.textContent=w;h.appendChild(s);if(i<t.split(' ').length-1)h.appendChild(document.createTextNode(' '));});}
  document.querySelectorAll('.greet h1').forEach(words);
  var g=document.querySelector('.greet'),fs=g.querySelector('.fibers'),mb=g.querySelector('.motion');
  var still=window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches;
  if(still&&fs.pauseAnimations)fs.pauseAnimations();
  mb.addEventListener('click',function(){var p=mb.getAttribute('aria-pressed')!=='true';mb.setAttribute('aria-pressed',p);g.classList.toggle('paused',p);if(p)fs.pauseAnimations();else fs.unpauseAnimations();mb.querySelector('span').textContent=p?'Play motion':'Pause motion';mb.querySelector('svg').innerHTML=p?'<path d="M4 2l8 5-8 5z"/>':'<rect x="3" y="2" width="3" height="10" rx="1"/><rect x="8" y="2" width="3" height="10" rx="1"/>';});
  try{var lol=document.querySelector('.lineup ol'),arr=document.querySelectorAll('.lineup .arrow'),lst=document.getElementById('lu-status');
  function lupd(){var max=lol.scrollWidth-lol.clientWidth;arr[0].setAttribute('aria-disabled',lol.scrollLeft<=2);arr[1].setAttribute('aria-disabled',lol.scrollLeft>=max-2);
    var items=lol.querySelectorAll('li'),r=lol.getBoundingClientRect(),vis=[];items.forEach(function(l,i){var b=l.getBoundingClientRect();if(b.left>=r.left-2&&b.right<=r.right+2)vis.push(i+1);});if(vis.length)lst.textContent='Showing speakers '+vis[0]+' to '+vis[vis.length-1]+' of '+items.length;}
  arr.forEach(function(b){b.addEventListener('click',function(){if(b.getAttribute('aria-disabled')==='true')return;var li=lol.querySelector('li');var step=li.getBoundingClientRect().width+parseFloat(getComputedStyle(lol).columnGap||0);lol.scrollBy({left:step*+b.dataset.dir,behavior:still?'auto':'smooth'});});});
  lol.addEventListener('scroll',function(){clearTimeout(lol._t);lol._t=setTimeout(lupd,80);},{passive:true});addEventListener('resize',lupd);lupd();
  }catch(e){}
  var lud=document.querySelector('.lu-d');if(lud)lud.addEventListener('toggle',function(){if(lud.open)lupd();});
  var cx=document.querySelectorAll('.core-x');cx.forEach(function(d){d.addEventListener('toggle',function(){cx.forEach(function(o){if(o!==d&&o.open!==d.open)o.open=d.open;});});});


  /* corner rules: draw in once their section is on screen */
  try{if('IntersectionObserver' in window){document.documentElement.classList.add('js-draw');/* Sections below Your week wait until its cards finish, so nothing further down moves first (MW 2026-11-24) */var brief=document.querySelector('.brief'),held=[],briefDone=!brief||!!(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches);var q=[],busy=false;function next(){if(busy||!q.length)return;var t=q.shift();t.classList.add('drawn');busy=t.matches('.sh,#news-h,.proposal,.tk,.ls-head,.lineup');if(busy)setTimeout(function(){busy=false;next();},1700);else next();}function draw(t){q.push(t);next();}function release(){if(briefDone&&!held.length)return;briefDone=true;held.forEach(draw);held=[];}if(!briefDone){var left=[].filter.call(brief.querySelectorAll('.bi:not([hidden])'),function(b){var c=getComputedStyle(b,'::before');return c.display!=='none'&&/trace|bislide/.test(c.animationName);}).length;brief.addEventListener('animationend',function(ev){if(/^(trace|bislide)$/.test(ev.animationName)&&--left<=0)release();});}var dio=new IntersectionObserver(function(es){es.forEach(function(e){if(!e.isIntersecting)return;var t=e.target;dio.unobserve(t);if(t===brief){t.classList.add('drawn');setTimeout(release,6000);}else if(!briefDone&&brief.getBoundingClientRect().bottom<0){release();draw(t);}else if(!briefDone&&(brief.compareDocumentPosition(t)&Node.DOCUMENT_POSITION_FOLLOWING))held.push(t);else draw(t);});},{rootMargin:'0px 0px -40% 0px'});document.querySelectorAll('.ns-band,.cx,.sh,#news-h,.proposal,.tk,.ls-head,.lineup,.brief').forEach(function(el){dio.observe(el);});}}catch(e){}

  try{var otp=document.querySelector('.otp'),links=[].slice.call(otp.querySelectorAll('ol a'));
    
    var tr=otp.querySelector('.otp-track'),olx=otp.querySelector('ol');
    function spy(){var cur=links[0],ci=0;links.forEach(function(a,i){var h=document.getElementById(a.dataset.t);if(h&&h.getBoundingClientRect().top<innerHeight*0.35){cur=a;ci=i;}});links.forEach(function(a,i){a.setAttribute('aria-current',a===cur);a.classList.toggle('seen',i<ci);});
      try{var o=otp.getBoundingClientRect(),f=links[0].getBoundingClientRect(),l=links[links.length-1].getBoundingClientRect(),c=cur.getBoundingClientRect();var top=f.top-o.top+16,end=l.top-o.top+16;tr.style.setProperty('--tt',top+'px');tr.style.setProperty('--th',(end-top)+'px');tr.style.setProperty('--tf',(c.top-o.top+16-top)+'px');}catch(e){}}
    var gr=document.querySelector('.greet');function place(){otp.style.top=Math.max(124,Math.round(gr.getBoundingClientRect().bottom+48))+'px';}
    addEventListener('scroll',function(){place();clearTimeout(otp._t);otp._t=setTimeout(spy,60);},{passive:true});addEventListener('resize',place);place();spy();
    var ob=document.querySelector('.otp-btn');if(ob){function setOpen(v){otp.classList.toggle('open',v);ob.setAttribute('aria-expanded',v);if(v){spy();}}
      ob.addEventListener('click',function(e){e.stopPropagation();setOpen(!otp.classList.contains('open'));});
      otp.addEventListener('click',function(e){if(e.target.closest('a'))setOpen(false);});
      document.addEventListener('click',function(e){if(otp.classList.contains('open')&&!otp.contains(e.target))setOpen(false);});
      document.addEventListener('keydown',function(e){if(e.key==='Escape'&&otp.classList.contains('open')){setOpen(false);ob.focus();}});}
    otp.addEventListener('mouseenter',function(){setTimeout(spy,260);});otp.addEventListener('mouseleave',function(){setTimeout(spy,260);});otp.addEventListener('focusin',function(){setTimeout(spy,260);});}catch(e){}

  try{if(!(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches)){var fd=document.querySelector('.fund');fd.classList.add('grow-wait');var gt;new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){clearTimeout(gt);gt=setTimeout(function(){fd.classList.add('grown');},900);}else clearTimeout(gt);});},{threshold:.35}).observe(fd);}}catch(e){}


  try{var ml=document.querySelector('.mp-list'),ma=document.querySelectorAll('.mp-arrow');function mupd(){var mx=ml.scrollWidth-ml.clientWidth;ma[0].setAttribute('aria-disabled',ml.scrollLeft<=2);ma[1].setAttribute('aria-disabled',ml.scrollLeft>=mx-2);}
    ma.forEach(function(b){b.addEventListener('click',function(){if(b.getAttribute('aria-disabled')==='true')return;ml.scrollBy({left:ml.clientWidth*0.8*+b.dataset.dir,behavior:still?'auto':'smooth'});});});
    ml.addEventListener('scroll',function(){clearTimeout(ml._t);ml._t=setTimeout(mupd,80);},{passive:true});addEventListener('resize',mupd);mupd();}catch(e){}

  try{var web=document.querySelector('.cm-web');if(!still){web.classList.add('wait');new IntersectionObserver(function(es,o){if(es[0].isIntersecting){setTimeout(function(){web.classList.add('go');},150);o.disconnect();}},{threshold:.4}).observe(web);}}catch(e){}
  (function(){
    var vis=[].slice.call(document.querySelectorAll('.brief .bi'));vis.forEach(function(e,i){e.classList.toggle('lastvis',i===vis.length-1);});
    var n=0;vis.forEach(function(e){e.style.setProperty('--n',n++);var k=e.querySelector('.kind');if(k)e.style.setProperty('--k',getComputedStyle(k).color);});
    var first=true;document.querySelectorAll('.brief .bi:not(.intro)').forEach(function(e){if(first){first=false;e.classList.add('firstvis');}else{e.classList.add('compact');}});
  })();
  /* the avatar menu */
  try{var am=document.querySelector('.acct'),ab=am.querySelector('.avatar');function amOpen(v){am.classList.toggle('open',v);ab.setAttribute('aria-expanded',v);}
    ab.addEventListener('click',function(e){e.stopPropagation();amOpen(!am.classList.contains('open'));});
    document.addEventListener('click',function(e){if(!am.contains(e.target))amOpen(false);});
    document.addEventListener('keydown',function(e){if(e.key==='Escape'&&am.classList.contains('open')){amOpen(false);ab.focus();}});}catch(e){}
})();
