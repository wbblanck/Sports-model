/* The eleven pages under More: tables that sort, lists that filter, and the charts. The pages are already on screen as plain HTML; this adds to them. */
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
  if ("week" in v) week(p, v);
  $$("[data-only]", p).forEach(g => { const L = document.getElementById(g.dataset.only), on = v[$("button", g).dataset.f]; cut(L, $$(".pk:not(.pkh)", L).filter(r => !(r.hidden = on !== "all" && r.dataset.k !== on))); });
}

/* ---- Props mix: an earlier week's picks, game by game ---- */
function week(p, v) {
  const s = $("[data-sel=week]", p), past = v.week !== $("option[selected]", s).value, sec = s.closest(".sec"), box = $("[data-past]", sec), games = $("[data-games]", box);
  $$("[data-cur]", sec).forEach(x => { x.hidden = past; }); box.hidden = !past; $("h2", sec).textContent = `Week ${v.week} picks`;
  if (!past) return void $$("[data-f=kind]", box).forEach((b, i) => b.setAttribute("aria-pressed", String(!i)));    // this week has its own filters, so the address drops the prop type
  if (games.dataset.week === v.week) return tally(box, v.kind);
  games.dataset.week = v.week; games.textContent = ""; games.appendChild(el("p", {class: "nt"}, "Loading the picks")); tally(box, v.kind);
  const put = () => {
    if (games.dataset.week !== v.week) return;
    const h = (window.PICKS || {})[v.week];
    if (h) games.innerHTML = h; else { delete games.dataset.week; games.textContent = ""; games.appendChild(el("p", {class: "nt"}, "The picks could not be loaded. Reload the page.")); }
    tally(box, $("[data-f=kind][aria-pressed=true]", box).dataset.v);
  };
  if ((window.PICKS || {})[v.week]) return put();
  const f = document.body.appendChild(el("script", {src: `picks-${v.week}.js`})); f.onload = put; f.onerror = () => { f.remove(); put(); };
}
/* each game's record and units, the week's, and how many picks each prop type has, all counted from the rows */
function tally(box, kind) {
  const rows = $$("[data-games] .pk[data-k]", box), of = r => ({W: r.filter(x => x.dataset.res === "W").length, L: r.filter(x => x.dataset.res === "L").length, v: r.filter(x => x.dataset.res === "void").length, u: r.reduce((a, x) => a + +x.dataset.u, 0)});
  $$("[data-f=kind]", box).forEach(b => { const n = b.dataset.v === "all" ? rows.length : rows.filter(x => x.dataset.k === b.dataset.v).length; $("span", b).textContent = n || ""; b.hidden = !n && b.dataset.v !== "all" && b.dataset.v !== kind; });
  rows.forEach(x => { x.hidden = kind !== "all" && x.dataset.k !== kind; });
  $$("[data-games] details", box).forEach(g => {
    const on = $$(".pk[data-k]:not([hidden])", g), t = of(on), graded = t.W + t.L; g.hidden = !on.length;
    $("[data-rec]", g).textContent = graded ? `${t.W}–${t.L}` : `${on.length} picks`;
    const u = $("[data-units]", g); u.textContent = ""; if (graded) u.appendChild(el("b", {class: t.u > 0 ? "u" : t.u < 0 ? "d" : "s"}, sgn(t.u, 2)));
  });
  const on = rows.filter(x => !x.hidden), t = of(on), left = on.length - t.W - t.L - t.v, line = $("[data-total]", box);
  line.textContent = !rows.length ? "" : !on.length ? "No pick of this prop type this week." : [`${t.W} won`, `${t.L} lost`, t.v && `${t.v} void`, left && `${left} awaiting stats`].filter(Boolean).join(", ") + ", ";
  if (on.length) line.appendChild(el("b", {class: t.u > 0 ? "u" : t.u < 0 ? "d" : "s"}, `${sgn(t.u, 2)} units`));
}
/* the stadium asks for a week: null is the season, which shows this week's list */
document.addEventListener("bowlweek", e => {
  const s = $("#mix [data-sel=week]"); if (!s) return; const cur = $("option[selected]", s).value, w = String(e.detail ?? cur);
  s.value = [...s.options].some(o => o.value === w) ? w : cur; const p = s.closest(".pane"); apply(p); keep(p);
});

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

/* By prop: a heading orders the rows by its column, best first, then worst first. Readable squares, then dashed ones, then empty ones,
   so a few lucky bets never top the list. The first heading brings back the first order. Both price views of one section move together. */
