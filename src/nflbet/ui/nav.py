"""Navigation and usability layer for the dashboard (presentation only).

Nothing here touches a number, a pick or a record. It adds:
  * a search box (press / or Ctrl+K) that finds a player, team, game or tab across every tab and jumps to it;
  * #tab links: #mix, #engine, ... open that tab, and any other #id opens the tab that holds it;
  * a bottom sheet on phones that holds each pick's venue prices and detail rows, so the list stays short (injury and
    depth-chart warnings stay on the row);
  * a small helper that animates picks and cards to their new place when a sort or filter changes
    (window.fxFlip, used by the Props mix and Outliers controls);
  * polish: sticky tab bar with scroll shadows, even stat tiles, aligned digits, row hover, back-to-top.

Everything reads text out of the page that is already there and writes it back with textContent / cloneNode, never
innerHTML. With scripts off the page is the full static page; animation sits behind prefers-reduced-motion.
"""

HTML = """
<dialog id="palette" aria-label="Search the dashboard"><div class="pal">
<input id="palq" type="text" role="searchbox" inputmode="search" enterkeyhint="go" placeholder="Search a player, team, game or tab" autocomplete="off" spellcheck="false" aria-controls="pallist" aria-label="Search">
<ul id="pallist" role="listbox" aria-label="Results"></ul>
<p class="palhint" id="palhint">Up and down to move · Enter to open · Esc to close</p></div></dialog>
<dialog id="sheet" aria-label="Pick details"><div class="shbar" id="shbar" aria-hidden="true"></div>
<div id="shbody"></div><button type="button" class="shclose" id="shclose">Close</button></dialog>
<button type="button" id="totop" class="totop" hidden aria-label="Back to top">&#8593;</button>
"""

SEARCH_BUTTON = ('<button type="button" class="themebtn" id="searchbtn" aria-label="Search players, teams, games and tabs (press /)">'
                 'Search <kbd>/</kbd></button>')

