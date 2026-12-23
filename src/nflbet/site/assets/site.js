(function(){
"use strict";
var $=function(s,r){return(r||document).querySelector(s)},$$=function(s,r){return[].slice.call((r||document).querySelectorAll(s))};
var root=document.documentElement,NS="http://www.w3.org/2000/svg";
var panes=$$(".pane"),order=panes.map(function(p){return p.id}),alias=JSON.parse($("#alias").textContent);
var drawer=$("#drawer"),navs=$("#navs"),find=$("#find"),tip=$("#tip"),current="",lastOpen=null;
function el(n,a,t){var e=document.createElement(n);for(var k in a||{})e.setAttribute(k,a[k]);if(t!=null)e.textContent=t;return e}
function sv(n,a,p,t){var e=document.createElementNS(NS,n);for(var k in a)e.setAttribute(k,a[k]);if(t!=null)e.textContent=t;if(p)p.appendChild(e);return e}
function setUrl(u){try{history.replaceState(null,"",u)}catch(e){}}   /* some embedded previews forbid it; the page works without */
function keep(k,v){try{v?localStorage.setItem(k,v):localStorage.removeItem(k)}catch(e){}}
function sgn(v,d,s){var r=Math.abs(v).toFixed(d);return(+r===0?"":v>0?"+":"−")+r+(s||"")}

/* pages and links */
/* marks grow out of the line when they come into view, so motion always happens where the reader is looking */
function play(e,i){e.style.setProperty("--i",Math.min(i,16));e.classList.add("enter");clearTimeout(e._t);e._t=setTimeout(function(){e.classList.remove("enter")},1700)}
var io="IntersectionObserver" in window?new IntersectionObserver(function(es){es.filter(function(e){return e.isIntersecting}).forEach(function(e,i){io.unobserve(e.target);play(e.target,i)})}):null;
function enter(p){if(!io||still())return;if(p.closest("dialog")){p.classList.remove("enter");void p.offsetWidth;play(p,0);return}
  io.disconnect();$$(".enter",p).forEach(function(e){e.classList.remove("enter")});$$(".ev > .g,.rows > li,.fcl > li,.ch,.wall > li",p).forEach(function(e){io.observe(e)})}
function still(){return root.dataset.calm==="1"||matchMedia("(prefers-reduced-motion:reduce)").matches}
/* going to another page: the marker slides down the menu, and the dark panel and the title change in place */
function lead(id){var p=document.getElementById(id);return p&&$$(".ev",p).filter(function(e){return e.offsetParent})[0]}
function turn(from,to,f){if(!from||from===to||!document.startViewTransition||still()||document.hidden||document.querySelector("dialog[open]"))return f();
  var a=lead(from),b,y=a&&a.getBoundingClientRect();if(a&&y.bottom>0&&y.top<innerHeight)a.style.viewTransitionName="panel";root.dataset.dir=order.indexOf(to)<order.indexOf(from)?"up":"down";
  var t=document.startViewTransition(function(){if(a)a.style.viewTransitionName="";f();b=lead(to);if(b)b.style.viewTransitionName="panel"});
  t.ready.catch(function(){});t.finished.then(function(){if(b)b.style.viewTransitionName=""},function(){if(b)b.style.viewTransitionName=""})}
function gone(id){var p=document.getElementById(id),o=$(".gone",p);if(o)o.remove();var n=el("p",{"class":"alert gone",role:"status"},"That pick is no longer on the page. It may have been replaced by a newer run.");p.insertBefore(n,p.children[1]||null);setUrl("#"+id)}
function show(id,quiet){
  if(id===current)return;current=id;
  panes.forEach(function(p){p.hidden=p.id!==id});
  $$("[data-to]").forEach(function(a){a.dataset.to===id?a.setAttribute("aria-current","page"):a.removeAttribute("aria-current")});
  var a=$('.rail [data-to="'+id+'"]'),h=$(".here");h.firstElementChild.textContent=a.firstElementChild.textContent;h.lastElementChild.textContent=a.lastElementChild.innerHTML.replace(/<[^>]+>/g," ")||"All pages";
  document.title=a.firstElementChild.textContent+" · NFL betting research";
  var p=document.getElementById(id);charts(p);if(!quiet)enter(p)}
function openPick(id,from){
  var t=document.getElementById("d-"+id);if(!t)return false;
  var b=$(".dbody",drawer);b.textContent="";b.appendChild(t.content.cloneNode(true));lastOpen=from||null;
  if(!drawer.open)drawer.showModal();drawer.scrollTop=0;enter(b);var h=$("h2",b);if(h)h.focus({preventScroll:true});return true}
function pick(id,from){setUrl("#"+from.closest(".pane").id+"/pick-"+id);openPick(id,from)}
function route(){
  var h="";try{h=decodeURIComponent(location.hash.slice(1))}catch(e){}
  if(h==="main"&&current){$("#main").focus();return}
  var m=h.match(/^([a-z]+)\/pick-(.+)$/),id=m?m[1]:h;
  if(alias[id])id=alias[id];
  if(!m&&drawer.open)drawer.close();
  if(!id||id==="main")id="board";
  var e0=order.indexOf(id)<0&&document.getElementById(id),p0=e0&&e0.closest(".pane");turn(current,p0?p0.id:order.indexOf(id)<0?"board":id,function(){land(id,m)})}
function land(id,m){
  if(order.indexOf(id)<0){var e=document.getElementById(id),p=e&&e.closest(".pane");if(p){show(p.id);e.scrollIntoView();return}show("board");setUrl("#board");return}
  var was=current;show(id);
  if(m){if(!openPick(m[2],lastOpen))gone(id)}else if(was!==id)window.scrollTo(0,0)}
window.addEventListener("hashchange",function(){if(navs.open)navs.close();if(find.open)find.close();route()});
document.addEventListener("click",function(e){
  var b=e.target.closest("button,a");if(!b)return;
  if(b.dataset.open)pick(b.dataset.open,b);
  else if(b.dataset.to&&navs.open&&b.dataset.to===current)navs.close();
  else if("clear" in b.dataset)clear(b.closest(".pane"))
  else if("close" in b.dataset)b.closest("dialog").close();
  else if("search" in b.dataset)openFind();
  else if("rail" in b.dataset){var d=$(".dbody",navs);d.textContent="";var n=el("div",{"class":"navl"});$$("#rail > h2,#rail > ul,#rail > .stand").forEach(function(x){n.appendChild(x.cloneNode(true))});d.appendChild(n);navs.showModal()}
  else if(b.dataset.step){var i=(order.indexOf(current)+ +b.dataset.step+order.length)%order.length;location.hash=order[i]}
  else if("pop" in b.dataset){var m=$("#menu");m.hidden=!m.hidden;b.setAttribute("aria-expanded",String(!m.hidden))}
  else if("themeSet" in b.dataset){keep("theme",b.dataset.themeSet);root.dataset.theme=b.dataset.themeSet==="auto"?(matchMedia("(prefers-color-scheme:light)").matches?"light":"dark"):b.dataset.themeSet;prefs()}
  else if("calm" in b.dataset){keep("calm",b.dataset.calm==="1"?"1":"");b.dataset.calm==="1"?root.dataset.calm="1":delete root.dataset.calm;prefs()}
  else if("share" in b.dataset){var done=function(t){b.textContent=t;setTimeout(function(){b.textContent="Copy link"},1600)};
    navigator.clipboard?navigator.clipboard.writeText(location.href).then(function(){done("Copied")},function(){done("Could not copy")}):done("Could not copy")}
  else if(b.dataset.f)press(b)});
document.addEventListener("click",function(e){var m=$("#menu");if(!m.hidden&&!e.target.closest(".pop")){m.hidden=true;$("[data-pop]").setAttribute("aria-expanded","false")}});
[drawer,navs,find].forEach(function(d){d.addEventListener("click",function(e){if(e.target===d)d.close()})});
drawer.addEventListener("close",function(){if(/\/pick-/.test(location.hash))setUrl("#"+current);if(lastOpen&&lastOpen.isConnected)lastOpen.focus({preventScroll:true});hide();lastOpen=null});
function saved(k){try{return localStorage.getItem(k)}catch(e){return null}}
function prefs(){$$("[data-theme-set]").forEach(function(b){b.setAttribute("aria-pressed",String((saved("theme")||"dark")===b.dataset.themeSet))});
  $$(".menu [data-calm]").forEach(function(b){b.setAttribute("aria-pressed",String((root.dataset.calm||"0")===b.dataset.calm))})}

/* search */
var F=JSON.parse($("#find-data").textContent),q=$("input",find),hits=$("#hits"),sel=0;
function openFind(){q.value="";fill();find.showModal();q.focus()}
function fill(){var w=q.value.toLowerCase().replace(/['’.-]/g,"").split(/\s+/).filter(Boolean),r=F.filter(function(x){var s=" "+(x.t+" "+x.s).toLowerCase().replace(/['’.-]/g,""),c=" "+(x.k||"").toLowerCase()+" ";return w.every(function(k){return c.indexOf(" "+k+" ")>-1||(k.length>2||/\d/.test(k)?s.indexOf(k):s.indexOf(" "+k))>-1})}).sort(function(a,b){var f=function(x){return w.some(function(k){return(" "+(x.k||"").toLowerCase()+" ").indexOf(" "+k+" ")>-1})?0:1};var k=function(x){var m=x.s.match(/week (\d+)/);return m?+m[1]:99};return f(a)-f(b)||(w.length?k(b)-k(a):0)});
  if(!w.length)r=F.filter(function(x){return x.s==="Page"});hits.textContent="";sel=0;
  r.slice(0,40).forEach(function(x,i){var l=el("li",{role:"option",id:"h"+i,"aria-selected":String(!i)});l.appendChild(el("b",{},x.t));l.appendChild(el("small",{},x.s));l.addEventListener("click",function(){go(x)});l._x=x;hits.appendChild(l)});
  if(!r.length)hits.appendChild(el("li",{"class":"none"},"Nothing matches. Try a last name or a team code such as GB."));q.setAttribute("aria-activedescendant",r.length?"h0":"")}
