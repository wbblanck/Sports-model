/* The nine pages under More: tables that sort, lists that filter, and the charts. The pages are already on screen as plain HTML; this adds to them. */
window.MORE = (() => {
"use strict";
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const NS = "http://www.w3.org/2000/svg", tip = document.getElementById("tip"), TR = window.TRADE;
const UP = "var(--up)", DN = "var(--dn)";
const calm = () => document.documentElement.dataset.calm === "1" || matchMedia("(prefers-reduced-motion:reduce)").matches;
const el = (n, a = {}, t) => { const e = document.createElement(n); for (const k in a) e.setAttribute(k, a[k]); if (t != null) e.textContent = t; return e; };
const sv = (n, a, p, t) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (t != null) e.textContent = t; if (p) p.appendChild(e); return e; };
const sgn = (v, d, s = "") => { const r = Math.abs(v).toFixed(d); return (+r === 0 ? "" : v > 0 ? "+" : "−") + r + s; };
const FMT = {u: v => sgn(v, 2), $: v => (v < 0 ? "−" : "+") + "$" + Math.abs(Math.round(v)).toLocaleString("en-US")};
const eight = p => p && p.closest(".eight");

/* ---- the note that follows the pointer ---- */
const hide = () => { tip.hidden = true; };
function tipAt(x, y, l) {
  tip.textContent = ""; l.forEach((t, i) => tip.appendChild(el(i ? "span" : "b", {}, t))); tip.hidden = false;
  tip.style.left = Math.max(8, Math.min(innerWidth - tip.offsetWidth - 8, x - tip.offsetWidth / 2)) + "px"; tip.style.top = (y - tip.offsetHeight - 14 < 8 ? y + 18 : y - tip.offsetHeight - 14) + "px";
}
function hover(n, lines, click) {
  const at = () => { const r = n.getBoundingClientRect(); tipAt(r.left + r.width / 2, r.top, lines); };
  n.setAttribute("tabindex", "0"); n.setAttribute("aria-label", lines.join(", "));
  n.addEventListener("pointerenter", at); n.addEventListener("focus", at); n.addEventListener("pointerleave", hide); n.addEventListener("blur", hide);
  if (click) { n.setAttribute("role", "button"); n.addEventListener("click", click); n.addEventListener("keydown", e => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); click(); } }); }
}
addEventListener("scroll", hide, {passive: true});

/* ---- choices in the address: #mix/chk-both/book-Novig ---- */
const ctls = p => [...$$(".sift", p).map(e => ({k: "edge", e, get: () => e.dataset.r || "", first: "", set: v => { e.dataset.r = v; }})), ...$$("[data-sel],[role=group]", p).map(e => e.dataset.sel ? {k: e.dataset.sel, e, get: () => e.value, first: (e.querySelector("option[selected]") || e.options[0]).value, set: v => { if ([...e.options].some(o => o.value === v)) e.value = v; }}
  : {k: $("button", e).dataset.f, e, get: () => $("[aria-pressed=true]", e).dataset.v, first: $("button", e).dataset.v, set: v => { const b = $$("button", e).find(q => q.dataset.v === v); if (b) $$("button", e).forEach(q => q.setAttribute("aria-pressed", String(q === b))); }})];
const sift = p => $(".sift", p);
const address = p => "#" + [p.id, ...ctls(p).filter(c => c.k && c.get() !== c.first).map(c => c.k + "-" + encodeURIComponent(c.get()))].join("/");
const keep = p => { try { history.replaceState(history.state, "", address(p)); } catch (e) { /* some embedded previews forbid it */ } };
function restore(p, tail) {
  const want = new Map(tail.map(s => [s.slice(0, s.indexOf("-")), s.slice(s.indexOf("-") + 1)]));
  ctls(p).forEach(c => c.set(want.has(c.k) ? want.get(c.k) : c.first)); apply(p); draw(p, !!$("[data-from]", p));
}
function apply(p) {
  const v = Object.fromEntries(ctls(p).map(c => [c.k, c.get()]));
  $$("select[data-sel]", p).forEach(s => s.classList.toggle("set1", s.value !== (s.querySelector("option[selected]") || s.options[0]).value && !("tracker" in s.dataset)));
  if ("basis" in v) $$("[data-b]", p).forEach(x => { x.hidden = x.dataset.b !== v.basis; });
  if ("by" in v) $$("[data-by]", p).forEach(x => { x.hidden = x.dataset.by !== v.by; });
  if ("tracker" in v) $$("[data-t]", p).forEach(x => { x.hidden = x.dataset.t !== v.tracker; });
  const c = $("[data-list]", p); if (c) list(c, v);
  $$("[data-only]", p).forEach(g => { const L = document.getElementById(g.dataset.only), on = v[$("button", g).dataset.f]; cut(L, $$(".pk:not(.pkh)", L).filter(r => !(r.hidden = on !== "all" && r.dataset.k !== on))); });
}