CSS = """
/* ---- polish */
html{scroll-padding-top:62px}
.tabs{position:sticky;top:0;z-index:30;scroll-snap-type:x proximity;
  /* edge shadows appear only while there is more to scroll in that direction (no script) */
  background:linear-gradient(90deg,var(--bg) 30%,transparent) left center/38px 100% no-repeat local,
    linear-gradient(270deg,var(--bg) 30%,transparent) right center/38px 100% no-repeat local,
    radial-gradient(farthest-side at 0 50%,rgba(8,14,22,.32),transparent) left center/12px 100% no-repeat scroll,
    radial-gradient(farthest-side at 100% 50%,rgba(8,14,22,.32),transparent) right center/12px 100% no-repeat scroll,
    var(--bg)}
.tabs button{scroll-snap-align:center}
.hero .stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(158px,1fr));gap:8px 10px;flex:1 1 100%}
.price,.probs,.line,.impl,.vq,.stat .v,.actual,.big,.mid,.pbig,.ev,td,.ko{font-variant-numeric:tabular-nums}
.pick{transition:background-color .15s ease}
.pick:hover{background:color-mix(in srgb,var(--accent) 5%,transparent)}
:where(button,summary,a,input,select):focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:4px}
.themebtn kbd{font:600 11px var(--mono);border:1px solid var(--line);border-radius:3px;padding:0 5px;margin-left:4px;color:var(--muted);background:var(--bg)}
.stamp{display:flex;flex-wrap:wrap;align-items:center;justify-content:flex-end;gap:6px 8px}
.totop{position:fixed;right:16px;bottom:18px;z-index:40;width:42px;height:42px;border-radius:50%;border:1px solid var(--line);
  background:var(--raised);color:var(--ink);font:700 20px/1 var(--display);cursor:pointer;box-shadow:0 6px 18px -6px rgba(8,14,22,.55)}
.totop:hover{border-color:var(--accent);color:var(--accent)}
.flash{outline:2px solid var(--accent);outline-offset:-2px;background:var(--accent-soft)!important}

/* ---- search palette and phone sheet */
dialog#palette,dialog#sheet{border:1px solid var(--line);padding:0;background:var(--raised);color:var(--ink);
  box-shadow:0 24px 60px -16px rgba(0,0,0,.7)}
dialog#palette::backdrop,dialog#sheet::backdrop{background:rgba(8,14,22,.55);backdrop-filter:blur(2px)}
dialog#palette{width:min(600px,92vw);margin:9vh auto auto;border-radius:12px;overflow:hidden}
.pal input{width:100%;font:500 17px var(--body);padding:15px 16px;border:0;border-bottom:1px solid var(--line);background:transparent;color:var(--ink);outline:none}
#pallist{list-style:none;margin:0;padding:6px;max-height:min(56vh,440px);overflow:auto}
#pallist li{display:flex;flex-direction:column;gap:1px;padding:8px 10px;border-radius:7px;cursor:pointer}
#pallist li[aria-selected="true"]{background:var(--accent-soft);box-shadow:inset 3px 0 0 var(--accent)}
#pallist .pl{font:600 15px var(--body)}#pallist .ps{font:12.5px var(--mono);color:var(--muted)}
#pallist .pf{font:600 11px var(--display);letter-spacing:.08em;text-transform:uppercase;color:var(--warn-ink);background:var(--warn-bg);
  border-radius:3px;padding:0 5px;align-self:flex-start;margin-top:2px}
.palhint{margin:0;padding:8px 14px;font:12px var(--mono);color:var(--muted);border-top:1px solid var(--line)}
dialog#sheet{width:100%;max-width:none;margin:auto 0 0;border-radius:16px 16px 0 0;max-height:86vh;overflow:auto;border-bottom:0}
.shbar{width:44px;height:5px;border-radius:3px;background:var(--line);margin:8px auto 4px;touch-action:none;cursor:grab}
#shbody{padding:0 0 4px}
#shbody .pick{border-top:0;padding:8px 16px}
#shbody .pick .who{display:none}
#shbody .pickhead{display:flex;flex-direction:column;gap:2px;padding:6px 16px 8px;border-bottom:1px solid var(--line)}
#shbody .pickhead b{font:600 18px var(--body)}#shbody .pickhead span{font:13px var(--mono);color:var(--muted)}
.shclose{display:block;width:calc(100% - 32px);margin:8px 16px 16px;padding:11px;font:600 14px var(--display);letter-spacing:.08em;text-transform:uppercase;
  background:var(--surface);color:var(--ink);border:1px solid var(--line);border-radius:8px;cursor:pointer}
.more{display:none}
@media (max-width:760px){
  html.sheet-on .pick>[data-x]{display:none}
  html.sheet-on .pick>.more{display:block;grid-column:1/-1;justify-self:start;font:600 12px var(--display);letter-spacing:.08em;
    text-transform:uppercase;color:var(--accent);background:none;border:0;padding:4px 0;cursor:pointer}
  html.sheet-on .pick{cursor:pointer}
  html.sheet-on #shbody .pick{cursor:default}
  .stamp{justify-content:flex-start}
}
@media (prefers-reduced-motion:no-preference){
  html{scroll-behavior:smooth}
  dialog#palette[open]{animation:navpop .16s ease-out}
  dialog#sheet[open]{animation:navsheet .26s cubic-bezier(.2,.8,.2,1)}
  dialog#palette[open]::backdrop,dialog#sheet[open]::backdrop{animation:navfade .2s ease-out}
  .flash{transition:background-color .6s ease}
  @keyframes navpop{from{opacity:0;transform:translateY(-8px) scale(.98)}to{opacity:1;transform:none}}
  @keyframes navsheet{from{transform:translateY(100%)}to{transform:none}}
  @keyframes navfade{from{opacity:0}to{opacity:1}}
}
"""