function go(x){find.close();if(location.hash===x.h)route();else location.hash=x.h}
q.addEventListener("input",fill);
q.addEventListener("keydown",function(e){var o=$$("[role=option]",hits);if(e.key==="ArrowDown"||e.key==="ArrowUp"){e.preventDefault();if(!o.length)return;o[sel].setAttribute("aria-selected","false");sel=(sel+(e.key==="ArrowDown"?1:-1)+o.length)%o.length;o[sel].setAttribute("aria-selected","true");o[sel].scrollIntoView({block:"nearest"});q.setAttribute("aria-activedescendant",o[sel].id)}
  else if(e.key==="Enter"&&o[sel])go(o[sel]._x)});
document.addEventListener("keydown",function(e){if((e.key==="/"||(e.key==="k"&&(e.metaKey||e.ctrlKey)))&&!/INPUT|SELECT|TEXTAREA/.test(e.target.tagName)&&!find.open){e.preventDefault();openFind()}
  if(e.key==="Escape")hide();
  if(e.key==="Escape"&&!$("#menu").hidden){$("#menu").hidden=true;$("[data-pop]").focus()}});

/* filters and sorting */
function press(b){$$("button",b.parentNode).forEach(function(x){x.setAttribute("aria-pressed",String(x===b))});var c=b.closest("[data-list]");
  if(c)list(c);else if(b.dataset.f==="basis")$$("[data-b]",b.closest(".pane")).forEach(function(x){x.hidden=x.dataset.b!==b.dataset.v});else weekf(b.closest(".pane"))}
