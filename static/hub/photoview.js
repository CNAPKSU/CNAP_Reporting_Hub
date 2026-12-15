/* Photo viewer for the Site Visit gallery (MW 2026-12-01: "it should be possible to scroll left or right once the
   photo opens"). A click on a photograph opens it large on the page. Arrows, the arrow keys, and a swipe move to the
   previous or next photograph. Escape, the close button, or a click outside the photograph closes it. */
(function(){
  var links=[].slice.call(document.querySelectorAll('.pg-grid .pg-real a'));
  if(!links.length)return;
  var i=0,box=document.createElement('div');
  box.className='pv';box.hidden=true;box.setAttribute('role','dialog');box.setAttribute('aria-modal','true');box.setAttribute('aria-label','Photograph');
  box.innerHTML='<button type="button" class="pv-x" aria-label="Close">×</button><button type="button" class="pv-p" aria-label="Previous photograph">‹</button><figure class="pv-f"><img alt=""><figcaption><span class="pv-c"></span><span class="pv-n"></span></figcaption></figure><button type="button" class="pv-nx" aria-label="Next photograph">›</button>';
  document.body.appendChild(box);
  var img=box.querySelector('img'),cap=box.querySelector('.pv-c'),num=box.querySelector('.pv-n'),last=null;
  var PT=window.PhotoTags;if(PT)PT.attach(box.querySelector('.pv-f'));  /* tags on the photographs (MW 2026-12-15) */
  function show(k){i=(k+links.length)%links.length;var a=links[i],t=a.querySelector('img');img.src=a.href;img.alt=t?t.alt:'';cap.textContent=t?t.alt:'';num.textContent=(i+1)+' of '+links.length;
    if(PT)PT.show(a);
    [-1,1].forEach(function(d){var n=new Image();n.src=links[(i+d+links.length)%links.length].href;});}
  function open(k){last=document.activeElement;show(k);box.hidden=false;document.documentElement.style.overflow='hidden';box.querySelector('.pv-nx').focus();}
  function close(){box.hidden=true;document.documentElement.style.overflow='';if(last)last.focus();}
  links.forEach(function(a,k){a.addEventListener('click',function(e){if(e.metaKey||e.ctrlKey||e.shiftKey)return;e.preventDefault();open(k);});});
  box.querySelector('.pv-x').onclick=close;box.querySelector('.pv-p').onclick=function(){show(i-1);};box.querySelector('.pv-nx').onclick=function(){show(i+1);};
  box.addEventListener('click',function(e){if(e.target===box)close();});
  document.addEventListener('keydown',function(e){if(box.hidden)return;if(e.target&&e.target.tagName==='INPUT')return;if(e.key==='Escape'){if(!(PT&&PT.escape()))close();}else if(e.key==='ArrowLeft')show(i-1);else if(e.key==='ArrowRight')show(i+1);});
  var x0=null;box.addEventListener('touchstart',function(e){x0=e.touches[0].clientX;},{passive:true});
  box.addEventListener('touchend',function(e){if(x0===null)return;var dx=e.changedTouches[0].clientX-x0;if(Math.abs(dx)>40)show(i+(dx<0?1:-1));x0=null;});
  /* A link such as #photo-sv-03 (from "Photos you're in" on Profile) opens that photograph */
  var h=/^#photo-(sv-\d{2})$/.exec(location.hash);
  if(h){links.forEach(function(a,k){if(PT&&PT.keyFor(a)==='sv2026/'+h[1])open(k);});}
})();