# Defined first so the Props mix and Outliers scripts can call window.fxFlip when their controls change.
HELPERS = r"""
(function(){
  // fxFlip(root, selector) -> done(): call it before the page re-orders or filters the matching items, call done()
  // afterwards. Items that moved glide from their old place; items that appeared fade in. It does nothing during page
  // load, when the viewer asked for less motion, or when the root is not on screen.
  window.fxFlip=function(root,sel){
    var noop=function(){};
    try{
      if(!root||document.readyState!=='complete'||!Element.prototype.animate)return noop;
      if(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches)return noop;
      if(!root.getClientRects().length)return noop;
      var vh=window.innerHeight,first=new Map();
      function visible(el){return el.getClientRects().length>0}
      root.querySelectorAll(sel).forEach(function(el){if(visible(el)){var r=el.getBoundingClientRect();first.set(el,{x:r.left,y:r.top})}});
      return function(){
        try{
          var n=0,ease='cubic-bezier(.2,.8,.2,1)';
          root.querySelectorAll(sel).forEach(function(el){
            if(n>=140||!visible(el))return;
            var r=el.getBoundingClientRect();
            if(r.bottom<-vh||r.top>2*vh)return;
            var f=first.get(el);
            if(f){
              var dx=f.x-r.left,dy=f.y-r.top;
              if(Math.abs(dx)<1&&Math.abs(dy)<1)return;
              el.animate([{transform:'translate('+dx+'px,'+dy+'px)'},{transform:'none'}],{duration:320,easing:ease});
            }else{
              el.animate([{opacity:0,transform:'translateY(6px)'},{opacity:1,transform:'none'}],{duration:260,easing:ease});
            }
            n++;
          });
        }catch(e){}
      };
    }catch(e){return noop}
  };
})();
"""