function list(c){
  var L=document.getElementById(c.dataset.list),v={};$$("[aria-pressed=true]",c).forEach(function(b){v[b.dataset.f]=b.dataset.v});$$("[data-sel]",c).forEach(function(s){v[s.dataset.sel]=s.value});
  var so=($("[data-sort]",c)||{}).value||"game",n=0,all=L._all||(L._all=$$(".row",L).map(function(r){return{r:r,li:r.parentNode,ul:r.closest("ul"),g:r.closest(".gm")}}));
  all.forEach(function(x){var d=x.r.dataset,ok=true;
    if(v.src)ok=(" "+d.src+" ").indexOf(" "+v.src+" ")>-1;
    if(v.game&&v.game!=="all")ok=ok&&x.g.dataset.g===v.game;
    if(v.chk&&v.chk!=="all")ok=ok&&d[v.chk]==="1";
    if(v.book&&v.book!=="all")ok=ok&&d.book===v.book;
    if(v.nv)ok=ok&&+d.nv>=+v.nv;
    if(v.up==="1")ok=ok&&d.up==="1";
    if(v.min&&+v.min>-99)ok=ok&&(+(v.at==="dk"?d.dk:d.edge))>=+v.min;
    x.li.hidden=!ok;if(ok)n++});
  var flat=L._flat||(L._flat=L.insertBefore(el("ul",{"class":"rows flat"}),L.lastElementChild));
  if(so==="game"){all.forEach(function(x){x.ul.appendChild(x.li)});flat.hidden=true}
  else{flat.hidden=false;all.slice().sort(function(a,b){return +b.r.dataset[so]-+a.r.dataset[so]}).forEach(function(x){if(!x.tag){x.tag=el("small",{"class":"mt"}," "+x.g.dataset.n);$(".bt",x.r).appendChild(x.tag)}flat.appendChild(x.li)})}
  L.classList.toggle("isflat",so!=="game");
  $$(".gm",L).forEach(function(g){g.hidden=so!=="game"||!$(".rows > li:not([hidden])",g)});
  cut(L,$$(".row",L).map(function(r){return r.parentNode}).filter(function(x){return!x.hidden}));$$(".gm",L).forEach(function(g){g.hidden=so!=="game"||!$(".rows > li:not([hidden])",g)});
  var t=$('[data-cnt="'+L.id+'"]');if(t)t.textContent=n===all.length?"":n?n+" of "+all.length+" sides shown":"No side matches these filters.";
  $$("[data-when]",c.closest(".pane")).forEach(function(x){x.hidden=x.dataset.when.split(" ").indexOf(v.src)<0});var ax=$(".axg",L);if(ax&&!n)ax.hidden=true;else if(ax&&!ax.dataset.when)ax.hidden=false;
  var cb=$("[data-clear]",t.parentNode);if(!n&&!cb)t.parentNode.insertBefore(el("button",{type:"button","class":"btn","data-clear":""},"Clear filters"),t.nextSibling);else if(cb)cb.hidden=!!n;
  if(L._go)enter(L.closest(".pane"));L._go=1}
/* a long list shows its first rows and a button for the rest */
function cut(L,vis){var N=+L.dataset.cap;if(!N)return;var b=L._cut,long=!L._open&&vis.length>N+3;
  if(long)vis.slice(N).forEach(function(x){x.hidden=true});
  if(!b&&long){b=L._cut=el("button",{type:"button","class":"btn rest"});L.parentNode.insertBefore(b,L.nextSibling);b.onclick=function(){L._open=1;b.hidden=true;var a=L._cutoff||[];a.forEach(function(x){x.hidden=false;var g=x.closest(".gm");if(g)g.hidden=false});if(a[0]){var f=$("button,a",a[0])||a[0];if(f===a[0])f.tabIndex=-1;f.focus({preventScroll:true})}}}
  if(b){b.hidden=!long;if(long){L._cutoff=vis.slice(N);b.textContent="Show all "+vis.length}}}
