/* The nine pages under More: tables that sort, lists that filter, and the charts. The pages are already on screen as plain HTML; this adds to them. */
window.MORE = (() => {
"use strict";
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const NS = "http://www.w3.org/2000/svg", tip = document.getElementById("tip"), TR = window.TRADE;
const UP = "var(--up)", DN = "var(--dn)", INK = "var(--ink)", LT = "var(--lt)", GREY = "var(--ring)", BG = "var(--bg)";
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
function yax(b, n, y, fm, r) { for (let v = n.a; v <= n.b + n.s / 2; v += n.s) { const z = Math.abs(v) < n.s / 1e3; sv("line", {x1: 0, x2: r, y1: y(v), y2: y(v), class: z ? "z" : "gr"}, b.s); sv("text", {x: r + 8, y: y(v) + 4}, b.s, fm(z ? 0 : v)); } }
const square = (s, x, y, r, a) => sv("rect", {x: x - r, y: y - r, width: 2 * r, height: 2 * r, class: "dot", ...a}, s);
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
/* more than three lines: one small chart each on the same scale, with the rest faint behind it */
function panels(f, c, S, W, FM) {
  f.textContent = ""; const G = f.appendChild(el("div", {class: "sm"})), V = S.flatMap(s => W.filter(w => s.values[w] != null).map(w => s.values[w])); if (c.zero) V.push(0); if (c.ref) V.push(c.ref.y);
  const n = nice(Math.min(...V), Math.max(...V), 3), H = 92; S.forEach(() => G.appendChild(el("div")));
  S.forEach((s, j) => {
    const d = G.children[j], k = W.filter(w => s.values[w] != null), z = s.values[k[k.length - 1]], h = el("p"); h.appendChild(el("span", {}, s.name)); h.appendChild(el("b", c.zero ? {class: z > 0 ? "u" : "d"} : {}, FM(z))); d.appendChild(h);
    const w = Math.max(120, d.clientWidth), g = sv("svg", {viewBox: `0 0 ${w} ${H + 18}`, height: H + 18}, d), y = v => 6 + (n.b - v) / (n.b - n.a) * (H - 12), x = q => W.length < 2 ? w / 2 : 4 + (q - W[0]) / (W[W.length - 1] - W[0]) * (w - 8), P = t => "M" + W.filter(q => t.values[q] != null).map(q => x(q).toFixed(1) + " " + y(t.values[q]).toFixed(1)).join("L");
    const col = c.zero ? (z > 0 ? UP : DN) : INK, y0 = y(c.zero ? 0 : n.a);
    S.forEach(t => { if (t !== s) sv("path", {d: P(t), fill: "none", stroke: "var(--hair)", "stroke-width": 2}, g); });
    if (n.a <= 0 && n.b >= 0) sv("line", {x1: 0, x2: w, y1: y(0), y2: y(0), class: "z"}, g); if (c.ref) { sv("line", {x1: 0, x2: w, y1: y(c.ref.y), y2: y(c.ref.y), stroke: "var(--soft2)", "stroke-dasharray": "4 4"}, g); sv("text", {x: 0, y: y(c.ref.y) + 16}, g, c.ref.label.split(" (")[0]); }
    if (k.length > 1) sv("path", {d: `${P(s)}V${y0.toFixed(1)}H${x(k[0]).toFixed(1)}Z`, fill: col, opacity: .16}, g); draws(sv("path", {d: P(s), fill: "none", stroke: col, "stroke-width": 2.5, pathLength: 1}, g), j);
    k.forEach((q, i) => hover(square(g, x(q), y(s.values[q]), i === k.length - 1 ? 4 : 2.5, {fill: col}), [s.name, "Week " + q, FM(s.values[q])]));
    sv("text", {x: 0, y: H + 16}, g, "Week " + W[0]); if (W.length > 1) sv("text", {x: w, y: H + 16, "text-anchor": "end"}, g, W[W.length - 1]);
  });
}
const C = {
  lines(f, c) {
    const p = f.closest(".pane"), A = $("[data-from]", p), B = $("[data-to]", p), a = A ? +A.value : 0, z = B ? +B.value : 99, S = c.series.filter(s => Object.keys(s.values).some(w => +w >= a && +w <= z)), W = [...new Set(S.flatMap(s => Object.keys(s.values).map(Number)))].filter(w => w >= a && w <= z).sort((x, y) => x - y), FM = WFMT[c.fmt];
    if (!S.length) { f.textContent = ""; f.appendChild(el("p", {class: "s"}, "No graded history in this range yet.")); return; }
    if (S.length > 3) { panels(f, c, S, W, FM); numbers(f, S, W, FM); return; }
    const b = box(f, 236), V = S.flatMap(s => W.filter(w => s.values[w] != null).map(w => s.values[w])); if (c.zero || c.type === "stack") V.push(0);
    const n = nice(Math.min(...V), Math.max(...V), 4), r = b.w - 48, y = v => 12 + (n.b - v) / (n.b - n.a) * 190, x = w => W.length < 2 ? r / 2 : 6 + (w - W[0]) / (W[W.length - 1] - W[0]) * (r - 12);
    yax(b, n, y, v => v.toFixed(dp(n.s)).replace("-", "−"), r); W.forEach((w, i) => { if ((W.length < 9 || i % 2 === 0) && !(i === 1 && x(W[1]) - x(W[0]) < 58)) sv("text", {x: x(w), y: 230, "text-anchor": i ? i === W.length - 1 && W.length > 1 ? "end" : "middle" : W.length < 2 ? "middle" : "start"}, b.s, (i ? "" : "Week ") + w); });
    /* won and lost are green and red; a sportsbook is grey, as the market is everywhere; a model is white or yellow */
    const mine = [[INK, ""], [LT, ""], [INK, "5 4"]], mkt = [[GREY, ""], [GREY, "6 4"], [GREY, "2 4"]]; let i0 = 0, i1 = 0;
    const st = S.map(s => c.type === "stack" ? [/won/i.test(s.name) ? UP : DN, ""] : VEN.test(s.name) && S.some(q => !VEN.test(q.name)) || S.every(q => VEN.test(q.name)) ? mkt[i1++ % 3] : mine[i0++ % 3]);
    const G = el("div", {class: "lgd"}); f.insertBefore(G, b.s);
    S.forEach((s, i) => {
      const k = W.filter(w => s.values[w] != null), [col, dash] = st[i], d = "M" + k.map(w => x(w).toFixed(1) + " " + y(s.values[w]).toFixed(1)).join("L");
      if (k.length > 1) { const e = sv("path", {d, fill: "none", stroke: col, "stroke-width": 2.5, ...(dash ? {"stroke-dasharray": dash} : {pathLength: 1})}, b.s); if (!dash) draws(e, i); }
      k.forEach(w => hover(square(b.s, x(w), y(s.values[w]), k.length > 1 ? 3.5 : 5, {fill: col}), [s.name, "Week " + w, FM(s.values[w])]));
      const e = el("span"), q = el("i"); q.style.background = dash ? `repeating-linear-gradient(90deg,${col} 0 4px,transparent 4px 7px)` : col; e.appendChild(q); e.appendChild(document.createTextNode(s.name + " ")); e.appendChild(el("b", {}, FM(s.values[k[k.length - 1]]))); G.appendChild(e);
    });
    numbers(f, S, W, FM);
  },
  map(f, d) {
    const b = box(f, Math.max(300, Math.min(400, f.clientWidth * .72))), r = b.w - 44, H = b.h - 44, X = d.map(p => p[0]).concat(0), Y = d.map(p => p[1]).concat(0), nx = nice(Math.min(...X), Math.max(...X), 6), ny = nice(Math.min(...Y), Math.max(...Y), 6), x = v => (v - nx.a) / (nx.b - nx.a) * r, y = v => 8 + (ny.b - v) / (ny.b - ny.a) * (H - 8);
    sv("rect", {x: x(0), y: 8, width: r - x(0), height: y(0) - 8, fill: "url(#sg)", opacity: .55}, b.s); yax(b, ny, y, v => sgn(v, 0, "%"), r);
    for (let v = nx.a; v <= nx.b + .01; v += nx.s) { const z = Math.abs(v) < .01; sv("line", {x1: x(v), x2: x(v), y1: 8, y2: H, class: z ? "z" : "gr"}, b.s); sv("text", {x: x(v), y: H + 17, "text-anchor": v === nx.a ? "start" : "middle"}, b.s, sgn(z ? 0 : v, 0, "%")); }
    sv("text", {x: r, y: H + 38, "text-anchor": "end"}, b.s, "Market EV"); sv("text", {x: 6, y: 24}, b.s, "Model EV");
    const both = p => p[0] > 0 && p[1] > 0;
    [...d].sort((p, q) => both(p) - both(q)).forEach(p => hover(square(b.s, x(p[0]), y(p[1]), both(p) ? 6 : 4, {fill: both(p) ? UP : p[0] > 0 || p[1] > 0 ? "var(--mid)" : BG, stroke: both(p) ? BG : "var(--mid)", "stroke-width": 1.5}), [p[2], `${p[3]} at ${p[4]}`, `Model EV ${sgn(p[1], 1, "%")}, market EV ${sgn(p[0], 1, "%")}`], () => { hide(); location.hash = "mix/pick-" + p[5]; }));
    const used = d.map(p => [x(p[0]) - 7, y(p[1]) - 7, 14, 14]), clash = q => q[0] < 2 || q[0] + q[2] > r || q[1] < 26 || q[1] + q[3] > H || used.some(u => q[0] < u[0] + u[2] && u[0] < q[0] + q[2] && q[1] < u[1] + u[3] && u[1] < q[1] + q[3]);
    d.filter(both).sort((p, q) => q[1] - p[1]).forEach(p => { const t = p[2].split(" ").slice(1).join(" ") || p[2], w = t.length * 7.6, px = x(p[0]), py = y(p[1]), at = [[px + 10, py - 7], [px - 10 - w, py - 7], [px - w / 2, py - 24], [px - w / 2, py + 9]].map(q => [q[0], q[1], w, 15]).find(q => !clash(q)); if (at) { used.push(at); sv("text", {x: at[0], y: at[1] + 12, class: "v"}, b.s, t); } });
  },
  /* one square per model: 2026 across, 2024-25 up. Only the average is marked, so no model reads as a pick */
  cloud(f, d) {
    const b = box(f, 300), r = b.w - 44, H = b.h - 44, X = d.map(p => p[0]).concat(0), Y = d.map(p => p[1]).concat(0), nx = nice(Math.min(...X), Math.max(...X), 6), ny = nice(Math.min(...Y), Math.max(...Y), 5), x = v => 6 + (v - nx.a) / (nx.b - nx.a) * (r - 12), y = v => 8 + (ny.b - v) / (ny.b - ny.a) * (H - 8);
    yax(b, ny, y, v => sgn(v, 0, "%"), r);
    for (let v = nx.a; v <= nx.b + .01; v += nx.s) { const z = Math.abs(v) < .01; sv("line", {x1: x(v), x2: x(v), y1: 8, y2: H, class: z ? "z" : "gr"}, b.s); sv("text", {x: x(v), y: H + 17, "text-anchor": v === nx.a ? "start" : "middle"}, b.s, sgn(z ? 0 : v, 0, "%")); }
    sv("text", {x: r, y: H + 38, "text-anchor": "end"}, b.s, "Return in 2026"); sv("text", {x: 6, y: 24}, b.s, "Return in 2024-25");
    [...d].sort((p, q) => p[5] - q[5]).forEach(p => { const n = square(b.s, x(p[0]), y(p[1]), p[5] ? 6 : 4, {fill: p[5] ? LT : "var(--soft2)", stroke: BG, "stroke-width": 1.5}); hover(n, [p[2], `2026: ${sgn(p[0], 1, "%")}, ${p[3]} bets`, `2024-25: ${sgn(p[1], 1, "%")}, ${p[4]} bets`]); if (!p[5]) n.setAttribute("tabindex", "-1"); });
  },
  wind(f, d) {
    const b = box(f, 330), r = b.w - 44, H = 286, Y = d.map(p => p[1]).concat(0), ny = nice(Math.min(...Y), Math.max(...Y), 5), X = d.map(p => p[0]), a = Math.min(6, Math.floor(Math.min(...X))), z = Math.max(17, Math.ceil(Math.max(...X))), x = v => (v - a) / (z - a) * r, y = v => 8 + (ny.b - v) / (ny.b - ny.a) * (H - 8);
    sv("rect", {x: x(8), y: 8, width: x(15) - x(8), height: H - 8, fill: "var(--band)"}, b.s); yax(b, ny, y, v => sgn(v, 0), r); for (let v = a; v <= z; v += z - a > 14 ? 2 : 1) sv("text", {x: x(v), y: H + 17, "text-anchor": v === a ? "start" : "middle"}, b.s, v);
    sv("text", {x: r, y: H + 38, "text-anchor": "end"}, b.s, "Forecast wind, knots"); sv("text", {x: 6, y: 24}, b.s, "Points under the total");
    d.forEach(p => { const c = p[1] > 0 ? UP : DN; hover(square(b.s, x(p[0]), y(p[1]), 5, p[4] ? {fill: BG, stroke: c, "stroke-width": 2.5} : {fill: c}), [p[2], p[3], p[0] + " knots forecast"]); });
  }
};
/* draw what is on screen, at its real width; hidden charts wait until they are shown */
function draw(p, force) {
  if (!eight(p)) return;
  wide(p);
  $$("[data-line],.fg", p).forEach(f => { const w = f.clientWidth; if (!w || !force && f._w === w) return; try { f.dataset.line ? total(f) : C[f.dataset.chart](f, f._d || (f._d = JSON.parse(f.dataset.d))); } catch (e) { console.error(e); f.textContent = f.getAttribute("aria-label"); } f._w = w; });
  $$(".sift", p).forEach(f => { const w = f.clientWidth, k = w + ctls(p).map(c => c.get()).join(); if (!w || f._k === k) return; f._k = k; SIFT.show(f, {which: () => ($("[data-f=by][aria-pressed=true]", p) || {dataset: {v: Object.keys(f._all)[0]}}).dataset.v, calm, hide, tip: tipAt, changed: () => { f._k = w + ctls(p).map(c => c.get()).join(); keep(p); }}); });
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