function ranked(sec) {
  const all = $$(".hm.rank table", sec);
  all.forEach(t => {
    t._rows = [...t.tBodies[t.tBodies.length - 1].rows];
    $$("thead th", t).forEach((h, i) => {
      const b = el("button", {type: "button"}, h.textContent); h.textContent = ""; h.appendChild(b);
      b.onclick = () => { const up = h.getAttribute("aria-sort") === "descending"; all.forEach(q => order(q, i, up)); };
    });
  });
}
function order(t, i, up) {
  $$("thead th", t).forEach((h, k) => { h.removeAttribute("aria-sort"); if (i && k === i) h.setAttribute("aria-sort", up ? "ascending" : "descending"); });
  const at = r => { const c = r.cells[i]; return c.dataset.v == null ? [2, 0] : [c.classList.contains("thin") ? 1 : 0, (up ? 1 : -1) * c.dataset.v]; };
  const rows = [...t._rows]; if (i) rows.sort((x, y) => { const [a, b] = at(x), [c, d] = at(y); return a - c || b - d; });
  rows.forEach(r => t.tBodies[t.tBodies.length - 1].appendChild(r));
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
/* Two lines are told apart by blue and orange, and the market (a sportsbook beside a model) is grey. Green, red and yellow keep their meaning: won, lost, the line to beat. */
const INK = ["var(--c1)", "var(--c2)", "var(--c3)"];
const cut0 = (q, a, z) => q < a ? a : q > z ? z : q;
/* the ground: green past the line to beat and red short of it, with faint lines at the ticks */
function ground(s, q) {
  if (q.y0 != null) { const y = cut0(q.y0, q.t, q.h); sv("rect", {x: q.l, y: q.t, width: q.w - q.l, height: y - q.t, class: "gu"}, s); sv("rect", {x: q.l, y, width: q.w - q.l, height: q.h - y, class: "gd"}, s); }
  q.ys.forEach(y => sv("line", {x1: q.l, x2: q.w, y1: y, y2: y, class: "gl"}, s));
}
const beat = (s, q) => { if (q.y0 != null && q.y0 <= q.h && q.y0 >= q.t) sv("line", {x1: q.l, x2: q.w, y1: q.y0, y2: q.y0, class: "be"}, s); if (q.x0 != null) sv("line", {x1: q.x0, x2: q.x0, y1: q.t, y2: q.h, class: "be"}, s); };
const steps = n => { const o = []; for (let v = n.a; v <= n.b + n.s / 2; v += n.s) o.push(Math.abs(v) < n.s / 1e3 ? 0 : v); return o; };
/* one mark: a square, sliding up from the line to beat the first time */
function mark(s, cls, x, y, from, r = 5) {
  const g = sv("g", {transform: `translate(${x.toFixed(1)} ${y.toFixed(1)})`, class: "dot"}, s), m = sv("g", {}, g); sv("circle", {r: 11, fill: "transparent"}, m); sv("rect", {x: -r, y: -r, width: 2 * r, height: 2 * r, class: "mk " + cls}, m);
  if (from && !calm()) m.animate([{transform: `translate(${from[0] - x}px,${from[1] - y}px)`, opacity: 0}, {transform: "none", opacity: 1}], {duration: 600, easing: "cubic-bezier(.2,.7,.2,1)", fill: "backwards"});
  return g;
}
/* two figures against each other, both to beat zero. Each corner says what it means and how many are in it. w: the words for both, only up, only right, neither */
function cross(f, d, h, nm, w) {
  const first = f._w == null, b = box(f, h), r = b.w - 44, T = 26, H = b.h - 66, X = d.map(p => p[0]), Y = d.map(p => p[1]), nx = nice(Math.min(...X, 0), Math.max(...X, 0), 6), ny = nice(Math.min(...Y, 0), Math.max(...Y, 0), 5), x = v => 8 + (v - nx.a) / (nx.b - nx.a) * (r - 16), y = v => T + 8 + (ny.b - v) / (ny.b - ny.a) * (H - T - 16), x0 = x(0), y0 = y(0);
  sv("rect", {x: x0, y: T, width: r - x0, height: y0 - T, class: "gu"}, b.s); sv("rect", {x: 0, y: y0, width: x0, height: H - y0, class: "gd"}, b.s);
  steps(nx).forEach(v => { sv("line", {x1: x(v), x2: x(v), y1: T, y2: H, class: "gl"}, b.s); sv("text", {x: x(v), y: H + 38, "text-anchor": "middle"}, b.s, sgn(v, 0, "%") || "0"); });
  steps(ny).forEach(v => { sv("line", {x1: 0, x2: r, y1: y(v), y2: y(v), class: "gl"}, b.s); sv("text", {x: r + 8, y: y(v) + 4}, b.s, sgn(v, 0, "%")); });
  beat(b.s, {l: 0, w: r, t: T, h: H, y0, x0});
  const n = k => d.filter(p => kind(p) === k).length, kind = p => p[0] > 0 && p[1] > 0 ? "u" : p[0] > 0 ? "r" : p[1] > 0 ? "t" : "d", at = (px, py, end, k, i) => sv("text", {x: px, y: py, "text-anchor": end ? "end" : "start", class: k === "u" ? "tu" : k === "d" ? "td" : "tm"}, b.s, `${w[i]}: ${n(k)}`);
  at(r, T - 9, 1, "u", 0); at(0, T - 9, 0, "t", 1); at(r, H + 17, 1, "r", 2); at(0, H + 17, 0, "d", 3);
  sv("text", {x: r, y: H + 60, "text-anchor": "end"}, b.s, nm[0] + " →"); sv("text", {x: 0, y: H + 60}, b.s, "↑ " + nm[1]);
  return {s: b.s, r, T, H, x, y, from: first ? [x0, y0] : null, cls: p => ({u: "u", d: "d"})[kind(p)] || "m"};
}
/* names beside their squares where there is room. far: look further out and draw a line to the square */
function labels(q, d) {
  const used = d.map(p => [q.x(p[0]) - 7, q.y(p[1]) - 7, 14, 14]), clash = z => z[0] < 2 || z[0] + z[2] > q.r || z[1] < q.T || z[1] + z[3] > q.H || used.some(u => z[0] < u[0] + u[2] && u[0] < z[0] + z[2] && z[1] < u[1] + u[3] && u[1] < z[1] + z[3]);
  return (p, t, far) => {
    const w = t.length * 7.6, px = q.x(p[0]), py = q.y(p[1]), spots = [[px + 10, py - 7], [px - 10 - w, py - 7], [px - w / 2, py - 24], [px - w / 2, py + 9]]; if (far) for (let k = 40; k < 190; k += 15) spots.push([px - w - 6, py - k], [px - w / 2, py - k], [px + 6, py - k], [px - w - 6, py + k], [px + 6, py + k]);
    const at = spots.map(z => [z[0], z[1], w, 15]).find(z => !clash(z)); if (!at) return; used.push(at);
    if (spots.findIndex(z => z[0] === at[0] && z[1] === at[1]) > 3) sv("line", {x1: px, y1: py, x2: Math.max(at[0], Math.min(at[0] + w, px)), y2: at[1] > py ? at[1] : at[1] + 16, style: "stroke:var(--ink);stroke-width:1.5"}, q.s);
    sv("text", {x: at[0], y: at[1] + 12, class: "on"}, q.s, t);
  };
}
/* a line with a square at each week and a soft fill down to the line to beat */
function trace(s, k, col, i, y0, id) {
  const [x, y] = k[k.length - 1], d = "M" + k.map(p => p.map(v => v.toFixed(1)).join(" ")).join("L");
  if (k.length > 1) {
    if (y0 != null) { const G = sv("linearGradient", {id, gradientUnits: "userSpaceOnUse", x1: 0, x2: 0, y1: Math.min(y0, ...k.map(p => p[1])), y2: Math.max(y0, ...k.map(p => p[1]))}, s), u = (y0 - G.getAttribute("y1")) / ((G.getAttribute("y2") - G.getAttribute("y1")) || 1); [[0, UP, .5], [u, UP, 0], [u, DN, 0], [1, DN, .5]].forEach(([o, c, a]) => sv("stop", {offset: o, style: `stop-color:${c};stop-opacity:${a}`}, G)); sv("path", {d: `${d}V${y0}H${k[0][0].toFixed(1)}Z`, fill: `url(#${id})`}, s); }
    draws(sv("path", {d, fill: "none", style: "stroke:" + col, "stroke-width": 3, "stroke-linejoin": "round", pathLength: 1}, s), i);
  }
  k.slice(0, -1).forEach(p => sv("rect", {x: p[0] - 2.5, y: p[1] - 2.5, width: 5, height: 5, style: "fill:" + col}, s)); sv("rect", {x: x - 5, y: y - 5, width: 10, height: 10, class: "mk", style: "fill:" + col}, s);
}
let ids = 0;
/* more than three lines: one small chart each on the same scale */
function panels(f, c, S, W, FM) {
  f.textContent = ""; const G = f.appendChild(el("div", {class: "sm"})), V = S.flatMap(s => W.filter(w => s.values[w] != null).map(w => s.values[w])); if (c.zero) V.push(0); if (c.ref) V.push(c.ref.y);
  const n = nice(Math.min(...V), Math.max(...V), 3), H = 104; S.forEach(() => G.appendChild(el("div")));
  S.forEach((s, j) => {
    const d = G.children[j], k = W.filter(w => s.values[w] != null), z = s.values[k[k.length - 1]], h = el("p"); h.appendChild(el("span", {}, s.name)); h.appendChild(el("b", c.zero ? {class: z > 0 ? "u" : "d"} : {}, FM(z))); d.appendChild(h);
    const w = Math.max(120, d.clientWidth), g = sv("svg", {viewBox: `0 0 ${w} ${H + 18}`, height: H + 18}, d), y = v => 8 + (n.b - v) / (n.b - n.a) * (H - 16), x = q => W.length < 2 ? w / 2 : 8 + (q - W[0]) / (W[W.length - 1] - W[0]) * (w - 16), y0 = c.zero ? y(0) : c.ref ? y(c.ref.y) : null;
    beat(g, {l: 0, w, t: 0, h: H, y0}); if (c.ref) sv("text", {x: 0, y: y0 + 16}, g, c.ref.label.split(" (")[0]); if (!c.ref) sv("line", {x1: 0, x2: w, y1: H, y2: H, class: "gl"}, g);
    trace(g, k.map(q => [x(q), y(s.values[q])]), c.zero ? "var(--c3)" : INK[0], j, c.zero ? y0 : null, "ga" + ids++);
    k.forEach(q => hover(sv("circle", {cx: x(q), cy: y(s.values[q]), r: 11, fill: "transparent", class: "dot"}, g), [s.name, "Week " + q, FM(s.values[q])]));
    sv("text", {x: 0, y: H + 16}, g, "Week " + W[0]); if (W.length > 1) sv("text", {x: w, y: H + 16, "text-anchor": "end"}, g, W[W.length - 1]);
  });
}
/* wins up in green, losses down in red, one pair a week */
function wonlost(f, S, W, FM) {
  const [won, lost] = S.map(s => s.values), b = box(f, 250), t = Math.max(...W.map(w => won[w] || 0)), l = Math.max(...W.map(w => lost[w] || 0)), T = 20, H = 206, u = (H - T) / (t + l || 1), y0 = T + t * u, st = b.w / W.length, bw = Math.min(54, st - 6);
  W.forEach((w, i) => {
    const X = st * (i + .5), a = won[w] || 0, z = lost[w] || 0, g = sv("g", {class: "dot"}, b.s); sv("rect", {x: X - st / 2, y: 0, width: st, height: 236, fill: "transparent"}, g);
    sv("rect", {x: X - bw / 2, y: y0 - a * u, width: bw, height: a * u, fill: UP}, g); sv("rect", {x: X - bw / 2, y: y0, width: bw, height: z * u, fill: DN}, g);
    sv("text", {x: X, y: y0 - a * u - 6, "text-anchor": "middle", class: "tu"}, g, a); sv("text", {x: X, y: y0 + z * u + 16, "text-anchor": "middle", class: "td"}, g, z); sv("text", {x: X, y: 246, "text-anchor": "middle"}, b.s, (i ? "" : st > 60 ? "Week " : "") + w); hover(g, ["Week " + w, `${a} won, ${z} lost`]);
  });
  numbers(f, S, W, FM);
}
const C = {
  lines(f, c) {
    const p = f.closest(".pane"), A = $("[data-from]", p), B = $("[data-to]", p), a = A ? +A.value : 0, z = B ? +B.value : 99, S = c.series.filter(s => Object.keys(s.values).some(w => +w >= a && +w <= z)), W = [...new Set(S.flatMap(s => Object.keys(s.values).map(Number)))].filter(w => w >= a && w <= z).sort((x, y) => x - y), FM = WFMT[c.fmt];
    if (!S.length) { f.textContent = ""; f.appendChild(el("p", {class: "s"}, "No graded history in this range yet.")); return; }
    if (c.type === "stack") return wonlost(f, S, W, FM);
    if (S.length > 3) { panels(f, c, S, W, FM); numbers(f, S, W, FM); return; }
    const b = box(f, 262), V = S.flatMap(s => W.filter(w => s.values[w] != null).map(w => s.values[w])); if (c.zero) V.push(0);
    const n = nice(Math.min(...V), Math.max(...V), 4), l = 40, H = 232, T = 6, y = v => T + 12 + (n.b - v) / (n.b - n.a) * (H - T - 24), last = S.map(s => { const k = W.filter(w => s.values[w] != null); return k[k.length - 1]; });
    /* with room, the name and figure stand at the end of the line; on a phone the names go on top */
    const roomy = b.w > 560, names = S.map((s, i) => [roomy ? s.name : "", FM(s.values[last[i]])]), pad = roomy ? Math.max(...S.map(s => s.name.length)) * 7.4 + 16 : Math.max(...names.map(q => q[1].length)) * 8.6 + 12, r = b.w - pad, x = w => W.length < 2 ? (l + r) / 2 : l + 12 + (w - W[0]) / (W[W.length - 1] - W[0]) * (r - l - 20), y0 = c.zero ? y(0) : null;
    ground(b.s, {l, w: r, t: T, h: H, y0, ys: steps(n).map(y)}); steps(n).forEach(v => sv("text", {x: l - 8, y: y(v) + 4, "text-anchor": "end"}, b.s, v.toFixed(dp(n.s)).replace("-", "−")));
    const gap = W.length < 2 ? 99 : (r - l) / (W[W.length - 1] - W[0]); W.forEach((w, i) => { if (gap > 27 || i % 2 === 0) sv("text", {x: x(w), y: H + 20, "text-anchor": "middle"}, b.s, (i || gap < 60 ? "" : "Week ") + w); });
    const mix = S.some(s => !VEN.test(s.name)); let i0 = 0; const col = S.map(s => mix && VEN.test(s.name) ? INK[2] : INK[i0++]), order = S.map((s, i) => i).sort((i, j) => (col[j] === INK[2]) - (col[i] === INK[2]));
    beat(b.s, {l, w: r, t: T, h: H, y0}); order.forEach(i => trace(b.s, W.filter(w => S[i].values[w] != null).map(w => [x(w), y(S[i].values[w])]), col[i], i, null, ""));
    const ends = S.map((s, i) => ({i, y: y(s.values[last[i]]) + 4})).sort((p, q) => p.y - q.y), step = roomy ? 36 : 18; ends.forEach((e, k) => { e.y = Math.max(e.y, T + 12, k ? ends[k - 1].y + step : 0); }); for (let k = ends.length - 1, m = H - (roomy ? 16 : 0); k >= 0; k--) { ends[k].y = Math.min(ends[k].y, m); m = ends[k].y - step; }
    ends.forEach(({i, y: Y}) => { sv("text", {x: r + 10, y: Y, style: `fill:${col[i]};font-weight:650;font-size:15px`}, b.s, names[i][1]); if (roomy) sv("text", {x: r + 10, y: Y + 16}, b.s, S[i].name); });
    if (!roomy) { const G = el("div", {class: "lgd rt"}); f.insertBefore(G, b.s); S.forEach((s, i) => { const e = el("span"), q = el("i"); q.style.setProperty("--c", col[i]); e.append(q, s.name); G.appendChild(e); }); }
    S.forEach(s => W.filter(w => s.values[w] != null).forEach(w => hover(sv("circle", {cx: x(w), cy: y(s.values[w]), r: 13, fill: "transparent", class: "dot"}, b.s), [s.name, "Week " + w, FM(s.values[w])])));
    numbers(f, S, W, FM);
  },
  map(f, d) {
    const q = cross(f, d, Math.max(340, Math.min(440, f.clientWidth * .8)), ["Better price", "Model likes it more"], ["Good price and model", "Model only", "Price only", "Neither"]), both = p => q.cls(p) === "u";
    [...d].sort((p, z) => both(p) - both(z)).forEach(p => hover(mark(q.s, q.cls(p), q.x(p[0]), q.y(p[1]), q.from), [p[2], `${p[3]} at ${p[4]}`, `Model EV ${sgn(p[1], 1, "%")}, market EV ${sgn(p[0], 1, "%")}`], () => { hide(); location.hash = "mix/pick-" + p[5]; }));
    const put = labels(q, d); d.filter(both).sort((p, z) => z[1] - p[1]).forEach(p => put(p, p[2].split(" ").slice(1).join(" ") || p[2], 0));
  },
  /* one square per model: 2026 across, 2024-25 up. The larger one is the average of every model */
  cloud(f, d) {
    const q = cross(f, d, Math.max(360, Math.min(440, f.clientWidth * .82)), ["2026 return", "2024-25 return"], ["Made money both times", "Only in 2024-25", "Only in 2026", "Lost both times"]);
    [...d].sort((p, z) => p[5] - z[5]).forEach(p => { const n = mark(q.s, p[5] ? "a" : q.cls(p), q.x(p[0]), q.y(p[1]), q.from, p[5] ? 7 : 5); hover(n, [p[2], `2026: ${sgn(p[0], 1, "%")}, ${p[3]} bets`, `2024-25: ${sgn(p[1], 1, "%")}, ${p[4]} bets`]); if (!p[5]) n.setAttribute("tabindex", "-1"); });
    const put = labels(q, d); d.filter(p => p[5]).forEach(p => put(p, "Average of every model", 1));
  },
  /* the yellow line is the total: above it the under won. The grey band is 8 to 15 knots */
  wind(f, d) {
    const first = f._w == null, b = box(f, 350), r = b.w - 44, T = 26, H = 290, Y = d.map(p => p[1]).concat(0), ny = nice(Math.min(...Y), Math.max(...Y), 5), X = d.map(p => p[0]), a = Math.min(6, Math.floor(Math.min(...X))), z = Math.max(17, Math.ceil(Math.max(...X))), x = v => 8 + (v - a) / (z - a) * (r - 16), y = v => T + 8 + (ny.b - v) / (ny.b - ny.a) * (H - T - 16);
    ground(b.s, {l: 0, w: r, t: T, h: H, y0: y(0), ys: steps(ny).map(y)}); sv("rect", {x: x(8), y: T, width: x(15) - x(8), height: H - T, class: "zn"}, b.s); beat(b.s, {l: 0, w: r, t: T, h: H, y0: y(0)});
    for (let v = a; v <= z; v += z - a > 14 ? 2 : 1) sv("text", {x: x(v), y: H + 36, "text-anchor": "middle"}, b.s, v); steps(ny).forEach(v => sv("text", {x: r + 8, y: y(v) + 4}, b.s, Math.abs(v)));
    sv("text", {x: 0, y: T - 9, class: "tu"}, b.s, `Under won: ${d.filter(p => p[1] > 0).length}`); sv("text", {x: 0, y: H + 17, class: "td"}, b.s, `Over won: ${d.filter(p => p[1] < 0).length}`); sv("text", {x: r, y: T - 9, "text-anchor": "end"}, b.s, "Points from the total"); sv("text", {x: r, y: H + 56, "text-anchor": "end"}, b.s, "Forecast wind in knots");
    d.forEach(p => hover(mark(b.s, (p[1] > 0 ? "u" : p[1] < 0 ? "d" : "m") + (p[4] ? " h" : ""), x(p[0]), y(p[1]), first ? [x(p[0]), y(0)] : null), [p[2], p[3], p[0] + " knots forecast"]));
  }
};
/* draw what is on screen, at its real width; hidden charts wait until they are shown */
function draw(p, force) {
  if (!eight(p)) return;
  wide(p); every(p); retro(p); grid(p);
  $$("[data-line],.fg", p).forEach(f => { const w = f.clientWidth; if (!w || !force && f._w === w) return; try { f.dataset.line ? total(f) : C[f.dataset.chart](f, f._d || (f._d = JSON.parse(f.dataset.d))); } catch (e) { console.error(e); f.textContent = f.getAttribute("aria-label"); } f._w = w; });
  $$(".sift", p).forEach(f => { const w = f.clientWidth, k = w + ctls(p).map(c => c.get()).join(); if (!w || f._k === k) return; f._k = k; SIFT.show(f, {which: () => ($("[data-f=by][aria-pressed=true]", p) || {dataset: {v: Object.keys(f._all)[0]}}).dataset.v, calm, hide, tip: tipAt, changed: () => { f._k = w + ctls(p).map(c => c.get()).join(); keep(p); }}); });
}
/* ---- All models: one square per model, piled up where models agree. Each player's row runs from the lowest model to the highest, with both numbers under its ends ---- */
function every(p) {
  const f = $("[data-every]", p); if (!f || p.hidden) return;
  if (window.EVERY === undefined) { if (!f._s) { f._s = document.body.appendChild(el("script", {src: "models.js"})); f._s.onload = () => every(p); f._s.onerror = () => { f.textContent = ""; f.appendChild(el("p", {class: "nt"}, "The forecasts could not be loaded. Reload the page to try again.")); }; } return; }
  const all = window.EVERY, v = Object.fromEntries(ctls(p).map(c => [c.k, c.get()])), W = f.clientWidth, key = [v.stat, v.m, v.g, v.inp, W].join(); if (!all || !W || f._k === key) return; const what = [v.stat, v.g, v.inp].join(); if (f._w !== what) f._all = 0; f._w = what; f._k = key;
  const E = v.inp === "new" && all.new || all, S = E.stats[v.stat] || {rows: []}, c = E.models.indexOf(v.m), R = S.rows.filter(r => !v.g || r[3] === v.g), fm = q => q === -2 ? "–" : q === -1 ? "under " + S.low : S.pct ? q + "%" : (q / S.k).toFixed(S.k > 1 ? 1 : 0), at = q => q === -1 ? S.low * S.k : q;
  $(".chs", f.previousElementSibling).parentNode.hidden = c < 0;
  f.textContent = ""; if (E !== all) f.appendChild(el("p", {class: "nt"}, `${E.models.length} models given 22 extra inputs. Untested for betting.`));
  const L = f.appendChild(el("ul", {class: "fcs"})), show = f._all ? R : R.slice(0, 20);
  show.forEach(r => {
    const li = L.appendChild(el("li")), b = li.appendChild(el("button", {type: "button", class: "fc", "aria-expanded": "false"})), mid = at(r[4]), got = r[5].map((q, i) => [q, i]).filter(q => q[0] > -2), lo = Math.min(...got.map(q => at(q[0]))), hi = Math.max(...got.map(q => at(q[0]))), T = q => S.pct ? q + "%" : (q / S.k).toFixed(S.k > 1 ? 1 : 0);
    b.innerHTML = TRADE.mug(r[0], r[2]); const nm = b.appendChild(el("span", {class: "n"})); nm.appendChild(el("b", {}, r[1])); nm.appendChild(el("span", {}, r[3]));
    const s = b.appendChild(el("span", {class: "evs"})), q = b.appendChild(el("span", {class: "q"})); q.appendChild(el("b", {}, fm(c < 0 ? r[4] : r[5][c]))); if (r[4] === -2) q.appendChild(el("span", {}, "no average")); else if (c > -1) q.appendChild(el("span", {}, `average ${fm(r[4])}`));
    s.setAttribute("role", "img"); s.setAttribute("aria-label", `One square for each of ${got.length} models, from ${T(lo)} to ${T(hi)}. ${r[4] === -2 ? "No average" : "Average " + fm(r[4])}`);
    const w = s.clientWidth, N = Math.floor((w + 2) / 10), X = z => 4 + (hi > lo ? (at(z) - lo) / (hi - lo) : .5) * (N - 1) * 10, piles = {}; got.forEach(([z, i]) => { const k = hi > lo ? Math.round((X(z) - 4) / 10) : Math.floor(N / 2); (piles[k] = piles[k] || []).push(i); });
    const top = Math.max(...Object.values(piles).map(k => k.length)), st = Math.min(10, 90 / top), H = Math.ceil(top * st), g = sv("svg", {viewBox: `0 0 ${w} ${H + 28}`, height: H + 28}, s);
    Object.entries(piles).forEach(([k, a]) => a.sort((y, z) => (z === c) - (y === c)).forEach((i, j) => sv("rect", {x: k * 10, y: H - (j + 1) * st, width: 8, height: st - Math.min(2, st / 4), class: c < 0 ? "one" : i === c ? "one on" : "one off"}, g)));
    sv("line", {x1: 0, x2: w, y1: H + 2, y2: H + 2, class: "ax"}, g); const avg = r[4] > -2, m = X(mid), word = Math.max(30, Math.min(w - 30, m)); if (avg) sv("path", {d: `M${m.toFixed(1)} ${H + 4}l5 7h-10z`, class: "av"}, g);
    sv("text", {x: 0, y: H + 22}, g, T(lo)); if (hi > lo) sv("text", {x: w, y: H + 22, "text-anchor": "end"}, g, T(hi)); if (avg && word > 62 && word < w - 62) sv("text", {x: word, y: H + 22, "text-anchor": "middle"}, g, "average");
    b.onclick = () => { const on = b.getAttribute("aria-expanded") === "true"; b.setAttribute("aria-expanded", String(!on)); if (li.children[1]) { li.children[1].hidden = on; return; } const d = li.appendChild(el("div", {class: "evl"})); [["Market Hawk", got.filter(z => z[1] < E.hawk)], ["This project", got.filter(z => z[1] >= E.hawk)]].filter(z => z[1].length).forEach(([t, a]) => { d.appendChild(el("h3", {}, t)); const o = d.appendChild(el("ul")); a.sort((y, z) => at(z[0]) - at(y[0])).forEach(z => { const e = o.appendChild(el("li", z[1] === c ? {class: "on"} : {})); e.appendChild(el("span", {}, E.models[z[1]])); e.appendChild(el("b", {}, fm(z[0]))); }); }); };
  });
  if (!R.length) f.appendChild(el("p", {class: "nt"}, "No player in this game has a forecast for this stat."));
  if (show.length < R.length) { const b = f.appendChild(el("button", {type: "button", class: "rest"}, "Show all " + R.length)); b.onclick = () => { f._all = 1; f._k = ""; every(p); $$(".fc", f)[20].focus({preventScroll: true}); }; }
}
/* ---- Prop types: every model on every prop (grid.js). A prop's name sorts the models by it; a square says its record ---- */
function grid(p) {
  const f = $("[data-grid]", p); if (!f || p.hidden) return;
  if (window.GRID === undefined) { if (!f._s) { f._s = document.body.appendChild(el("script", {src: "grid.js"})); f._s.onload = () => grid(p); f._s.onerror = () => { f.textContent = ""; f.appendChild(el("p", {class: "nt"}, "The models could not be loaded. Reload the page to try again.")); }; } return; }
  const G = window.GRID; if (!G) { f.textContent = ""; f.appendChild(el("p", {class: "nt"}, "This chart could not be made from the saved tests.")); return; }
  const v = Object.fromEntries(ctls(p).map(c => [c.k, c.get()])), acc = v.show === "acc";
  ["yrs", "ver"].forEach(k => { $(`[data-sel=${k}]`, p).parentNode.hidden = acc; });
  const src = acc ? G.accuracy : G.views[`${v.show}|${v.yrs}`][v.ver], cols = (acc ? G.acc : G.money).filter(k => Object.values(src).some(r => r[k])), by = cols.includes(f._by) ? f._by : acc ? "rec_yds" : "all";
  const later = !acc && v.yrs === "later", season = !acc && v.yrs === "season", since = later || season;
  const other = acc ? null : G.views[`${v.show}|${v.yrs === "2026" || season ? "2025" : "2026"}`][v.ver], then = v.yrs === "2026" || season ? "2024 and 2025" : "2026, weeks 5 to 15";
  const key = [v.show, v.yrs, v.ver, by, f._up, f._all].join(); if (f._k === key) return; f._k = key;
  const thin = c => !acc && c[4] === 2, mark = c => acc ? c[2] : c[4], signed = (x, d) => sgn(x, d, "%");
  /* readable squares first, then thin ones, then none: a few lucky bets never top the list */
  const at = m => { const c = src[m][by]; return !c ? [3, 0] : [thin(c) ? (c[1] < 30 ? 2 : 1) : 0, (f._up ? 1 : -1) * c[0]]; };
  const order = a => a.sort((x, y) => { const [i, j] = at(x), [k, l] = at(y); return i - k || j - l || x.localeCompare(y); });
  const names = Object.keys(src), solo = order(names.filter(m => !G.together.includes(m))), many = order(names.filter(m => G.together.includes(m)));
  const after = m => (w => w ? `Week ${w.join(" and ")} forecasts were made after the games` : "")(since && G.later.rebuilt[m]);
  const said = (m, c, k) => [m + ", " + G.cols[k], ...(acc ? [`Error ${Math.abs(c[0]).toFixed(1)}% ${c[0] < 0 ? "larger" : "smaller"} than the simple forecast's`, `${c[1].toLocaleString("en-US")} player games`]
    : [`${signed(c[0], 1)} on ${c[1].toLocaleString("en-US")} bets, ${c[2]} won and ${c[3]} lost`, c.length > 5 ? `95% range ${signed(c[5], 0)} to ${signed(c[6], 0)}` : later ? "No range from so few weeks" : "Too few to read",
      (o => o ? `${then}: ${signed(o[0], 1)} on ${o[1].toLocaleString("en-US")} bets` : `${then}: no bets`)((other[m] || {})[k]), ...(since && after(m) ? [`${after(m)}, from what was known before the games`] : [])])];
  f.textContent = "";
  const hm = f.appendChild(el("div", {class: "hm mg", tabindex: "0", role: "region", "aria-label": "Every model by prop, scrolls sideways"})), t = hm.appendChild(el("table")), head = t.appendChild(el("thead")).appendChild(el("tr"));
  head.appendChild(el("th", {scope: "col"}, "Model"));
  cols.forEach(k => { const h = head.appendChild(el("th", {scope: "col"})), b = h.appendChild(el("button", {type: "button"}, G.cols[k])); if (k === by) h.setAttribute("aria-sort", f._up ? "ascending" : "descending"); b.onclick = () => { f._up = k === by && !f._up; f._by = k; const x = hm.scrollLeft; grid(p); const n = $(".mg", f); n.scrollLeft = x; $$("thead button", n)[cols.indexOf(k)].focus({preventScroll: true}); }; });
  const row = (body, m) => {
    const tr = body.appendChild(el("tr")), th = tr.appendChild(el("th", {scope: "row"})), now = G.now[m];
    th.appendChild(now ? el("a", {href: "#allmodels/m-" + encodeURIComponent(now)}, m) : el("span", {class: "m"}, m)); if (G.what[m]) th.title = G.what[m]; if (acc && G.knew.includes(m)) th.appendChild(el("span", {}, "Knew who played")); if (since && G.later.rebuilt[m]) th.appendChild(el("span", {}, `Week ${G.later.rebuilt[m].join(" and ")} rebuilt`));
    cols.forEach(k => {
      const c = src[m][k]; if (!c) { tr.appendChild(el("td", {class: "hx"})); return; }
      const td = tr.appendChild(el("td", {class: "hc " + (thin(c) ? "thin" : mark(c) === 1 ? "pos" : mark(c) === -1 ? "neg" : "flat") + (c[0] < 0 ? " neg0" : ""), style: `--h:${(Math.min(Math.abs(c[0]) / (acc ? 15 : 30), 1) * (thin(c) ? .2 : 1)).toFixed(2)}`}));
      td.appendChild(el("b", {}, signed(c[0], acc ? 1 : 0))); td.appendChild(el("span", {}, c[1].toLocaleString("en-US")));
      const lines = said(m, c, k);
      if (acc) { hover(td, lines); td.addEventListener("click", e => { e.stopPropagation(); const r = td.getBoundingClientRect(); tipAt(r.left + r.width / 2, r.top, lines); }); }          // the page's own click closes notes
      else hover(td, lines, e => { if (e) { e.stopPropagation(); td.blur(); } betSheet({m, k, c, lines, view: v.yrs, key: `${v.show}|${v.ver}|${m}`, when: $("[data-sel=yrs]", p).selectedOptions[0].textContent, all: k === "all", cols: G.cols}); });
    });
  };
  const body = t.appendChild(el("tbody")); (f._all ? solo : solo.slice(0, 20)).forEach(m => row(body, m));
  if (many.length) { const b = t.appendChild(el("tbody")), h = b.appendChild(el("tr", {class: "set"})); h.appendChild(el("th", {scope: "row"}, "Several together")); h.appendChild(el("td", {colspan: cols.length})); many.forEach(m => row(b, m)); }
  hm.addEventListener("scroll", hide, {passive: true});
  const cells = names.flatMap(m => cols.filter(k => src[m][k] && !thin(src[m][k])).map(k => [m, k, src[m][k]])), up = cells.filter(x => mark(x[2]) === 1), down = cells.filter(x => mark(x[2]) === -1);
  const nt = f.appendChild(el("p", {class: "nt"})); nt.appendChild(el("span", {class: "hs"}, "Scroll sideways for the rest. "));
  nt.appendChild(document.createTextNode(acc ? "How much smaller each forecast's error is than a simple forecast's on 2024 and 2025 games, with the player games under it. Outlined: passed its test, or did worse. "
    : "Return on money staked, with the bet count under it. Outlined: the whole 95% range is on one side of break-even. Faded: under 30 bets or 5 weeks. "));
  if (!f._all && solo.length > 20) { const b = el("button", {type: "button", class: "rest"}, `Show all ${solo.length} models`); b.onclick = () => { f._all = 1; grid(p); }; hm.after(b); b.after(nt); }
  const none = acc ? G.untested : G.unpriced;
  if (later) f.appendChild(el("p", {class: "nt"}, `${Object.keys(G.later.rebuilt).length ? "Models marked rebuilt made that week's forecasts after the games, from what was known before them; the rest made them before the games. All miss" : "The models made these forecasts before the games, so they miss"} later injury news that prices may have had. No square is marked above or below break-even: there are too few weeks for a range. A prop with no column had no bet. Anytime TD has no mixed version.${G.later.no_td.length ? ` No anytime TD figures for week ${G.later.no_td.join(", ")}.` : ""}${G.later.missing.length ? ` No ${G.later.label.replace("2026, ", "")} figures for ${G.later.missing.join("; ")}.` : ""}${Object.entries(G.later.short).map(([m, w]) => ` ${m} has week ${w.join(" and ")} only.`).join("")} Market Hawk models are the versions from before the December 24 retraining.`));
  else f.appendChild(el("p", {class: "nt"}, `${up.length} of ${cells.length.toLocaleString("en-US")} squares ${acc ? "are clearly better than the simple forecast" : "are clearly above break-even"} and ${down.length} ${acc ? "clearly worse" : "clearly below"}. ${none.length ? (acc ? "No accuracy score: " : "No price test: ") + none.join("; ") + ". " : ""}Market Hawk models are the versions from before the December 24 retraining.`));
  if (season) f.appendChild(el("p", {class: "nt"}, `${Object.keys(G.later.rebuilt).length ? "Models marked rebuilt made that week's forecasts after the games, from what was known before them. " : ""}Forecasts after week 15 miss later injury news that prices may have had. Anytime TD has no mixed version.${G.later.no_td.length ? ` No anytime TD figures for week ${G.later.no_td.join(", ")}.` : ""}${G.later.missing.length ? ` Weeks 5 to 15 only: ${G.later.missing.join("; ")}.` : ""}${Object.entries(G.later.short).map(([m, w]) => ` After week 15, ${m} has week ${w.join(" and ")} only.`).join("")}`));
  if (!acc && up.length) {
    const d = f.appendChild(el("details", {class: "dd"})); if (f._open) d.open = true; d.ontoggle = () => { f._open = d.open; };
    d.appendChild(el("summary")).appendChild(el("span", {}, `The ${up.length === 1 ? "one square" : up.length + " squares"} clearly above break-even`));
    const L = d.appendChild(el("div")).appendChild(el("ul", {class: "why"}));
    up.sort((a, b) => b[2][0] - a[2][0]).forEach(([m, k, c]) => { const o = (other[m] || {})[k]; L.appendChild(el("li", {}, `${m}, ${G.cols[k]}: ${signed(c[0], 1)} on ${c[1]} bets. ${then}: ${o ? `${signed(o[0], 1)} on ${o[1]}` : "no bets"}.`)); });
  }
  wide(p);
}
/* ---- the bets behind one square, in the page's pick pop-up ---- */
function betList(view, then) {
  if ((window.BETS || {})[view]) return then(window.BETS[view]);
  const s = document.body.appendChild(el("script", {src: `bets-${view}.js`})); s.onload = () => then((window.BETS || {})[view]); s.onerror = () => { s.remove(); then(); };
}
let betsAt = null;          /* where the page was: closing through history can jump to the top instead */
function betsStay() { if (betsAt === null) return; const y = betsAt; betsAt = null; scrollTo(0, y); requestAnimationFrame(() => scrollTo(0, y)); }
function listSheet(id, name, what, lines, wait) {
  const d = $("#drawer"), b = $(".dbody", d); hide(); b.textContent = ""; b.dataset.cell = id;
  const h = b.appendChild(el("h2", {tabindex: "-1"}, name)); b.appendChild(el("p", {class: "dm"}, what));
  lines.forEach(t => b.appendChild(el("p", {class: "db"}, t)));
  const box = b.appendChild(el("div", {role: "status"}, wait));
  $("[data-share]", d).hidden = true; if (!d.open) { betsAt = scrollY; d.dataset.bets = "1"; history[history.state && history.state.bets ? "replaceState" : "pushState"]({bets: 1}, ""); d.showModal(); } d.scrollTop = 0; h.focus({preventScroll: true});          // Back closes it
  return box;
}
function betSheet(q) {
  const b = $("#drawer .dbody"), want = [q.view, q.key, q.k].join(), box = listSheet(want, q.m, `${q.cols[q.k]}, ${q.when}`, q.lines.slice(1), "Loading the bets");
  betList(q.view, B => {
    if (b.dataset.cell !== want) return;
    box.textContent = ""; box.removeAttribute("role");
    const on = atob((B && B.m[q.key]) || ""), rows = B ? B.b.filter((r, i) => on.charCodeAt(i >> 3) & 1 << (i & 7) && (q.all ? B.k[r[3]] !== "tds" : B.k[r[3]] === q.k)) : [];
    if (!rows.length) return void box.appendChild(el("p", {class: "db"}, B ? "The bets behind this square are not saved yet." : "The bets could not be loaded. Reload the page."));
    if (rows.length !== q.c[1]) box.appendChild(el("p", {class: "db"}, `This list has ${rows.length.toLocaleString("en-US")} bets and the square counted ${q.c[1].toLocaleString("en-US")}.`));
    const list = n => {
      const t = el("table"), head = t.appendChild(el("thead")).appendChild(el("tr")), body = t.appendChild(el("tbody")); let week = "";
      ["Player", "Bet", "Result"].forEach((x, i) => head.appendChild(el("th", {scope: "col", class: i < 2 ? "l" : ""}, x)));
      rows.slice(0, n).forEach(([season, wk, who, mk, line, side, res]) => {
        const at = `${season} week ${wk}`; if (at !== week) { week = at; body.appendChild(el("tr", {class: "wk"})).appendChild(el("th", {scope: "rowgroup", colspan: 3, class: "l"}, at)); }
        const tr = body.appendChild(el("tr")); tr.appendChild(el("td", {class: "l"}, B.p[who]));
        tr.appendChild(el("td", {class: "l"}, side === 2 ? "Yes" : `${side ? "Under" : "Over"} ${line}` + (q.all ? ` ${q.cols[B.k[mk]].toLowerCase()}` : "")));
        tr.appendChild(el("td", {class: ["lost", "won", ""][res]}, ["Lost", "Won", "Push"][res]));
      });
      return t;
    };
    const w = box.appendChild(el("div", {class: "tw betl"})); w.appendChild(list(50));
    if (rows.length > 50) { const more = box.appendChild(el("button", {type: "button", class: "btn"}, `Show all ${rows.length.toLocaleString("en-US")} bets`)); more.onclick = () => { w.textContent = ""; w.appendChild(list(rows.length)); more.remove(); w.tabIndex = -1; w.focus({preventScroll: true}); }; }
  });
}
/* a model pair's picks by week, from pair-picks.js: 2026, or 2024 and 2025 */
function pairSheet(key, name, yr) {
  const b = $("#drawer .dbody"), id = "pair " + key + " " + (yr || ""), box = listSheet(id, name, "", [], "Loading the picks");
  const show = () => {
    if (b.dataset.cell !== id) return;
    const F = window.PAIRPICKS, x = F && F.p[key]; box.textContent = ""; box.removeAttribute("role"); box.className = "ui wkp";
    if (!x) return void box.appendChild(el("p", {class: "nt"}, "The picks could not be loaded. Reload the page."));
    const many = x.y.length > 1, units = (t, u, s) => el(t, {class: s > 0 ? "u" : s < 0 ? "d" : "s"}, u);
    const tabs = many && box.appendChild(el("div", {class: "vw"})).appendChild(el("div", {role: "group", "aria-label": "Years"})), out = box.appendChild(el("div"));
    const year = p => {
      $(".dm", b).textContent = many ? x.w : `${x.w}, ${p.yr}`; out.textContent = "";
      if (tabs) $$("button", tabs).forEach(t => t.setAttribute("aria-pressed", String(t.textContent === p.yr)));
      const sum = out.appendChild(el("div", {class: "tot"}));
      p.t.forEach(([n, rec, u, s]) => { const c = sum.appendChild(el("div")); c.appendChild(el("span", {}, n)); if (u) c.appendChild(units("b", u, s)); c.appendChild(el("span", {}, rec)); });
      p.n.forEach(t => out.appendChild(el("p", {class: "nt"}, t)));
      p.k.forEach(([n, rec, u, s, rows]) => {
        const w = out.appendChild(el("details")), h = w.appendChild(el("summary")); h.appendChild(el("span", {}, n)); h.appendChild(el("span", {class: "rr"}, rec)); h.appendChild(units("b", u, s));
        w.addEventListener("toggle", () => { if (w.open && !w.children[1]) w.appendChild(el("div", {class: "pks", style: "--c:96px 64px"})).innerHTML = rows.map(i => F.h[i]).join(""); });
      });
    };
    if (tabs) x.y.forEach(p => tabs.appendChild(el("button", {type: "button"}, p.yr)).addEventListener("click", () => year(p)));
    year(x.y.find(p => p.id === yr) || x.y[0]);
  };
  if (window.PAIRPICKS) return show();
  const s = document.body.appendChild(el("script", {src: "pair-picks.js"})); s.onload = show; s.onerror = () => { s.remove(); show(); };
}
document.addEventListener("click", e => { const t = e.target.closest("[data-pair]"); if (t) pairSheet(t.dataset.pair, $("th", t.closest("tr")).textContent.replace(/^\d+\. /, ""), t.dataset.yr); });
$("#drawer").addEventListener("close", () => { const d = $("#drawer"); $("[data-share]", d).hidden = false; if (!d.dataset.bets) return; delete d.dataset.bets; $(".dbody", d).dataset.cell = ""; if (history.state && history.state.bets) history.back(); else betsStay(); });
addEventListener("popstate", () => { const d = $("#drawer"); if (d.open && d.dataset.bets && !(history.state && history.state.bets)) d.close(); else if (!d.open) betsStay(); });
/* ---- Simulator: the retro game, loaded when the page first opens ---- */
function retro(p) {
  const b = $("[data-retro]", p); if (!b || p.hidden) return; if (b._r) return b._r.id === $("[data-sel=game]", b).value ? b._r.paint() : b._r.choose(); if (b._s) return;
  const up = () => { b._r = RETROGAME.mount(b, JSON.parse(b.dataset.retro)); }; if (window.RETROGAME) return up();
  b._s = document.body.appendChild(el("script", {src: "retro.js"})); b._s.onload = up; b._s.onerror = () => { b.replaceWith(el("p", {class: "nt"}, "The game could not be loaded. Reload the page.")); };
}
/* a tracker's name in the heat map opens its rows below */
document.addEventListener("click", e => { const b = e.target.closest("[data-pickt]"); if (!b) return; const s = $("[data-tracker]", b.closest(".pane")); s.value = b.dataset.pickt; s.dispatchEvent(new Event("change", {bubbles: true})); s.closest(".sec").scrollIntoView({behavior: calm() ? "auto" : "smooth"}); s.focus({preventScroll: true}); });
/* a map wider than the screen fades at its edge and says that it scrolls */
function wide(p) { $$(".hm,.tbl", p).forEach(h => { if (!h.clientWidth) return; const on = () => h.classList.toggle("cut", h.scrollWidth - h.clientWidth - h.scrollLeft > 4); on(); if (h.matches(".hm")) { let s = h.nextElementSibling; if (s && s.matches("button")) s = s.nextElementSibling; if (s) s.classList.toggle("far", h.scrollWidth > h.clientWidth + 4); } h.onscroll = on; }); }
/* a page is shown: its strip scrolls to its name, its note goes to the top bar */
function show(p) {
  const n = $(".mn [aria-current]", p), s = $(".mn", p), note = document.getElementById("note"); if (n && s.scrollWidth > s.clientWidth) s.scrollLeft = n.offsetLeft - 60;
  const u = $(".hd .un", p); if (u && matchMedia("(min-width:1100px)").matches) note.replaceChildren(u.cloneNode(true));
  if (p.id === "mix" && TR && TR.dome && $(".cols", p)) { if (!TR.dome.el.isConnected) $(".cols", p).before(TR.dome.el); TR.dome.show(); }
  draw(p);
}
document.addEventListener("click", e => { const b = e.target.closest("[data-f]"); if (!b || !eight(b)) return; $$("button", b.parentNode).forEach(x => x.setAttribute("aria-pressed", String(x === b))); const p = b.closest(".pane"); if (b.dataset.f === "by") sift(p).dataset.r = ""; apply(p); keep(p); draw(p); });
document.addEventListener("change", e => {
  const s = e.target, p = eight(s) && s.closest(".pane"); if (!p) return;
  if ("from" in s.dataset || "to" in s.dataset) { const a = $("[data-from]", p), z = $("[data-to]", p); if (+a.value > +z.value) (s === a ? z : a).value = s.value; draw(p, true); }
  apply(p); keep(p); draw(p);
});
document.addEventListener("toggle", e => { if (e.target.open && !e.target.matches(".wg")) draw(e.target.closest(".pane")); }, true);
$$("table[data-sortable]").forEach(sortable);
new Set($$(".hm.rank").map(h => h.closest(".sec"))).forEach(ranked);
$$(".tbl[data-cap]").forEach(t => cut(t, $$("tbody tr", t)));
$$(".pks[data-cap]").forEach(l => { if (!l.id || !$(`[data-list="${l.id}"],[data-only="${l.id}"]`)) cut(l, $$(".pk:not(.pkh)", l)); });
$$(".eight .pane").forEach(apply);
return {show, draw, hide, restore, address};
})();