function clear(p){$$(".ctl .seg",p).forEach(function(s){var b=$("button[data-v=all]",s);if(b)$$("button",s).forEach(function(x){x.setAttribute("aria-pressed",String(x===b))})});$$(".ctl[data-list] select",p).forEach(function(s){s.selectedIndex=0});$$("[data-list]",p).forEach(list)}
function weekf(p){var s=$("[data-week]",p);if(!s)return;var v={};$$(".ctl [aria-pressed=true]",p).forEach(function(b){v[b.dataset.f]=b.dataset.v});
  $$(".wk",p).forEach(function(w){w.hidden=w.dataset.w!==s.value;$$(".row",w).forEach(function(r){r.parentNode.hidden=!((v.res==="all"||r.dataset.res===v.res)&&(v.news==="all"||r.dataset.news===v.news))});
    $$(".gm",w).forEach(function(g){g.hidden=!$("li:not([hidden])",g)});var none=$(".nomatch",w),any=$(".gm:not([hidden])",w);if(!any&&$(".gm",w)){if(!none)w.appendChild(el("p",{"class":"empty nomatch"},"No pick this week matches these filters."))}else if(none)none.remove()});enter(p)}
document.addEventListener("change",function(e){var s=e.target;if("week" in s.dataset)weekf(s.closest(".pane"));
  else if("tracker" in s.dataset){$$("[data-t]",s.closest(".pane")).forEach(function(x){x.hidden=x.dataset.t!==s.value});enter(s.closest(".pane"))}
  else if("from" in s.dataset||"to" in s.dataset){var p=s.closest(".pane"),fa=$("[data-from]",p),tz=$("[data-to]",p);if(+fa.value>+tz.value)(s===fa?tz:fa).value=s.value;$$(".tcs .ch",p).forEach(draw)}
  else{var c=s.closest("[data-list]");if(c)list(c)}});

/* time: text only, refreshed twice a minute while the page is visible */
function left(ms){var m=Math.max(0,Math.round(ms/6e4)),d=Math.floor(m/1440),h=Math.floor(m%1440/60);return d?d+"d "+h+"h":h?h+"h "+m%60+"m":m+"m"}
function clock(){var n=Date.now();$$("[data-ko]").forEach(function(e){var t=Date.parse(e.dataset.ko)-n;e.textContent=t>0?"in "+left(t):"Kicked off";e.classList.toggle("soon",t>0&&t<36e5)});
  $$("[data-ago]").forEach(function(e){e.textContent=left(n-Date.parse(e.dataset.ago))+" ago"})}
clock();setInterval(function(){if(!document.hidden)clock()},3e4);document.addEventListener("visibilitychange",function(){if(!document.hidden)clock()});

/* charts */
function tipAt(x,y,l){tip.textContent="";l.forEach(function(t,i){tip.appendChild(i?el("span",{style:"display:block"},t):el("b",{},t))});tip.hidden=false;var w=tip.offsetWidth,h=tip.offsetHeight;
  tip.style.left=Math.max(8,Math.min(innerWidth-w-8,x-w/2))+"px";tip.style.top=(y-h-14<8?y+18:y-h-14)+"px"}
function hover(n,f,click){n.setAttribute("tabindex","0");var at=function(){var r=n.getBoundingClientRect();tipAt(r.left+r.width/2,r.top,f)};n.addEventListener("pointerenter",at);n.addEventListener("focus",at);
  n.addEventListener("pointerleave",hide);n.addEventListener("blur",hide);n.setAttribute("aria-label",f.join(", "));if(click){n.addEventListener("click",click);n.addEventListener("keydown",function(e){if(e.key==="Enter"||e.key===" "){e.preventDefault();click()}})}}
function hide(){tip.hidden=true}
addEventListener("scroll",hide,{passive:true});
function nice(a,b,n){if(a===b){a-=1;b+=1}var r=(b-a)/n,p=Math.pow(10,Math.floor(Math.log10(r))),k=r/p,s=(k>5?10:k>2?5:k>1?2:1)*p;return{a:Math.floor(a/s+1e-9)*s,b:Math.ceil(b/s-1e-9)*s,s:s}}
function box(f,h){f.textContent="";var w=Math.max(200,f.clientWidth-32);f._w=f.clientWidth;return{w:w,h:h,s:sv("svg",{viewBox:"0 0 "+w+" "+h,height:h},f)}}
function yax(b,n,y,fm,l,r){for(var v=n.a;v<=n.b+n.s/2;v+=n.s){var z=Math.abs(v)<n.s/1e3;sv("line",{x1:l,x2:r,y1:y(v),y2:y(v),"class":z?"ln":"gr"},b.s);sv("text",{x:l-8,y:y(v)+4,"text-anchor":"end"},b.s,fm(z?0:v))}}
var dp=function(s){return s>=1?0:s>=.1?1:s>=.01?2:3};
var VEN=/DraftKings|FanDuel|Pinnacle|Novig|Kalshi|ProphetX|Polymarket/;
function numbers(f,S,W,FM){var D=el("details",{"class":"dt"}),T=el("table"),h=el("tr");D.appendChild(el("summary",{},W.length<2?"Only "+W.length+" week of history. Show the numbers":"Show the numbers"));h.appendChild(el("th",{"class":"l",scope:"col"},"Week"));S.forEach(function(s){h.appendChild(el("th",{scope:"col"},s.name))});T.appendChild(h);
  W.forEach(function(w){var t=el("tr");t.appendChild(el("td",{"class":"l"},w));S.forEach(function(s){t.appendChild(el("td",{},s.values[w]==null?"–":FM(s.values[w])))});T.appendChild(t)});var tw=el("div",{"class":"tw"});tw.appendChild(T);D.appendChild(tw);f.appendChild(D)}
