(function(){
"use strict";
var $=function(s,r){return(r||document).querySelector(s)},$$=function(s,r){return[].slice.call((r||document).querySelectorAll(s))};
var root=document.documentElement;
var panes=$$(".pane"),order=panes.map(function(p){return p.id}),alias=JSON.parse($("#alias").textContent);
var app=$("#app"),more=$("#more"),TR=null,drawer=$("#drawer"),find=$("#find"),current="",lastOpen=null;
function el(n,a,t){var e=document.createElement(n);for(var k in a||{})e.setAttribute(k,a[k]);if(t!=null)e.textContent=t;return e}
function setUrl(u){try{history.replaceState(null,"",u)}catch(e){}}   /* some embedded previews forbid it; the page works without */
function keep(k,v){try{v?localStorage.setItem(k,v):localStorage.removeItem(k)}catch(e){}}

/* pages and links */
function still(){return root.dataset.calm==="1"||matchMedia("(prefers-reduced-motion:reduce)").matches}
/* a page swap fades; the two drawn pages move their own pieces */
function turn(from,to,f){if(!from||from===to||!document.startViewTransition||still()||document.hidden||document.querySelector("dialog[open]"))return f();document.startViewTransition(f).ready.catch(function(){})}
/* the glass under the open page's name in the phone menu */
function lens(){var a=$(".tabs [aria-current]"),l=$(".tabs .lens");if(!a||!a.offsetWidth)return;l.hidden=false;l.style.width=a.offsetWidth+"px";l.style.transform="translateX("+a.offsetLeft+"px)"}
addEventListener("resize",lens);
function drawn(id){return TR&&TR.tabs.indexOf(id)>=0}
function gone(id){var p=document.getElementById(id),o=$(".gone",p);if(o)o.remove();var n=el("p",{"class":"alert gone",role:"status"},"That pick is no longer on the page. It may have been replaced by a newer run.");p.insertBefore(n,p.children[1]||null);setUrl("#"+id)}
function show(id){
  if(id===current)return;var was=current;current=id;
  panes.forEach(function(p){p.hidden=p.id!==id});more.hidden=id!=="more";app.hidden=!drawn(id);if(TR&&!drawn(id))TR.leave();
  var home=$$('.bar [data-to="'+id+'"]').length?id:"more";$$("[data-to]").forEach(function(a){a.dataset.to===home?a.setAttribute("aria-current","page"):a.removeAttribute("aria-current")});lens();
  var p=document.getElementById(id);document.title=(id==="more"?"More":p.getAttribute("aria-label"))+", NFL betting research";
  if(p.closest(".eight"))MORE.show(p)}
function openPick(id,from){
  var t=document.getElementById("d-"+id);if(!t)return false;
  var b=$(".dbody",drawer);b.textContent="";b.appendChild(t.content.cloneNode(true));lastOpen=from||null;
  if(!drawer.open)drawer.showModal();drawer.scrollTop=0;var h=$("h2",b);if(h)h.focus({preventScroll:true});return true}
function back(id){var p=document.getElementById(id);return p&&p.closest(".eight")?MORE.address(p):"#"+id}
function pick(id,from){var p=from.closest(".pane");if(p&&!drawer.open)place=scrollY;var u=p?"#"+p.id+"/pick-"+id:location.hash||"#"+current;try{history[drawer.open?"replaceState":"pushState"]({pick:1},"",u)}catch(e){setUrl(u)}openPick(id,from)}
var place=null;   /* where the list was when a pick opened. Going back in history would jump to the top of the page instead */
function stay(){if(place===null)return;var y=place;place=null;scrollTo(0,y);requestAnimationFrame(function(){scrollTo(0,y)})}
var closing=false;   /* the pick was closed by hand: its history entry goes too, and the page behind stays as it is */
function route(){
  var h="";try{h=decodeURIComponent(location.hash.slice(1))}catch(e){}
  if(h==="main"&&current){$("#main").focus();return}
  var m=h.match(/^([a-z0-9]+)\/pick-(.+)$/),id=h.split("/")[0];
  if(alias[id])id=alias[id];
  if(!m&&drawer.open)drawer.close();
  if(!id||id==="main")id="board";
  var e0=id!=="more"&&order.indexOf(id)<0&&document.getElementById(id),p0=e0&&e0.closest(".pane");turn(drawn(current)&&drawn(id)?"":current,p0?p0.id:id!=="more"&&order.indexOf(id)<0?"board":id,function(){land(id,m,h)})}
function land(id,m,h){
  if(id!=="more"&&order.indexOf(id)<0){var e=document.getElementById(id),p=e&&e.closest(".pane");if(p){show(p.id);if(drawn(p.id))TR.go(p.id);for(var d=e.closest("details");d;d=d.parentElement.closest("details"))d.open=true;e.scrollIntoView();return}id="board";h="board";setUrl("#board")}
  var was=current;show(id);
  if(drawn(id)){var fin=m&&!TR.has(m[2]);TR.go(fin?id:id+h.slice(h.split("/")[0].length));if(!fin){if(drawer.open)drawer.close();return}}
  var P=document.getElementById(id);if(P.closest(".eight")&&!m&&(h.indexOf("/")>0||was!==id))MORE.restore(P,h.split("/").slice(1));
  if(m){if(!openPick(m[2],lastOpen))gone(id)}else if(was!==id)window.scrollTo(0,0)}
window.addEventListener("popstate",function(){if(drawer.open&&drawn(current)&&!(history.state&&history.state.pick))drawer.close()});   /* the three drawn pages keep their address while details are open */
window.addEventListener("hashchange",function(){if(closing){closing=false;stay();return}var shut=drawer.open&&!/\/pick-/.test(location.hash)&&location.hash.split("/")[0]==="#"+current;if(find.open)find.close();route();if(shut)stay();else place=null});
document.addEventListener("click",function(e){
  var b=e.target.closest("button,a");if(!b||b.closest("#app,#note")&&!b.dataset.open&&!("search" in b.dataset))return;
  if(b.dataset.open)pick(b.dataset.open,b);
  else if("close" in b.dataset)b.closest("dialog").close();
  else if("search" in b.dataset)openFind();
  else if("themeSet" in b.dataset){keep("theme",b.dataset.themeSet);root.dataset.theme=b.dataset.themeSet==="auto"?(matchMedia("(prefers-color-scheme:light)").matches?"light":"dark"):b.dataset.themeSet;prefs()}
  else if("calm" in b.dataset){keep("calm",b.dataset.calm==="1"?"1":"");b.dataset.calm==="1"?root.dataset.calm="1":delete root.dataset.calm;prefs()}
  else if("share" in b.dataset){var done=function(t){b.textContent=t;setTimeout(function(){b.textContent="Copy link"},1600)};
    navigator.clipboard?navigator.clipboard.writeText(location.href).then(function(){done("Copied")},function(){done("Could not copy")}):done("Could not copy")}});
[drawer,find].forEach(function(d){d.addEventListener("click",function(e){if(e.target===d)d.close()})});
drawer.addEventListener("close",function(){var ours=history.state&&history.state.pick;if(ours&&drawn(current))history.back();else if(/\/pick-/.test(location.hash)&&!(drawn(current)&&TR.has(decodeURIComponent(location.hash.split("/pick-")[1]))))if(ours){closing=true;history.back()}else{setUrl(back(current));stay()}if(lastOpen&&lastOpen.isConnected)lastOpen.focus({preventScroll:true});MORE.hide();lastOpen=null});
function saved(k){try{return localStorage.getItem(k)}catch(e){return null}}
function prefs(){$$("[data-theme-set]").forEach(function(b){b.setAttribute("aria-pressed",String((saved("theme")||"dark")===b.dataset.themeSet))});
  $$(".set [data-calm]").forEach(function(b){b.setAttribute("aria-pressed",String((root.dataset.calm||"0")===b.dataset.calm))})}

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
  if(e.key==="Escape")MORE.hide()});

/* time: text only, refreshed twice a minute while the page is visible */
function left(ms){var m=Math.max(0,Math.round(ms/6e4)),d=Math.floor(m/1440),h=Math.floor(m%1440/60);return d?d+"d "+h+"h":h?h+"h "+m%60+"m":m+"m"}
function clock(){var n=Date.now();$$("[data-ko]").forEach(function(e){var t=Date.parse(e.dataset.ko)-n;e.textContent=t>0?"in "+left(t):"Kicked off";e.classList.toggle("soon",t>0&&t<36e5)});
  $$("[data-ago]").forEach(function(e){e.textContent=left(n-Date.parse(e.dataset.ago))+" ago"})}
clock();setInterval(function(){if(!document.hidden)clock()},3e4);document.addEventListener("visibilitychange",function(){if(!document.hidden)clock()});

var rz;addEventListener("resize",function(){clearTimeout(rz);rz=setTimeout(function(){MORE.draw(document.getElementById(current))},120)});

prefs();
TR=window.TRADE||null;
if(!TR)root.classList.add("fallback");
TR?TR.ready.then(route,route):route();
})();
