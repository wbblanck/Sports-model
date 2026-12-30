/* This week and Player props: the games and the chosen one, one pick at a time, and the replay of a past week. Draws only what site/trade.py put in the page. */
window.TRADE = (() => {
"use strict";
const D = JSON.parse(document.getElementById("trade-data").textContent);
if (!D.picks) return null;                                                          // the build could not make the data: site.js shows the plain tables
const main = document.getElementById("app"), root = document.documentElement;
const wideQ = matchMedia("(min-width:1100px)"), rm = matchMedia("(prefers-reduced-motion:reduce)"), calm = {get matches() { return rm.matches || root.dataset.calm === "1"; }};
const UP = "var(--up)", DN = "var(--dn)", EXP = "var(--soft2)", INK = "var(--ink)", AX = "var(--ax)";
const esc = s => String(s).replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
const odds = o => o == null ? "" : (o > 0 ? "+" : "−") + Math.abs(o);
const amer = c => Math.round(c >= .5 ? -100 * c / (1 - c) : 100 * (1 - c) / c);
const sgn = (v, k = 1) => (v < 0 ? "−" : "+") + Math.abs(v).toFixed(k);
const pct = p => (p * 100).toFixed(1) + "%";
const n0 = v => String(+(+v).toFixed(1)).replace("-", "−");
const some = (k, w) => k + " " + w + (k === 1 ? "" : "s");
const et = (o, t) => new Intl.DateTimeFormat("en-US", {timeZone: "America/New_York", ...o}).format(new Date(t)).replace(/,/g, "").replace(/\u202f/g, " ");
const when = t => et({weekday: "long", hour: "numeric", minute: "2-digit"}, t).replace(" at ", " ");
const brief = t => et({weekday: "short", hour: "numeric", minute: "2-digit"}, t).replace(" at ", " ");
const tile = (t, c = "") => `<i class="tl ${t} ${c}" role="img" aria-label="${D.nick[t] || ""}"></i>`;
/* a photo saved in the repo has a small cut; one read from ESPN when the page was built has only the full size */
const photo = p => { const f = p.id && D.ph[p.id]; return !f ? "" : "photos/" + (f.includes(".") ? f : f + ".webp"); };
const small = p => { const f = D.ph[p.id]; return f.includes(".") ? `photos/${f});background-size:149% auto;background-position:50% 40%` : `photos/s/${f}.webp)`; };
const face = p => isS(p) || !photo(p) ? tile(p.t) : `<i class="tl k ${p.t}" role="img" aria-label="${D.nick[p.t] || ""}"><i style="background-image:url(${small(p)}"></i></i>`;
const mark = (v, name) => `<i class="bl ${v.replace(/ /g, "")}" ${name ? `role="img" aria-label="${v}" title="${v}"` : 'aria-hidden="true"'}></i>`;
const chev = '<svg class="cv" width="14" height="9" viewBox="0 0 16 9" aria-hidden="true"><path d="M1 1l7 7 7-7" fill="none" stroke="currentColor" stroke-width="2"/></svg>';
const right = '<svg class="cv" width="9" height="16" viewBox="0 0 9 16" aria-hidden="true"><path d="M1 1l7 7-7 7" fill="none" stroke="var(--soft)" stroke-width="2"/></svg>';
const back = '<svg width="9" height="16" viewBox="0 0 9 16" aria-hidden="true"><path d="M8 1L1 8l7 7" fill="none" stroke="currentColor" stroke-width="2"/></svg>';
const NAMES = {board: "This week", props: "Player props", ats: "Spreads"};
const term = () => wideQ.matches && S.tab !== "props";                              // a list with the open pick beside it
const FROM = {props: "Player props", mix: "Props mix", ats: "Spreads", outliers: "Outliers"};
const SAVED = when(D.end * 1e3);
const COLS = `<p>Edge on a prop is the model's chance minus the chance the price needs. On a spread it is how many points better the best line is than ours.</p><p>Move is the change since the first price we saved at that sportsbook. Green means the market moved toward the pick.</p><p>Prices were saved ${SAVED} ET.</p>`;
const NOTE = {
  board: `<p>Line is the market's spread. Ours is our rating's. It is green where the best price beats ours and the game is marked Bet Now, Wait or Monitor.</p><p>On a prop the yellow mark is the chance the price needs, and the bar runs from there to the model's chance. Green is a price below the model's chance.</p><p>None of these picks has passed a test on new games. Each one is what a tracker's own rules recorded, and none is a recommendation.</p>${COLS}`,
  props: "<p>These picks have not passed a test on new games. The record uses the DraftKings price saved with each pick, 1 unit each.</p>",
  ats: `<p>In the list, the yellow mark is the best line you can get, and the bar runs from there to ours. The thin marks are 3 and 7, the margins games land on most.</p><p>These sides have not passed a test on new games, and none is a recommendation. Our rating did not beat closing spreads from 2022 to 2025.</p>${COLS}`};
const S = {tab: "board", view: "", inj: false, g: "", from: "", back: null, sort: "time", pick: null, book: "", hi: false, week: 0, weeks: false, rest: false, by: "label", rw: 0};
const color = v => v > 0 ? "u" : v < 0 ? "d" : "s";

/* the stadium. It stands on the Props mix page, which puts it in place (more.js) */
const dome = window.BOWL && BOWL(D.mix, calm, sgn);

/* ---- every pick, ready to show ---- */
const isS = p => p.fair != null;
function prep(p) {
  const s = isS(p);
  const h = Object.entries(p.h).filter(q => q[1].length);
  /* the move is read at one sportsbook, so it never compares two different ones */
  const base = p.h[p.v] && p.h[p.v].length > 1 ? p.v : p.h.DraftKings && p.h.DraftKings.length > 1 ? "DraftKings" : (h.filter(q => q[1].length > 1).sort((a, b) => b[1].length - a[1].length)[0] || [""])[0];
  p.base = s ? "Market" : base;
  const b = p.h[p.base] || [];
  p.move = b.length > 1 ? s ? Math.round((b[0][1] - b[b.length - 1][1]) * 10) / 10 + 0 : Math.round((b[b.length - 1][1] - b[0][1]) * 1000) / 10 + 0 : null;
  p.m = p.m || "Model";
  p.edge = s ? p.gap : Math.round(p.p * 1000) / 10 - Math.round(p.be * 1000) / 10;
  p.unit = s ? " pts" : "%";
}
const ALL = new Map([...D.picks, ...D.spreads].map(p => [p.key, p]));
ALL.forEach(prep); D.props.open.forEach(p => p.edge === undefined && prep(p));
D.games.forEach(g => { g.p = g.p.map(k => ALL.get(k)); });
const mvT = p => p.move == null ? "" : p.move === 0 ? "0.0" : sgn(p.move);
const edT = p => p.edge == null ? "" : sgn(p.edge) + p.unit;
const eg = (p, c = "") => p.edge == null ? "" : `<span class="${c} eg ${p.edge < 0 ? "d" : ""}" style="--a:${Math.min(.42, .14 + Math.max(0, p.edge) / (isS(p) ? 9 : 14) * .28).toFixed(2)}">${edT(p)}</span>`;
const val = p => S.sort === "move" ? `<span class="${color(p.move)}">${p.move == null ? "–" : mvT(p) + p.unit}</span>` : eg(p);

const info = (html, label = "Unvalidated") => `<div class="un"><button type="button" data-tip aria-expanded="false" ${label ? "" : 'aria-label="About this number"'}>${label}<i aria-hidden="true">i</i></button><div class="tip" hidden>${html}</div></div>`;
const glass = '<svg width="19" height="19" viewBox="0 0 20 20" aria-hidden="true"><path d="M8.5 1.5a7 7 0 100 14 7 7 0 000-14zM13.7 13.7l5 5" fill="none" stroke="currentColor" stroke-width="2"/></svg>';
const head = t => wideQ.matches ? `<h1 tabindex="-1" class="sr">${NAMES[t]}</h1>` : `<div class="hd"><h1 tabindex="-1">${NAMES[t]}</h1><div class="hr"><button type="button" class="fi" data-search aria-label="Search">${glass}</button>${info(NOTE[t])}</div></div>`;

function spark(p) {
  const h = (p.h[p.base] || []).map(q => [q[0], isS(p) ? -q[1] : q[1]]);
  if (h.length < 2) return "<span></span>";
  const W = 84, H = 28, t0 = h[0][0], t1 = h[h.length - 1][0], v = h.map(q => q[1]), mid = (Math.max(...v) + Math.min(...v)) / 2, sp = Math.max(Math.max(...v) - Math.min(...v), isS(p) ? 1 : .02), y = q => H / 2 - (q - mid) / sp * (H - 8), x = t => 1 + (t - t0) / (t1 - t0) * (W - 5);
  let d = `M${x(t0)} ${y(v[0]).toFixed(1)}`; h.slice(1).forEach(q => { d += `H${x(q[0]).toFixed(1)}V${y(q[1]).toFixed(1)}`; }); d += "h4";
  const c = p.move > 0 ? UP : p.move < 0 ? DN : AX;
  return `<svg class="sp" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true"><path d="${d}V${H}H1Z" fill="url(#${p.move > 0 ? "sg" : p.move < 0 ? "sr" : "sn"})"/><path d="${d}" fill="none" stroke="${c}" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>`;
}
/* the one bar for "how far is ours from what has to be beaten": yellow in the middle, green past it, red short of it */
const gapBar = (gap, full, say, ticks = "") => { const w = Math.min(50, Math.abs(gap) / full * 50); return `<span class="tr" role="img" aria-label="${say}">${ticks}<i class="${gap < 0 ? "d" : "u"}" style="left:${(gap < 0 ? 50 - w : 50).toFixed(1)}%;width:${w.toFixed(1)}%"></i><i class="z" style="left:50%"></i></span>`; };
const propBar = p => `<span class="gt">${gapBar(p.p - p.be, .15, `The price needs ${pct(p.be)}, ${p.m} says ${pct(p.p)}`)}</span>`;
const reach = p => p.best == null ? "<span></span>" : `<span class="gt"><em>Ours <b>${sgn(p.fair)}</b></em>${gapBar(p.edge, 7, `Best line ${sgn(p.best)}, our line ${sgn(p.fair)}`, [-7, -3, 3, 7].map(v => p.best - v).filter(v => v && Math.abs(v) < 7).map(v => `<i class="tick" style="left:${(50 + v / 14 * 100).toFixed(1)}%"></i>`).join(""))}</span>`;
const row = (p, d) => `<button type="button" class="r" data-pick="${p.key}" ${term() && cur() && cur().key === p.key ? 'aria-current="true"' : ""}>${face(p)}<span class="n"><b>${esc(p.n)}</b><span>${esc(d || p.d || p.lab)}${p.f.map(f => `<span class="w">${esc(f)}</span>`).join("")}</span></span>${S.tab === "ats" && isS(p) ? reach(p) : spark(p)}`
  + `<span class="q"><b>${p.v ? mark(p.v, 1) : ""} ${odds(p.o)}</b>${val(p)}</span><b class="c">${odds(p.o)}</b><span class="bk">${p.v ? mark(p.v, 1) : ""}</span><span class="c ${color(p.move)}">${mvT(p)}</span>${eg(p, "c")}</button>`;
const th = () => wideQ.matches ? `<div class="th"><div class="l">Pick</div><span></span><span class="c">${S.tab === "ats" ? "Gap" : "Trend"}</span><span class="c">Price</span><span class="c">Sportsbook</span><span class="c">Move</span><span class="c">Edge</span></div>` : "";

/* ---- this week ---- */
const left = t => { const m = Math.floor((new Date(t) - Date.now()) / 6e4), d = Math.floor(m / 1440), h = Math.floor(m / 60) % 24; return m <= 0 ? "Kicked off" : d ? `in ${d}d ${h}h` : h ? `in ${h}h ${m % 60}m` : `in ${m}m`; };
const names = g => { const [a, h] = g.split("-"); return `${D.nick[a]} at ${D.nick[h]}`; };
const HAS = {both: p => p.both, props: p => p.src.props, mix: p => p.src.mix, ats: p => p.src.ats, outliers: p => p.src.outliers};
const shown = () => D.games.filter(g => !S.g || g.id === S.g).map(g => ({...g, p: g.p.filter(p => !S.from || HAS[S.from](p))}));
function order() {
  const gs = shown(), all = gs.flatMap(g => g.p), on = all.filter(p => !p.hi || S.hi), k = S.sort;
  if (k === "time") return gs.map(g => ({t: names(g.id), at: g.at, p: g.p.filter(p => !p.hi || S.hi)})).filter(g => g.p.length);
  const by = (a, b) => (b[k] == null ? -1e9 : b[k]) - (a[k] == null ? -1e9 : a[k]);
  return [{t: "Spreads", p: on.filter(isS).sort(by)}, {t: "Player props", p: on.filter(p => !isS(p)).sort(by)}].filter(g => g.p.length);
}
/* one game's sides: the spread, then its props. A prop whose price is too high for the model is folded away once a game has six or more */
function sidesOf(g) {
  const q = D.games.find(x => x.id === g), l = (q ? q.p : []).filter(p => !isS(p) && (!S.from || HAS[S.from](p))), few = l.length < 6, s = !S.from || S.from === "ats" ? D.spreads.find(p => p.g === g) : null;
  return {s, open: l.filter(p => few || !p.hi), high: few ? [] : l.filter(p => p.hi)};
}
const chosen = () => S.g || (D.games[0] || {}).id;
const inGame = () => { const q = sidesOf(chosen()); return [...q.s ? [q.s] : [], ...q.open, ...S.hi ? q.high : []]; };
const list = () => S.tab === "board" ? S.view || S.back ? order().flatMap(g => g.p) : inGame() : S.tab === "ats" ? groups().flatMap(g => g[1]) : D.props.open;
const cur = () => { const l = list(); return S.pick ? l.find(p => p.key === S.pick) || every(S.pick) || l[0] : S.tab === "board" ? null : l[0]; };
const every = k => S.tab === "ats" ? D.spreads.find(p => p.key === k) : S.tab === "board" ? ALL.get(k) || D.picks.find(p => p.src.props === k) : D.props.open.find(p => p.key === k);
function strip() { return `<div class="gs ${S.g ? "" : "no"}" role="group" aria-label="Game"><button type="button" data-game="" aria-pressed="${!S.g}">All</button>${D.games.map(g => { const [a, h] = g.id.split("-"); return `<button type="button" data-game="${g.id}" aria-pressed="${S.g === g.id}" aria-label="${names(g.id)}, ${when(g.at)}">${tile(a)}${tile(h)}</button>`; }).join("")}</div>`; }
const BK = ["DraftKings", "FanDuel", "Novig", "Kalshi", "Polymarket US"];
const cost = o => o < 0 ? -o / (100 - o) : 100 / (100 + o);
const l5 = p => { const v = (p.last || []).map(q => q[2]), top = Math.max(...v, p.l || 1); return `<span class="l5">${v.map(q => `<i class="${(p.s === "over" ? q > p.l : q < p.l) ? "u" : ""}" style="height:${Math.max(2, q / top * 28).toFixed(0)}px"></i>`).join("")}</span>`; };
function line(p) {
  const s = isS(p), px = p.px.length ? p.px : p.o == null ? [] : [[p.v, p.o]];
  const cell = v => { const q = px.find(z => z[0] === v); if (!q) return "<span></span>"; const ok = s ? p.edge > 0 : cost(q[1]) < p.p, top = q[0] === p.v; return `<span class="${top ? "b" + (ok ? " g" : "") : ok ? "" : "x"}">${s ? `<span>${q[1]}<em>${odds(q[2])}</em></span>` : odds(q[1])}</span>`; };
  return `<button type="button" class="o" data-pick="${p.key}"><span>${face(p)}<span class="n"><b>${esc(p.n)}</b><span>${esc(p.d || p.lab)}</span></span></span>${l5(p)}${BK.map(cell).join("")}<span class="${color(p.move)}">${mvT(p)}</span><span>${s ? sgn(p.fair) : odds(amer(p.p))}</span><span class="${color(p.edge)}">${edT(p)}</span></button>`;
}
const HV = [["", "Games"], ["prices", "All prices"], ["map", "Heat map"]];
const shade = m => { const a = Math.min(1, Math.abs(m || 0) / 4), k = Math.round((m ? .3 : 0) * 100 + a * 70); return `color-mix(in oklab,${m > 0 ? "#107347" : "#bb3a40"} ${k}%,var(--tile))`; };
const mapped = () => shown().flatMap(g => g.p).filter(p => !isS(p) && p.edge > 0).sort((a, b) => b.edge - a.edge);
const mapView = () => `<div class="ky"><span>Bigger tile, bigger edge</span><span><i style="background:${shade(4)}"></i>Moved toward the pick</span><span><i style="background:${shade(-4)}"></i>Away</span></div><div id="map"></div>`;
/* squarified treemap */
function squares(v, X, Y, W, H) {
  const out = [], tot = v.reduce((a, b) => a + b, 0), k = W * H / tot; let i = 0;
  while (i < v.length) {
    const side = Math.min(W, H), worst = r => { const s = r.reduce((a, b) => a + b, 0); return Math.max(side * side * Math.max(...r) / (s * s), s * s / (side * side * Math.min(...r))); };
    let row = [v[i] * k]; while (i + row.length < v.length && worst([...row, v[i + row.length] * k]) <= worst(row)) row.push(v[i + row.length] * k);
    const s = row.reduce((a, b) => a + b, 0), th = s / side; let o = 0;
    row.forEach(a => { const l = a / th; out.push(W >= H ? [X, Y + o, th, l] : [X + o, Y, l, th]); o += l; });
    if (W >= H) { X += th; W -= th; } else { Y += th; H -= th; }
    i += row.length;
  }
  return out;
}
function drawMap() {
  const box = document.getElementById("map"); if (!box) return;
  const ps = mapped(); if (!ps.length) { box.innerHTML = '<p class="nt">No prop here is priced below the model.</p>'; return; }
  if (!wideQ.matches) box.style.height = Math.max(240, Math.min(1180, ps.length * 70)) + "px";
  const R = squares(ps.map(p => p.edge + (wideQ.matches ? 1.2 : 2.6)), 0, 0, box.clientWidth, box.clientHeight);
  box.innerHTML = ps.map((p, i) => { const [x, y, w, h] = R[i]; let f = Math.max(13, Math.min(30, Math.min(w / 6.6, h / 4.4))), ph = Math.min(h - f * 2.5 - 26, w / 1.2, h * .72), wideT = h > 70 && w - h * .78 > 100 && ph < 90, big = ph > 62 || wideT, sm = h < 70, short = p.n.replace(/ (Jr\.|Sr\.|I{2,3}|IV)$/, ""), room = w - 20, name = short.length * f * .57 < room ? short : short.split(" ").slice(1).join(" ") || short;
    f = Math.max(13, Math.min(f, (w - (w < 90 ? 15 : 24)) / (name.length * .6)));
    return `<button type="button" data-pick="${p.key}" aria-label="${esc(p.n)}, ${esc(p.d)}, ${edT(p)} edge" style="--i:${i};--p:${w < 90 ? "6px 7px" : "9px 11px"};background-image:linear-gradient(160deg,rgb(255 255 255/.1),transparent 45%,rgb(0 0 0/.26));--h:${Math.round(wideT ? h * .78 : ph)}px;--f:${f.toFixed(1)}px;left:${(x + 1.5).toFixed(1)}px;top:${(y + 1.5).toFixed(1)}px;width:${(w - 3).toFixed(1)}px;height:${(h - 3).toFixed(1)}px;background-color:${shade(p.move)}">${big && photo(p) ? `<img src="${photo(p)}" alt="">` : ""}<b>${esc(name)}</b>${sm ? "" : `<span>${esc(w < (wideT ? 250 : 160) ? p.d.replace(/ (receptions|rush|completions).*/, "") : p.d)}</span>`}<span class="e">${edT(p)}</span></button>`; }).join("");
}
/* anything that stays on screen slides to its new place */
function flip(f) {
  const q = () => [...main.querySelectorAll("#list [data-pick]")], a = new Map(q().map(e => [e.dataset.pick, e.getBoundingClientRect()]));
  f(); if (calm.matches) return;
  q().forEach(e => { const o = a.get(e.dataset.pick), n = e.getBoundingClientRect(); if (n.top > innerHeight + 200) return; if (!o) { e.animate([{opacity: 0}, {opacity: 1}], {duration: 260}); return; } const dx = o.left - n.left, dy = o.top - n.top; if (dx || dy || Math.abs(o.width - n.width) > 1) e.animate([{transformOrigin: "0 0", transform: `translate(${dx}px,${Math.max(-220, Math.min(220, dy))}px) scale(${e.closest("#map") ? o.width / n.width : 1},${e.closest("#map") ? o.height / n.height : 1})`}, {transformOrigin: "0 0", transform: "none"}], {duration: 420, easing: "cubic-bezier(.2,.8,.2,1)"}); });
}
const KINDS = [["", "All trackers"], ["both", "Both checks"], ["props", "Player props"], ["mix", "Props mix"], ["ats", "Spreads"], ["outliers", "Outliers"]];
const views = () => { const all = D.games.flatMap(g => g.p), n = k => k ? all.filter(HAS[k]).length : all.length, ks = KINDS.filter(([k]) => n(k)); return `<div class="vw"><div role="group" aria-label="View">${HV.map(([k, n]) => `<button type="button" data-view="${k}" aria-pressed="${S.view === k}">${n}</button>`).join("")}</div>${ks.length > 2 ? `<select aria-label="Tracker" id="from">${ks.map(([k, t]) => `<option value="${k}" ${S.from === k ? "selected" : ""}>${t}</option>`).join("")}</select>` : ""}</div>`; };
function grid() {
  const b = (k, t) => `<button type="button" data-sort="${k}" aria-pressed="${S.sort === k}">${t}</button>`;
  if (!list().length) return '<p class="nt">No tracker has a side here.</p>';
  return `<div class="ap"><div class="t"><div class="o oh"><span>${b("time", "Kickoff")}${b("edge", "Edge")}${b("move", "Move")}</span><span class="l5" style="align-items:center">Last five</span>${BK.map(v => `<span>${mark(v, !wideQ.matches)}${wideQ.matches ? " " + v : ""}</span>`).join("")}<span>Move</span><span>Ours</span><span>Edge</span></div>${order().map(g => g.p.map(line).join("")).join("")}</div></div>`;
}
function table() {
  const k = shown().flatMap(g => g.p).filter(p => p.hi).length;
  return S.view === "map" ? mapView() : grid() + (k ? `<button type="button" class="mo" data-hi aria-expanded="${S.hi}"><span>${S.hi ? "Hide" : "Show"} ${k} where the price is too high</span>${chev}</button>` : "");
}
const none = () => '<p class="nt">No tracker has a side for a game still to come. Runs are started by hand before each game window.</p>';

/* the games: two teams, the market's line and ours, and a face for every player with a price below the model's chance */
const market = s => { const h = s.h.Market || []; return h.length ? h[h.length - 1][1] : s.best; };
const liked = s => SHOWN.includes(s.lab) && s.edge > 0;
function card(g) {
  const [a, h] = g.id.split("-"), s = D.spreads.find(p => p.g === g.id), at = v => v == null ? "–" : Math.abs(v) < .05 ? "Even" : sgn(v), seen = new Set(), q = sidesOf(g.id).open.filter(p => p.edge > 0 && p.id && !seen.has(p.id) && seen.add(p.id)), n = q.length > 7 ? 6 : 7;
  const side_ = t => { const m = s ? market(s) : null, k = s && s.t === t ? 1 : -1; return `<span class="team">${tile(t)}<span><b>${D.nick[t]}</b> ${recT(t)}</span><span>${m == null ? "–" : at(m * k)}</span><span class="cell ${s && s.t === t && liked(s) ? "g" : ""}">${s ? at(s.fair * k) : "–"}</span></span>`; };
  return `<button type="button" class="card" data-at="${g.id}" aria-pressed="${wideQ.matches && g.id === chosen()}"><span class="cap"><span>${brief(g.at)}</span><span>Line</span><span>Ours</span></span>${side_(a)}${side_(h)}<span class="crew">${q.slice(0, n).map(face).join("")}${q.length > n ? `<b>+${q.length - n}</b>` : ""}</span></button>`;
}
const gameAt = g => (D.games.find(q => q.id === g) || D.spreads.find(q => q.g === g) || {}).at;
const match = id => { const [a, h] = id.split("-"), one = t => `<div>${tile(t)}<h2>${D.nick[t]}</h2><span>${recT(t)}</span></div>`; return `<div class="mu ${a}" style="--a:var(--tc)"><div class="mu2 ${h}">${one(a)}<b>${brief(gameAt(id))}</b>${one(h)}</div></div>`; };
/* where the market's line and ours fall, from the away team by 10 to the home team by 10 */
function ruler(s) {
  const m = market(s); if (m == null) return "";
  const [a, h] = s.g.split("-"), w = s.t === h ? -1 : 1, x = v => 50 + Math.max(-10, Math.min(10, v)) * 5, L = x(m * w), O = x(s.fair * w), c = liked(s) ? "var(--up)" : INK, say = v => Math.abs(v) < .05 ? "Even" : `${D.nick[v > 0 ? h : a]} by ${n0(Math.abs(v))}`;
  return `<div class="rul" role="img" aria-label="Line: ${say(m * w)}. Ours: ${say(s.fair * w)}"><div></div>${[-10, -7, -3, 0, 3, 7, 10].map(v => `<i style="left:${x(v)}%"></i><span style="left:${x(v)}%">${v ? Math.abs(v) : "Even"}</span>`).join("")}<i class="g" style="left:${Math.min(L, O).toFixed(1)}%;width:${Math.abs(L - O).toFixed(1)}%;background:${c}"></i><i class="m" style="left:${L.toFixed(1)}%"></i><i class="o2" style="left:${O.toFixed(1)}%;background:${c}"></i><span class="la" style="left:${L.toFixed(1)}%;transform:translateX(-${L.toFixed(0)}%)">Line <b>${say(m * w)}</b></span><span class="lo" style="left:${O.toFixed(1)}%;color:${c};transform:translateX(-${O.toFixed(0)}%)">Ours <b>${say(s.fair * w)}</b></span></div>`;
}
const gRow = p => { const s = isS(p), ok = s ? liked(p) : p.edge > 0; return `<button type="button" class="gr" data-pick="${p.key}">${face(p)}<span class="n"><b>${esc(p.n)}</b><span>${esc(s ? p.lab : p.d)}${p.f.map(f => `<span class="w">${esc(f)}</span>`).join("")}</span></span><span class="p">${p.v ? mark(p.v, 1) : ""}<span>${odds(p.o)}</span></span>${s ? `<span class="${ok ? "u" : "s"}">${edT(p)}</span>` : propBar(p)}<span class="cell ${ok ? "g" : ""}">${s ? sgn(p.fair) : pct(p.p)}</span></button>`; };
function game(g) {
  const q = sidesOf(g), l = [...q.s ? [q.s] : [], ...q.open], s = D.spreads.find(p => p.g === g);
  return match(g) + (s ? ruler(s) : "") + (l.length ? `<div class="gr grh"><span>Side</span><span>Price</span><span>Gap</span><span>Ours</span></div>${l.map(gRow).join("")}` : '<p class="nt">No tracker has a side here.</p>')
    + (q.high.length ? `${S.hi ? q.high.map(gRow).join("") : ""}<button type="button" class="mo" data-hi aria-expanded="${S.hi}"><span>${S.hi ? "Hide" : "Show"} ${q.high.length} where the price is too high</span>${chev}</button>` : "") + hurt(g);
}
/* the Props mix season, one bar a week. It opens the page the stadium is on */
function season() {
  const w = D.mix.filter(q => q.W + q.L); if (!w.length) return "";
  const k = z => w.reduce((a, q) => a + q[z], 0), m = Math.max(...w.map(q => Math.abs(q.u)), 1), W = 440, b = W / Math.max(w.length, 5), y = 70, h = v => Math.max(1, Math.abs(v) / m * 48);
  return `<a class="blk sea" href="#mix"><h2>Props mix season${right}</h2><div class="fig"><b class="big ${color(k("u"))}">${sgn(k("u"), 2)}</b><b>units</b><span>${k("W")}–${k("L")}</span></div><svg viewBox="0 0 ${W} 156" role="img" aria-label="Units by week: ${w.map(q => `week ${q.w} ${sgn(q.u)}`).join(", ")}"><path d="M0 ${y}H${W}" stroke="${AX}"/>${w.map((q, i) => `<rect x="${(i * b + 8).toFixed(1)}" width="${(b - 16).toFixed(1)}" y="${(q.u > 0 ? y - h(q.u) : y).toFixed(1)}" height="${h(q.u).toFixed(1)}" fill="${q.u > 0 ? UP : DN}"/><text x="${(i * b + b / 2).toFixed(1)}" y="${(q.u > 0 ? y - h(q.u) - 6 : y + h(q.u) + 16).toFixed(1)}">${sgn(q.u)}</text><text class="s" x="${(i * b + b / 2).toFixed(1)}" y="150">${i ? q.w : "Week " + q.w}</text>`).join("")}</svg></a>`;
}
const beside = () => S.pick ? sheet(cur()) : game(chosen());
const board = () => head("board") + (!D.games.length ? none() : views() + (S.view ? `${strip()}<div class="blk" id="list">${table()}</div>` : `<div class="split"><div class="cards">${D.games.map(card).join("")}</div>${wideQ.matches ? `<aside aria-label="Chosen game"><div class="blk" id="one">${beside()}</div>${season()}</aside>` : season()}</div>`));

/* ---- one pick ---- */
const WORDS = ["", "Last game", "Last two games", "Last three games", "Last four games", "Last five games"];
function last(p) {
  const v = p.last.map(q => q[2]);
  if (!v.length) return "";
  const top = Math.max(...v, p.l) * 1.12, H = 120, win = q => p.s === "over" ? q > p.l : q < p.l;
  return `<div class="sec"><div class="sh"><h2>${WORDS[v.length]}</h2></div><div class="ch" role="img" aria-label="${WORDS[v.length]}, oldest first: ${v.map(n0).join(", ")}. The line is ${p.l}.">`
    + p.last.map(([w, o, q], k) => { const px = Math.max(3, q / top * H); return `<div class="${win(q) ? "w" : ""}"><i style="--k:${k};height:${px.toFixed(1)}px"><em class="${px > 34 ? "" : "hi"}">${n0(q)}</em></i>${tile(o)}</div>`; }).join("") + `<s style="bottom:${(34 + p.l / top * H).toFixed(1)}px"><b>${p.l}</b></s></div></div>`;
}
const pickBook = p => isS(p) ? "Market" : p.h[S.book] ? S.book : p.base || p.v;
const recT = t => { const [w, l, d] = D.rec[t] || []; return w == null ? "" : `${w}–${l}${d ? "–" + d : ""}`; };
const COL = {Out: "d", "Injured Reserve": "d", Doubtful: "w", Questionable: "s"};
function hurt(id) {
  if (!D.injt) return "";
  const but = `<button type="button" class="mo" data-inj aria-expanded="${S.inj}"><span>${S.inj ? "Hide" : "Show"} injuries</span>${chev}</button>`;
  return but + (!S.inj ? "" : `<div class="ij">${id.split("-").map(t => `<div><h3>${tile(t)}${D.nick[t]}</h3><ul>${(D.inj[t] || []).map(q => `<li><b>${esc(q[0])} <span class="s">${esc(q[1])}</span></b><span class="${COL[q[2]]}">${esc(q[2])}</span></li>`).join("") || '<li class="s">None listed</li>'}</ul></div>`).join("")}</div><p class="nt">ESPN, ${brief(D.injt)}</p>`);
}
const rolled = t => `<span aria-hidden="true">${[...t].map((c, i) => /\d/.test(c) ? digit(+c, "in") : `<span>${c}</span>`).join("")}</span>`;
function title(p) {
  const vb = pickBook(p), h = p.h[vb] || [], t0 = h.length ? brief(h[0][0] * 1e3) : "", s = isS(p);
  const mv = h.length > 1 ? s ? h[0][1] - h[h.length - 1][1] : (h[h.length - 1][1] - h[0][1]) * 100 : null, r = mv == null ? 0 : Math.round(mv * 10) / 10 + 0;
  const say = mv == null ? "One saved price so far" : r === 0 ? `No move ${s ? "in the market" : "at " + vb} since ${t0}` : `<b class="${color(r)}">${sgn(r)}${p.unit}</b> ${s ? "in the market" : "at " + vb} since ${t0}`;
  const at_ = `${mark(p.v || "")} ${esc(p.v)}`, num = s ? sgn(p.best || 0) : odds(p.o), pr = p.best === null ? "" : `<div class="pr"><b class="big" aria-label="${num}">${rolled(num)}</b><span class="s">${s ? odds(p.o) + " at " : ""}${at_}</span></div>`, fl = p.f.map(f => ` <span class="w">${esc(f)}</span>`).join("");
  if (s) return match(p.g) + ruler(p) + `<div class="ti"><div><h2>${esc(p.n)}</h2><p>${esc(p.lab)}, ${brief(p.at)}${fl}</p></div></div>${pr}<p class="mv" id="mv">${say}</p>`;
  return `<div class="he ${p.t} ${photo(p) ? "" : "np"}" style="background:none"><div class="sl"><i class="${p.t}"></i></div>${photo(p) ? `<img src="${photo(p)}" alt="" width="440" height="320">` : ""}<h2>${esc(p.n)}</h2><p>${esc(p.d)}<br>${brief(p.at)}${fl}</p>${pr}</div><p class="mv" id="mv">${say}</p>`;
}
const stats = p => isS(p) ? [["Best line", p.best == null ? "–" : sgn(p.best)], ["Our line", sgn(p.fair)], ["Edge", `<span class="${color(p.edge)}">${edT(p)}</span>`]] : [["Price needs", pct(p.be)], [p.m + " says", pct(p.p)], ["Edge", `<span class="${color(p.edge)}">${edT(p)}</span>`]];
const hundred = p => { const a = Math.round(p.be * 100), b = Math.round(p.p * 100), lo = Math.min(a, b), hi = Math.max(a, b); return `<div class="hu" role="img" aria-label="Out of 100, the price needs ${a} wins and ${p.m} says ${b}">${Array.from({length: 100}, (_, i) => `<i class="${i < lo ? "n" : i < hi ? b > a ? "g" : "b" : ""}"></i>`).join("")}</div>`; };
function center(p) {
  return title(p) + `<div class="pc" id="pc" role="img" aria-label="${isS(p) ? "Market spread" : "Price"} over time against ${isS(p) ? "our line" : p.m + "'s price"}"></div>${isS(p) ? "" : hundred(p)}<div class="st">${stats(p).map(q => `<div><span>${q[0]}</span><b>${q[1]}</b></div>`).join("")}</div>`
    + both(p) + (p.qb ? `<p class="nt w">${esc(p.qb)}</p>` : "");
}
function depth(p) {
  if (!p.b.length) return "";
  let sum = 0; const rows = p.b.map(q => [q[0], q[1], sum += q[1]]), k = rows.filter(q => q[0] < p.p).length, fair = `<li class="fair">${p.m} ${odds(amer(p.p))}</li>`;
  return `<div class="sec"><div class="sh"><h2>Novig order book</h2><span>${brief(p.bt * 1e3)}</span></div><ul class="ob">${rows.map((q, i) => (i === k ? fair : "") + `<li class="${q[0] < p.p ? "" : "x"}"><i style="--k:${i};width:${(q[2] / sum * 100).toFixed(1)}%"></i><b>${odds(amer(q[0]))}</b><span>$${Math.round(q[1]).toLocaleString("en-US")}</span></li>`).join("")}${k === rows.length ? fair : ""}</ul></div>`;
}
function books(p) {
  if (isS(p)) return p.px.length ? `<div class="sec"><div class="sh"><h2>Sportsbooks</h2><span>${brief(D.spriced * 1e3)}</span></div><ul class="ob">${p.px.map(q => `<li><span>${mark(q[0])}&ensp;${esc(q[0])}</span><b>${q[1]} at ${odds(q[2])}</b></li>`).join("")}</ul></div>` : "";
  const px = p.px.length ? p.px : [[p.v, p.o]], be = o => o < 0 ? -o / (100 - o) : 100 / (100 + o), k = px.filter(q => be(q[1]) < p.p).length, fair = `<li class="fair">${p.m} ${odds(amer(p.p))}</li>`, on = pickBook(p);
  return `<div class="sec"><div class="sh"><h2>Sportsbooks</h2><span>${brief(D.end * 1e3)}</span></div><ul class="ob">${px.map((q, i) => (i === k ? fair : "") + `<li style="padding:0">${p.h[q[0]] ? `<button type="button" data-book="${esc(q[0])}" aria-pressed="${on === q[0]}" class="${i < k ? "" : "x"}">` : '<button type="button" disabled>'}<span>${mark(q[0])}&ensp;${esc(q[0])}</span><b>${odds(q[1])}</b></button></li>`).join("")}${k === px.length ? fair : ""}</ul></div>`;
}
const both = p => { const o = isS(p) ? null : (S.tab === "props" ? D.games.flatMap(g => g.p) : D.props.open).find(q => q.k === p.k), a = S.tab === "props" ? p : o, b = S.tab === "props" ? o : p; return o && Math.abs(o.p - p.p) > .02 ? `<p class="nt w">The two models disagree: Player props says ${pct(a.p)}, Props mix says ${pct(b.p)}.</p>` : ""; };
/* the tracker's own page of details: why it was picked, the news on it and what else was recorded */
const from = p => `<div class="fr2">${Object.entries(p.src).map(([s, id]) => `<button type="button" class="ln" data-open="${id}">${FROM[s]} details${right}</button>`).join("")}</div>`;
const also = p => { if (S.tab === "board") return ""; const g = D.games.find(q => q.id === p.g), l = g ? g.p.filter(q => !isS(q) && !q.hi) : []; return l.length ? `<div class="sec"><div class="sh"><h2>Player props in this game</h2></div>${l.map(q => row(q)).join("")}</div>` : ""; };
const panes = p => { const season = S.tab === "ats" ? byLabel() + overTime() : ""; return p ? `<div id="mid">${center(p)}${isS(p) ? also(p) + hurt(p.g) : last(p)}</div><div id="rt">${depth(p)}${books(p)}${from(p)}${season}</div>` : `<div></div><div id="rt">${season}</div>`; };
function sheet(p) {
  const l = list(), i = l.indexOf(p);
  const to = S.tab !== "board" ? NAMES[S.tab] : S.back ? HV.find(v => v[0] === S.back.view)[1] : names(p.g);
  return `<div class="bk2"><button type="button" data-back>${back}${to}</button><h1 tabindex="-1" class="sr">${esc(p.n)}</h1><div><button type="button" data-go="-1" aria-label="Previous pick" ${i > 0 ? "" : "disabled"}><span style="transform:rotate(180deg)">${chev}</span></button><button type="button" data-go="1" aria-label="Next pick" ${i >= 0 && i < l.length - 1 ? "" : "disabled"}>${chev}</button></div></div>${center(p)}${depth(p)}${books(p)}${isS(p) ? also(p) + hurt(p.g) : last(p)}${from(p)}`;
}

/* a line chart with the level to beat, tags on the right and a crosshair */
let plots = 0;
function plot(box, o) {
  const uid = "g" + ++plots;
  const W = box.clientWidth, H = box.clientHeight, L = wideQ.matches ? 18 : 16, Rr = 64, T = 14, B = o.vol ? 92 : 26, xs = o.x, x = v => L + (v - xs[0]) / Math.max(1e-9, xs[1] - xs[0]) * (W - L - Rr);
  const vs = o.lines.flatMap(l => l.p.map(q => q[1])).concat((o.exp || []).map(q => q[1])).concat(o.level == null ? [] : [o.level]), mn = Math.min(...vs), mx = Math.max(...vs), pad = Math.max((mx - mn) * .18, o.pad), lo = mn - pad, hi = mx + pad, y = v => T + (hi - v) / (hi - lo) * (H - T - B);
  const step = p => p.map((q, i) => i ? `H${x(q[0]).toFixed(1)}V${y(q[1]).toFixed(1)}` : `M${x(q[0]).toFixed(1)} ${y(q[1]).toFixed(1)}`).join("");
  const m = o.lines.find(l => l.on), e = m && m.p[m.p.length - 1];
  let ty = m ? y(e[1]) : -99, ly = o.level == null ? -99 : y(o.level);
  if (m && o.level != null && Math.abs(ty - ly) < 23) { const c = (ty + ly) / 2, u = ty <= ly ? -1 : 1; ty = c + u * 11.5; ly = c - u * 11.5; }
  let s = o.grid(lo, hi).map(v => { const yy = y(v[0]); return `<path d="M${L} ${yy.toFixed(1)}H${W - Rr + 4}" stroke="var(--hair)"/>` + (Math.min(Math.abs(yy - ty), Math.abs(yy - ly), o.exp ? Math.abs(yy - y(o.exp[o.exp.length - 1][1])) : 99) < 19 ? "" : `<text x="${W - Rr + 12}" y="${(yy + 4.5).toFixed(1)}">${v[1]}</text>`); }).join("");
  s += o.ticks.map((t, i) => `<text x="${x(t[0]).toFixed(1)}" y="${H - 6}" text-anchor="${i === o.ticks.length - 1 ? "end" : "start"}">${i && W < 260 ? t[1].replace("Week ", "") : t[1]}</text>`).join("");
  if (o.vol && o.volName) s += `<text x="${(L + (W - L - Rr) / 2).toFixed(1)}" y="${H - 6}" text-anchor="middle">${W < 420 ? o.volShort || o.volName : o.volName}</text>`;
  if (m && o.level != null) { const g = o.good ? UP : DN, a = y(e[1]), z = y(o.level); s += `<defs><linearGradient id="${uid}p" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="${a.toFixed(1)}" y2="${z.toFixed(1)}"><stop stop-color="${g}" stop-opacity=".34"/><stop offset="1" stop-color="${g}" stop-opacity=".04"/></linearGradient></defs><path class="ar" d="${step(m.p)}V${z.toFixed(1)}H${x(m.p[0][0]).toFixed(1)}Z" fill="url(#${uid}p)"/>`; }
  o.lines.filter(l => !l.on).forEach(l => { s += `<path d="${step(l.p)}${l.p.length > 1 ? "" : "h6"}" fill="none" stroke="var(--ax)" stroke-width="2"/>`; });
  if (m && o.base != null) { const yb = y(o.base).toFixed(1), d = step(m.p), half = (id, a, b, c) => `<defs><linearGradient id="${id}g" gradientUnits="userSpaceOnUse" x1="0" x2="0" y1="${id.endsWith("above") ? T : b}" y2="${yb}"><stop stop-color="${c}" stop-opacity=".6"/><stop offset="1" stop-color="${c}" stop-opacity=".06"/></linearGradient></defs><clipPath id="${id}"><rect x="0" y="${a}" width="${W}" height="${Math.max(0, b - a)}"/></clipPath><g clip-path="url(#${id})"><path d="${d}V${yb}H${x(m.p[0][0]).toFixed(1)}Z" fill="url(#${id}g)" class="ar"/><path class="draw" pathLength="1" d="${d}" fill="none" stroke="${c}" stroke-width="2.5"/></g>`; s += `<path d="M${L} ${yb}H${W - Rr + 4}" stroke="var(--ax)"/>` + half(uid + "above", 0, +yb, UP) + half(uid + "below", +yb, H - B + 8, DN); }
  else if (m) s += `<path class="draw" pathLength="1" d="${step(m.p)}" fill="none" stroke="${m.c}" stroke-width="2.5"/>` + (o.dots ? m.p.map(q => `<rect x="${(x(q[0]) - 3.5).toFixed(1)}" y="${(y(q[1]) - 3.5).toFixed(1)}" width="7" height="7" fill="${m.c}"/>`).join("") : "");
  const tag = (yy, t, c) => `<rect x="${W - Rr + 6}" y="${(yy - 11).toFixed(1)}" width="${Rr - 8}" height="22" fill="${c}"/><text class="tg" x="${W - Rr + 12}" y="${(yy + 4.5).toFixed(1)}" style="fill:var(--bg)">${t}</text>`;
  if (o.level != null) s += `<path d="M${L} ${y(o.level).toFixed(1)}H${W - Rr + 6}" stroke="${INK}" stroke-width="2"/><text x="${L}" y="${(y(o.level) + (y(o.level) < 30 ? 18 : -7)).toFixed(1)}" style="fill:${INK};font-weight:600;paint-order:stroke;stroke:var(--bg);stroke-width:5px">${o.name}</text>` + tag(ly, o.fmt(o.level), INK);
  if (o.gap && Math.abs(y(e[1]) - y(o.level)) > 46) s += `<rect class="gapb" x="${(L + (W - L - Rr) / 2 - o.gap.length * 4.5 - 8).toFixed(1)}" y="${((y(e[1]) + y(o.level)) / 2 - 14).toFixed(1)}" width="${o.gap.length * 9 + 16}" height="28"/><text class="gap" x="${(L + (W - L - Rr) / 2).toFixed(1)}" y="${((y(e[1]) + y(o.level)) / 2 + 6).toFixed(1)}" text-anchor="middle" style="fill:${INK}">${o.gap}</text>`;
  if (o.vol) { const yv = H - 58, V = o.vol.map((v, i) => typeof v === "number" ? [i, i + 1, v] : v), mv = Math.max(...V.map(q => Math.abs(q[2]))); s += `<g class="vl"><path d="M${L} ${yv}H${W - Rr}" stroke="var(--ax)"/>${V.map(([v0, v1, v], i) => { const bw = x(v1) - x(v0), h = Math.abs(v) / mv * 26; return `<rect class="${v > 0 ? "p" : "m"}" style="--k:${i}" x="${(x(v0) + bw * .16).toFixed(1)}" y="${(v > 0 ? yv - h : yv).toFixed(1)}" width="${(bw * .68).toFixed(1)}" height="${h.toFixed(1)}" fill="${v > 0 ? UP : DN}"/>`; }).join("")}</g>`; }
  if (m) s += tag(ty, o.fmt(e[1]), m.c);
  if (m && o.mname) { const ym = y(m.p[0][1]); s += `<text x="${L}" y="${(ym + (ym > y(o.level) ? 21 : -10)).toFixed(1)}" style="fill:${m.c};font-weight:600;paint-order:stroke;stroke:var(--bg);stroke-width:5px">${o.mname}</text>`; }
  if (o.exp) { const q = o.exp[o.exp.length - 1]; s += `<path d="${o.exp.map((z, i) => (i ? "L" : "M") + x(z[0]).toFixed(1) + " " + y(z[1]).toFixed(1)).join("")}" fill="none" stroke="${EXP}" stroke-width="2" stroke-dasharray="5 5"/><text x="${(x(q[0] * .7)).toFixed(1)}" y="${(y(o.exp[Math.round((o.exp.length - 1) * .7)][1]) - 12).toFixed(1)}" text-anchor="end" style="fill:${EXP};font-weight:600">${o.expName ?? "Model expected"}</text>` + tag(y(q[1]), o.fmt(q[1]), EXP); }
  box.innerHTML = `<svg viewBox="0 0 ${W} ${H}" aria-hidden="true">${s}<g class="cr"></g></svg>`;
  if (o.logos) { let ys = o.lines.map(l => ({v: l.v, y: y(l.p[l.p.length - 1][1]), on: l.on})).sort((a, b) => a.y - b.y); ys.forEach((q, i) => { if (i && q.y - ys[i - 1].y < 20) q.y = ys[i - 1].y + 20; }); const ex = ys[ys.length - 1].y - (H - B - 4); if (ex > 0) ys.forEach(q => { q.y -= ex; }); box.insertAdjacentHTML("beforeend", ys.map(q => `<i class="bl lg ${q.v.replace(/ /g, "")}" style="left:${W - Rr - 16}px;top:${q.y.toFixed(1)}px" aria-hidden="true"></i>`).join("")); }
  if (m && !calm.matches && o.anim) box.querySelectorAll(".draw").forEach(d => { d.style.strokeDasharray = "1 1"; d.animate([{strokeDashoffset: 1}, {strokeDashoffset: 0}], {duration: o.anim, easing: "ease-out"}).onfinish = () => { d.style.strokeDasharray = ""; }; });
  const cr = box.querySelector(".cr");
  const move = ev => { if (!m) return; const px = ev.clientX - box.getBoundingClientRect().left; let b = 0; m.p.forEach((q, i) => { if (Math.abs(x(q[0]) - px) < Math.abs(x(m.p[b][0]) - px)) b = i; }); const q = m.p[b]; cr.innerHTML = `<path d="M${x(q[0]).toFixed(1)} ${T}V${H - B}" stroke="var(--soft)" stroke-dasharray="3 3"/><rect x="${(x(q[0]) - 5).toFixed(1)}" y="${(y(q[1]) - 5).toFixed(1)}" width="10" height="10" fill="${INK}"/>`; o.say(b); };
  const out = () => { cr.innerHTML = ""; o.say(-1); };
  box.onpointermove = move; box.onpointerdown = move; box.onpointerleave = out; box.onpointercancel = out; box.onpointerup = ev => { if (ev.pointerType !== "mouse") out(); };
}
function drawPick(anim = 500) {
  const box = document.getElementById("pc"), p = wideQ.matches || S.open ? cur() : null; if (!box || !p) return;
  const s = isS(p), on = pickBook(p), f = v => s ? -v : v, all = Object.entries(p.h).filter(q => q[1].length && (s || p.px.some(z => z[0] === q[0]) || q[0] === on));
  if (!all.length) { box.innerHTML = '<p class="nt">No saved prices at this line.</p>'; return; }
  const t0 = Math.min(...all.map(q => q[1][0][0])), t9 = Math.max(D.end, ...all.map(q => q[1][q[1].length - 1][0])), t1 = t9, h = p.h[on], dv = f(h[h.length - 1][1]) - f(h[0][1]), c = dv > 1e-4 ? UP : dv < -1e-4 ? DN : "var(--soft)", mvEl = document.getElementById("mv"), base = mvEl.innerHTML;
  const fmt = v => s ? (Math.abs(v) < .05 ? "0.0" : sgn(-v)) : odds(amer(v));
  const grid = (lo, hi) => { const o = [], g = s ? [1, 2, 5].find(q => (hi - lo) / q <= 6) || 10 : [.01, .02, .05, .1].find(q => (hi - lo) / q <= 6) || .2; for (let v = Math.ceil(lo / g) * g; v <= hi; v += g) o.push([v, fmt(v)]); return o; };
  const mid = (t0 + t1) / 2, ticks = t1 - t0 < 3600 ? [[t1, brief(t1 * 1e3)]] : [[t0, brief(t0 * 1e3)], [t1, brief(t1 * 1e3)]];
  plot(box, {x: [t1 - t0 < 3600 ? t1 - 36e3 : t0, t1], lines: all.map(([v, q]) => ({p: q.map(z => [z[0], f(z[1])]), on: v === on, c, v})), logos: !s, gap: p.edge ? edT(p) + " edge" : "", level: f(s ? p.fair : p.p), name: s ? "Our line" : p.m, mname: s ? "Market line" : "", good: f(h[h.length - 1][1]) < f(s ? p.fair : p.p), fmt, grid, ticks, pad: s ? .6 : .008, dots: true, anim,
    say: i => { mvEl.innerHTML = i < 0 ? base : `${brief(h[i][0] * 1e3)}, <b>${s ? sgn(h[i][1]) : odds(amer(h[i][1]))}</b> ${s ? "in the market" : "at " + on}`; }});
}

/* ---- player props ---- */
const digit = (n, cls = "") => `<span class="rl ${cls}" data-n="${n}"><span style="transform:translateY(${-n}em)">${[0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map(k => `<em>${k}</em>`).join("")}</span></span>`;
const digits = (a, b) => [...String(a)].map(q => digit(+q)).join("") + "<span>–</span>" + [...String(b)].map(q => digit(+q)).join("");
function props() {
  const P = D.props; if (!P.weeks.length && !P.open.length) return head("props") + '<p class="nt">No pick is recorded yet. The rule runs when someone starts it by hand.</p>';
  const wk = P.weeks, vis = S.weeks ? wk : wk.slice(0, 5), res = r => r === "W" ? 0 : r === "L" ? 1 : 2;
  const acc = `<div class="acc"><p class="big" id="rec">${P.W}–${P.L}${P.P ? "–" + P.P : ""}</p><div class="rt"><span id="mv"><b class="${color(P.units)}">${sgn(P.units, 2)} units${P.roi == null ? "" : `, ${sgn(P.roi)}%`}</b> this season</span>${P.eq.length ? info(`${P.lo == null ? "" : `<p>${P.lo <= 0 && P.hi >= 0 ? "Luck can explain this. " : ""}The 95% range for the true return is ${sgn(P.lo, 0)}% to ${sgn(P.hi, 0)}%, because results vary this much from week to week.</p>`}<p>The picks won ${P.won}% and the prices needed ${P.need}%.</p><p>The dashed line is what the units would be if the model's chances were right.</p>`, "") : ""}</div></div>${!P.eq.length ? "" : `<div class="pc" id="eq" style="min-height:330px" role="img" aria-label="Units won after each of ${P.eq.length} picks, ending at ${sgn(P.units, 2)}"></div>`}`;
  const open = `<div class="sec"><div class="sh"><h2>Open picks</h2></div>${P.open.length ? th() : '<p class="nt">No open pick. The rule runs when someone starts it by hand.</p>'}${P.open.map(p => row(p, wideQ.matches ? p.d + ", " + brief(p.at) : p.d)).join("")}</div>`;
  const hist = !wk.length ? "" : `<div class="sec"><div class="sh"><h2>Results</h2><button type="button" class="btn" data-play="${wk[0].w}">Replay week ${wk[0].w}</button></div>`
    + vis.map(w => `<button type="button" class="wk" data-week="${w.w}" aria-label="Week ${w.w}, ${w.W} won, ${w.L} lost, ${sgn(w.u, 2)} units"><span>Week ${w.w}</span><div>${[...w.p].sort((a, b) => res(a.r) - res(b.r)).map(p => tile(p.t, p.r === "L" ? "lo2" : "")).join("")}</div><b>${w.W}–${w.L}</b><b class="${color(w.u)}">${sgn(w.u, 2)}</b>${right}</button>`).join("")
    + (wk.length > 5 ? `<button type="button" class="mo" data-weeks aria-expanded="${S.weeks}"><span>${S.weeks ? "Show fewer" : `Show ${some(wk.length - 5, "more week")}`}</span>${chev}</button>` : "") + "</div>";
  const K = P.kinds, hi = Math.max(0, ...K.map(q => q[3])), lo = Math.min(0, ...K.map(q => q[3])), X = v => (v - lo) / (hi - lo) * 100;
  const kinds = !K.length ? "" : `<div class="sec"><div class="sh"><h2>Units by prop type</h2></div>${K.map(q => `<div class="kd"><span>${esc(q[0][0].toUpperCase() + q[0].slice(1))}</span><i style="--z:${X(0).toFixed(1)}%"><i class="${q[3] < 0 ? "d" : ""}" style="left:${X(Math.min(0, q[3])).toFixed(1)}%;width:${Math.abs(X(q[3]) - X(0)).toFixed(1)}%"></i></i><b>${q[1]}–${q[2]}</b><b class="${color(q[3])}">${sgn(q[3], 2)}</b></div>`).join("")}</div>`;
  return head("props") + (wideQ.matches ? `<div class="cols"><div>${acc}${open}</div><div>${hist}${kinds}</div></div>` : acc + open + hist + kinds);
}
function drawEq(anim = 900) {
  const box = document.getElementById("eq"); if (!box) return;
  const E = D.props.eq, pts = [[0, 0], ...E.map((q, i) => [i + 1, q[4]])], mvEl = document.getElementById("mv"), base = mvEl.innerHTML, ticks = [[0, "Week " + E[0][0]], [E.length, "Week " + E[E.length - 1][0]]];
  plot(box, {x: [0, E.length], lines: [{p: pts, on: true, c: D.props.units >= 0 ? UP : DN}], level: null, base: 0, vol: E.map(q => q[3]), volName: "Bars: each pick", volShort: "Each pick", exp: [[0, 0], ...E.map((q, i) => [i + 1, q[5]])], fmt: v => sgn(v, 2), grid: (lo, hi) => { const o = [], g = [.5, 1, 2, 5].find(q => (hi - lo) / q <= 6) || 10; for (let v = Math.ceil(lo / g) * g; v <= hi; v += g) if (Math.abs(v - D.props.units) > g * .3 && Math.abs(v - E[E.length - 1][5]) > g * .3) o.push([v, v === 0 ? "0" : sgn(v, g < 1 ? 1 : 0)]); return o; }, ticks, pad: .3, dots: false, anim,
    say: i => { const q = E[i - 1]; mvEl.innerHTML = i < 1 || !q ? base : `<b class="${color(q[3])}">${sgn(q[3], 2)}</b> ${esc(q[1])}, ${esc(q[2])}, week ${q[0]}`; }});
}

/* ---- spreads ---- */
const SHOWN = ["Bet Now", "Wait", "Monitor"];
const MEAN = {"Bet Now": "The best line is at least 1 point better than ours, crosses 3 or 7 and is at least as good as the exchanges, and both starting quarterbacks are clear.", Wait: "It meets Bet Now, but a starting quarterback is listed as questionable or worse.", Monitor: "The best line is at least 1.5 points better than ours, or 1 point across 3 or 7, but misses part of Bet Now.", "No Value": "The best line is less than 1 point better than ours, or less than 1.5 without crossing 3 or 7."};
D.spreads.sort((a, b) => (b.gap || 0) - (a.gap || 0));
const ATS = [["label", "Label"], ["at", "Kickoff"], ["edge", "Edge"], ["move", "Move"]];
const groups = () => {
  if (S.by !== "label") { const z = v => v == null ? -1e9 : v, all = D.spreads.filter(p => S.rest || SHOWN.includes(p.lab)).sort((a, b) => z(b[S.by === "at" ? "edge" : S.by]) - z(a[S.by === "at" ? "edge" : S.by]));
    return S.by !== "at" ? [["", all]].filter(g => g[1].length) : [...new Set(all.map(p => p.at))].sort().map(t => [brief(t), all.filter(p => p.at === t)]); }
  const rest = D.spreads.filter(p => !SHOWN.includes(p.lab)), l = SHOWN.map(k => [k, D.spreads.filter(p => p.lab === k)]); if (S.rest) [...new Set(rest.map(p => p.lab))].forEach(k => l.push([k, rest.filter(p => p.lab === k)])); return l.filter(g => g[1].length); };
const bars = K => { const hi = Math.max(0, ...K.map(q => q[3])), lo = Math.min(0, ...K.map(q => q[3])), X = v => (v - lo) / (hi - lo || 1) * 100; return K.map(q => `<div class="kd"><span>${esc(q[0])}</span><i style="--z:${X(0).toFixed(1)}%"><i class="${q[3] < 0 ? "d" : ""}" style="left:${X(Math.min(0, q[3])).toFixed(1)}%;width:${Math.abs(X(q[3]) - X(0)).toFixed(1)}%"></i></i><b>${q[1]}–${q[2]}${q[4] ? "–" + q[4] : ""}</b><b class="${color(q[3])}">${sgn(q[3], 2)}</b></div>`).join(""); };
const byLabel = () => { const A = D.ats; return !A || !A.labs.some(q => q[1] + q[2]) ? "" : `<div class="sec lb"><div class="sh"><h2>Units by label</h2>${info(`<p>1 unit each at the number and price recorded across five sportsbooks. No Value games are graded for reference only.</p>${A.labs.filter(q => q[5] != null).map(q => `<p>${q[0]} beat the closing line by ${sgn(q[5], 2)} points on average.</p>`).join("")}`, "")}</div>${bars(A.labs)}</div>`; };
/* finished Bet Now games by week; a week opens in place */
function weeksOf() {
  const W = new Map(); D.ats.eq.forEach(q => W.has(q[0]) ? W.get(q[0]).push(q) : W.set(q[0], [q])); if (!W.size) return "";
  const k = [...W.keys()].reverse(), vis = S.weeks ? k : k.slice(0, 5), n = (q, r) => q.filter(z => z[5] === r).length;
  return `<div class="sec"><div class="sh"><h2>Results</h2></div>${vis.map(w => { const q = W.get(w), u = q.reduce((a, z) => a + z[2], 0), P = n(q, "P"), rec = `${n(q, "W")}–${n(q, "L")}${P ? "–" + P : ""}`, on = S.rw === w; return `<button type="button" class="wk" data-rw="${w}" aria-expanded="${on}" aria-label="Week ${w}, ${rec}, ${sgn(u, 2)} units"><span>Week ${w}</span><div>${[...q].sort((a, b) => b[2] - a[2]).map(z => tile(z[4], z[5] === "L" ? "lo2" : "")).join("")}</div><b>${rec}</b><b class="${color(u)}">${sgn(u, 2)}</b>${right}</button>`
    + (on ? `<ul class="gs2">${q.map(z => `<li>${tile(z[4])}<span>${esc(z[1])}</span><b class="${color(z[2])}">${z[5] === "P" ? "Push" : sgn(z[2], 2)}</b></li>`).join("")}</ul>` : ""); }).join("")}`
    + (k.length > 5 ? `<button type="button" class="mo" data-weeks aria-expanded="${S.weeks}"><span>${S.weeks ? "Show fewer" : `Show ${some(k.length - 5, "more week")}`}</span>${chev}</button>` : "") + "</div>";
}
const overTime = () => { const A = D.ats; return !A || !A.eq.length ? "" : `<div class="sec"><div class="sh"><h2>Bet Now units</h2><span id="mv2"></span></div><div class="pc" id="eqs" role="img" aria-label="Units after each of ${A.eq.length} Bet Now games, ending at ${sgn(A.units, 2)} units"></div></div>${weeksOf()}`; };
function spreads() {
  const A = D.ats, rest = D.spreads.filter(p => !SHOWN.includes(p.lab)).length;
  if (!A) return head("ats") + '<p class="nt">No runs yet. An S1 run, started by hand, records the week\'s games.</p>';
  const acc = `<div class="acc"><p class="big">${A.W}–${A.L}${A.P ? "–" + A.P : ""}</p><div class="rt"><span><b class="${color(A.units)}">${sgn(A.units, 2)} units${A.roi == null ? "" : `, ${sgn(A.roi)}%`}</b> on Bet Now this season</span>${info(`${A.lo == null ? "" : `<p>${A.lo <= 0 && A.hi >= 0 ? "Luck can explain this. " : ""}The 95% range for the true return is ${sgn(A.lo, 0)}% to ${sgn(A.hi, 0)}%.</p>`}<p>The season test uses Bet Now games only. It needs 30 games in 10 weeks and has ${A.W + A.L + A.P} in ${A.weeks}.</p>`, "")}</div></div>`;
  const t = acc + (D.spreads.length ? `<div class="vw"><div role="group" aria-label="Sort">${ATS.map(([k, t]) => `<button type="button" data-by="${k}" aria-pressed="${S.by === k}">${t}</button>`).join("")}</div></div>` + th() : '<p class="nt">No spread is recorded for a game still to come.</p>') + groups().map(([l, ps]) => (l ? `<div class="gp">${esc(l)}${MEAN[l] ? info(`<p>${MEAN[l]}</p>`, "") : ""}</div>` : "") + ps.map(p => row(p, S.by === "label" ? brief(p.at) : p.lab)).join("")).join("")
    + (rest ? `<button type="button" class="mo" data-rest aria-expanded="${S.rest}"><span>${S.rest ? "Hide" : "Show"} ${some(rest, "game")} with no value</span>${chev}</button>` : "")
    + (wideQ.matches ? "" : overTime() + byLabel());
  return head("ats") + (wideQ.matches ? `<div class="term"><div id="list" class="gap">${t}</div>${panes(cur())}</div>` : `<div id="list" class="gap">${t}</div>`);
}
function drawSpreads(anim = 900) {
  const box = document.getElementById("eqs"); if (!box) return;
  const E = D.ats.eq, mv = document.getElementById("mv2");
  plot(box, {x: [0, E.length], lines: [{p: [[0, 0], ...E.map((q, i) => [i + 1, q[3]])], on: true, c: D.ats.units >= 0 ? UP : DN}], level: null, base: 0, vol: E.map(q => q[2]), volName: "Bars: each game", volShort: "Each game", fmt: v => sgn(v, 2), pad: .3, anim, ticks: [[0, "Week " + E[0][0]], [E.length, "Week " + E[E.length - 1][0]]],
    grid: (lo, hi) => { const o = [], g = [1, 2, 5].find(q => (hi - lo) / q <= 6) || 10; for (let v = Math.ceil(lo / g) * g; v <= hi; v += g) o.push([v, v === 0 ? "0" : sgn(v, 0)]); return o; },
    say: i => { const q = E[i - 1]; mv.innerHTML = i < 1 || !q ? "" : `<b class="${color(q[2])}">${sgn(q[2], 2)}</b> ${esc(q[1])}, week ${q[0]}`; }});
}

/* ---- replay ---- */
let R = null;
function replay() {
  const w = D.props.weeks.find(q => q.w === S.week);
  return `${wideQ.matches ? head("props") : ""}<div class="rh"><div class="hd"><h1 tabindex="-1">Week ${w.w}</h1><button type="button" class="cl" data-end>Close</button></div>`
    + `<div class="sc"><span class="big" id="score">${digit(0)}<span>–</span>${digit(0)}</span><span class="x" id="clock"></span><div class="go"><button type="button" class="btn" id="go">Play</button></div></div>`
    + `<input type="range" id="at" min="0" max="1000" value="1000" aria-label="Time in week ${w.w}"></div>`
    + `<div class="rs">${w.p.map(p => `<div class="rp"><button type="button" class="r" data-open="${p.key}">${face(p)}<span class="n"><b>${esc(p.n)}</b><span>${esc(p.d)}${p.news ? '<span class="w">News against</span>' : ""}</span></span><span class="q" style="display:block"><b class="v"></b><span class="z"></span></span></button>${p.q.length ? "<svg aria-hidden=\"true\"></svg>" : ""}</div>`).join("")}</div>`;
}
function startReplay(auto) {
  const w = D.props.weeks.find(q => q.w === S.week), seg = [];
  Object.values(w.ck).map(c => [c[0][0], c[c.length - 1][0]]).sort((a, b) => a[0] - b[0]).forEach(s => { const e = seg[seg.length - 1]; e && s[0] < e[1] + 1200 ? e[1] = Math.max(e[1], s[1]) : seg.push([...s]); });
  if (!seg.length) { const t = w.p.map(p => new Date(p.at) / 1e3); seg.push([Math.min(...t), Math.max(...t) + 12600]); }
  const len = seg.reduce((a, s) => a + s[1] - s[0], 0);
  R = {w, seg, len, u: 1, on: false, last: 0, dur: Math.min(34, Math.max(12, len / 3600 * 1.9)), score: ""};
  R.rows = w.p.map((p, k) => { const el = main.querySelectorAll(".rp")[k], o = [el.querySelector(".v"), el.querySelector(".z")]; return {p, val: o[0], state: o[1], svg: el.querySelector("svg"), key: ""}; });
  if (auto) { R.u = 0; }
  paint();
  if (auto) play(true);
}
const wallAt = u => { let s = u * R.len; for (const [a, b] of R.seg) { if (s <= b - a) return a + s; s -= b - a; } return R.seg[R.seg.length - 1][1]; };
function elapsed(p, T) {
  const c = R.w.ck[p.g];
  if (!c) { const k = new Date(p.at) / 1e3; return T < k ? -1 : R.u >= 1 || T > k + 12600 ? 1e9 : 0; }
  if (R.u >= 1 || T >= c[c.length - 1][0]) return 1e9;
  if (T < c[0][0]) return -1;
  for (let k = 1; k < c.length; k++) if (T < c[k][0]) return c[k - 1][1] + (c[k][1] - c[k - 1][1]) * (T - c[k - 1][0]) / Math.max(1, c[k][0] - c[k - 1][0]);
  return 1e9;
}
const quarter = s => { if (s >= 3600) return "Overtime"; const q = Math.floor(s / 900), r = Math.round(900 - s % 900); return `${["1st", "2nd", "3rd", "4th"][q]} quarter, ${Math.floor(r / 60)}:${String(r % 60).padStart(2, "0")} left`; };
function roll(box, a, b) {
  const want = [...String(a), "–", ...String(b)], have = [...box.children];
  if (want.length !== have.length) { box.innerHTML = digits(a, b); return; }
  want.forEach((q, k) => { const e = have[k]; if (q !== "–" && e.dataset.n !== q) { e.dataset.n = q; e.firstChild.style.transform = `translateY(${-q * 1}em)`; } });
}
function paint() {
  const T = wallAt(R.u); let W = 0, L = 0;
  R.rows.forEach(o => {
    const p = o.p, e = elapsed(p, T), done = e >= 1e9, q = p.q.filter(z => z[0] <= e), v = done ? p.a : q.length ? q[q.length - 1][1] : 0;
    const res = done ? p.r : e >= 0 && p.inc && v > p.l ? (p.s === "over" ? "W" : "L") : "";
    if (res === "W") W++; if (res === "L") L++;
    const word = {W: "Won", L: "Lost", P: "Push", V: "Void"}[res] || (e < 0 ? "Not started" : "Live"), txt = e < 0 || v == null ? "" : n0(v);
    if (o.val.textContent !== txt) o.val.textContent = txt;
    if (o.state.textContent !== word) { o.state.textContent = word; o.state.className = "z " + (res || "s"); }
    if (o.svg) draw(o, e, q, v);
  });
  const key = W + "-" + L;
  if (key !== R.score) { R.score = key; const s = document.getElementById("score"); roll(s, W, L); s.setAttribute("aria-label", `${W} won, ${L} lost`); }
  const t = when(T * 1e3), c = document.getElementById("clock"); if (c.textContent !== t) c.textContent = t;
  const a = document.getElementById("at"); a.style.setProperty("--at", R.u * 100 + "%"); a.setAttribute("aria-valuetext", t); if (document.activeElement !== a || R.on) a.value = Math.round(R.u * 1000);
}
function draw(o, e, q, v) {
  const p = o.p, W = o.svg.clientWidth || 292, H = o.svg.clientHeight || 70, c = R.w.ck[p.g], end = Math.max(3600, c ? c[c.length - 1][1] : 0, p.q[p.q.length - 1][0]);
  const all = p.q.map(z => z[1]), lo = Math.min(0, ...all), hi = Math.max(p.l * 1.62, ...all.map(z => z * 1.12)), y = z => H - 2 - (z - lo) / (hi - lo) * (H - 2), x = s => Math.min(s, end) / end * W;
  const st = o.state.className, col = st.includes("W") ? UP : st.includes("L") ? DN : INK, key = col + q.length + "|" + (e < 0 ? "a" : e >= 1e9 ? "z" : Math.round(x(e))) + "|" + W;
  if (key === o.key) return; o.key = key;
  let d = `M0 ${y(0).toFixed(1)}`; q.forEach(z => { d += `H${x(z[0]).toFixed(1)}V${y(z[1]).toFixed(1)}`; }); if (e >= 0) d += `H${x(e).toFixed(1)}`;
  const cr = q.find(z => z[1] > p.l), xx = cr ? x(cr[0]) : 0, yl = y(p.l), end_ = e < 0 ? "" : `<rect x="${(x(e) - 10).toFixed(1)}" y="${(y(v) - 5).toFixed(1)}" width="10" height="10" fill="${col}"/>`;
  const fresh = cr && !o.cr; o.cr = !!cr;
  const lab = cr ? `<rect class="${fresh && R.on ? "pop" : ""}" x="${Math.min(W - 12, Math.max(0, xx - 6)).toFixed(1)}" y="${(yl - 6).toFixed(1)}" width="12" height="12" fill="${LN}"/><text x="${xx > W / 2 ? 8 : W - 8}" y="${(xx > W / 2 ? yl - 9 : yl + 20).toFixed(1)}" text-anchor="${xx > W / 2 ? "start" : "end"}">${quarter(cr[0])}</text>` : "";
  if (o.keep && !fresh && o.keepK === (cr ? 1 : 0) && o.keepW === W && o.keepC === col) { o.path.setAttribute("d", d); o.fill.setAttribute("d", `${d}V${y(0).toFixed(1)}H0Z`); if (o.dot && e >= 0) { o.dot.setAttribute("x", (x(e) - 10).toFixed(1)); o.dot.setAttribute("y", (y(v) - 5).toFixed(1)); return; } }
  o.svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  o.svg.innerHTML = `<path d="M0 ${yl.toFixed(1)}H${W}" stroke="${LN}" stroke-width="3"/><path class="pf" d="${d}V${y(0).toFixed(1)}H0Z" fill="url(#${col === UP ? "sg" : col === DN ? "sr" : "sn"})"/><path class="p" d="${d}" fill="none" stroke="${col}" stroke-width="3"/><g class="e">${end_}</g>${lab}`;
  o.keep = true; o.keepK = cr ? 1 : 0; o.keepW = W; o.keepC = col; o.path = o.svg.querySelector(".p"); o.fill = o.svg.querySelector(".pf"); o.dot = o.svg.querySelector(".e rect");
}
function play(on) {
  R.on = on; document.getElementById("go").textContent = on ? "Pause" : "Play";
  if (!on) return;
  if (R.u >= 1) R.u = 0;
  R.last = performance.now();
  const me = R, tick = t => { if (R !== me || !R.on) return; R.u = Math.min(1, R.u + Math.max(0, t - R.last) / 1e3 / R.dur); R.last = t; paint(); R.u >= 1 ? play(false) : requestAnimationFrame(tick); };
  requestAnimationFrame(tick);
}

/* ---- routes ---- */
const ordered = () => S.tab === "ats" && S.by !== "label" ? `/by-${S.by}` : "";
const hash = () => S.week ? `props/week-${S.week}` : S.pick ? `${S.tab}/pick-${S.pick}${ordered()}` : S.tab === "ats" ? "ats" + ordered() : S.tab === "board" ? ["board", S.view, S.g].filter(Boolean).join("/") : S.tab;
function read(h) {
  const [t, ...rest] = h.split("/"), tail = rest.join("/").replace(/\/by-[a-z]+$/, ""), m = /^week-(\d+)$/.exec(tail);
  Object.assign(S, {tab: NAMES[t] ? t : "board", pick: null, open: false, week: 0});
  const by = rest.find(q => q.startsWith("by-")); if (S.tab === "ats" && (by || !tail.startsWith("pick-"))) S.by = by && ATS.some(a => a[0] === by.slice(3)) ? by.slice(3) : "label";
  if (S.tab === "props" && m && D.props.weeks.some(w => w.w === +m[1])) S.week = +m[1];
  else if (tail.startsWith("pick-") && every(tail.slice(5))) { const p = every(tail.slice(5)); S.pick = p.key; S.open = true; if (p.hi) S.hi = true; if (S.tab === "ats" && !SHOWN.includes(p.lab)) S.rest = true; if (S.tab === "board") { S.view = ""; S.g = p.g; } if (S.from && !HAS[S.from](p)) S.from = ""; }
  else if (S.tab === "board" && !tail.startsWith("pick-")) { S.view = rest.find(q => q === "prices" || q === "map") || ""; S.g = rest.find(q => D.games.some(g => g.id === q)) || ""; }
}
const save = () => { try { history.replaceState(history.state, "", "#" + hash()); } catch (e) {} };
/* opened from the page itself, so the page's own Back is the browser's Back */
const push = h => { try { history.pushState({in: 1}, "", "#" + h); } catch (e) { location.hash = h; } }, pushed = () => !!(history.state && history.state.in);
let auto = false, shownAs = "";
const morph = (f, before) => { if (!document.startViewTransition || calm.matches || wideQ.matches) return f(); before && before(); document.startViewTransition(() => { f(); main.firstElementChild.classList.add("vt"); }).finished.finally(() => { main.querySelectorAll("[style*=view-transition-name]").forEach(e => { e.style.viewTransitionName = ""; }); }); };
/* what is on screen: a phone shows the games, then one game, then one pick, each a page of its own. layer says how far in */
const y0 = {}, phoneGame = () => S.tab === "board" && !S.view && !!S.g && !S.pick && !wideQ.matches;
const page = () => [S.tab, S.view, S.week || (S.open && !term() ? "pick" : phoneGame() ? S.g : "")].join("/"), layer = () => S.week || S.open && !term() ? 2 : phoneGame() ? 1 : 0;
let deep = 0;
function render(fresh, anim) {
  R = null;
  const alone = S.open && S.pick && !term();
  main.innerHTML = `<div class="${fresh ? "view" : ""}">${S.week ? replay() : alone ? `<div class="blk">${sheet(cur())}</div>` : phoneGame() ? `<div class="blk"><div class="bk2"><button type="button" data-back>${back}Games</button><h1 tabindex="-1" class="sr">${names(S.g)}</h1></div>${game(S.g)}</div>` : {board, props, ats: spreads}[S.tab]()}</div>`;
  document.title = `${S.week ? "Week " + S.week + " replay" : S.open && cur() ? cur().n : phoneGame() ? names(S.g) : NAMES[S.tab]}, NFL betting research`;
  root.classList.toggle("one", !!(S.week || alone || phoneGame())); root.classList.toggle("ground", S.tab === "board"); root.classList.toggle("replay", !!S.week);
  const n = document.getElementById("note"); n.innerHTML = wideQ.matches ? `<span>Prices ${brief(D.end * 1e3)}</span>${info(NOTE[S.tab])}` : "";
  if (S.week) { startReplay(auto && !calm.matches); auto = false; }
  if (fresh) main.querySelectorAll(".card,.r,.o[data-pick]").forEach((e, i) => e.style.setProperty("--i", i));
  drawMap(); drawPick(anim); drawEq(fresh ? 1100 : 0); drawSpreads(fresh ? 1100 : 0);
}
function route(h) {
  const was = shownAs; read(h); shownAs = page(); const out = layer() < deep && was.split("/")[0] === S.tab; deep = layer(); render(true);
  scrollTo(0, out ? y0[shownAs] || 0 : 0);
}
/* called by the page's own router with the address, for these two pages only. A pick that is not here (a finished one) is left to the details panel */
function go(h) {
  if (h === hash() && shownAs === page() && main.firstElementChild) return;
  S.back = null;
  const back_ = S.open && S.pick, f = () => { route(h); const t = main.querySelector("h1"); t && t.focus({preventScroll: true}); const e = back_ && main.querySelector(`.r[data-pick="${back_}"] .tl`); if (e) e.style.viewTransitionName = "face"; };
  back_ && !main.hidden ? morph(f, () => { const i = main.querySelector(".he img"); if (i) i.style.viewTransitionName = "face"; }) : f();
}
function leave() { if (R) R.on = false; R = null; shownAs = ""; main.innerHTML = ""; document.getElementById("note").innerHTML = ""; root.classList.remove("one", "replay", "ground"); }
addEventListener("scroll", () => { if (shownAs) y0[shownAs] = scrollY; }, {passive: true});
wideQ.addEventListener("change", () => { if (!shownAs) return; shownAs = page(); deep = layer(); render(); });
let rz; addEventListener("resize", () => { clearTimeout(rz); rz = setTimeout(() => { if (dome && dome.el.isConnected) dome.size(); if (!shownAs) return; if (R) paint(); drawMap(); drawPick(0); drawEq(0); drawSpreads(0); }, 120); });
setInterval(() => document.querySelectorAll("[data-left]").forEach(e => { e.textContent = left(e.dataset.left); }), 2e4);

const beside_ = anim => { const b = document.getElementById("one"); b.innerHTML = beside(); b.parentNode.scrollTop = 0; main.querySelectorAll("[data-at]").forEach(e => e.setAttribute("aria-pressed", e.dataset.at === chosen())); if (!calm.matches) b.animate([{opacity: .3}, {opacity: 1}], {duration: 180}); drawPick(anim); };
const side = anim => { const p = cur(), m = document.getElementById("mid"), r = document.getElementById("rt"), x = document.createElement("div"); x.innerHTML = panes(p); m.innerHTML = x.children[0].innerHTML; r.innerHTML = x.children[1].innerHTML; m.scrollTop = 0; drawPick(anim); drawSpreads(0); };
function select(key) {
  S.pick = key; S.open = false; S.book = ""; if (S.tab === "board") { S.g = every(key).g; save(); beside_(500); return; } save();
  main.querySelectorAll(".r").forEach(e => e.dataset.pick === key ? e.setAttribute("aria-current", "true") : e.removeAttribute("aria-current"));
  side(500);
}
const relist = () => { const at = main.querySelector(".gs"), x = at && at.scrollLeft, y = scrollY; render(false, 0); const b = main.querySelector(".gs"); if (b) b.scrollLeft = x; scrollTo(0, y); };
const hold = f => { const l = document.getElementById("list"), a = l && l.scrollTop, y = scrollY; f(); const m = document.getElementById("list"); if (m) m.scrollTop = a; scrollTo(0, y); };
const closeTips = but => document.querySelectorAll(".tip:not([hidden])").forEach(t => { if (t !== but) { t.hidden = true; t.previousElementSibling.setAttribute("aria-expanded", "false"); } });
document.addEventListener("click", ev => {
  const b = ev.target.closest("button,a");
  if (!ev.target.closest(".un")) closeTips();
  if (!b || !b.closest("#app") && !b.hasAttribute("data-tip")) return;
  const d = b.dataset, terminal = term();
  if (b.hasAttribute("data-tip")) { const t = b.nextElementSibling, on = t.hidden; closeTips(t); t.hidden = !on; b.setAttribute("aria-expanded", on); if (on) { t.style.transform = ""; const r = t.getBoundingClientRect(), box = b.closest("#list") ? b.closest("#list").getBoundingClientRect().left : 0; if (r.left < box + 12) t.style.transform = `translateX(${box + 12 - r.left}px)`; } }
  else if ("game" in d) { S.g = d.game; save(); flip(relist); main.querySelector(`.gs [data-game="${S.g}"]`).focus({preventScroll: true}); }
  else if (d.at && wideQ.matches) { S.g = d.at; S.pick = null; S.back = null; save(); beside_(0); }
  else if (d.at) { push(`board/${d.at}`); route(`board/${d.at}`); }
  else if (d.sort) { S.sort = d.sort; flip(relist); main.querySelector(`[data-sort="${d.sort}"]`).focus({preventScroll: true}); }
  else if ("view" in d) { S.view = d.view; S.pick = null; S.back = null; S.g = ""; save(); shownAs = page(); render(true, 500); main.querySelector(`[data-view="${d.view}"]`).focus({preventScroll: true}); }
  else if (b.hasAttribute("data-inj")) { S.inj = !S.inj; if (terminal && S.tab === "ats") { const t = document.getElementById("mid").scrollTop; side(0); document.getElementById("mid").scrollTop = t; } else relist(); main.querySelector("[data-inj]").focus({preventScroll: true}); }
  else if (b.hasAttribute("data-rest")) { S.rest = !S.rest; if (!S.rest && S.pick && !list().some(p => p.key === S.pick)) S.pick = null; hold(() => render(false, 0)); main.querySelector("[data-rest]").focus({preventScroll: true}); }
  else if (d.by) { S.by = d.by; save(); flip(() => hold(() => render(false, 0))); main.querySelector(`[data-by="${d.by}"]`).focus({preventScroll: true}); }
  else if (d.pick && S.tab === "ats" && !every(d.pick)) { S.book = ""; S.g = ""; S.from = ""; location.hash = `board/pick-${d.pick}`; }
  else if (d.pick && terminal && S.view) { S.back = {view: S.view, g: S.g}; S.view = ""; S.pick = d.pick; S.g = every(d.pick).g; S.open = false; save(); shownAs = page(); render(true, 500); scrollTo(0, 0); const e = main.querySelector(".card[aria-pressed=true]"); e && e.scrollIntoView({block: "nearest"}); }
  else if (d.pick && terminal) select(d.pick);
  else if (d.pick) { S.book = ""; if (S.view) S.back = {view: S.view, g: S.g}; const f = b.querySelector(".tl"); morph(() => { if (f) f.style.viewTransitionName = ""; push(`${S.tab}/pick-${d.pick}${ordered()}`); route(`${S.tab}/pick-${d.pick}`); const i = main.querySelector(".he img"); if (i) i.style.viewTransitionName = "face"; }, () => { if (f) f.style.viewTransitionName = "face"; }); }
  else if (d.book) { S.book = d.book; if (terminal && S.tab === "board") beside_(350); else if (terminal) side(350); else { const y = scrollY; render(false, 350); scrollTo(0, y); } const f = main.querySelector(`[data-book="${d.book}"]`); f && f.focus({preventScroll: true}); }
  else if (d.go) step(+d.go);
  else if (b.hasAttribute("data-back") && terminal) { const v = S.back; S.pick = null; S.back = null; if (v) { S.view = v.view; S.g = v.g; } save(); if (v) { shownAs = page(); render(true, 0); } else beside_(0); }
  else if (b.hasAttribute("data-back")) { if (pushed()) history.back(); else location.hash = S.tab === "board" && S.pick ? `board/${every(S.pick).g}` : S.tab; }
  else if (b.hasAttribute("data-hi")) { S.hi = !S.hi; if (!S.hi && S.pick && (every(S.pick) || {}).hi) S.pick = null; flip(relist); main.querySelector("[data-hi]").focus({preventScroll: true}); }
  else if (b.hasAttribute("data-weeks")) { S.weeks = !S.weeks; hold(() => render(false, 0)); main.querySelector("[data-weeks]").focus({preventScroll: true}); }
  else if (d.rw) { S.rw = S.rw === +d.rw ? 0 : +d.rw; hold(() => render(false, 0)); main.querySelector(`[data-rw="${d.rw}"]`).focus({preventScroll: true}); }
  else if (d.week || d.play) { auto = !!d.play; location.hash = `props/week-${d.week || d.play}`; }
  else if (b.hasAttribute("data-end")) location.hash = "props";
  else if (b.id === "go") play(!R.on);
});
/* next and previous pick: from the arrows on a phone, from the keyboard on a laptop */
function step(n) {
  const l = list(), i = l.indexOf(cur()), p = l[i + n]; if (!p) return;
  if (term()) { select(p.key); const e = main.querySelector(".r[aria-current]"); if (e) { e.focus({preventScroll: true}); e.scrollIntoView({block: "nearest"}); } }
  else { S.pick = p.key; S.book = ""; save(); render(true, 500); scrollTo(0, 0); }
}
document.addEventListener("pointerover", ev => { const b = ev.target.closest && ev.target.closest("[data-pick]"), q = b && every(b.dataset.pick); if (q && photo(q)) new Image().src = photo(q); });
document.addEventListener("change", ev => { if (ev.target.id !== "from") return; S.from = ev.target.value; S.pick = null; S.open = false; save(); flip(relist); document.getElementById("from").focus({preventScroll: true}); });
document.addEventListener("input", ev => { if (ev.target.id === "at") { R.on && play(false); R.u = ev.target.value / 1000; paint(); } });
document.addEventListener("keydown", ev => {
  if (!shownAs || ev.metaKey || ev.ctrlKey || ev.altKey || /INPUT|SELECT|TEXTAREA/.test(ev.target.tagName) || document.querySelector("dialog[open]")) return;
  const k = ev.key;
  if (k === "Escape") { if (document.querySelector(".tip:not([hidden])")) closeTips(); else if (S.week) location.hash = "props"; else { const b = main.querySelector("[data-back]"); b && b.click(); } return; }
  const n = {ArrowDown: 1, j: 1, ArrowUp: -1, k: -1}[k];
  if (!n || !term() || S.view) return;
  ev.preventDefault();
  if (S.tab !== "board" || S.pick) return step(n);
  const g = D.games[D.games.findIndex(q => q.id === chosen()) + n]; if (g) { S.g = g.id; save(); beside_(0); const e = main.querySelector(`[data-at="${g.id}"]`); e.focus({preventScroll: true}); e.scrollIntoView({block: "nearest"}); }
});
return {tabs: Object.keys(NAMES), go, leave, plot, dome, mug: (id, t) => face({id, t}), has: q => { const k = q.replace(/\/by-[a-z]+$/, ""); return D.picks.some(p => p.key === k || p.src.props === k) || D.spreads.some(p => p.key === k); }, ready: Promise.all([document.fonts.load("650 100px Hanken Grotesk"), document.fonts.load("450 15px Hanken Grotesk")])};
})();