/* four or more lines: one small chart each on the same scale, with the rest faint behind it */
function panels(f,c,S,W,FM){f.textContent="";f._w=f.clientWidth;var G=el("div",{"class":"sm"}),V=[];S.forEach(function(s){W.forEach(function(w){if(s.values[w]!=null)V.push(s.values[w])})});if(c.zero)V.push(0);f.appendChild(G);
  var lo=Math.min.apply(null,V),hi=Math.max.apply(null,V),n=nice(lo,hi,3);
  S.forEach(function(){G.appendChild(el("div"))});   /* all the boxes first, so each is measured at its final width */
  S.forEach(function(s,j){var d=G.children[j],k=W.filter(function(w){return s.values[w]!=null}),z=s.values[k[k.length-1]],h=el("p");h.appendChild(el("span",{},s.name));h.appendChild(el("b",{},FM(z)));d.appendChild(h);
    var w=Math.max(120,d.clientWidth),H=104,g=sv("svg",{viewBox:"0 0 "+w+" "+(H+18),height:H+18},d),y=function(v){return 6+(n.b-v)/(n.b-n.a)*(H-12)},x=function(q){return W.length<2?w/2:5+(q-W[0])/(W[W.length-1]-W[0])*(w-10)},P=function(t){return"M"+W.filter(function(q){return t.values[q]!=null}).map(function(q){return x(q).toFixed(1)+" "+y(t.values[q]).toFixed(1)}).join("L")};
    if(n.a<=0&&n.b>=0)sv("line",{x1:0,x2:w,y1:y(0),y2:y(0),"class":"ln"},g);if(c.ref&&c.ref.y<=n.b)sv("line",{x1:0,x2:w,y1:y(c.ref.y),y2:y(c.ref.y),stroke:"var(--warn)","stroke-dasharray":"4 4"},g);
    S.forEach(function(t){if(t!==s)sv("path",{d:P(t),fill:"none",stroke:"var(--hair)","stroke-width":2},g)});
    var col=VEN.test(s.name)?"var(--ring)":"var(--model)";sv("path",{d:P(s),fill:"none",stroke:col,"stroke-width":3,"stroke-linejoin":"round",pathLength:1,"stroke-dasharray":1,"class":"draw"},g);
    k.forEach(function(q,i){var o=sv("circle",{cx:x(q),cy:y(s.values[q]),r:i===k.length-1?5:3,fill:col,"class":"dot"},g);hover(o,[s.name,"Week "+q,FM(s.values[q])])});
    sv("text",{x:0,y:H+16},g,"Week "+W[0]);if(W.length>1)sv("text",{x:w,y:H+16,"text-anchor":"end"},g,W[W.length-1])})}
