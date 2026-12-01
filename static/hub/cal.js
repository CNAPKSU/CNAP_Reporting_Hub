(function(){
/* calendar: dates come from the Hub (reporting sessions, NeuroSync talks, funding deadlines, and research events).
   One script for Home and Events (MW 2026-11-30), so both pages show the same dates and work the same way. */
  if(document.getElementById('hub-cal'))try{
  var KIND={ns:'NeuroSync',ctr:'Center event',due:'Deadline',you:'Your meeting · only you see this',cam:'K-State'};
  var SHAPE={ns:'<circle cx="5" cy="5" r="4"/>',ctr:'<path d="M5 .5L9.5 5 5 9.5 .5 5z"/>',due:'<rect x="1" y="1" width="8" height="8" rx="1"/>',you:'<circle cx="5" cy="5" r="3.4" fill="none" stroke-width="2"/>',cam:'<path d="M5 .8L9.4 9H.6z"/>'};
  var CAL=JSON.parse(document.getElementById('hub-cal').textContent),EV=CAL.events,BRK=CAL.breaks||[];
  var MON=['January','February','March','April','May','June','July','August','September','October','November','December'],WD=['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
  var TODAY=CAL.today,sel=TODAY,ym=[+TODAY.slice(0,4),+TODAY.slice(5,7)-1],on={ns:1,ctr:1,due:1,you:1,cam:1};
  function iso(y,m,d){return y+'-'+String(m+1).padStart(2,'0')+'-'+String(d).padStart(2,'0');}
  function dt(s){var a=s.split('-');return new Date(+a[0],a[1]-1,+a[2]);}
  function evOn(d){return EV.filter(function(e){return on[e[2]]&&(e[0]===d||(e[4]&&e[0]<=d&&d<=e[4]));});}
  function brk(d){return BRK.some(function(b){return b[0]<=d&&d<=b[1];});}
  function esc(t){return String(t||'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;');}
  function mk(k){return '<svg viewBox="0 0 10 10" class="k-'+k+'" aria-hidden="true">'+SHAPE[k]+'</svg>';}
  var body=document.getElementById('cm-body'),cmh=document.getElementById('cm-h'),clb=document.getElementById('cl-body'),clh=document.getElementById('cl-h'),tb=document.querySelector('.cl-today');
  function month(focus){var y=ym[0],m=ym[1],first=new Date(y,m,1).getDay(),days=new Date(y,m+1,0).getDate(),h='',c=0;cmh.textContent=MON[m]+' '+y;
    for(var i=0;i<first;i++){if(c%7===0)h+='<tr>';h+='<td></td>';c++;}
    for(var d=1;d<=days;d++){if(c%7===0)h+='<tr>';var s=iso(y,m,d),es=evOn(s),cls='dbtn'+(s<TODAY?' past':'')+(s===TODAY?' today':'')+(brk(s)?' brk':''),ks=[];es.forEach(function(e){if(ks.indexOf(e[2])<0)ks.push(e[2]);});
      var lab='';
      h+='<td><button type="button" class="'+cls+'" data-d="'+s+'" tabindex="'+(s===sel?0:-1)+'" aria-pressed="'+(s===sel)+'"'+(s===TODAY?' aria-current="date"':'')+' aria-label="'+WD[new Date(y,m,d).getDay()]+', '+MON[m]+' '+d+(es.length?', '+es.length+(es.length>1?' items':' item'):', nothing scheduled')+'"><span class="dn">'+d+'</span>'+lab+'<span class="ces">'+es.filter(function(e){return !(e[4]&&/break/.test(e[3])&&e[0]!==s&&new Date(y,m,d).getDay()!==0);}).slice(0,3).map(function(e){var short=e[1]==='All day'||e[1]==='All week'?'':e[1].replace(' p.m.','').replace(' a.m.',' a.m.');return '<span class="ce k-'+e[2]+'"><span class="ci"><span class="lead">'+mk(e[2])+(short?'<span class="tm">'+short+'</span>':'')+'</span>'+(short?'':'')+'<span class="ct">'+e[3]+'</span></span></span>';}).join('')+(es.length>3?'<span class="ce-more">'+(es.length-3)+' more</span>':'')+'</span><span class="mks">'+ks.map(mk).join('')+'</span></button></td>';c++;if(c%7===0)h+='</tr>';}
    while(c%7){h+='<td></td>';c++;if(c%7===0)h+='</tr>';}
    body.innerHTML=h;
    if(focus){var f=body.querySelector('[tabindex="0"]')||body.querySelector('.dbtn');if(f){f.tabIndex=0;f.focus();}}}
  function list(){var D=dt(sel),es=evOn(sel);
    clh.textContent=(sel===TODAY?'Today, ':'')+WD[D.getDay()]+', '+MON[D.getMonth()]+' '+D.getDate();tb.hidden=sel===TODAY;
    clb.innerHTML=es.length?es.map(function(e){return '<a class="cd-ev" href="'+(e[5]||'#cal-h')+'" data-ev="'+EV.indexOf(e)+'"><span class="t">'+e[1]+'</span><span class="kind k-'+e[2]+'">'+mk(e[2])+' '+KIND[e[2]]+'</span><b>'+e[3]+'</b></a>';}).join(''):'<p class="cd-empty">Nothing is scheduled. Choose another day, or turn on more types above.</p>';}
  /* Click an event to see all of it (MW 2026-11-29): a card with the full name, day, time, place, and details,
     and a link to its page. Escape, the close button, or a click elsewhere closes it. */
  var pop=document.createElement('div');pop.className='ev-pop';pop.setAttribute('role','dialog');pop.setAttribute('aria-modal','false');pop.setAttribute('aria-labelledby','ev-pop-h');pop.hidden=true;document.body.appendChild(pop);var popFrom=null;
  var MORE={ns:'See the talk on the NeuroSync page',due:'Open it',ctr:'More information',cam:'More information',you:'Open'};
  function longDate(s){var D=dt(s);return WD[D.getDay()]+', '+MON[D.getMonth()]+' '+D.getDate();}
  function showEv(i,from){var e=EV[i];if(!e)return;popFrom=from;pop.classList.remove('ev-pop-day');
    var when=longDate(e[0])+(e[4]?' through '+longDate(e[4]):''),tm=e[6]||(e[1]==='All day'||e[1]==='All week'?'All day':e[1]);
    var more=e[5]&&e[5]!=='#cal-h'?'<a class="ev-pop-go" href="'+esc(e[5])+'"'+(/^https?:/.test(e[5])?' target="_blank" rel="noopener"':'')+'>'+(e[2]==='due'&&/funding/.test(e[5])?'Open the Funding page':e[2]==='due'?'Open My tasks':MORE[e[2]]||'More information')+'</a>':'';
    pop.innerHTML='<button type="button" class="ev-pop-x" aria-label="Close">×</button><p class="ev-pop-k k-'+e[2]+'">'+mk(e[2])+' '+KIND[e[2]]+'</p><h3 id="ev-pop-h">'+esc(e[3])+'</h3>'
      +'<dl><div><dt>When</dt><dd>'+when+(tm?'<br>'+esc(tm):'')+'</dd></div>'+(e[7]?'<div><dt>Where</dt><dd>'+esc(e[7])+'</dd></div>':'')+'</dl>'
      +(e[8]?'<p class="ev-pop-d">'+esc(e[8])+'</p>':'')+more;
    pop.hidden=false;var r=from.getBoundingClientRect(),w=pop.offsetWidth,h=pop.offsetHeight,vw=document.documentElement.clientWidth,vh=innerHeight;
    var left=Math.min(Math.max(12,r.left),vw-w-12),top=r.bottom+8;if(top+h>vh-12)top=Math.max(12,r.top-h-8);
    pop.style.left=left+'px';pop.style.top=top+'px';pop.querySelector('.ev-pop-x').focus();}
  /* Month view (MW 2026-11-30): hover or click a day with events and a bigger bubble opens right beside it, with
     each event's full name, time and place. The full list below the calendar stays as it is. */
  var dayT=null,dayFrom=null;
  function showDay(d,from,hover){var es=evOn(d);if(!es.length)return;popFrom=from;dayFrom=from;
    var items=es.map(function(e){var i=EV.indexOf(e),tm=e[6]||(e[1]==='All day'||e[1]==='All week'?'All day':e[1]);
      return '<li><button type="button" class="ev-day-i" data-ev="'+i+'"><span class="ev-pop-k k-'+e[2]+'">'+mk(e[2])+' '+KIND[e[2]]+(tm?' · '+esc(tm):'')+'</span><b>'+esc(e[3])+'</b>'+(e[7]?'<span class="ev-day-w">'+esc(e[7])+'</span>':'')+'</button></li>';}).join('');
    pop.innerHTML='<button type="button" class="ev-pop-x" aria-label="Close">×</button><p class="ev-day-h" id="ev-pop-h">'+longDate(d)+'</p><ul class="ev-day">'+items+'</ul><p class="ev-day-n">Click an event for its details and link.</p>';
    pop.classList.add('ev-pop-day');pop.hidden=false;
    var r=from.getBoundingClientRect(),w=pop.offsetWidth,h=pop.offsetHeight,vw=document.documentElement.clientWidth,vh=innerHeight;
    var left=r.right+8;if(left+w>vw-12)left=r.left-w-8;if(left<12)left=Math.min(Math.max(12,r.left),vw-w-12);
    var top=Math.min(Math.max(12,r.top),vh-h-12);
    pop.style.left=left+'px';pop.style.top=top+'px';if(!hover)pop.querySelector('.ev-pop-x').focus();}
  body.addEventListener('mouseover',function(e){var b=e.target.closest&&e.target.closest('.dbtn');if(!b||!matchMedia('(hover:hover)').matches)return;
    clearTimeout(dayT);if(b===dayFrom&&!pop.hidden)return;dayT=setTimeout(function(){showDay(b.dataset.d,b,true);},220);});
  body.addEventListener('mouseout',function(e){var b=e.target.closest&&e.target.closest('.dbtn');if(!b||b.contains(e.relatedTarget))return;clearTimeout(dayT);
    dayT=setTimeout(function(){if(!pop.matches(':hover')&&pop.classList.contains('ev-pop-day')&&!pop.contains(document.activeElement))hideEv(false);},250);});
  pop.addEventListener('mouseleave',function(){if(!pop.classList.contains('ev-pop-day')||pop.contains(document.activeElement))return;dayT=setTimeout(function(){hideEv(false);},250);});
  pop.addEventListener('mouseenter',function(){clearTimeout(dayT);});
  function hideEv(back){if(pop.hidden)return;pop.hidden=true;dayFrom=null;if(back&&popFrom&&document.contains(popFrom))popFrom.focus();}
  document.addEventListener('click',function(ev){var a=ev.target.closest&&ev.target.closest('[data-ev]');
    if(a&&!ev.metaKey&&!ev.ctrlKey&&!ev.shiftKey){ev.preventDefault();showEv(+a.dataset.ev,a);return;}
    if(ev.target.closest('.ev-pop-x')){hideEv(true);return;}
    if(!pop.hidden&&!pop.contains(ev.target)&&!(ev.target.closest&&ev.target.closest('.dbtn')))hideEv(false);});
  document.addEventListener('keydown',function(ev){if(ev.key==='Escape')hideEv(true);});
  addEventListener('scroll',function(){hideEv(false);},{passive:true});
  function pick(d,focus){sel=d;var D=dt(d);ym=[D.getFullYear(),D.getMonth()];render(focus);}
  body.addEventListener('click',function(e){var b=e.target.closest('.dbtn');if(!b)return;var d=b.dataset.d;pick(d,true);clearTimeout(dayT);
    var nb=body.querySelector('.dbtn[data-d="'+d+'"]');if(nb&&evOn(d).length)showDay(d,nb,false);else hideEv(false);});
  body.addEventListener('keydown',function(e){var b=e.target.closest('.dbtn');if(!b)return;var mv={ArrowLeft:-1,ArrowRight:1,ArrowUp:-7,ArrowDown:7}[e.key];if(!mv)return;e.preventDefault();var D=dt(b.dataset.d);D.setDate(D.getDate()+mv);if(D<MIN||D>MAX)return;var d=iso(D.getFullYear(),D.getMonth(),D.getDate());
    if(D.getMonth()!==ym[1]){ym=[D.getFullYear(),D.getMonth()];month(false);updNav();}body.querySelectorAll('.dbtn').forEach(function(x){x.tabIndex=x.dataset.d===d?0:-1;});var t=body.querySelector('[data-d="'+d+'"]');if(t)t.focus();});

  var view=document.getElementById('cv').getAttribute('data-view')||'week',tbl=document.querySelector('.cm-grid'),cv=document.getElementById('cv'),cday=document.querySelector('.cm-day'),MIN=dt(CAL.min),MAX=dt(CAL.max);
  function chip(e){var t=e[1]==='All day'||e[1]==='All week'?'':e[1];return '<a class="ce ce-a k-'+e[2]+'" href="'+(e[5]||'#cal-h')+'" data-ev="'+EV.indexOf(e)+'" title="'+esc(e[3])+'"><span class="ci"><span class="lead">'+mk(e[2])+(t?'<span class="tm">'+t+'</span>':'')+'</span><span class="ct">'+e[3]+'</span></span></a>';}
  function week(){var D=dt(sel);D.setDate(D.getDate()-D.getDay());var a=new Date(D),h='<div class="wk">';
    for(var i=0;i<7;i++){var s=iso(D.getFullYear(),D.getMonth(),D.getDate()),es=evOn(s);
      h+='<div class="wk-d'+(brk(s)?' brk':'')+(s===TODAY?' today':'')+(s===sel?' sel':'')+'"><button type="button" class="wk-h" data-d="'+s+'" aria-pressed="'+(s===sel)+'"'+(s===TODAY?' aria-current="date"':'')+'><span class="wk-wd">'+WD[D.getDay()]+'</span><span class="dn num">'+D.getDate()+'</span></button><div class="wk-evs">'+(es.length?es.map(chip).join(''):'<span class="wk-none">Nothing scheduled</span>')+'</div></div>';D.setDate(D.getDate()+1);}
    var b=new Date(D);b.setDate(b.getDate()-1);cmh.textContent=MON[a.getMonth()]+' '+a.getDate()+' to '+(a.getMonth()!==b.getMonth()?MON[b.getMonth()]+' ':'')+b.getDate()+', '+b.getFullYear();cv.innerHTML=h+'</div>';}
  function agenda(){var out=[];EV.forEach(function(e,i){if(!on[e[2]])return;var end=e[4]||e[0];if(end<sel)return;out.push([e[0]<sel?sel:e[0],e,i]);});
    var AD=function(o){return /^all day$/i.test(o[1][1])?0:1;};out.sort(function(a,b){return a[0]<b[0]?-1:a[0]>b[0]?1:(AD(a)-AD(b))||a[2]-b[2];});var S=dt(sel);cmh.textContent='Coming up from '+MON[S.getMonth()]+' '+S.getDate();
    if(!out.length){cv.innerHTML='<p class="cl-empty">Nothing else is on the calendar with these filters.</p>';return;}
    var h='',cur='',curM='';out.forEach(function(o){var d=o[0],e=o[1],D=dt(d);if(d!==cur){if(cur)h+='</div></div>';cur=d;
      /* one column, with a month heading where the month changes (MW 2026-11-30) */
      if(d.slice(0,7)!==curM){curM=d.slice(0,7);h+='<h4 class="cl-m">'+MON[D.getMonth()]+' '+D.getFullYear()+'</h4>';}
      h+='<div class="cl-day"><div class="cl-date"><span class="d-wd">'+WD[D.getDay()].slice(0,3)+'</span><span class="d-num num">'+D.getDate()+'</span></div><div class="cl-evs">';}
      /* Calmer list (MW 2026-12-01: "a lot of cog load"): each event a row with its time on the left, then its colored
         marker and title. The marker's color and shape say the kind, as in the filters above. A "Deadline:" prefix repeats the kind, so it is left out. */
      var ttl=e[2]==='due'?e[3].replace(/^Deadline:\s*/i,''):e[3],tm=/^all day$/i.test(e[1])?'':e[1];
      h+='<a class="cl-ev" href="'+(e[5]||'#cal-h')+'" data-ev="'+EV.indexOf(e)+'"><span class="cl-tm">'+(tm||'All day')+'</span><span class="cl-main"><span class="kind k-'+e[2]+'" title="'+KIND[e[2]]+'">'+mk(e[2])+'<span class="sr">'+KIND[e[2]]+': </span></span><b>'+ttl+(e[4]?' <span class="meta">through '+MON[dt(e[4]).getMonth()]+' '+dt(e[4]).getDate()+'</span>':'')+'</b></span></a>';});
    cv.innerHTML='<div class="ag">'+h+'</div></div></div>';}
  function year(){var Y0=MIN.getFullYear(),M0=MIN.getMonth();cmh.textContent='Academic year '+Y0+' to '+(Y0+1);var h='<div class="yr">';
    for(var k=0;k<12;k++){var y=Y0+Math.floor((M0+k)/12),m=(M0+k)%12,first=new Date(y,m,1).getDay(),days=new Date(y,m+1,0).getDate();
      h+='<div class="ym"><h4>'+MON[m]+' '+y+'</h4><div class="ym-g">';['S','M','T','W','T','F','S'].forEach(function(x){h+='<span class="ym-w" aria-hidden="true">'+x+'</span>';});
      for(var i=0;i<first;i++)h+='<span></span>';
      for(var d=1;d<=days;d++){var s=iso(y,m,d),es=evOn(s);h+='<button type="button" class="ym-d'+(es.length?' has':'')+(brk(s)?' brk':'')+(s===TODAY?' today':'')+'" data-d="'+s+'" tabindex="'+(es.length||s===TODAY?0:-1)+'" aria-label="'+WD[new Date(y,m,d).getDay()]+', '+MON[m]+' '+d+(es.length?', '+es.length+(es.length>1?' items':' item'):'')+'">'+d+(es.length?'<span class="ym-mk" aria-hidden="true">'+es.map(function(e){return e[2];}).filter(function(k,i,a){return a.indexOf(k)===i;}).slice(0,3).map(mk).join('')+'</span>':'')+'</button>';}
      h+='</div></div>';}
    cv.innerHTML=h+'</div>';}
  function updNav(){var a=document.querySelectorAll('.cm-nav .arrow'),nav=document.querySelector('.cm-nav');nav.hidden=(view==='list'||view==='year');var lo,hi;
    if(view==='month'){lo=ym[0]*12+ym[1]<=MIN.getFullYear()*12+MIN.getMonth();hi=ym[0]*12+ym[1]>=MAX.getFullYear()*12+MAX.getMonth();}else{var D=dt(sel);lo=D-MIN<7*864e5;hi=MAX-D<7*864e5;}
    a[0].setAttribute('aria-disabled',lo);a[1].setAttribute('aria-disabled',hi);a[0].setAttribute('aria-label',view==='week'?'Previous week':'Previous month');a[1].setAttribute('aria-label',view==='week'?'Next week':'Next month');}
  function render(focus){tbl.hidden=view!=='month';cv.hidden=view==='month';cday.hidden=view!=='month';cv.className='cv cv-'+view;
    if(view==='month'){month(focus);list();}else if(view==='week')week();else if(view==='list')agenda();else year();
    updNav();document.querySelectorAll('.cm-views button').forEach(function(b){b.setAttribute('aria-pressed',b.dataset.v===view);});}
  document.querySelectorAll('.cm-views button').forEach(function(b){b.addEventListener('click',function(){view=b.dataset.v;render(false);});});
  document.querySelectorAll('.cm-nav .arrow').forEach(function(b){b.addEventListener('click',function(){if(b.getAttribute('aria-disabled')==='true')return;var dir=+b.dataset.m;
    if(view==='month'){var D=new Date(ym[0],ym[1]+dir,1);ym=[D.getFullYear(),D.getMonth()];render(false);var x=body.querySelector('[data-d="'+sel+'"]')||body.querySelector('.dbtn');body.querySelectorAll('.dbtn').forEach(function(y){y.tabIndex=-1;});if(x)x.tabIndex=0;}
    else{var W=dt(sel);W.setDate(W.getDate()+7*dir);sel=iso(W.getFullYear(),W.getMonth(),W.getDate());ym=[W.getFullYear(),W.getMonth()];render(false);}});});
  cv.addEventListener('click',function(e){var b=e.target.closest('[data-d]');if(!b)return;sel=b.dataset.d;var D=dt(sel);ym=[D.getFullYear(),D.getMonth()];if(view==='year')view='month';render(view==='month');});
  tb.addEventListener('click',function(){pick(TODAY,false);});
  document.querySelectorAll('.cf').forEach(function(b){b.addEventListener('click',function(){var v=b.getAttribute('aria-pressed')!=='true';b.setAttribute('aria-pressed',v);on[b.dataset.k]=v?1:0;render(false);});});
  render(false);
  }catch(e){}
})();