JS = r"""
(function(){
  var root=document.documentElement,bar=document.querySelector('.tabs');
  function reduced(){return window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches}
  function isPhone(){return window.matchMedia&&matchMedia('(max-width: 760px)').matches}
  function norm(s){return(s||'').replace(/\s+/g,' ').trim()}
  function tabLabel(id){var b=document.querySelector('.tabs button[data-tab="'+id+'"]');return b?norm(b.textContent):id}

  // ---- tab strip: start with the selected tab in view
  if(bar){
    var cur=bar.querySelector('button[aria-selected="true"]');
    if(cur)bar.scrollLeft=Math.max(0,cur.offsetLeft-(bar.clientWidth-cur.offsetWidth)/2);
  }

  // ---- back to top
  var up=document.getElementById('totop');
  if(up){
    var tick=false;
    window.addEventListener('scroll',function(){if(tick)return;tick=true;requestAnimationFrame(function(){tick=false;up.hidden=window.scrollY<1100})},{passive:true});
    up.addEventListener('click',function(){window.scrollTo({top:0,behavior:reduced()?'auto':'smooth'})});
  }

  // ---- search palette
  var dlg=document.getElementById('palette'),q=document.getElementById('palq'),list=document.getElementById('pallist'),hint=document.getElementById('palhint');
  var shown=[],active=0,pool=[];
  function buildPool(){
    pool=[];
    document.querySelectorAll('.tabs button').forEach(function(b){
      var t=norm(b.textContent);pool.push({kind:'tab',tab:b.getAttribute('data-tab'),label:t,sub:'Open this tab',key:('tab '+t).toLowerCase(),lab:t.toLowerCase()});
    });
    document.querySelectorAll('.tabpane .pick,.tabpane .ocard,.tabpane .ats-card').forEach(function(el){
      var pane=el.closest('.tabpane');
      for(var a=el.parentElement;a&&a!==pane;a=a.parentElement){if(a.hidden)return}
      var label='',sub='',t=function(s){var n=el.querySelector(s);return n?norm(n.textContent):''};
      if(el.classList.contains('pick')){
        label=t('.name')+'  '+[t('.side-pill'),t('.line'),t('.mkt')].filter(Boolean).join(' ');
        var teams=[];el.querySelectorAll('.who .team').forEach(function(x){teams.push(norm(x.textContent))});
        sub=teams.join(' · ');
      }else if(el.classList.contains('ocard')){label=t('h4');sub=t('.ogame')}
      else{label=t('.ats-pick');sub=t('.ats-game')}
      label=norm(label);if(!label)return;
      pool.push({kind:'item',el:el,tab:pane.id.slice(4),label:label,sub:(sub?sub+' · ':'')+tabLabel(pane.id.slice(4)),
        key:norm(el.textContent).toLowerCase(),lab:label.toLowerCase(),filtered:!!el.hidden});
    });
  }
  function run(){
    var terms=norm(q.value).toLowerCase().split(' ').filter(Boolean);
    var hits=[];
    if(!terms.length){hits=pool.filter(function(x){return x.kind==='tab'})}
    else{
      pool.forEach(function(x){
        if(terms.every(function(t){return x.key.indexOf(t)>-1}))hits.push({x:x,s:terms.every(function(t){return x.lab.indexOf(t)>-1})?0:1});
      });
      hits.sort(function(a,b){return a.s-b.s});hits=hits.map(function(h){return h.x});
    }
    var total=hits.length;shown=hits.slice(0,40);active=0;paint();
    hint.textContent=!terms.length?'Type a player, team, game or prop. Up and down to move, Enter to open, Esc to close.'
      :total===0?'No match. Only rows currently on the page are searched.'
      :(total>shown.length?total+' matches, showing the first '+shown.length+'. Add a word to narrow it.':total+(total===1?' match':' matches'))+' · Enter to open · Esc to close';
  }
  function paint(){
    list.textContent='';
    shown.forEach(function(x,i){
      var li=document.createElement('li');li.setAttribute('role','option');li.setAttribute('aria-selected',i===active?'true':'false');
      var a=document.createElement('span');a.className='pl';a.textContent=x.label;li.appendChild(a);
      var b=document.createElement('span');b.className='ps';b.textContent=x.sub;li.appendChild(b);
      if(x.filtered){var f=document.createElement('span');f.className='pf';f.textContent='Hidden by a filter, will be shown';li.appendChild(f)}
      li.addEventListener('mousemove',function(){if(active!==i){active=i;mark()}});
      li.addEventListener('click',function(){go(x)});
      list.appendChild(li);
    });
    mark();
  }
  function mark(){
    [].forEach.call(list.children,function(li,i){li.setAttribute('aria-selected',i===active?'true':'false');if(i===active)li.scrollIntoView({block:'nearest'})});
  }
  function openPal(){
    if(!dlg||!dlg.showModal)return;
    buildPool();q.value='';run();
    if(!dlg.open)dlg.showModal();
    q.focus();
  }
  function closePal(){if(dlg&&dlg.open)dlg.close()}
  function go(x){
    closePal();
    if(window.nflShowTab)window.nflShowTab(x.tab);
    if(x.kind==='tab'){window.scrollTo({top:0});return}
    var el=x.el;el.hidden=false;
    for(var g=el.closest('.game');g;g=g.parentElement?g.parentElement.closest('.game'):null)g.hidden=false;
    for(var d=el.closest('details');d;d=d.parentElement?d.parentElement.closest('details'):null)d.open=true;
    setTimeout(function(){
      el.scrollIntoView({block:'center',behavior:reduced()?'auto':'smooth'});
      el.classList.add('flash');setTimeout(function(){el.classList.remove('flash')},1800);
    },30);
  }
  if(dlg&&q){
    q.addEventListener('input',run);
    q.addEventListener('keydown',function(e){
      if(e.key==='ArrowDown'){e.preventDefault();if(shown.length){active=(active+1)%shown.length;mark()}}
      else if(e.key==='ArrowUp'){e.preventDefault();if(shown.length){active=(active-1+shown.length)%shown.length;mark()}}
      else if(e.key==='Enter'){e.preventDefault();if(shown[active])go(shown[active])}
    });
    dlg.addEventListener('click',function(e){if(e.target===dlg)closePal()});
    var sb=document.getElementById('searchbtn');if(sb)sb.addEventListener('click',openPal);
    document.addEventListener('keydown',function(e){
      var typing=/^(INPUT|TEXTAREA|SELECT)$/.test((e.target&&e.target.tagName)||'')||(e.target&&e.target.isContentEditable);
      if((e.key==='k'||e.key==='K')&&(e.ctrlKey||e.metaKey)){e.preventDefault();dlg.open?closePal():openPal()}
      else if(e.key==='/'&&!typing&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!(document.querySelector('dialog[open]'))){e.preventDefault();openPal()}
    });
  }

  // ---- phone sheet: prices and detail rows move off the row and into a bottom sheet
  var sheet=document.getElementById('sheet'),body=document.getElementById('shbody');
  var CORE=['who','bet','price','probs','res','evc','more'];
  function isCore(c){return CORE.some(function(k){return c.classList.contains(k)})}
  if(sheet&&body&&sheet.showModal){
    document.querySelectorAll('.tabpane .pick').forEach(function(p){
      var extras=0;
      [].forEach.call(p.children,function(c){
        if(isCore(c))return;
        if(c.querySelector&&c.querySelector('.chip.flag,.chip.warn'))return;      // warnings stay on the row
        c.setAttribute('data-x','');extras++;
      });
      if(extras){var b=document.createElement('button');b.type='button';b.className='more';b.textContent='Prices and details ›';p.appendChild(b)}
    });
    root.classList.add('sheet-on');
    document.addEventListener('click',function(e){
      var t=e.target;if(!t.closest||!isPhone()||t.closest('#sheet'))return;
      var li=t.closest('.pick');if(!li||!li.querySelector(':scope>.more'))return;
      if(t.closest('a,summary,input,select,label,details')||(t.closest('button')&&!t.closest('button.more')))return;
      openSheet(li);
    });
    var shut=function(){if(sheet.open)sheet.close()};
    document.getElementById('shclose').addEventListener('click',shut);
    sheet.addEventListener('click',function(e){if(e.target===sheet)shut()});
    sheet.addEventListener('close',function(){body.textContent='';sheet.style.transform=''});
    var bar2=document.getElementById('shbar'),y0=null,dy=0;
    sheet.addEventListener('pointerdown',function(e){
      if(e.target!==bar2&&!(e.target.closest&&e.target.closest('.pickhead')))return;
      y0=e.clientY;dy=0;try{sheet.setPointerCapture(e.pointerId)}catch(x){}
    });
    sheet.addEventListener('pointermove',function(e){
      if(y0===null)return;dy=Math.max(0,e.clientY-y0);sheet.style.transform='translateY('+dy+'px)';
    });
    function endDrag(){if(y0===null)return;var d=dy;y0=null;dy=0;if(d>90)shut();else sheet.style.transform=''}
    sheet.addEventListener('pointerup',endDrag);sheet.addEventListener('pointercancel',endDrag);
    function openSheet(li){
      body.textContent='';
      var head=document.createElement('div');head.className='pickhead';
      var nm=li.querySelector('.name'),b=document.createElement('b');b.textContent=nm?norm(nm.textContent):'Pick';head.appendChild(b);
      var teams=[];li.querySelectorAll('.who .team').forEach(function(x){teams.push(norm(x.textContent))});
      var bet=[].map.call(li.querySelectorAll('.bet .side-pill,.bet .line,.bet .mkt'),function(x){return norm(x.textContent)}).join(' ');
      var s=document.createElement('span');s.textContent=[teams.join(' · '),bet].filter(Boolean).join(' · ');head.appendChild(s);
      body.appendChild(head);
      var ul=document.createElement('ul');ul.className='picks';
      var c=li.cloneNode(true);
      c.removeAttribute('hidden');c.classList.remove('flash');
      [].forEach.call(c.querySelectorAll('[data-x]'),function(x){x.removeAttribute('data-x')});
      var m=c.querySelector(':scope>.more');if(m)m.remove();
      c.querySelectorAll('details.why').forEach(function(d){d.open=true});
      ul.appendChild(c);body.appendChild(ul);
      sheet.showModal();
    }
  }
})();
"""