var C={
steps:function(f,d){var b=box(f,300),l=44,r=b.w-64,v=[0].concat(d.map(function(p){return p[0]})),n=nice(Math.min.apply(null,v),Math.max.apply(null,v),5),y=function(x){return 14+(n.b-x)/(n.b-n.a)*248},x=function(i){return l+i/(d.length)*(r-l)};
  yax(b,n,y,function(t){return sgn(t,dp(n.s))},l,r);var p="M"+x(0)+" "+y(0),wk=0,lx=-99;
  d.forEach(function(q,i){if(q[3]!==wk){wk=q[3];if(x(i)-lx>(b.w>500?62:34)){lx=x(i);sv("text",{x:lx,y:290},b.s,(b.w>500?"Week ":"W")+wk)}}p+="H"+x(i+1)+"V"+y(q[0])});
  sv("path",{d:p,fill:"none",stroke:"var(--model)","stroke-width":2.5,pathLength:1,"stroke-dasharray":1,"class":"draw"},b.s);
  d.forEach(function(q,i){var c=sv("circle",{cx:x(i+1),cy:y(q[0]),r:4.5,"class":"dot",fill:q[1]==="W"?"var(--win)":"var(--sheet)",stroke:q[1]==="W"?"var(--win)":"var(--loss)","stroke-width":2},b.s);hover(c,[q[2],(q[1]==="W"?"Won ":"Lost ")+sgn(q[4],2)+" units","Running total "+sgn(q[0],2)])});
  var e=d[d.length-1];sv("text",{x:x(d.length)+10,y:y(e[0])+5,"class":"v"},b.s,sgn(e[0],2))},
weeks:function(f,d){var b=box(f,Math.max(120,d.length*38+20)),m=Math.max.apply(null,d.map(function(q){return Math.abs(q[1])}))||1,z=b.w*.4,k=Math.min((z-64)/m,(b.w-z-110)/m);
  sv("line",{x1:z,x2:z,y1:0,y2:b.h,"class":"ln"},b.s);d.forEach(function(q,i){var y=i*38+10,w=Math.abs(q[1])*k;sv("text",{x:0,y:y+15},b.s,"Week "+q[0]);
    sv("rect",{x:q[1]>0?z:z-w,y:y,width:w,height:20,fill:q[1]>0?"var(--model)":"var(--sheet)",stroke:q[1]>0?"var(--model)":"var(--ring)","stroke-width":2},b.s);
    sv("text",{x:q[1]>0?z+w+8:z+8,y:y+15,"text-anchor":"start","class":"v"},b.s,sgn(q[1],2));sv("text",{x:b.w,y:y+15,"text-anchor":"end"},b.s,q[2]+"–"+q[3])})},
lines:function(f,c){
  var p=f.closest(".pane"),A=$("[data-from]",p),B=$("[data-to]",p),a=A?+A.value:9,z=B?+B.value:99,W=[],S=c.series.filter(function(s){return Object.keys(s.values).some(function(w){return +w>=a&&+w<=z})});
  S.forEach(function(s){Object.keys(s.values).forEach(function(w){w=+w;if(w>=a&&w<=z&&W.indexOf(w)<0)W.push(w)})});W.sort(function(x,y){return x-y});
  if(!S.length){f.textContent="";f.appendChild(el("p",{"class":"cap"},"No graded history in this range yet."));f._w=f.clientWidth;return}
  var FM={n:function(v){return Math.round(v)},u:function(v){return sgn(v,2)},ll:function(v){return v.toFixed(3)},p:function(v){return sgn(v,1)+" pts"},pc:function(v){return v.toFixed(0)+"%"},e:function(v){return v.toFixed(2)}}[c.fmt];
  if(S.length>3){panels(f,c,S,W,FM);numbers(f,S,W,FM);return}
  var b=box(f,270),l=48,r=b.w-Math.min(150,b.w*.32),V=[];S.forEach(function(s){W.forEach(function(w){if(s.values[w]!=null)V.push(s.values[w])})});if(c.zero||c.type==="stack")V.push(0);
  var n=nice(Math.min.apply(null,V),Math.max.apply(null,V),4),y=function(v){return 12+(n.b-v)/(n.b-n.a)*220},x=function(w){return W.length<2?(l+r)/2:l+8+(w-W[0])/(W[W.length-1]-W[0])*(r-l-16)};
  yax(b,n,y,function(v){return v.toFixed(dp(n.s)).replace("-","−")},l,r);W.forEach(function(w,i){if(W.length<9||i%2===0)sv("text",{x:x(w),y:256,"text-anchor":"middle"},b.s,(i?"":"Wk ")+w)});
  /* a venue is grey, as the market is everywhere else on the site; a model or a rule is blue or ink */
  var mo=[["var(--model)",3,""],["var(--ink)",2,""],["var(--model)",2,"5 4"]],ma=[["var(--ring)",3,""],["var(--ring)",2,"6 4"],["var(--ring)",2,"2 4"]],im=0,ia=0,E=[],st=S.map(function(s){return VEN.test(s.name)?ma[ia++%3]:mo[im++%3]});
  if(c.ref&&c.ref.y<=n.b)sv("line",{x1:l,x2:r,y1:y(c.ref.y),y2:y(c.ref.y),stroke:"var(--warn)","stroke-dasharray":"4 4"},b.s);
  S.forEach(function(s,i){var k=W.filter(function(w){return s.values[w]!=null}),g=st[i];
    if(k.length>1)sv("path",{d:"M"+k.map(function(w){return x(w).toFixed(1)+" "+y(s.values[w]).toFixed(1)}).join("L"),fill:"none",stroke:g[0],"stroke-width":g[1],"stroke-linejoin":"round","stroke-dasharray":g[2]},b.s);
    k.forEach(function(w){var o=sv("circle",{cx:x(w),cy:y(s.values[w]),r:k.length>1?3.5:5,fill:g[0],"class":"dot"},b.s);hover(o,[s.name,"Week "+w,FM(s.values[w])])});
    var w=k[k.length-1];E.push({y:y(s.values[w]),x:x(w),t:s.name.replace(/:.*/,""),v:FM(s.values[w]),c:g[0]})});
  E.sort(function(p,q){return p.y-q.y});var gap=32,i;for(i=1;i<E.length;i++)if(E[i].y-E[i-1].y<gap)E[i].y=E[i-1].y+gap;var over=E[E.length-1].y-236;if(over>0)for(i=E.length-1;i>=0;i--){E[i].y-=over;over=i?Math.max(0,gap-(E[i].y-over*0-E[i-1].y)):0;if(i&&E[i].y-E[i-1].y>=gap)break}
  E.forEach(function(e){sv("rect",{x:r+4,y:e.y-9,width:4,height:26,fill:e.c},b.s);sv("text",{x:r+14,y:e.y+1,"class":"v"},b.s,e.v);sv("text",{x:r+14,y:e.y+16},b.s,e.t.length>17?e.t.slice(0,16)+"…":e.t)});
  numbers(f,S,W,FM)},
map:function(f,d){var b=box(f,Math.min(460,Math.max(340,f.clientWidth*.5))),l=46,r=b.w-8,X=d.map(function(p){return p[0]}).concat(0),Y=d.map(function(p){return p[1]}).concat(0),nx=nice(Math.min.apply(null,X),Math.max.apply(null,X),6),ny=nice(Math.min.apply(null,Y),Math.max.apply(null,Y),6),H=b.h-52,
  x=function(v){return l+(v-nx.a)/(nx.b-nx.a)*(r-l)},y=function(v){return 8+(ny.b-v)/(ny.b-ny.a)*(H-8)};
  sv("rect",{x:x(0),y:8,width:r-x(0),height:y(0)-8,fill:"var(--model)",opacity:.09},b.s);yax(b,ny,y,function(v){return sgn(v,0,"%")},l,r);
  for(var v=nx.a;v<=nx.b+.01;v+=nx.s){var z=Math.abs(v)<.01;sv("line",{x1:x(v),x2:x(v),y1:8,y2:H,"class":z?"ln":"gr"},b.s);sv("text",{x:x(v),y:H+18,"text-anchor":"middle"},b.s,sgn(z?0:v,0,"%"))}
  sv("text",{x:r,y:H+40,"text-anchor":"end"},b.s,"Market EV, right is better");sv("text",{x:l+8,y:24},b.s,"Model EV, up is better");
  d.forEach(function(p){var ok=p[0]>0&&p[1]>0,c=sv("circle",{cx:x(p[0]),cy:y(p[1]),r:ok?8:5.5,"class":"dot",role:"button",fill:ok?"var(--model)":"var(--sheet)",stroke:ok?"var(--sheet)":"var(--ring)","stroke-width":2},b.s);
    hover(c,[p[2],p[3]+" at "+p[4],"Model EV "+sgn(p[1],1,"%")+", market EV "+sgn(p[0],1,"%")],function(){pick(p[5],c);hide()})});
  var T=d.filter(function(p){return p[0]>0&&p[1]>0}).sort(function(p,q){return q[1]-p[1]}),used=[];if(b.w>=520)T.forEach(function(p,k){var py=y(p[1])+(k%2?18:-9),px=x(p[0])+13,n=p[2].split(" ").slice(1).join(" ")||p[2],w=n.length*8;if(px+w>r){px=x(p[0])-13-w}if(px<l)return;var hit=function(X,Y){return Y<20||used.some(function(u){return Math.abs(u[1]-Y)<17&&X<u[0]+u[2]+4&&u[0]<X+w+4})||d.some(function(o){var ox=x(o[0]),oy=y(o[1]),q=o[0]>0&&o[1]>0?10:7;return ox+q>X&&ox-q<X+w&&oy+q>Y-13&&oy-q<Y+3})};
    var L=x(p[0])-13-w,R=x(p[0])+13,Y=y(p[1]),t=[[R,Y+5],[R,Y-9],[R,Y+18],[L,Y+5],[L,Y-9],[L,Y+18],[R-13-w/2,Y-15],[R-13-w/2,Y+26]].filter(function(q){return q[0]>=l&&q[0]+w<=r&&!hit(q[0],q[1])})[0];if(!t)return;px=t[0];py=t[1];used.push([px,py,w]);sv("text",{x:px,y:py,"class":"v"},b.s,n)})},
wind:function(f,d){var b=box(f,340),l=46,r=b.w-8,Y=d.map(function(p){return p[1]}).concat(0),ny=nice(Math.min.apply(null,Y),Math.max.apply(null,Y),5),X=d.map(function(p){return p[0]}),a=Math.min(6,Math.floor(Math.min.apply(null,X))),z=Math.max(17,Math.ceil(Math.max.apply(null,X))),H=290,x=function(v){return l+(v-a)/(z-a)*(r-l)},y=function(v){return 8+(ny.b-v)/(ny.b-ny.a)*(H-8)};
  sv("rect",{x:x(8),y:8,width:x(15)-x(8),height:H-8,fill:"var(--press)"},b.s);yax(b,ny,y,function(v){return sgn(v,0)},l,r);for(var v=a;v<=z;v+=(z-a>14?2:1))sv("text",{x:x(v),y:H+18,"text-anchor":"middle"},b.s,v);
  sv("text",{x:r,y:H+40,"text-anchor":"end"},b.s,"Forecast wind, knots");sv("text",{x:l+8,y:24},b.s,"Points under the total");
  d.forEach(function(p){var u=p[1]>0,c=sv(p[4]?"rect":"circle",p[4]?{x:x(p[0])-6,y:y(p[1])-6,width:12,height:12}:{cx:x(p[0]),cy:y(p[1]),r:7},b.s);c.setAttribute("class","dot");c.setAttribute("fill",u?"var(--model)":"var(--sheet)");c.setAttribute("stroke",u?"var(--sheet)":"var(--ring)");c.setAttribute("stroke-width",2);
    hover(c,[p[2],p[3],p[0]+" knots forecast"])})}
};
function draw(f){try{C[f.dataset.chart](f,f._d||(f._d=JSON.parse(f.dataset.d)))}catch(e){console.error(e);f.textContent=f.getAttribute("aria-label")}}
function wide(p){$$(".tw",p).forEach(function(t){var o=t.scrollWidth>t.clientWidth+4,n=t._n;if(o&&!n){n=t._n=el("p",{"class":"swipe"},"Scroll the table sideways for more columns.");t.parentNode.insertBefore(n,t);t.tabIndex=0;t.setAttribute("role","region");t.setAttribute("aria-label","Table, scrolls sideways")}if(n&&t.clientWidth)n.hidden=!o})}
function charts(p){wide(p);$$(".ch",p).forEach(function(f){if(f._w!==f.clientWidth&&f.clientWidth)draw(f)});
  $$(".ev > .g > .t",p).forEach(function(t){var a=$(".axis",t);if(a&&a.offsetTop)t.style.setProperty("--lh",a.offsetTop+"px")})}
