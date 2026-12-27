/* Trends, "Do bigger edges win more?": every graded pick is a square on a histogram of its edge. Drag across a range and those picks turn green or red and
   move to the week they were played, while the record beside the title counts only them. Data and totals come from more.py (sift). */
window.SIFT = (() => {
"use strict";
const $ = (s, r) => r.querySelector(s), mk = (n, c, p, t) => { const e = document.createElement(n); if (c) e.className = c; if (t != null) e.textContent = t; return p.appendChild(e); };
const sgn = (v, d) => { const t = Math.abs(v).toFixed(d); return (+t === 0 ? "" : v > 0 ? "+" : "−") + t; };
const REPS = 4000;

/* 95% range of the return, resampling whole games, as the rest of the page does it. The draws are made once, so a range does not flicker while dragging */
function resampler(n) {
  let s = 11; const next = () => { s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return (t ^ t >>> 14) >>> 0; };
  const pick = new Uint16Array(REPS * n).map(() => next() >>> 16);
  return (sum, cnt) => {
    const live = []; for (let g = 0; g < n; g++) if (cnt[g]) live.push(g);
    if (live.length < 5) return null;
    const m = live.length, out = [];
    for (let r = 0; r < REPS; r++) { let a = 0, b = 0; for (let k = 0; k < m; k++) { const g = live[pick[r * n + k] * m >>> 16]; a += sum[g]; b += cnt[g]; } out.push(a / b); }
    out.sort((x, y) => x - y); return [out[Math.floor(REPS * .025)], out[Math.floor(REPS * .975)]];
  };
}

function show(f, o) {
  const all = f._all || (f._all = JSON.parse(f.dataset.sift)), key = o.which(), d = all[key], N = d.p.length;
  const S = f._s || (f._s = {});
  if (!S.wrap) {
    f.textContent = "";
    S.top = mk("div", "acc sft", f); S.big = mk("p", "big", S.top); S.say = mk("p", "sy", S.top); S.all = mk("button", "sfa", S.top, "All picks"); S.all.type = "button"; S.all.onclick = () => { set(D().lo, D().hi); done(); }; S.st = mk("div", "st", f);
    S.v = ["Won", "Prices needed", "95% range"].map(t => { const q = mk("div", "", S.st); mk("span", "", q, t); return mk("b", "", q); });
    S.wrap = mk("div", "sfw", f); S.cv = mk("canvas", "", S.wrap); S.cv.setAttribute("aria-hidden", "true");
    S.h = ["Lowest edge", "Highest edge"].map((t, i) => { const b = mk("button", "sfh", S.wrap); b.type = "button"; b.setAttribute("role", "slider"); b.setAttribute("aria-label", t); b.onkeydown = e => keys(e, i); return b; });
    S.live = mk("p", "sr", f); S.live.setAttribute("aria-live", "polite");
    S.wrap.onpointerdown = down; S.wrap.onpointermove = move; S.wrap.onpointerup = up; S.wrap.onpointercancel = () => { if (S.drag) { [S.a, S.b] = S.drag.was; S.drag = null; paint(); } }; S.wrap.onpointerleave = () => { if (!S.drag) o.hide(); };
    new MutationObserver(() => { ink(); kick(); }).observe(document.documentElement, {attributes: true, attributeFilter: ["data-theme"]});
  }
  function D() { return S.d; }
  const fresh = S.key !== key;
  if (fresh) {
    S.key = key; S.d = d; S.seen = false; S.range = resampler(d.g);
    S.q = d.p.map((p, i) => ({i, e: p[0], u: p[1], w: p[2], g: p[3], need: p[4], n: p[5], b: Math.min(Math.round((d.hi - d.lo) / d.step) - 1, Math.max(0, Math.floor((p[0] - d.lo) / d.step + 1e-9))), t: 0}));
    S.wk = [...new Set(S.q.map(q => q.w))].sort((a, b) => a - b);
  }
  const m = /^(-?[\d.]+)~(-?[\d.]+)$/.exec(f.dataset.r || ""), clip = v => Math.max(d.lo, Math.min(d.hi, Math.round(v / d.step) * d.step));
  [S.a, S.b] = m && +m[1] < +m[2] ? [clip(+m[1]), clip(+m[2])] : [d.a, d.hi];
  if (S.a >= S.b) [S.a, S.b] = [d.a, d.hi];
  ink(); lay(); paint();

  function ink() { const c = getComputedStyle(f), v = n => c.getPropertyValue(n).trim(); S.c = {ink: v("--ink"), soft: v("--soft"), hair: v("--hair"), ax: v("--ax"), ring: v("--ring"), gone: v("--gone"), band: v("--band"), up: v("--up"), dn: v("--dn"), bg: v("--bg")}; }
  /* sizes: side by side when there is room, histogram above the weeks when there is not. One square size for both, as large as fits */
  function lay() {
    const d = D(), w = S.wrap.clientWidth, side = w >= 820, H = side ? 306 : 372, r = Math.min(2, devicePixelRatio || 1), bins = Math.round((d.hi - d.lo) / d.step);
    const A = side ? {x: 0, y: 12, w: Math.round(w * .36), h: 250} : {x: 0, y: 12, w, h: 144}, B = side ? {x: A.w + 82, y: 12, w: w - A.w - 82, h: 250} : {x: 34, y: 206, w: w - 34, h: 144};
    const bw = A.w / bins, cw = B.w / S.wk.length, pad = side ? 14 : 6, count = Array(bins).fill(0), won = {}, lost = {};
    S.q.forEach(q => { count[q.b]++; const t = q.u > 0 ? won : lost; t[q.w] = (t[q.w] || 0) + 1; });
    const top = Math.max(...count), mu = Math.max(...Object.values(won)), md = Math.max(...Object.values(lost));
    let p = 11; for (; p > 2; p -= .25) { const k = Math.floor((bw - 1) / p), z = Math.floor((cw - pad) / p); if (k > 0 && z > 0 && Math.ceil(top / k) * p <= A.h && (Math.ceil(mu / z) + Math.ceil(md / z)) * p <= B.h - 6) break; }
    const k = Math.max(1, Math.floor((bw - 1) / p)); let z = Math.max(1, Math.floor((cw - pad) / p)); const tall = n => (Math.ceil(mu / n) + Math.ceil(md / n)) * p <= B.h - 6;
    while (z > 2 && tall(z - 1)) z--;
    Object.assign(S, {w, H, r, A, B, bw, cw, p, k, z, s: p >= 5 ? p - 1.5 : p * .8, base: B.y + 2 + Math.ceil(mu / z) * p});
    S.cv.width = w * r; S.cv.height = H * r; S.cv.style.height = S.wrap.style.height = H + "px";
    const at = Array(bins).fill(0);
    S.q.forEach(q => { const n = at[q.b]++; q.hx = A.x + q.b * bw + (bw - k * p) / 2 + (n % k) * p; q.hy = A.y + A.h - (Math.floor(n / k) + 1) * p; if (q.x == null || !S.seen) { q.x = q.hx; q.y = q.hy; q.t = 0; } });
  }
  function xOf(v) { return S.A.x + (v - D().lo) / (D().hi - D().lo) * S.A.w; }
  function vOf(x) { return D().lo + (x - S.A.x) / S.A.w * (D().hi - D().lo); }
  function word(v, end) { const d = D(); return end && v >= d.hi ? "" : d.unit === "%" ? sgn(v, 0) + "%" : v + (v === 1 ? " point" : " points"); }
  function said() { const d = D(), lo = S.a <= d.lo, hi = S.b >= d.hi; return lo && hi ? "every graded pick" : hi ? `edges of ${word(S.a)} or more` : lo ? `edges under ${word(S.b)}` : `edges from ${word(S.a)} to ${word(S.b)}`; }
  /* which picks are in, where they go, and what they add up to */
  function paint() {
    const d = D(), put = {}, sum = new Float64Array(d.g), cnt = new Uint16Array(d.g), a = Math.round((S.a - d.lo) / d.step), b = Math.round((S.b - d.lo) / d.step); let n = 0, won = 0, u = 0, need = 0;
    S.q.forEach(q => {
      q.on = q.b >= a && q.b < b;
      if (!q.on) { q.tx = q.hx; q.ty = q.hy; return; }
      const win = q.u > 0, key = q.w + (win ? "w" : "l"), at = put[key] = (put[key] ?? -1) + 1, row = Math.floor(at / S.z);
      q.tx = S.B.x + S.wk.indexOf(q.w) * S.cw + (S.cw - S.z * S.p) / 2 + (at % S.z) * S.p; q.ty = win ? S.base - (row + 1) * S.p : S.base + 3 + row * S.p;
      n++; won += win; u += q.u; need += q.need; sum[q.g] += q.u; cnt[q.g]++;
    });
    const R = n ? S.range(sum, cnt) : null, r = u / n;
    S.big.textContent = `${won}–${n - won}`; S.say.textContent = "";
    if (n) { const x = mk("b", u > 0 ? "u" : u < 0 ? "d" : "", S.say, `${sgn(u, 2)} units, ${sgn(r * 100, 1)}%`); x.after(` on ${said()}`); } else S.say.textContent = `No pick with ${said()}`;
    S.v[0].textContent = n ? (won / n * 100).toFixed(1) + "%" : "–"; S.v[1].textContent = n ? (need / n * 100).toFixed(1) + "%" : "–"; S.v[2].textContent = R ? `${sgn(R[0] * 100, 0)}% to ${sgn(R[1] * 100, 0)}%` : n ? "too few games" : "–";
    S.h.forEach((h, i) => { const v = i ? S.b : S.a; h.style.left = xOf(v) + "px"; h.style.top = S.A.y + "px"; h.style.height = S.A.h + "px"; h.setAttribute("aria-valuemin", d.lo); h.setAttribute("aria-valuemax", d.hi); h.setAttribute("aria-valuenow", v); h.setAttribute("aria-valuetext", v >= d.hi ? word(v) + " and over" : word(v)); });
    S.all.hidden = S.a <= d.lo && S.b >= d.hi;
    if (S.seen || !o.calm()) kick(); if (o.calm()) { S.q.forEach(q => { q.x = q.tx; q.y = q.ty; q.t = +q.on; }); draw(); }
  }
  function kick() { if (S.raf) return; S.last = 0; S.raf = requestAnimationFrame(step); }
  function step(now) {
    const dt = S.last ? Math.min(50, now - S.last) : 16, calm = o.calm(); S.last = now; let busy = false;
    S.q.forEach(q => { const k = calm ? 1 : 1 - Math.exp(-dt / (85 + q.i % 7 * 14)); q.x += (q.tx - q.x) * k; q.y += (q.ty - q.y) * k; q.t += (+q.on - q.t) * k; if (Math.abs(q.tx - q.x) + Math.abs(q.ty - q.y) > .3 || Math.abs(+q.on - q.t) > .02) busy = true; else { q.x = q.tx; q.y = q.ty; q.t = +q.on; } });
    draw(); S.seen = true; S.raf = busy ? requestAnimationFrame(step) : 0;
  }
  function draw() {
    const g = S.cv.getContext("2d"), {A, B, c, s, d} = S, wide = S.wk.length; g.setTransform(S.r, 0, 0, S.r, 0, 0); g.clearRect(0, 0, S.w, S.H);
    g.font = '450 13px "Hanken Grotesk",system-ui,sans-serif'; g.textBaseline = "alphabetic";
    g.fillStyle = c.band; g.fillRect(xOf(S.a), A.y, xOf(S.b) - xOf(S.a), A.h);
    g.fillStyle = c.ax; g.fillRect(A.x, A.y + A.h, A.w, 1); g.fillRect(B.x, S.base + 1, B.w, 1);
    g.fillStyle = c.soft; const every = [1, 2, 4, 5, 10].map(k => k * (d.unit === "%" ? 1 : .5)).find(k => k / (d.hi - d.lo) * A.w >= 42);
    for (let v = Math.ceil(d.lo / every) * every; v <= d.hi + 1e-9; v += every) { const last = v >= d.hi - 1e-9; if (!last && xOf(d.hi) - xOf(v) < 52) continue; g.textAlign = v <= d.lo ? "left" : last ? "right" : "center"; g.fillText((d.unit === "%" && !last ? sgn(v, 0) : String(v)) + (d.unit === "%" && v ? "%" : "") + (last ? "+" : ""), xOf(v), A.y + A.h + 18); }
    g.textAlign = "left"; g.fillText(d.axis, A.x, A.y + A.h + 36);
    S.wk.forEach((w, i) => { if (S.cw < 30 && i % 2) return; g.textAlign = "center"; g.fillText((S.cw >= 60 ? "Week " : "") + w, B.x + (i + .5) * S.cw, B.y + B.h + 18); });
    g.textAlign = "left"; if (S.cw < 60) g.fillText("Week", B.x - 34, B.y + B.h + 18); g.fillText("Won", B.x - 34, S.base - 5); g.fillText("Lost", B.x - 34, S.base + 16);
    /* where a pick has left the histogram, a faint square stays, so the shape can still be read */
    g.fillStyle = c.gone; S.q.forEach(q => { if (q.t > .02) g.fillRect(q.hx, q.hy, s, s); });
    S.q.forEach(q => { if (q.t < .98) { g.globalAlpha = 1 - q.t; g.fillStyle = c.ring; g.fillRect(q.x, q.y, s, s); } if (q.t > .02) { g.globalAlpha = q.t; g.fillStyle = q.u > 0 ? c.up : c.dn; g.fillRect(q.x, q.y, s, s); } }); g.globalAlpha = 1;
  }
  function set(a, b) { const d = D(), c = v => Math.max(d.lo, Math.min(d.hi, Math.round(v / d.step) * d.step)); a = c(a); b = c(b); if (b - a < d.step - 1e-9) return; if (a !== S.a || b !== S.b) { S.a = a; S.b = b; paint(); } }
  function done() { const d = D(); f.dataset.r = S.a === d.a && S.b === d.hi ? "" : `${+S.a.toFixed(1)}~${+S.b.toFixed(1)}`; S.live.textContent = `${S.big.textContent}, ${S.say.textContent}, 95% range ${S.v[2].textContent}`; o.changed(); }
  function spot(e) { const r = S.wrap.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
  function down(e) {
    if (e.button > 0) return; const [x, y] = spot(e), {A} = S; if (x < A.x - 20 || x > A.x + A.w + 20 || y < A.y || y > A.y + A.h + 26) return;
    const n = [S.a, S.b].map(v => Math.abs(xOf(v) - x)), i = n[1] < n[0] || n[0] === n[1] && x > xOf(S.a) ? 1 : 0; o.hide();
    S.drag = {was: [S.a, S.b], x, from: n[i] <= 14 ? (i ? S.a : S.b) : vOf(x), grip: n[i] <= 14}; S.wrap.setPointerCapture(e.pointerId); if (e.pointerType === "mouse") e.preventDefault();
  }
  function move(e) {
    const [x, y] = spot(e), g = S.drag, st = D().step;
    if (!g) { let b = null, m = 90; S.q.forEach(q => { const z = (q.x + S.s / 2 - x) ** 2 + (q.y + S.s / 2 - y) ** 2; if (z < m) { m = z; b = q; } }); if (e.pointerType === "mouse") b ? o.tip(e.clientX, e.clientY, [b.n, `Week ${b.w}, edge ${D().unit === "%" ? sgn(b.e, 1) + "%" : b.e.toFixed(1) + " points"}`, `${b.u > 0 ? "Won" : "Lost"}, ${sgn(b.u, 2)} units`]) : o.hide(); return; }
    if (!g.on && Math.abs(x - g.x) < 5) return; g.on = true; const v = vOf(x), lo = Math.min(v, g.from), hi = Math.max(v, g.from);
    if (g.grip) { const w = Math.round(v / st) * st; if (Math.abs(w - g.from) > st / 2) set(Math.min(w, g.from), Math.max(w, g.from)); } else set(Math.floor(lo / st + 1e-9) * st, Math.ceil(hi / st - 1e-9) * st);
  }
  function up(e) {
    const g = S.drag; S.drag = null; if (!g) return; const st = D().step;
    if (!g.on && !g.grip) { const v = Math.floor(vOf(g.x) / st + 1e-9) * st; set(v, v + st); }
    if (S.a !== g.was[0] || S.b !== g.was[1]) done();
  }
  function keys(e, i) {
    const d = D(), k = {ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageDown: -4, PageUp: 4, Home: -99, End: 99}[e.key]; if (!k) return; e.preventDefault(); e.stopPropagation();
    if (i) set(S.a, Math.max(S.a + d.step, S.b + k * d.step)); else set(Math.min(S.b - d.step, S.a + k * d.step), S.b); done();
  }
}
return {show};
})();