/* ---- a list of sides: filter, sort, show more ---- */
function list(c, v) {
  const L = document.getElementById(c.dataset.list); if (!L) return;
  const all = L._all || (L._all = $$(".gm .pk", L).map(r => ({r, box: r.parentNode, g: r.closest(".gm")}))), flat = v.sort !== "game", d = x => x.r.dataset;
  const ok = x => (v.game === "all" || (v.game === "up" ? d(x).up === "1" : x.g.dataset.g === v.game)) && (v.chk === "all" || d(x)[v.chk] === "1") && (v.book === "all" || d(x).book === v.book) && +d(x).nv >= +v.nv && (+v.min < 0 || +(v.at === "dk" ? d(x).dk : d(x).edge) >= +v.min);
  if (!L._flat) L._flat = L.appendChild(el("div", {class: "in"}));
  if (flat) [...all].sort((a, b) => +d(b)[v.sort] - +d(a)[v.sort]).forEach(x => { if (!x.tag) $(".sb", x.r).appendChild(x.tag = el("span", {}, ", " + x.g.dataset.n)); x.tag.hidden = false; L._flat.appendChild(x.r); });
  else all.forEach(x => { if (x.tag) x.tag.hidden = true; x.box.appendChild(x.r); });
  const vis = (flat ? $$(".pk", L._flat).map(r => all.find(x => x.r === r)) : all).filter(ok), set = new Set(vis);
  all.forEach(x => { x.r.hidden = !set.has(x); });
  cut(L, vis.map(x => x.r));
  $$(".gm", L).forEach(g => { g.hidden = flat || !$(".pk:not([hidden])", g); });
  const t = $(`[data-cnt="${L.id}"]`); t.textContent = vis.length === all.length ? "" : vis.length ? `${vis.length} of ${all.length} sides shown` : "No side matches these filters.";
  let b = t.nextElementSibling; if (!b || !b.classList.contains("clr")) { b = el("button", {type: "button", class: "clr"}, "Clear filters"); b.onclick = () => { const p = L.closest(".pane"); restore(p, []); keep(p); }; t.after(b); }
  b.hidden = vis.length === all.length; $(".pkh", L).hidden = !vis.length;
}
/* a long list or table shows its first rows and a button for the rest */
function cut(L, vis) {
  const n = +L.dataset.cap; if (!n) return;
  const long = !L._open && vis.length > n + 3;
  if (long) vis.slice(n).forEach(x => { x.hidden = true; });
  if (!L._cut && long) { L._cut = el("button", {type: "button", class: "rest"}); L.after(L._cut); L._cut.onclick = () => { L._open = 1; L._cut.hidden = true; const a = L._off; a.forEach(x => { x.hidden = false; const g = x.closest(".gm"); if (g) g.hidden = false; }); const f = a[0]; if (!f.matches("button")) f.tabIndex = -1; f.focus({preventScroll: true}); }; }
  if (L._cut) { L._cut.hidden = !long; if (long) { L._off = vis.slice(n); L._cut.textContent = "Show all " + vis.length; } }
}

/* ---- tables sort by any column ---- */
const figure = td => { if (td.dataset.v != null) return isNaN(td.dataset.v) ? td.dataset.v : +td.dataset.v; const t = td.textContent.trim(), m = t.replace(/−/g, "-").replace(/[$,+%]/g, "").match(/^-?\d+(\.\d+)?/); return m ? +m[0] : t === "–" || !t ? null : t.toLowerCase(); };
function sortable(t) {
  $$("th", t).forEach((h, i) => {
    const b = el("button", {type: "button"}, h.textContent); h.textContent = ""; h.appendChild(b);
    b.onclick = () => {
      const down = h.getAttribute("aria-sort") ? h.getAttribute("aria-sort") === "ascending" : !h.classList.contains("l"), box = t.closest(".tbl"), body = t.tBodies[0];
      $$("th", t).forEach(q => q.removeAttribute("aria-sort")); h.setAttribute("aria-sort", down ? "descending" : "ascending");
      const rows = [...body.rows].map(r => [figure(r.cells[i]), r]).sort(([a], [z]) => a === null ? 1 : z === null ? -1 : (typeof a === typeof z ? (a < z ? -1 : a > z ? 1 : 0) : typeof a === "number" ? 1 : -1) * (down ? -1 : 1));
      rows.forEach(([, r]) => { r.hidden = false; body.appendChild(r); }); cut(box, rows.map(q => q[1]));
    };
  });
}