var rz;addEventListener("resize",function(){clearTimeout(rz);rz=setTimeout(function(){charts(document.getElementById(current))},120)});
document.addEventListener("toggle",function(e){if(e.target.open)charts(document.getElementById(current))},true);

/* ---- countdown, game chips, and the week's replay ---- */
function clk(){$$("[data-clk]").forEach(function(e){var s=Math.max(0,Math.floor((Date.parse(e.dataset.clk)-Date.now())/1000)),v=[Math.floor(s/86400),Math.floor(s/3600)%24,Math.floor(s/60)%60,s%60];$$("b",e).forEach(function(b,i){var t=i?String(v[i]).padStart(2,"0"):String(v[i]);if(b.textContent!==t)b.textContent=t})})}
clk();setInterval(function(){if(!document.hidden&&current==="board")clk()},1000);
document.addEventListener("click",function(e){var b=e.target.closest("[data-goto]");if(!b)return;var p=b.closest(".pane");[["game",b.dataset.goto],["src","all"]].forEach(function(k){var x=$$('[data-f="'+k[0]+'"]',p).filter(function(q){return q.dataset.v===k[1]})[0];if(x)press(x)});$("#sides").scrollIntoView({behavior:still()?"auto":"smooth"})});
/* A count that passes its line is settled there. Yards can go back down, so those wait for the final whistle.
   The replay runs on the clock time nflverse records for each play. Hours with no game on are skipped. */
