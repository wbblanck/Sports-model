/* The stadium at the top of Props mix. One block of seats a week, one seat for every prop the Props mix picked: a fan won, an empty seat lost, an outline is still to play. The yellow rail is how many wins the prices needed.
   Drawn on a canvas from D.mix (site/trade.py); returns the element and what the page may ask of it. */
window.BOWL = (mix, calm, sgn) => {
"use strict";
const weeks = mix.filter(w => w.W + w.L || w.open), done = weeks.filter(w => w.W + w.L);
if (!done.length) return null;
const el = document.createElement("section");
el.id = "bowl"; el.setAttribute("aria-label", "Props mix this season");
el.innerHTML = `<canvas role="img" aria-label="A stadium with one block of seats a week. ${done.map(w => `Week ${w.w}: ${w.W} won, ${w.L} lost, ${sgn(w.u, 1)} units, the prices needed ${w.need} wins`).join(". ")}."></canvas><div class="say"><h2>Props mix season</h2><p aria-live="polite"></p></div>`
  + `<div class="ctl"><div class="wks" role="group" aria-label="Week"><button type="button" aria-pressed="true">Season</button>${done.map(w => `<button type="button" aria-pressed="false" aria-label="Week ${w.w}">${w.w}</button>`).join("")}</div><div class="act"><button type="button" class="goto">See this week's picks</button><button type="button" class="again">Replay season</button></div></div>`;
const cv = el.querySelector("canvas"), g = cv.getContext("2d"), say = el.querySelector(".say"), line_ = say.querySelector("p"), btns = [...el.querySelectorAll(".wks button")];
const GAP = 3.2, ROW = 2.75, RISE = 1.45, F = '"Hanken Grotesk",sans-serif', DONE = done.length;
let W = 0, H, P, RM, yaw = 0, f = 1, cx = 0, cy = 0, tilt, dist, ring, blocks, sel = -1, raf = 0, fill = weeks.map(() => 1), wave = -1, num, hot = [], ready = false, played = false;
const rnd = i => { const x = Math.sin(i * 127.1) * 43758.5453; return x - Math.floor(x); };
const tot = k => { const a = done.slice(0, k), s = q => a.reduce((t, w) => t + w[q], 0); return [s("u"), s("W"), s("L")]; };
const goal = () => sel < 0 ? tot(DONE) : [done[sel].u, done[sel].W, done[sel].L];
const now = () => +document.querySelector("#mix [data-sel=week] option[selected]")?.value, tell = () => el.dispatchEvent(new CustomEvent("bowlweek", {bubbles: true, detail: sel < 0 ? null : done[sel].w}));
function words() {
  const w = done[sel];
  el.querySelector(".goto").textContent = w && now() && w.w !== now() ? `See week ${w.w}'s picks` : "See this week's picks";
  line_.textContent = w ? `Week ${w.w}: ${w.W} won and ${w.L} lost. The prices needed ${Math.round(w.need)} wins.` : `Each fan is a prop that won, each empty seat one that lost. Yellow marks the wins the prices needed.`;
}
/* seats in feet-like units, seen from above one long side; on a phone the field stands upright */
function proj(x, y, z = 0) { const c = Math.cos(yaw), s = Math.sin(yaw), X = x * c - y * s, Y = x * s + y * c, d = dist + Y * Math.cos(tilt) - z * Math.sin(tilt), k = f / d; return [cx + X * k, cy - (Y * Math.sin(tilt) + z * Math.cos(tilt)) * k, k]; }
function build() {
  const A = P ? 38 : 71, B = P ? 70 : 38, N = 1440, e = 2 / 3.1, pts = [], nb = weeks.length; let len = 0;
  for (let i = 0; i <= N; i++) { const a = Math.PI / 2 - i / N * 2 * Math.PI, c = Math.cos(a), s = Math.sin(a), x = A * Math.sign(c) * Math.abs(c) ** e, y = B * Math.sign(s) * Math.abs(s) ** e, nx = Math.sign(x) * Math.abs(x / A) ** 2.1 / A, ny = Math.sign(y) * Math.abs(y / B) ** 2.1 / B, m = Math.hypot(nx, ny); if (i) len += Math.hypot(x - pts[i - 1][0], y - pts[i - 1][1]); pts.push([x, y, nx / m, ny / m, len]); }
  ring = (q, o) => { q = (q % 1 + 1) % 1; const t = q * len; let lo = 0, hi = N; while (lo < hi) { const m = lo + hi >> 1; pts[m][4] < t ? lo = m + 1 : hi = m; } const p = pts[lo]; return [p[0] + p[2] * o, p[1] + p[3] * o]; };
  blocks = weeks.map((w, i) => {
    const q0 = i / nb, q1 = (i + 1) / nb, n = w.W + w.L + w.open, seats = [], rows = [], arc = o => { let L = 0, a = ring(q0, o); for (let k = 1; k <= 24; k++) { const b = ring(q0 + (q1 - q0) * k / 24, o); L += Math.hypot(b[0] - a[0], b[1] - a[1]); a = b; } return L; };
    for (let r = 0; seats.length < n; r++) { const L = arc(r * ROW), pad = GAP / 2 / L, c = Math.max(1, Math.floor((L - GAP) / 2.6)); rows.push({c, pad, at: seats.length}); for (let k = 0; k < c && seats.length < n; k++) { const q = q0 + (q1 - q0) * (pad + (1 - 2 * pad) * (k + .5) / c), p = ring(q, r * ROW); seats.push({x: p[0], y: p[1], z: 2 + r * RISE, i: seats.length, q}); } }
    return {...w, i, n, q0, q1, seats, rows, G: w.W + w.L};
  });
  RM = Math.max(...blocks.map(b => b.rows.length));
}
function fit() {
  f = 1; cx = cy = 0; let a = 1e9, b = -1e9, c = 1e9, d = -1e9; const y0 = yaw; yaw = 0;
  blocks.forEach(q => { for (let k = 0; k <= 6; k++) for (const [o, z] of [[-1, 0], [RM * ROW + 1, 4 + RM * RISE]]) { const p = proj(...ring(q.q0 + (q.q1 - q.q0) * k / 6, o), z); a = Math.min(a, p[0]); b = Math.max(b, p[0]); c = Math.min(c, p[1]); d = Math.max(d, p[1]); } }); yaw = y0;
  const ctl = el.querySelector(".ctl"), left = say.offsetLeft + say.offsetWidth, bx = P && W >= 760 ? [left + 60, 56, W - left - 130, H - 56] : P ? [40, say.offsetTop + say.offsetHeight + 34, W - 80, ctl.offsetTop - 34] : [left + 70, 52, W - left - 190, H - 50], w = bx[2], h = bx[3] - bx[1];
  f = Math.min(w / (b - a), h / (d - c)); cx = bx[0] + w / 2 - (a + b) / 2 * f; cy = bx[1] + h / 2 - (c + d) / 2 * f;
}
function layout() { const r = el.getBoundingClientRect(); if (!r.width) return false; W = r.width; H = r.height; P = W < 1000; const k = Math.min(2, devicePixelRatio || 1); cv.width = W * k; cv.height = H * k; g.setTransform(k, 0, 0, k, 0, 0); tilt = P ? .98 : .8; dist = P ? 330 : 300; build(); fit(); return true; }
const poly = (p, c) => { g.fillStyle = c; g.beginPath(); p.forEach(a => g.lineTo(a[0], a[1])); g.closePath(); g.fill(); };
const line = (p, c, w) => { g.strokeStyle = c; g.lineWidth = w; g.lineJoin = "round"; g.beginPath(); p.forEach(a => g.lineTo(a[0], a[1])); g.stroke(); };
/* letters lying on the grass, one at a time so each follows the perspective */
function paint(t, x, y, sz, rot = 0) {
  g.save(); g.font = '400 100px "Field Numerals"'; g.textAlign = "center"; g.textBaseline = "middle"; g.fillStyle = "#fff";
  const m = [...t].map(c => g.measureText(c).width * .94), s = sz / 100, cr = Math.cos(rot), sr = Math.sin(rot), k0 = g.getTransform(); let u = -m.reduce((a, b) => a + b, 0) / 2;
  [...t].forEach((c, i) => { const du = (u + m[i] / 2) * s; u += m[i]; const px = x + du * cr, py = y + du * sr, o = proj(px, py), a = proj(px + cr, py + sr), b = proj(px - sr, py + cr); g.setTransform(k0); g.transform((a[0] - o[0]) * s, (a[1] - o[1]) * s, (o[0] - b[0]) * s, (o[1] - b[1]) * s, o[0], o[1]); g.fillText(c, 0, 4); });
  g.restore();
}
function field() {
  const Q = (a, b, c, d) => P ? [proj(b, a), proj(d, a), proj(d, c), proj(b, c)] : [proj(a, b), proj(a, d), proj(c, d), proj(c, b)], hw = 26.65;
  poly([[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => P ? proj(a * 33, b * 65) : proj(a * 65, b * 33)), "#20492a");
  for (let i = -6; i < 6; i++) poly(Q(i * 10, -hw, i * 10 + 10, hw), i === -6 || i === 5 ? "#173a63" : i % 2 ? "#377a40" : "#2f6d39");
  for (let y = -50; y <= 50; y += 5) line(P ? [proj(-hw, y), proj(hw, y)] : [proj(y, -hw), proj(y, hw)], y % 50 ? "#ffffff59" : "#fffffff0", Math.abs(y) === 50 ? 2 : 1.1);
  const edge = Q(-60, -hw, 60, hw); line([...edge, edge[0]], "#fffffff0", 2.4);
  const c = proj(0, 0), l = g.createRadialGradient(c[0], c[1], 0, c[0], c[1], 61 * c[2]); l.addColorStop(0, "#fffbe626"); l.addColorStop(1, "#00060f55"); poly(edge, l);
  const won = Math.round(num[1]) + " won", lost = Math.round(num[2]) + " lost";
  paint(sgn(num[0], 2), 0, P ? 3 : 4, P ? 14.5 : 25); paint("units", 0, P ? -10 : -16, P ? 6 : 8);
  P ? (paint(won, 0, 55, 7.4), paint(lost, 0, -55, 7.4)) : (paint(won, -55, 0, 7.4, Math.PI / 2), paint(lost, 55, 0, 7.4, Math.PI / 2));
}
function block(b) {
  const N = 14, dim = sel >= 0 && done[sel].w !== b.w, back = RM * ROW - .9, top = 2 + RM * RISE, k_ = b.rows[0].pad * .7, e = (o, z) => Array.from({length: N + 1}, (_, k) => proj(...ring(b.q0 + (b.q1 - b.q0) * (k_ + (1 - 2 * k_) * k / N), o), z)), bt = e(back, top).reverse();
  g.globalAlpha = 1; poly([...e(-2, 0), ...e(-2, 2).reverse()], "#46566b"); poly([...e(back, 0), ...bt], "#131b27"); poly([...e(-2, 2), ...bt], dim ? "#151d29" : "#222d3c");
  for (let r = 0; r < RM; r++) line(e(r * ROW - 1.35, 2 + r * RISE), dim ? "#1d2735" : "#344357", 1);
  const fl = fill[b.i] * b.G; g.globalAlpha = dim ? .22 : 1;
  for (const [p, s] of b.seats.map(s => [proj(s.x, s.y, s.z), s]).sort((a, c) => a[0][1] - c[0][1])) {
    const k = p[2], w = 1.75 * k;
    if (s.i >= b.G) { g.strokeStyle = "#8fa3bd"; g.lineWidth = 1; g.strokeRect(p[0] - w / 2, p[1] - w * .95, w, w * .9); }
    else if (s.i < b.W && s.i < fl) {
      let u = 0; if (wave >= 0) { let d = Math.abs(s.q - wave); d = Math.min(d, 1 - d); u = Math.max(0, 1 - d * 11) * 1.9; }
      const h = (2.1 + u * .3) * k, y = p[1] - u * k, v = rnd(s.i + b.i * 977);
      g.fillStyle = v < .6 ? "#f8fafc" : v < .85 ? "#dfe6ee" : "#c3cedb"; g.beginPath(); g.roundRect ? g.roundRect(p[0] - w / 2, y - h * .82, w, h, w * .32) : g.rect(p[0] - w / 2, y - h * .82, w, h); g.fill();
      if (u > .4) { g.fillRect(p[0] - w * .52, y - h * 1.5, w * .2, h * .8); g.fillRect(p[0] + w * .32, y - h * 1.5, w * .2, h * .8); }
      g.fillStyle = ["#8d5a3c", "#c68e6a", "#e8bc98", "#5f3d2a"][Math.floor(rnd(s.i * 3 + b.i) * 4)]; g.beginPath(); g.arc(p[0], y - h * 1.02, w * .33, 0, 7); g.fill();
    } else { g.fillStyle = "#35598c"; g.fillRect(p[0] - w * .44, p[1] - w * .85, w * .88, w * .5); g.fillStyle = "#1b3252"; g.fillRect(p[0] - w * .44, p[1] - w * .35, w * .88, w * .3); }
  }
  const n = Math.round(b.need || 0), r = b.rows.findIndex(x => n > x.at && n <= x.at + x.c);                  // the rail, in front of the seat the prices needed
  if (r >= 0) { const x = b.rows[r], k = n - x.at, q = j => b.q0 + (b.q1 - b.q0) * (x.pad + (1 - 2 * x.pad) * j / x.c), z = 2.6 + r * RISE, p = []; for (let j = 0; j <= k; j++) p.push(proj(...ring(q(j), r * ROW + 1.4), z + 1.2)); for (let j = k; j <= x.c && k < x.c; j++) p.push(proj(...ring(q(j), r * ROW - 1.35), z)); g.globalAlpha = dim ? .25 : 1; line(p, "#0008", P ? 4.5 : 6); line(p, "#ffd23f", P ? 2.4 : 3.4); }
  g.globalAlpha = 1;
}
function label(b) {
  const m = (b.q0 + b.q1) / 2, o = ring(m, RM * ROW + (P ? 1 : 2)), p = proj(...o, 3 + RM * RISE), side = P && Math.abs(o[0]) > 45, dim = sel >= 0 && done[sel].w !== b.w;
  const t = [side ? String(b.w) : `Week ${b.w}`, b.G ? sgn(b.u, 1) : `${b.open} to play`]; let x = p[0], y = p[1] + (o[1] > 0 ? -22 : 26);
  g.font = `800 ${P ? 14 : 17}px ${F}`; const w = Math.max(...t.map(a => g.measureText(a).width)) + 4;
  if (side) { x += Math.sign(o[0]) * (w / 2 + 1); y = p[1] - 4; } else if (!P && Math.abs(o[0]) > 90) { x += Math.sign(o[0]) * (w / 2 + 4); y = p[1]; }
  x = Math.max(w / 2 + 6, Math.min(W - w / 2 - 6, x)); g.textAlign = "center"; g.textBaseline = "alphabetic"; g.lineWidth = 4; g.strokeStyle = "#0b111acc"; g.lineJoin = "round"; g.globalAlpha = dim ? .5 : 1;
  t.forEach((a, i) => { const Y = y + (i ? P ? 15 : 19 : 0); g.fillStyle = i && b.G ? b.u < 0 ? "#ff8080" : "#3fdb98" : "#fff"; g.strokeText(a, x, Y); g.fillText(a, x, Y); }); g.globalAlpha = 1;
  hot[b.i] = proj(...ring(m, b.rows.length * ROW / 2), 4);
}
function draw() {
  g.clearRect(0, 0, W, H); poly(Array.from({length: 96}, (_, k) => proj(...ring(k / 96, RM * ROW + 5), 0)), "#05080d");
  const bs = blocks.map(b => [proj(...ring((b.q0 + b.q1) / 2, 0))[1], b]).sort((a, b) => a[0] - b[0]), c = proj(0, 0);
  bs.filter(b => b[0] < c[1]).forEach(b => block(b[1])); field(); bs.filter(b => b[0] >= c[1]).forEach(b => block(b[1]));
  const lt = g.createRadialGradient(c[0], c[1], (P ? 52 : 66) * c[2], c[0], c[1], (P ? 112 : 118) * c[2]); lt.addColorStop(0, "#04070c00"); lt.addColorStop(1, "#04070ccc"); g.save(); g.globalCompositeOperation = "source-atop"; g.fillStyle = lt; g.fillRect(0, 0, W, H); g.restore();
  bs.forEach(b => label(b[1]));
}
const rest = () => { cancelAnimationFrame(raf); wave = -1; fill.fill(1); num = goal(); };
function run(ms, fn) { cancelAnimationFrame(raf); if (calm.matches) { fn(1); wave = -1; draw(); return; } const t0 = performance.now(); (function s(t) { const p = Math.min(1, Math.max(0, (t - t0) / ms)); fn(p); if (p === 1) wave = -1; draw(); if (p < 1 && el.isConnected) raf = requestAnimationFrame(s); else if (p < 1) rest(); })(t0); }
function pick(i) { sel = i; words(); tell(); btns.forEach((b, k) => b.setAttribute("aria-pressed", k - 1 === i)); const a = num.slice(), b = goal(), at = i < 0 ? 0 : blocks.findIndex(q => q.w === done[i].w); fill.fill(1); run(700, p => { const e = 1 - (1 - p) ** 3; num = a.map((v, k) => p === 1 ? b[k] : v + (b[k] - v) * e); wave = i < 0 ? -1 : blocks[at].q0 - .1 + p * .33; }); }
/* the seats fill week by week while the total on the field counts along, then the crowd does a wave */
function replay(each) { sel = -1; words(); btns.forEach((b, k) => b.setAttribute("aria-pressed", !k)); const T = DONE * each + 1300; run(T, p => { const t = p * T, k = Math.min(DONE - 1, Math.floor(t / each)), q = Math.min(1, (t - k * each) / each * 1.15), a = tot(k), b = tot(k + 1); fill = weeks.map((_, i) => i < k ? 1 : i === k ? q : p === 1 ? 1 : 0); num = p === 1 ? tot(DONE) : a.map((v, j) => v + (b[j] - v) * q); wave = t > DONE * each ? (t - DONE * each) / 1300 * 1.2 - .1 : -1; }); }
btns.forEach((b, i) => { b.onclick = () => pick(i - 1 === sel ? -1 : i - 1); });
el.querySelector(".goto").onclick = () => { tell(); const n = document.getElementById("mix-week") || el.nextElementSibling; if (n) scrollTo({top: scrollY + n.getBoundingClientRect().top - (innerWidth < 1100 ? 0 : 96), behavior: calm.matches ? "auto" : "smooth"}); };
el.querySelector(".again").onclick = () => replay(460);
let dn = null;
cv.onpointerdown = e => { dn = {x: e.clientX, y: yaw, m: 0}; };
cv.onpointermove = e => { if (!dn) return; const d = e.clientX - dn.x; if (Math.abs(d) > 5 && !dn.m) { dn.m = 1; cv.setPointerCapture(e.pointerId); } if (dn.m) { yaw = Math.max(-.5, Math.min(.5, dn.y + d / W * 1.3)); rest(); draw(); } };
cv.onpointerup = e => { if (dn && !dn.m) { const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top; let b = null, m = P ? 46 : 95; hot.forEach((h, i) => { const d = Math.hypot(h[0] - x, h[1] - y); if (d < m) { m = d; b = blocks[i]; } }); const i = b ? done.findIndex(w => w.w === b.w) : -1; if (b && i < 0) el.querySelector(".goto").click(); else if (i >= 0 || sel >= 0) pick(i === sel ? -1 : i); } dn = null; };
cv.onpointercancel = () => { dn = null; };
words(); num = goal();
const fonts = Promise.all([document.fonts.load('40px "Field Numerals"', "0"), document.fonts.load(`800 16px ${F}`, "0")]).catch(() => 0);
/* called each time the page puts the stadium in place: the seats fill once per visit, after that it is simply there */
function show() { fonts.then(() => { if (!el.isConnected || !layout()) return; ready = true; if (played) { rest(); draw(); } else { played = true; replay(170); } }); }
return {el, show, size() { if (ready && el.isConnected && Math.round(el.getBoundingClientRect().width) !== Math.round(W) || ready && !P) { rest(); if (layout()) draw(); } }};
};