/* ---- charts ---- */
function nice(a, b, n) { if (a === b) { a -= 1; b += 1; } const r = (b - a) / n, p = 10 ** Math.floor(Math.log10(r)), k = r / p, s = (k > 5 ? 10 : k > 2 ? 5 : k > 1 ? 2 : 1) * p; return {a: Math.floor(a / s + 1e-9) * s, b: Math.ceil(b / s - 1e-9) * s, s}; }
const dp = s => s >= 1 ? 0 : s >= .1 ? 1 : s >= .01 ? 2 : 3;
function box(f, h) { f.textContent = ""; const c = getComputedStyle(f), w = Math.max(200, f.clientWidth - parseFloat(c.paddingLeft) - parseFloat(c.paddingRight)); return {w, h, s: sv("svg", {viewBox: `0 0 ${w} ${h}`, height: h}, f)}; }
const draws = (path, k = 0) => { if (!calm()) { path.style.strokeDasharray = "1 1"; path.animate([{strokeDashoffset: 1}, {strokeDashoffset: 0}], {duration: 700, delay: k * 60, easing: "ease-out", fill: "backwards"}).onfinish = () => { path.style.strokeDasharray = ""; }; } };

/* a running total, drawn by the same code as the Player props record */
function total(f) {
  const d = f._d || (f._d = JSON.parse(f.dataset.line)), E = d.p[d.p.length - 1], fm = FMT[d.u]; let at = [0, 0];
  if (!TR) { f.textContent = f.getAttribute("aria-label"); return; }
  f.addEventListener("pointermove", e => { at = [e.clientX, e.clientY]; }, {capture: true, passive: true});
  TR.plot(f, {x: [0, E[0]], lines: [{p: d.p, on: true, c: E[1] >= 0 ? UP : DN}], level: null, base: 0, vol: d.v, exp: d.e, expName: "", expC: "var(--soft2)", volName: d.nm ? `Bars: ${d.nm}, each week` : "Bars: each week", volShort: d.nm ? d.nm + " each week" : "Each week", fmt: fm, pad: .3, anim: f._w ? 0 : 900, ticks: d.t,
    grid: (lo, hi) => { const n = nice(lo, hi, 5), o = []; for (let v = Math.ceil(lo / n.s) * n.s; v <= hi; v += n.s) o.push([v, Math.abs(v) < 1e-9 ? "0" : d.u === "$" ? fm(v) : sgn(v, dp(n.s))]); return o; },
    say: i => { const l = d.l[i - 1]; if (i < 1 || !l) return hide(); tipAt(at[0], at[1], [`${l[1]}, week ${l[0]}`, `${fm(l[2])} in this game`, `${fm(d.p[i][1])} so far`]); }});
}
const VEN = /DraftKings|FanDuel|Pinnacle|Novig|Kalshi|ProphetX|Polymarket/;
const WFMT = {n: v => String(Math.round(v)), u: v => sgn(v, 2), ll: v => v.toFixed(3), p: v => sgn(v, 1) + " pts", pc: v => v.toFixed(0) + "%", e: v => v.toFixed(2)};
function numbers(f, S, W, FM) {
  const D = el("details", {class: "dd"}), T = el("table"), h = el("tr"), b = el("tbody"), t = el("div", {class: "tbl"}); D.appendChild(el("summary", {}, W.length < 2 ? "One week shown. Show the numbers" : "Show the numbers"));
  h.appendChild(el("th", {class: "l", scope: "col"}, "Week")); S.forEach(s => h.appendChild(el("th", {scope: "col"}, s.name))); T.appendChild(el("thead")).appendChild(h);
  W.forEach(w => { const r = el("tr"); r.appendChild(el("td", {class: "l"}, w)); S.forEach(s => r.appendChild(el("td", {}, s.values[w] == null ? "–" : FM(s.values[w])))); b.appendChild(r); }); T.appendChild(b); t.appendChild(T); D.appendChild(t); f.appendChild(D);
}
/* The big charts are drawn on one field. Yellow is the line to beat, the grass is lit past it and in shade short of it. Routes and marks are white, orange or blue, in this order;
   a sportsbook is always blue beside a model. No green or red: a place on the field is not a verdict. */