$$("[data-replay]").forEach(function(R){
  var G=JSON.parse(R.dataset.replay),w=R.closest(".wk"),I=$("input",R),B=$("[data-play]",R),T=$$(".rpt > *",R),run=0,rows=$$(".gd",w).filter(function(r){return r.dataset.rp}).map(function(r){var d=JSON.parse(r.dataset.rp);return{r:r,d:d,c:G[d.g],cb:$(".cb",r),ball:$(".bl",r),fin:$(".fin",r),out:$(".out",r),by:$(".by",r),end:{fin:$(".fin",r).textContent,out:$(".out",r).innerHTML,by:$(".by",r).textContent,cls:r.className,top:$(".bl",r).style.top}}}).filter(function(x){return x.c});
  var S=Object.keys(G).map(function(g){return[G[g][0][0],G[g][G[g].length-1][0]]}).sort(function(a,b){return a[0]-b[0]}),M=[];S.forEach(function(s){var l=M[M.length-1];if(l&&s[0]<=l[1])l[1]=Math.max(l[1],s[1]);else M.push(s.slice())});
  var L=M.reduce(function(a,m){return a+m[1]-m[0]},0);
  function at(f){var x=f*L;for(var i=0;i<M.length;i++){var n=M[i][1]-M[i][0];if(x<=n||i===M.length-1)return M[i][0]+Math.min(x,n);x-=n}}
  function el(c,t){if(t<=c[0][0])return-1;for(var i=1;i<c.length;i++)if(t<c[i][0])return c[i-1][1]+(c[i][1]-c[i-1][1])*(t-c[i-1][0])/Math.max(1,c[i][0]-c[i-1][0]);return 1e9}
  function set(f){w.classList.add("scrub");if(f>=1){rows.forEach(function(x){x.fin.textContent=x.end.fin;x.out.innerHTML=x.end.out;x.by.textContent=x.end.by;x.r.className=x.end.cls;x.cb.style.removeProperty("--cut");x.ball.style.left="100%";x.ball.style.top=x.end.top;x.ball.hidden=false});T[0].textContent="";T[1].textContent="";return}
    var t=at(f),W=0,Z=0,live=0;rows.forEach(function(x){var e=el(x.c,t),d=x.d,v=0,y=x.cb.dataset.y.split(" ").map(Number);d.q.forEach(function(q){if(q[1]<=e)v=q[2]});var over=v>d.l,done=e>=1e9||over&&d.n,res=done?((over?"over":"under")===d.s?"W":"L"):"";
      if(e>=1e9)res=d.r;if(res==="W")W++;else if(res==="L")Z++;var on=e>=0&&e<1e9;if(on)live++;var k=Math.min(1,Math.max(0,e/d.e));
      x.cb.style.setProperty("--cut",(100-k*100)+"%");x.ball.style.left=k*100+"%";x.ball.style.top=100-(v-y[0])/(y[1]-y[0])*100+"%";x.ball.hidden=e<0;
      x.fin.textContent=e<0?"–":String(v).replace("-","−");x.r.className=x.end.cls.replace(/ [WL]$/,"")+(res?" "+res:"");if(res)x.out.innerHTML=x.end.out.indexOf(res==="W"?"Won":"Lost")>-1?x.end.out:(res==="W"?"Won":"Lost");else x.out.textContent=e<0?"Not started":"Playing";
      x.by.textContent=e<0?"":e>=1e9?x.end.by:over?(v-d.l)+" over":(d.l-v)+" from the line"});
    T[0].textContent=new Date(t*1000).toLocaleString("en-US",{weekday:"short",hour:"numeric",minute:"2-digit",timeZone:"America/New_York"})+" ET";T[1].textContent=W+"–"+Z+(live?", "+live+" playing":"")}
  function stop(){cancelAnimationFrame(run);run=0;root.classList.remove("playing");B.textContent=+I.value>=1000?"Replay the week":"Resume"}
  I.addEventListener("input",function(){if(run)stop();set(I.value/1000);B.textContent=+I.value>=1000?"Replay the week":"Resume"});
  B.addEventListener("click",function(){if(run){stop();return}if(+I.value>=1000)I.value=0;root.classList.add("playing");B.textContent="Pause";var a=performance.now(),s=I.value/1000,D=Math.max(9000,Math.min(26000,L/1500*1000));
    (function f(n){var v=s+(n-a)/D;if(v>=1||!R.offsetParent){I.value=1000;set(1);stop();return}I.value=v*1000;set(v);run=requestAnimationFrame(f)})(a)})});
$$(".tw[data-cap]").forEach(function(t){cut(t,$$("tbody tr",t))});$$("[data-list]").forEach(function(c){list(c)});prefs();route();
if(document.fonts&&document.fonts.ready)document.fonts.ready.then(function(){charts(document.getElementById(current))});
})();