const YEL = "#ffd23f", WHT = "#fff", ORG = "#ffa552", SKY = "#7accff";
const BALL = "M-18.5 0C-11-9.5-5-10.5 0-10.5S11-9.5 18.5 0C11 9.5 5 10.5 0 10.5S-11 9.5-18.5 0Z";
/* q: {w: width, t: top, h: bottom, xs: where the yard lines are, y0, x0: where the line to beat is, over: is past the line up} */
function field(s, q) {
  const g = sv("g", {}, s), e = [0, ...q.xs.filter(x => x > 1 && x < q.w - 1), q.w];
  e.slice(1).forEach((x, i) => sv("rect", {x: e[i], y: q.t, width: x - e[i] + .5, height: q.h - q.t, class: i % 2 ? "g2" : "g1"}, g));
  if (q.y0 != null && q.y0 < q.h) sv("rect", {x: 0, y: q.y0, width: q.w, height: q.h - q.y0, class: "sh"}, g);
  if (q.x0 != null && q.x0 > 0) sv("rect", {x: 0, y: q.t, width: q.x0, height: q.h - q.t, class: "sh"}, g);
  q.xs.forEach(x => sv("line", {x1: x, x2: x, y1: q.t, y2: q.h, class: "yd"}, g));
  for (let y = q.t + 7; y < q.h - 3; y += 9) sv("path", {d: `M${(q.w * .36).toFixed(1)} ${y}h6M${(q.w * .64).toFixed(1)} ${y}h-6`, class: "yd"}, g);
  if (q.y0 != null) sv("line", {x1: 0, x2: q.w, y1: q.y0, y2: q.y0, class: "tb"}, g); if (q.x0 != null) sv("line", {x1: q.x0, x2: q.x0, y1: q.t, y2: q.h, class: "tb"}, g);
}
const ticks = (b, n, y, fm, r) => { for (let v = n.a; v <= n.b + n.s / 2; v += n.s) sv("text", {x: r + 8, y: y(v) + 4}, b.s, fm(Math.abs(v) < n.s / 1e3 ? 0 : v)); };
/* a player's assignment: a ring where it starts, a dot each week and an arrow where it stands */
function route(s, k, col, dash, w, i) {
  const d = "M" + k.map(p => p.map(v => v.toFixed(1)).join(" ")).join("L"), [x, y] = k[k.length - 1], q = k[k.length - 2];
  if (!q) { sv("circle", {cx: x, cy: y, r: w * 1.6, fill: "none", stroke: col, "stroke-width": w * .8}, s); return; }
  const e = sv("path", {d, fill: "none", stroke: col, "stroke-width": w, "stroke-linejoin": "round", ...(dash ? {"stroke-dasharray": dash} : {pathLength: 1})}, s); if (!dash) draws(e, i);
  sv("circle", {cx: k[0][0], cy: k[0][1], r: w * 1.5, class: "g1", style: `stroke:${col};stroke-width:${w * .8}`}, s); k.slice(1, -1).forEach(p => sv("circle", {cx: p[0], cy: p[1], r: w * .95, fill: col}, s));
  sv("path", {d: `M${w * 1.7} 0L${-w * 2.4} ${w * 2.2}L${-w * 1.2} 0L${-w * 2.4} ${-w * 2.2}Z`, fill: col, transform: `translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${(Math.atan2(y - q[1], x - q[0]) * 180 / Math.PI).toFixed(1)})`}, s);
}
/* X, O and triangle as a coach draws them, and the ball. They run to their places from the crossing of the two lines the first time */
const SHAPE = {o: ["M-5 0A5 5 0 1 0 5 0A5 5 0 1 0-5 0Z", WHT], x: ["M-4.5-4.5L4.5 4.5M4.5-4.5L-4.5 4.5", ORG], t: ["M-5.5-4H5.5L0 5.5Z", SKY]};
function mark(s, kind, x, y, from) {
  const g = sv("g", {transform: `translate(${x.toFixed(1)} ${y.toFixed(1)})`, class: "dot"}, s), m = sv("g", {}, g); sv("circle", {r: 11, fill: "transparent"}, m);
  if (kind === "ball") { sv("path", {d: BALL, class: "bll", transform: "scale(.85)"}, m); sv("path", {d: "M-6 0H6M-4-2.5V2.5M0-2.5V2.5M4-2.5V2.5", stroke: "#fff", "stroke-width": 1.4}, m); }
  else sv("path", {d: SHAPE[kind][0], fill: "none", stroke: SHAPE[kind][1], "stroke-width": 2.5}, m);
  if (from && !calm()) m.animate([{transform: `translate(${from[0] - x}px,${from[1] - y}px)`, opacity: 0}, {transform: "none", opacity: 1}], {duration: 500 + Math.hypot(from[0] - x, from[1] - y) * 1.6, easing: "cubic-bezier(.2,.7,.2,1)", fill: "backwards"});
  return g;
}
/* two figures against each other, both to beat zero */
function cross(f, X, Y, h, nm) {
  const first = f._w == null, b = box(f, h), r = b.w - 44, H = b.h - 44, nx = nice(Math.min(...X, 0), Math.max(...X, 0), 6), ny = nice(Math.min(...Y, 0), Math.max(...Y, 0), 5), x = v => 8 + (v - nx.a) / (nx.b - nx.a) * (r - 16), y = v => 14 + (ny.b - v) / (ny.b - ny.a) * (H - 22), xs = [];
  for (let v = nx.a; v <= nx.b + nx.s / 2; v += nx.s) { xs.push(x(v)); sv("text", {x: x(v), y: H + 17, "text-anchor": "middle"}, b.s, sgn(Math.abs(v) < nx.s / 1e3 ? 0 : v, 0, "%")); }
  field(b.s, {w: r, t: 0, h: H, xs, y0: y(0), x0: x(0)}); ticks(b, ny, y, v => sgn(v, 0, "%"), r);
  sv("text", {x: r, y: H + 38, "text-anchor": "end"}, b.s, nm[0]); sv("text", {x: 10, y: 20, class: "on"}, b.s, nm[1]);
  return {s: b.s, r, H, x, y, from: first ? [x(0), y(0)] : null, kind: p => p[0] > 0 && p[1] > 0 ? "o" : p[0] > 0 || p[1] > 0 ? "t" : "x"};
}
/* more than three lines: one small field each on the same scale, with the rest faint behind it */
function panels(f, c, S, W, FM) {
  f.textContent = ""; const G = f.appendChild(el("div", {class: "sm"})), V = S.flatMap(s => W.filter(w => s.values[w] != null).map(w => s.values[w])); if (c.zero) V.push(0); if (c.ref) V.push(c.ref.y);
  const n = nice(Math.min(...V), Math.max(...V), 3), H = 104; S.forEach(() => G.appendChild(el("div")));
  S.forEach((s, j) => {
    const d = G.children[j], k = W.filter(w => s.values[w] != null), z = s.values[k[k.length - 1]], h = el("p"); h.appendChild(el("span", {}, s.name)); h.appendChild(el("b", c.zero ? {class: z > 0 ? "u" : "d"} : {}, FM(z))); d.appendChild(h);
    const w = Math.max(120, d.clientWidth), g = sv("svg", {viewBox: `0 0 ${w} ${H + 18}`, height: H + 18}, d), y = v => 10 + (n.b - v) / (n.b - n.a) * (H - 20), x = q => W.length < 2 ? w / 2 : 12 + (q - W[0]) / (W[W.length - 1] - W[0]) * (w - 24), P = t => W.filter(q => t.values[q] != null).map(q => [x(q), y(t.values[q])]);
    field(g, {w, t: 0, h: H, xs: W.map(x), y0: c.zero ? y(0) : c.ref ? y(c.ref.y) : null}); if (c.ref) sv("text", {x: 8, y: y(c.ref.y) + 16, class: "on"}, g, c.ref.label.split(" (")[0]);
    S.forEach(t => { const q = P(t); if (t !== s && q.length > 1) sv("path", {d: "M" + q.map(a => a.map(v => v.toFixed(1)).join(" ")).join("L"), fill: "none", stroke: "#ffffff52", "stroke-width": 1.5}, g); });
    route(g, P(s), WHT, "", 2.5, j); k.forEach(q => hover(sv("circle", {cx: x(q), cy: y(s.values[q]), r: 11, fill: "transparent", class: "dot"}, g), [s.name, "Week " + q, FM(s.values[q])]));
    sv("text", {x: 0, y: H + 16}, g, "Week " + W[0]); if (W.length > 1) sv("text", {x: w, y: H + 16, "text-anchor": "end"}, g, W[W.length - 1]);
  });
}
const C = {
  lines(f, c) {
    const p = f.closest(".pane"), A = $("[data-from]", p), B = $("[data-to]", p), a = A ? +A.value : 0, z = B ? +B.value : 99, S = c.series.filter(s => Object.keys(s.values).some(w => +w >= a && +w <= z)), W = [...new Set(S.flatMap(s => Object.keys(s.values).map(Number)))].filter(w => w >= a && w <= z).sort((x, y) => x - y), FM = WFMT[c.fmt];
    if (!S.length) { f.textContent = ""; f.appendChild(el("p", {class: "s"}, "No graded history in this range yet.")); return; }
    if (S.length > 3) { panels(f, c, S, W, FM); numbers(f, S, W, FM); return; }
    const b = box(f, 262), V = S.flatMap(s => W.filter(w => s.values[w] != null).map(w => s.values[w])); if (c.zero || c.type === "stack") V.push(0);
    const n = nice(Math.min(...V), Math.max(...V), 4), r = b.w - 48, H = 258, y = v => 14 + (n.b - v) / (n.b - n.a) * 196, x = w => W.length < 2 ? r / 2 : 22 + (w - W[0]) / (W[W.length - 1] - W[0]) * (r - 44);
    field(b.s, {w: r, t: 0, h: H, xs: W.map(x), y0: c.zero ? y(0) : null}); ticks(b, n, y, v => v.toFixed(dp(n.s)).replace("-", "−"), r);
    const gap = W.length < 2 ? 99 : (r - 44) / (W[W.length - 1] - W[0]); W.forEach((w, i) => { if (gap > 27 || i % 2 === 0) sv("text", {x: x(w), y: H - 11, "text-anchor": "middle", class: "nu"}, b.s, w); });
    /* a sportsbook is blue beside a model; between sportsbooks alone the three colors tell them apart */
    const own = [WHT, ORG, WHT], book = S.some(s => !VEN.test(s.name)); let i0 = 0, i1 = 0;
    const st = S.map(s => c.type === "stack" ? [/won/i.test(s.name) ? WHT : ORG, ""] : book && VEN.test(s.name) ? [SKY, i1++ ? "6 4" : ""] : book ? [own[i0], i0++ > 1 ? "6 4" : ""] : [[WHT, SKY, ORG][i0++], ""]);
    const G = el("div", {class: "lgd rt"}); f.insertBefore(G, b.s);
    S.forEach((s, i) => {
      const k = W.filter(w => s.values[w] != null), [col, dash] = st[i]; route(b.s, k.map(w => [x(w), y(s.values[w])]), col, dash, 3, i);
      const e = el("span"), q = el("i"); q.style.setProperty("--c", dash ? `repeating-linear-gradient(90deg,${col} 0 5px,transparent 5px 8px)` : col); e.appendChild(q); e.appendChild(document.createTextNode(s.name + " ")); e.appendChild(el("b", {}, FM(s.values[k[k.length - 1]]))); G.appendChild(e);
    });
    S.forEach(s => W.filter(w => s.values[w] != null).forEach(w => hover(sv("circle", {cx: x(w), cy: y(s.values[w]), r: 13, fill: "transparent", class: "dot"}, b.s), [s.name, "Week " + w, FM(s.values[w])])));
    numbers(f, S, W, FM);
  },
  map(f, d) {
    const q = cross(f, d.map(p => p[0]), d.map(p => p[1]), Math.max(320, Math.min(420, f.clientWidth * .78)), ["Market EV", "Model EV"]), both = p => q.kind(p) === "o";
    [...d].sort((p, z) => both(p) - both(z)).forEach(p => hover(mark(q.s, q.kind(p), q.x(p[0]), q.y(p[1]), q.from), [p[2], `${p[3]} at ${p[4]}`, `Model EV ${sgn(p[1], 1, "%")}, market EV ${sgn(p[0], 1, "%")}`], () => { hide(); location.hash = "mix/pick-" + p[5]; }));
    const used = d.map(p => [q.x(p[0]) - 7, q.y(p[1]) - 7, 14, 14]), clash = z => z[0] < 2 || z[0] + z[2] > q.r || z[1] < 26 || z[1] + z[3] > q.H || used.some(u => z[0] < u[0] + u[2] && u[0] < z[0] + z[2] && z[1] < u[1] + u[3] && u[1] < z[1] + z[3]);
    d.filter(both).sort((p, z) => z[1] - p[1]).forEach(p => { const t = p[2].split(" ").slice(1).join(" ") || p[2], w = t.length * 7.6, px = q.x(p[0]), py = q.y(p[1]), at = [[px + 10, py - 7], [px - 10 - w, py - 7], [px - w / 2, py - 24], [px - w / 2, py + 9]].map(z => [z[0], z[1], w, 15]).find(z => !clash(z)); if (at) { used.push(at); sv("text", {x: at[0], y: at[1] + 12, class: "on"}, q.s, t); } });
  },
  /* one mark per model: 2026 across, 2024-25 up. The ball is the average of every model */
  cloud(f, d) {
    const q = cross(f, d.map(p => p[0]), d.map(p => p[1]), Math.max(340, Math.min(420, f.clientWidth * .8)), ["Return in 2026", "Return in 2024-25"]);
    [...d].sort((p, z) => p[5] - z[5]).forEach(p => { const n = mark(q.s, p[5] ? "ball" : q.kind(p), q.x(p[0]), q.y(p[1]), q.from); hover(n, [p[2], `2026: ${sgn(p[0], 1, "%")}, ${p[3]} bets`, `2024-25: ${sgn(p[1], 1, "%")}, ${p[4]} bets`]); if (!p[5]) n.setAttribute("tabindex", "-1"); });
  },
  /* the yellow line is the total; the brighter grass is 8 to 15 knots */
  wind(f, d) {
    const first = f._w == null, b = box(f, 340), r = b.w - 44, H = 296, Y = d.map(p => p[1]).concat(0), ny = nice(Math.min(...Y), Math.max(...Y), 5), X = d.map(p => p[0]), a = Math.min(6, Math.floor(Math.min(...X))), z = Math.max(17, Math.ceil(Math.max(...X))), x = v => 8 + (v - a) / (z - a) * (r - 16), y = v => 14 + (ny.b - v) / (ny.b - ny.a) * (H - 22), xs = [];
    for (let v = a; v <= z; v += z - a > 14 ? 2 : 1) { xs.push(x(v)); sv("text", {x: x(v), y: H + 17, "text-anchor": "middle"}, b.s, v); }
    field(b.s, {w: r, t: 0, h: H, xs, y0: y(0)}); sv("rect", {x: x(8), y: 0, width: x(15) - x(8), height: H, class: "zn"}, b.s); ticks(b, ny, y, v => sgn(v, 0), r);
    sv("text", {x: r, y: H + 38, "text-anchor": "end"}, b.s, "Forecast wind, knots"); sv("text", {x: 10, y: 20, class: "on"}, b.s, "Points under the total");
    d.forEach(p => hover(mark(b.s, p[4] ? "t" : "ball", x(p[0]), y(p[1]), first ? [x(p[0]), y(0)] : null), [p[2], p[3], p[0] + " knots forecast"]));
  }
};
/* draw what is on screen, at its real width; hidden charts wait until they are shown */
function draw(p, force) {
  if (!eight(p)) return;
  wide(p); every(p);
  $$("[data-line],.fg", p).forEach(f => { const w = f.clientWidth; if (!w || !force && f._w === w) return; try { f.dataset.line ? total(f) : C[f.dataset.chart](f, f._d || (f._d = JSON.parse(f.dataset.d))); } catch (e) { console.error(e); f.textContent = f.getAttribute("aria-label"); } f._w = w; });
  $$(".sift", p).forEach(f => { const w = f.clientWidth, k = w + ctls(p).map(c => c.get()).join(); if (!w || f._k === k) return; f._k = k; SIFT.show(f, {which: () => ($("[data-f=by][aria-pressed=true]", p) || {dataset: {v: Object.keys(f._all)[0]}}).dataset.v, calm, hide, tip: tipAt, changed: () => { f._k = w + ctls(p).map(c => c.get()).join(); keep(p); }}); });
}
/* ---- All models: every model's own line for one stat, a strip of field a player. The strips share one scale, each centered on its average ---- */
function every(p) {
  const f = $("[data-every]", p); if (!f || p.hidden) return;
  if (window.EVERY === undefined) { if (!f._s) { f._s = document.body.appendChild(el("script", {src: "models.js"})); f._s.onload = () => every(p); f._s.onerror = () => { f.textContent = ""; f.appendChild(el("p", {class: "nt"}, "The forecasts could not be loaded. Reload the page to try again.")); }; } return; }
  const E = window.EVERY, v = Object.fromEntries(ctls(p).map(c => [c.k, c.get()])), W = f.clientWidth, key = [v.stat, v.m, v.g, W].join(); if (!E || !W || f._k === key) return; const what = [v.stat, v.g].join(); if (f._w !== what) f._all = 0; f._w = what; f._k = key;
  const S = E.stats[v.stat], c = E.models.indexOf(v.m), R = S.rows.filter(r => !v.g || r[3] === v.g), fm = q => q === -2 ? "–" : q === -1 ? "under " + S.low : S.pct ? q + "%" : (q / S.k).toFixed(S.k > 1 ? 1 : 0), at = q => q === -1 ? S.low * S.k : q;
  const off = S.rows.map(r => Math.max(...r[5].filter(q => q > -1).map(q => Math.abs(q - at(r[4]))), 0)).sort((a, b) => a - b), half = Math.max(1, off[Math.floor(off.length * .8)]), n = nice(-half, half, 6);
  f.textContent = ""; const L = f.appendChild(el("ul", {class: "fcs"})), show = f._all ? R : R.slice(0, 20);
  show.forEach(r => {
    const li = L.appendChild(el("li")), b = li.appendChild(el("button", {type: "button", class: "fc", "aria-expanded": "false"})), mid = at(r[4]), got = r[5].map((q, i) => [q, i]).filter(q => q[0] > -2), lo = Math.min(...got.map(q => at(q[0]))), hi = Math.max(...got.map(q => at(q[0]))), T = q => S.pct ? q + "%" : (q / S.k).toFixed(S.k > 1 ? 1 : 0);
    b.innerHTML = TRADE.mug(r[0], r[2]); const nm = b.appendChild(el("span", {class: "n"})); nm.appendChild(el("b", {}, r[1])); nm.appendChild(el("span", {}, r[3]));
    const s = b.appendChild(el("span", {class: "evs"})), q = b.appendChild(el("span", {class: "q"})); q.appendChild(el("b", {}, fm(c < 0 ? r[4] : r[5][c]))); q.appendChild(el("span", {}, c < 0 ? `${T(lo)} to ${T(hi)}` : `average ${fm(r[4])}`));
    const w = s.clientWidth, H = 62, x = z => Math.max(7, Math.min(w - 7, w / 2 + (z - mid) / half * (w / 2 - 12))), g = sv("svg", {viewBox: `0 0 ${w} ${H}`, height: H, class: "fsv", role: "img", "aria-label": `${r[1]}: average ${fm(r[4])}, models from ${T(lo)} to ${T(hi)}`}, s), xs = [];
    for (let z = Math.ceil((mid - half * 1.05) / n.s) * n.s; z <= mid + half * 1.05; z += n.s) if (z >= 0) xs.push(z);
    field(g, {w, t: 0, h: H, xs: xs.map(x)}); xs.forEach(z => { if (Math.abs(x(z) - w / 2) > 26 && x(z) > 16 && x(z) < w - 16) sv("text", {x: x(z), y: H - 5, "text-anchor": "middle", class: "nu"}, g, S.pct ? z : +(z / S.k).toFixed(1)); });
    /* marks at the same place stand in a file */
    const pile = {}; got.forEach(([z, i]) => { const k = Math.round(x(at(z)) / 6); (pile[k] = pile[k] || []).push([x(at(z)), i]); }); let O = "", D = "";
    Object.values(pile).forEach(a => { const st = Math.min(6.5, (H - 12) / a.length); a.sort((m, z) => m[1] - z[1]).forEach(([X, i], j) => { const Y = H / 2 + (j - (a.length - 1) / 2) * st, t = `M${X.toFixed(1)} ${Y.toFixed(1)}`; if (i < E.hawk) O += t + "m-2.4 0a2.4 2.4 0 1 0 4.8 0a2.4 2.4 0 1 0-4.8 0"; else D += t + "m-3-2.2h6l-3 5z"; }); });
    sv("path", {d: O, fill: "none", stroke: WHT, "stroke-width": 1.4}, g); sv("path", {d: D, fill: "none", stroke: SKY, "stroke-width": 1.4}, g);
    const m = mark(g, "ball", x(mid), H / 2); m.setAttribute("class", ""); if (c > -1 && r[5][c] > -2) { const X = x(at(r[5][c])); sv("path", {d: SHAPE.x[0], transform: `translate(${X.toFixed(1)} ${H / 2}) scale(1.7)`, fill: "none", stroke: "#0b1a12", "stroke-width": 4.6}, g); sv("path", {d: SHAPE.x[0], transform: `translate(${X.toFixed(1)} ${H / 2}) scale(1.7)`, fill: "none", stroke: ORG, "stroke-width": 2.4}, g); }
    b.onclick = () => { const on = b.getAttribute("aria-expanded") === "true"; b.setAttribute("aria-expanded", String(!on)); if (li.children[1]) { li.children[1].hidden = on; return; } const d = li.appendChild(el("div", {class: "evl"})); [["Market Hawk", got.filter(z => z[1] < E.hawk)], ["This project", got.filter(z => z[1] >= E.hawk)]].forEach(([t, a]) => { d.appendChild(el("h3", {}, t)); const o = d.appendChild(el("ul")); a.sort((y, z) => at(z[0]) - at(y[0])).forEach(z => { const e = o.appendChild(el("li", z[1] === c ? {class: "on"} : {})); e.appendChild(el("span", {}, E.models[z[1]])); e.appendChild(el("b", {}, fm(z[0]))); }); }); };
  });
  if (!R.length) f.appendChild(el("p", {class: "nt"}, "No player in this game has a forecast for this stat."));
  if (show.length < R.length) { const b = f.appendChild(el("button", {type: "button", class: "rest"}, "Show all " + R.length)); b.onclick = () => { f._all = 1; f._k = ""; every(p); $$(".fc", f)[20].focus({preventScroll: true}); }; }
}
/* a tracker's name in the heat map opens its rows below */
document.addEventListener("click", e => { const b = e.target.closest("[data-pickt]"); if (!b) return; const s = $("[data-tracker]", b.closest(".pane")); s.value = b.dataset.pickt; s.dispatchEvent(new Event("change", {bubbles: true})); s.closest(".sec").scrollIntoView({behavior: calm() ? "auto" : "smooth"}); s.focus({preventScroll: true}); });
/* a map wider than the screen fades at its edge and says that it scrolls */
function wide(p) { $$(".hm,.tbl", p).forEach(h => { if (!h.clientWidth) return; const on = () => h.classList.toggle("cut", h.scrollWidth - h.clientWidth - h.scrollLeft > 4); on(); if (h.matches(".hm")) h.nextElementSibling.classList.toggle("far", h.scrollWidth > h.clientWidth + 4); h.onscroll = on; }); }
/* a page is shown: its strip scrolls to its name, its note goes to the top bar */
function show(p) {
  const n = $(".mn [aria-current]", p), s = $(".mn", p), note = document.getElementById("note"); if (n && s.scrollWidth > s.clientWidth) s.scrollLeft = n.offsetLeft - 60;
  const u = $(".hd .un", p); if (u && matchMedia("(min-width:1100px)").matches) note.replaceChildren(u.cloneNode(true));
  draw(p);
}
document.addEventListener("click", e => { const b = e.target.closest("[data-f]"); if (!b || !eight(b)) return; $$("button", b.parentNode).forEach(x => x.setAttribute("aria-pressed", String(x === b))); const p = b.closest(".pane"); if (b.dataset.f === "by") sift(p).dataset.r = ""; apply(p); keep(p); draw(p); });
document.addEventListener("change", e => {
  const s = e.target, p = eight(s) && s.closest(".pane"); if (!p) return;
  if ("from" in s.dataset || "to" in s.dataset) { const a = $("[data-from]", p), z = $("[data-to]", p); if (+a.value > +z.value) (s === a ? z : a).value = s.value; draw(p, true); }
  apply(p); keep(p); draw(p);
});
document.addEventListener("toggle", e => { if (e.target.open) draw(e.target.closest(".pane")); }, true);
$$("table[data-sortable]").forEach(sortable);
$$(".tbl[data-cap]").forEach(t => cut(t, $$("tbody tr", t)));
$$(".pks[data-cap]").forEach(l => { if (!l.id || !$(`[data-list="${l.id}"],[data-only="${l.id}"]`)) cut(l, $$(".pk:not(.pkh)", l)); });
$$(".eight .pane").forEach(apply);
return {show, draw, hide, restore, address};
})();
