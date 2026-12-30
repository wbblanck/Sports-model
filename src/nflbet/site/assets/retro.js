/* The retro game on the Simulator page (page.py writes it, with the games, to retro.js; more.js loads it when the page opens).
   Every play, gain, clock and score is one the simulator played (gamesim/replays.py). Where the players run is drawn here. */
window.RETROGAME = (() => {
const D = window.RETRO, still = matchMedia("(prefers-reduced-motion:reduce)");

/* ---- lettering: 5 by 7, each number one column from the left, lowest bit on top; drawn twice, one pixel apart, for a heavy stroke ---- */
const GL = {"!": "00005f0000", "%": "2313086462", "&": "3649562050", "'": "0008070300", "+": "08083e0808", ",": "0080703000", "-": "0808080808", ".": "0000606000", "/": "2010080402", ":": "0000140000",
  0: "3e4141413e", 1: "00427f4000", 2: "7249494946", 3: "2141494d33", 4: "1814127f10", 5: "2745454539", 6: "3c4a494931", 7: "4121110907", 8: "3649494936", 9: "464949291e",
  A: "7c1211127c", B: "7f49494936", C: "3e41414122", D: "7f4141413e", E: "7f49494941", F: "7f09090901", G: "3e41415173", H: "7f0808087f", I: "00417f4100", J: "2040413f01", K: "7f08142241", L: "7f40404040", M: "7f021c027f",
  N: "7f0408107f", O: "3e4141413e", P: "7f09090906", Q: "3e4151215e", R: "7f09192946", S: "2649494932", T: "03017f0103", U: "3f4040403f", V: "1f2040201f", W: "3f4038403f", X: "6314081463", Y: "0304780403", Z: "6159494d43"};
const len = (s, z = 1) => s.length * 7 * z - z;
function write(g, s, x, y, c, z = 1, a = 0) {                       // a: 0 from x, .5 around x, 1 up to x
  s = s.toUpperCase(); x = Math.round(x - len(s, z) * a); y = Math.round(y); g.fillStyle = c;
  for (const ch of s) { const q = GL[ch]; if (q) for (let i = 0; i < 5; i++) { const b = parseInt(q.substr(i * 2, 2), 16); for (let j = 0; j < 7; j++) if (b >> j & 1) g.fillRect(x + i * z, y + j * z, 2 * z, z); } x += 7 * z; }
}
const inked = (g, s, x, y, c, z, a) => { for (const [i, j] of [[-1, 0], [1, 0], [0, -1], [0, 1], [1, 1]]) write(g, s, x + i * z, y + j * z, "#05070c", z, a); write(g, s, x, y, c, z, a); };

/* ---- teams: shirt, trousers, helmet, stripe ---- */
const TC = {ARI: "97233f fff fff 97233f", ATL: "a71930 fff 1a1a1a a71930", BAL: "3b2a86 fff 1c1530 9e7c0c", BUF: "1d4fb0 fff fff c60c30", CAR: "0a8fd4 c9ced2 b5bcc2 101820", CHI: "13284c fff 13284c c83803", CIN: "fb4f14 fff fb4f14 111", CLE: "4a2a12 fff ff5a1f fff",
  DAL: "16397d b9c2ca b9c2ca 16397d", DEN: "fb4f14 fff 12285a fb4f14", DET: "0a84cc b9c2ca b9c2ca 0a84cc", GB: "23483d ffb612 ffb612 fff", HOU: "12305a fff 0b2342 c4122f", IND: "1348a0 fff fff 1348a0", JAX: "0a7a8c fff 141414 d7a22a", KC: "e31837 fff e31837 ffb81c",
  LA: "1546b8 ffd100 1546b8 ffd100", LAC: "1893dc ffc20e fff ffc20e", LV: "151515 b4bbc0 b4bbc0 151515", MIA: "0a9aa6 fff fff fc4c02", MIN: "5a2f91 fff 5a2f91 ffc62f", NE: "12305a c0c6cb c0c6cb c60c30", NO: "181818 d3bc8d d3bc8d 181818", NYG: "1c3fa0 fff 1c3fa0 fff",
  NYJ: "17694f fff 17694f fff", PHI: "0a5a62 fff 0a4a52 c3cad0", PIT: "181818 ffb612 181818 ffb612", SEA: "12305a 12305a 12305a 69be28", SF: "b81212 c9ab6b c9ab6b b81212", TB: "c8102e 8d8478 8d8478 c8102e", TEN: "4b92db fff 12285a 4b92db", WAS: "6b1f1f ffb612 6b1f1f ffb612"};
const kit = t => (TC[t] || "888 fff 888 fff").split(" ").map(c => "#" + c);
const SKIN = ["#8a5636", "#5d3820", "#c68d63", "#74462b"];

/* ---- players ---- */
const ART = {
  run0: ["....HHHH....", "...HHTTHH...", "...HHHHHFF..", "...HHHHKF...", "....HHKKF...", "..JJJJJJ....", ".JJJJJJJJK..", ".KJWWJJJ.KK.", ".K.JJJJ.....", "...JJJJ.....", "...PPPPP....", "..PPP.PPP...", "..PP...PP...", ".BB.....BB.."],
  run1: ["....HHHH....", "...HHTTHH...", "...HHHHHFF..", "...HHHHKF...", "....HHKKF...", "...JJJJJ....", "..JJJJJJJ...", "..JKWWJJ....", "..JKJJJK....", "...JJJJ.....", "...PPPP.....", "....PPPP....", "....PPP.....", "....BBBB...."],
  set: ["............", "............", "............", "......HHHH..", ".....HHTTHH.", ".JJJ.HHHHHFF", "JJJJJJHHHKF.", "JJJJJJJHKKF.", "PPJJJJJ.K...", "PPPJJJ..K...", "PPPP....K...", "PP.PP...K...", "PP..PP......", "BB...BB....."],
  up: ["..K.....K...", "..K.HHHHK...", "..JHHTTHHJ..", "..JHHHHHFF..", "...HHHHKF...", "...JHHKKF...", "...JJJJJ....", "...JWWJJ....", "...JJJJJ....", "...JJJJ.....", "...PPPPP....", "...PP.PP....", "..PP...PP...", "..BB...BB..."],
  down: ["............", "............", "............", "............", "............", "............", "............", "............", "............", ".HHH........", "HHTTHJJJPP..", "FHHKJJWJPPPB", ".FFKJJJJPPPB", "....KK......"]};
const bake = {};
function sprite(team, away, pose, skin, left) {
  const k = [team, away, pose, skin, left].join(); if (bake[k]) return bake[k];
  const [j, p, h, t] = kit(team), C = {H: h, T: t, F: "#c9d1d9", K: SKIN[skin], J: away ? "#f4f6f8" : j, W: away ? j : "#f4f6f8", P: away ? (p === "#fff" ? j : p) : p, B: "#14161a"}, A = ART[pose], c = document.createElement("canvas"); c.width = 14; c.height = 16; const g = c.getContext("2d");
  const at = (x, y) => (A[y] || "")[left ? 11 - x : x] || ".";
  for (let y = -1; y < 15; y++) for (let x = -1; x < 13; x++) { let q = x >= 0 && x < 12 ? at(x, y) : "."; if (q === ".") { if ([[1, 0], [-1, 0], [0, 1], [0, -1]].some(([a, b]) => x + a >= 0 && x + a < 12 && at(x + a, y + b) !== ".")) g.fillStyle = "#0b0f14"; else continue; } else g.fillStyle = C[q]; g.fillRect(x + 1, y + 1, 1, 1); }
  return bake[k] = c;
}
const HELM = ["......HHHHHHH.......", "....HHHHTTHHHHH.....", "...HHHHHTTHHHHHH....", "..HHHHHHTTHHHHHHH...", ".HHHHHHHTTHHHHHHH...", ".HHHHHHHTTHHHHKKK...", "HHHHHHHHTTHHKKKKKG..", "HHHHHHHHHHHHKKKKKGGG", "HHHHHHBHHHHHGGGGGGGG", "HHHHHBBBHHHHKKKKKG.G", ".HHHHHBHHHHHGGGGGGGG", ".HHHHHHHHHHHKKKK.G.G", "..HHHHHHHHHH.GGGGGGG", "...HHHHHHHH......GG."];
function helmet(g, team, x, y, z, left) { const [, , h, t] = kit(team), C = {H: h, T: t, K: SKIN[1], G: "#c9d1d9", B: "#14161a"}, has = (i, j) => (HELM[j] || "")[i] > "."; for (let j = -1; j < 15; j++) for (let i = -1; i < 21; i++) if (!has(i, j) && (has(i + 1, j) || has(i - 1, j) || has(i, j + 1) || has(i, j - 1))) { g.fillStyle = "#f3f6fa"; g.fillRect(x + (left ? 19 - i : i) * z, y + j * z, z, z); } HELM.forEach((r, j) => [...r].forEach((q, i) => { if (q === ".") return; g.fillStyle = C[q]; g.fillRect(x + (left ? 19 - i : i) * z, y + j * z, z, z); })); }

/* ---- the saved games: eight characters a play (replays.pack) ---- */
const num = c => c - (c > 92 ? 36 : 35);
function read(s) {
  const P = []; for (let i = 0; i < s.length; i += 9) { const n = k => num(s.charCodeAt(i + k)), sp = n(2) * 91 + n(3), one = Math.floor(sp / 100), kf = n(5), tail = n(6) * 91 + n(7), pt = tail % 18, w = Math.floor(one / 5);
    P.push({sec: n(0) * 91 + n(1), q: (w >> 1) + 1, side: w & 1, down: one % 5 + 1, yl: sp % 100, togo: n(4), kind: (kf >> 2) - 3, td: (kf & 3) === 1, lost: (kf & 3) === 2, good: (kf & 3) === 3, gain: Math.floor(tail / 18) - 40, who: n(8), h: pt > 8 ? pt - 9 : 0, a: pt > 8 ? 0 : pt}); }
  let h = 0, a = 0; P.forEach(p => { p.h0 = h; p.a0 = a; h += p.h; a += p.a; p.h1 = h; p.a1 = a; }); return P;
}
/* the field runs 0 to 120, end zones included. The visitors go right, the home team left */
const X = p => p.side ? 110 - p.yl : 10 + p.yl, dirOf = side => side ? 1 : -1;
const ORD = ["", "1st", "2nd", "3rd", "4th"];
const spot = (p, n) => p.yl === 50 ? "the 50" : `${n[p.yl > 50 === !!p.side ? 0 : 1]} ${p.yl > 50 ? 100 - p.yl : p.yl}`;
const clock = p => { const s = p.q > 4 ? p.sec : p.sec - (4 - p.q) * 900, t = Math.max(0, Math.min(900, Math.round(s))); return Math.floor(t / 60) + ":" + String(t % 60).padStart(2, "0"); };
const rnd = seed => () => { seed = seed + 0x6d2b79f5 | 0; let t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; };

/* a player's last name: Kenneth Walker III is Walker, Amon-Ra St. Brown is St. Brown */
const last_ = s => s.replace(/ (Jr\.|Sr\.|II|III|IV|V)$/, "").replace(/^\S+ /, "");
function said(p, n, men) {
  const me = n[p.side ? 0 : 1], them = n[p.side ? 1 : 0], y = Math.abs(p.gain), yd = y ? `${y} yard${y === 1 ? "" : "s"}` : "no gain";
  if (p.kind === -1) return `${me} return the kick for a touchdown`;
  if (p.kind === 1) return p.td ? `${them} return the punt for a touchdown` : `${me} punt`;
  if (p.kind === 2) return `${me} field goal, ${p.yl + 18} yards, ${p.good ? "good" : "no good"}`;
  if (p.kind === 8) return `${them} intercept${p.td ? " and score" : ""}`;
  if (p.lost || p.td && (p.side ? p.h : p.a)) return `${me} fumble, ${them} ${p.td ? "score" : "recover"}`;
  if (!p.td && (p.side ? p.h : p.a)) return `${me} tackled in the end zone, safety`;
  if (p.kind === 10) return `Penalty, ${yd} ${p.gain < 0 ? "back" : "forward"}`;
  const M = men[p.side ? 0 : 1], one = last_(M[p.who][0]), qb = last_(M[0][0]);
  const w = {[-3]: `${qb} spikes the ball`, [-2]: `${qb} kneels`, 3: `${one} runs`, 4: `${qb} runs`, 5: `${qb} sacked`, 6: `${qb} to ${one}`, 7: `${qb} to ${one}, incomplete`}[p.kind];
  return `${w}${[3, 4, 6].includes(p.kind) ? (p.td ? `${y ? `, ${yd}` : ""}, touchdown` : p.gain < 0 ? `, loss of ${y}` : `, ${yd}`) : p.kind === 5 && y ? `, loss of ${y}` : ""}`;
}
const banner = p => { const o = p.side ? p.h : p.a; return p.td ? "Touchdown!" : p.kind === 2 ? (p.good ? "Field goal!" : "No good") : p.kind === 8 ? "Intercepted!" : o ? "Safety!" : p.lost ? "Fumble!" : p.kind === 5 ? "Sacked!" : p.kind > 2 && p.kind < 8 && p.down === 4 && p.gain < p.togo ? "Stopped!" : p.kind > 2 && p.kind < 7 && p.gain >= 20 ? p.gain + " yards!" : ""; };

/* ---- the box score: each play counted for the player the simulator gave it to. Index 0 is the visitors, 1 the home team ---- */
function tally(P) {
  const T = [0, 1].map(() => ({pass: {}, rush: {}, rec: {}, lost: {}, kick: {made: 0, tries: 0, long: 0, xp: 0}}));
  const add = (o, i, v) => { const r = o[i] = o[i] || {n: 0, c: 0, y: 0, td: 0, int: 0, sk: 0, long: null}; for (const k in v) r[k] = k === "long" ? r.long === null ? v.long : Math.max(r.long, v.long) : r[k] + v[k]; };
  for (const p of P) {
    const t = T[p.side ? 0 : 1], td = p.td && (p.side ? p.a : p.h) ? 1 : 0, y = p.gain, k = p.kind, got = p.a ? 0 : 1;
    if (k === 3 || k === 4) add(t.rush, p.who, {n: 1, y, td, long: y});
    if (k === -2) add(t.rush, 0, {n: 1, y: -1, long: -1});
    if (k === 5) add(t.pass, 0, {sk: 1});
    if (k > 5 && k < 9) { add(t.pass, 0, {n: 1, c: k === 6 ? 1 : 0, y: k === 6 ? y : 0, td, int: k === 8 ? 1 : 0}); add(t.rec, p.who, k === 6 ? {n: 1, c: 1, y, td, long: y} : {n: 1}); }
    if (k > 2 && k < 7 && (p.lost || p.td && !td)) t.lost[k === 3 || k === 6 ? p.who : 0] = (t.lost[k === 3 || k === 6 ? p.who : 0] || 0) + 1;
    if (k === 2) { t.kick.tries++; if (p.good) { t.kick.made++; t.kick.long = Math.max(t.kick.long, p.yl + 18); } }
    if (p.td && (p.a || p.h) === 7) T[got].kick.xp++;
  }
  return T;
}
function sheet(T, men, foot, name, team, score) {                          // one team's tables, in the page's own table style
  const esc = s => String(s).replace(/[&<>"]/g, c => `&#${c.charCodeAt(0)};`), sum = (R, k) => R.reduce((s, r) => s + r[k], 0), top = R => Math.max(...R.map(r => r.long === null ? -99 : r.long));
  const part = (h, cols, o, cells, by) => { const ids = Object.keys(o).filter(i => o[i].n || o[i].sk).sort((a, b) => by(o[b]) - by(o[a]) || o[b].n - o[a].n), R = ids.map(i => o[i]); if (!R.length) return "";
    const tr = (n, r, c = "") => `<tr${c}><th scope="row" class="l">${n}</th>${cells(r).map(v => `<td>${v < 0 ? "−" + -v : v}</td>`).join("")}</tr>`, all = {n: sum(R, "n"), c: sum(R, "c"), y: sum(R, "y"), td: sum(R, "td"), int: sum(R, "int"), sk: sum(R, "sk"), long: top(R)};
    return `<div class="tbl${cols.length > 4 ? " few" : ""}"><table><thead><tr><th scope="col" class="l">${h}</th>${cols.map(c => `<th scope="col">${c}</th>`).join("")}</tr></thead><tbody>${ids.map(i => tr(`${esc(men[i][0])} <span>${esc(men[i][1])}</span>`, o[i])).join("")}${R.length > 1 ? tr("Team", all, ' class="all"') : ""}</tbody></table></div>`; };
  const long = r => r.long === null || r.long < -90 ? "" : r.long, k = T.kick, lost = Object.keys(T.lost).map(i => esc(men[i][0]) + (T.lost[i] > 1 ? ` ${T.lost[i]}` : ""));
  return `<section><div class="rgh"><i class="tl ${team}" aria-hidden="true"></i><h2>${esc(name)}</h2><b>${score}</b></div>`
    + part("Passing", ["Passes", "Yards", "TD", "Int", "Sacks"], T.pass, r => [`${r.c}/${r.n}`, r.y, r.td, r.int, r.sk], r => r.y)
    + part("Rushing", ["Carries", "Yards", "TD", "Long"], T.rush, r => [r.n, r.y, r.td, long(r)], r => r.y)
    + part("Receiving", ["Caught", "Yards", "TD", "Long"], T.rec, r => [`${r.c}/${r.n}`, r.y, r.td, long(r)], r => r.y)
    + (k.tries || k.xp ? `<div class="tbl few feet"><table><thead><tr><th scope="col" class="l">Kicking</th><th scope="col">Field goals</th><th scope="col">Long</th><th scope="col">Extra points</th></tr></thead><tbody><tr><th scope="row" class="l">${foot ? `${esc(foot)} <span>K</span>` : "Team"}</th><td>${k.made}/${k.tries}</td><td>${k.made ? k.long : ""}</td><td>${k.xp}</td></tr></tbody></table></div>` : "")
    + (lost.length ? `<p class="nt">Fumbles lost: ${lost.join(", ")}</p>` : "") + "</section>";
}

/* ---- the game cut into scenes: the plays that matter are played out, the rest are marched through ---- */
function cut(P) {
  const big = P.map((p, i) => i === 0 && p.kind > 2 || i === P.length - 1 && p.kind > 0 || p.td || p.kind === 2 || p.kind === 8 || p.lost || p.h || p.a || p.kind > 2 && p.kind < 8 && (p.gain >= 30 || p.down === 4)), S = [];
  P.forEach((p, i) => { const n = P[i + 1], L = S[S.length - 1];
    if (big[i]) S.push({t: "play", i, p, n}); else if (p.kind === 1) S.push({t: "punt", i, p, n});
    else if (L && L.t === "march" && L.side === p.side && P[i - 1].side === p.side && P[i - 1].q === p.q) L.ps.push(p); else S.push({t: "march", side: p.side, i, ps: [p]}); });
  return S;
}

/* ---- where everyone runs. An actor is {o: on offense, s: skin, k: [[time 0 to 1, yards past the line, lane 0 to 53, pose]]} ---- */
const LINE = [20, 23.4, 26.8, 30.2, 33.6], lerp = (a, b, t) => a + (b - a) * t;
function stage(sc, seed) { const z = place(sc, seed); z.dur *= .72; return z; }
function place(sc, seed) {
  const p = sc.p, R = rnd(seed), r = (a, b) => a + R() * (b - a), d = dirOf(p.side), x0 = X(p), A = [], goal = p.yl, add = (o, ...k) => { const a = {o, s: Math.floor(R() * 4), k}; A.push(a); return a; };
  const end = p.td && !p.lost && p.kind > 2 && p.kind < 7 && !(p.side ? p.h : p.a) ? goal + 4 : p.gain, back = sc.n ? (X(sc.n) - x0) * d : 0, theirs = p.td && (p.kind === 8 || (p.side ? p.h : p.a));
  let ball = [], dur = 1350 + Math.min(1500, Math.abs(end) * 38), mid = r(15, 38), out = Math.max(3, Math.min(50, mid + r(-14, 14)));
  if (p.kind === -1) {                                                    // a kick brought all the way back
    const c = add(1, [0, 2 - (110 - x0 * 1 - 0) * 0, 26, "run0"]); c.k = [[0, goal - 100, 26], [.35, goal - 72, mid], [.7, goal - 30, out], [1, goal + 4, out, "up"]]; ball = [[0, c]];
    for (let i = 0; i < 7; i++) add(1, [0, goal - 85 + r(-6, 10), 6 + i * 7], [1, goal - r(8, 40), 6 + i * 7]); for (let i = 0; i < 9; i++) add(0, [0, goal - 45 + r(-6, 6), 4 + i * 5.5], [.4, goal - 62 + r(-8, 12), lerp(4 + i * 5.5, mid, .6)], [1, goal - r(5, 34), lerp(4 + i * 5.5, out, .7)]);
    return {A, ball, dur: 3000, d, x0, cam: [[0, goal - 95], [1, goal]]};
  }
  const pass = p.kind >= 5 && p.kind <= 8, kick = p.kind === 2 || p.kind === 1;
  LINE.forEach((y, i) => { add(1, [0, -1.2, y, "set"], [.12, -1.2, y, "set"], [.5, pass || kick ? -2 : 1.2 + r(-.5, 1.5), y + r(-1, 1)], [1, pass || kick ? -2.4 : Math.min(Math.max(end, 1) * .5, 9) + r(-1, 1), y + r(-3, 3)]);
    if (i < 4) add(0, [0, 1.4, y + 1.7, "set"], [.12, 1.4, y + 1.7, "set"], [.5, pass || kick ? -.4 : 2.6 + r(-.5, 1.5), y + 1.7 + r(-1, 1)], [1, pass || kick ? -1 : lerp(3, end - r(1, 5), .6), lerp(y, out, .4)]); });
  if (kick) {                                                             // a field goal, or a punt
    const fg = p.kind === 2, K = add(1, [0, fg ? -9 : -13, 26, "run0"], [.25, fg ? -7.4 : -12, 26.8], [1, fg ? -6 : -10, 26.8, fg && p.good ? "up" : "run1"]);
    if (fg) add(1, [0, -7, 28.6, "set"], [1, -7, 28.6, "set"]); for (let i = 0; i < 4; i++) add(1, [0, -1.4, i < 2 ? 12 + i * 4 : 37 + i * 2, "set"], [.25, -1.4, i < 2 ? 12 + i * 4 : 37 + i * 2, "set"], [1, fg ? -1 : 26, i < 2 ? 12 + i * 5 : 30 + i * 4]);
    for (let i = 0; i < 6; i++) add(0, [0, 2, 10 + i * 6.6, "set"], [.2, 2, 10 + i * 6.6, "set"], [.6, fg ? -1 : 6, 13 + i * 5.4, fg ? "up" : 0], [1, fg ? -1 : 24, 13 + i * 5.4]);
    if (fg) return {A, ball: [[0, null, -1, 26.8, 0], [.16, null, -7, 27.4, 0], [.26, null, -7, 27.4, 0], [1, null, goal + 11, p.good ? 26.5 : R() < .5 ? 17 : 36, 34]], arc: [.26, 1, 58], dur: 2100, d, x0, cam: [[0, 0], [.26, 0], [1, goal + 4]], posts: 1};
    const land = p.td ? goal - r(15, 40) : Math.max(back, 12), rt = add(0, [0, land, 26], [.75, land, 26, "up"], [1, p.td ? goal - 100 - 4 : land, p.td ? out : 26, p.td ? "up" : 0]); void K;
    return {A, ball: [[0, null, -1, 26.8, 0], [.14, null, -12, 27, 0], [.25, null, -12, 27, 0], [.75, rt]], arc: [.25, .75, 60], dur: p.td ? 3600 : 1300, d, x0, cam: [[0, 0], [.25, 0], [.75, land], [1, p.td ? goal - 100 : land]]};
  }
  const lanes = [5, 48, 37], drop = pass || p.kind === 4 ? -7 : -4.4, qb = add(1, [0, -2.4, 26.8, "set"], [.1, -2.4, 26.8, "set"], [.3, drop, 26.8]), rb = add(1, [0, -7, 26.8, "run1"], [.1, -7, 26.8, "run1"]), W = lanes.map(y => add(1, [0, -.8, y, "run1"], [.1, -.8, y, "run1"]));
  const DB = [5, 48, 37, 20, 34].map((y, i) => add(0, [0, i < 3 ? 5 : 13, y, "run1"], [.1, i < 3 ? 5 : 13, y, "run1"])), LB = [16, 38].map(y => add(0, [0, 5, y, "run1"], [.14, 5, y, "run1"]));
  const chase = (x, y, t, from, tackle) => [...LB, ...DB].forEach((q, i) => { const last = q.k[q.k.length - 1]; if (last[0] >= t) return; const near = tackle && i % 3 === from % 3; q.k.push([t, near ? x + r(-.6, 1) : p.td && !theirs ? Math.min(lerp(last[1], x, .8), x - r(5, 14)) : lerp(last[1], x, r(.45, .8)), near ? y + r(-2.4, 2.4) : lerp(last[2], y, r(.3, .7))]); });
  let car, body = "down";
  if (!pass) {
    car = p.kind === 4 ? qb : rb; if (car === rb) { rb.k.push([.26, -4.8, 26.8]); ball = [[0, null, -1, 26.8, 0], [.08, qb], [.26, rb]]; } else { ball = [[0, null, -1, 26.8, 0], [.08, qb]]; rb.k.push([1, 0, 32]); }
    car.k.push([.46, Math.min(end * .3, 2), mid], [.9, end, out], [1, end, out, p.td && !theirs ? "up" : body]); W.forEach((w, i) => w.k.push([1, Math.max(4, end * .7 - i * 2), lerp(lanes[i], out, .2)])); if (car === rb) qb.k.push([1, -5, 24]);
  } else if (p.kind === 5) {
    car = qb; dur = 1500; ball = [[0, null, -1, 26.8, 0], [.08, qb]]; qb.k.push([.8, end, 27.4], [.9, end, 27.4], [1, end, 27.4, body]); W.forEach((w, i) => w.k.push([1, r(9, 16), lanes[i]])); rb.k.push([1, -4, 31]); LB.forEach((q, i) => q.k.push([.86, end + (i ? 1.2 : -.8), 27.4 + (i ? 2 : -2)], [1, end + (i ? 1 : -.6), 27.4 + (i ? 1.4 : -1.4)]));
  } else {
    const w = Math.floor(R() * 3), tg = W[w], miss = p.kind === 7, pick = p.kind === 8, air = pick ? Math.max(6, Math.min(goal + 4, theirs ? r(5, 14) : r(8, 26))) : miss ? Math.min(goal + 6, r(8, 22)) : p.gain <= 2 ? Math.min(p.gain, 1) : p.td ? Math.min(p.gain, 28) * r(.6, 1) : p.gain * r(.5, .85), cy = lerp(lanes[w], 26, r(.1, .5)), tc = pick ? .55 : .62;
    ball = [[0, null, -1, 26.8, 0], [.08, qb], [.36, qb]]; qb.k.push([.36, drop, 26.8, "up"], [1, drop + 1, 26.8]); rb.k.push([1, 2, 41]);
    W.forEach((q, i) => i !== w && q.k.push([1, r(10, 20), lerp(lanes[i], 26, r(0, .4))])); tg.k.push([tc, air + (miss ? -1.5 : pick ? -2 : 0), cy, "up"]);
    if (miss) { ball.push([tc, null, air + 1, cy, 9], [.78, null, air + 4, cy + 2, 0], [1, null, air + 6, cy + 3, 0]); tg.k.push([1, air + 2, cy]); chase(air, cy, 1, w, 1); dur = 1700; }
    else if (pick) { const q = DB[w], to = theirs ? goal - 104 : sc.n ? back : air; q.k.push([tc, air, cy, "up"]); ball.push([tc, q]); q.k.push([.95, to, out], [1, to, out, theirs ? "up" : "run1"]); W.concat(rb).forEach(a => a.k[a.k.length - 1][0] < 1 && a.k.push([1, lerp(air, to, .7) + r(0, 6), lerp(cy, out, .5)])); A.forEach(a => !a.o && a !== q && a.k[a.k.length - 1][0] < 1 && a.k.push([1, lerp(air, to, .6), r(8, 45)])); dur = 2300 + Math.abs(to - air) * 22;
      return {A, ball, arc: [.36, tc, 22], dur: Math.min(4200, dur), d, x0, cam: [[0, 0], [.36, 0], [tc, air], [1, to]]}; }
    else { car = tg; ball.push([tc, tg]); tg.k.push([.92, end, out], [1, end, out, p.td && !theirs ? "up" : body]); }
    if (miss) return {A, ball, arc: [.36, tc, 20], dur, d, x0, cam: [[0, 0], [.36, 0], [tc, air], [1, air]]};
  }
  if (p.lost || theirs && !pass || theirs && p.kind < 8) { const q = LB[0], fx = theirs && p.lost !== true ? goal - 104 : end + 1.5; car.k[car.k.length - 1][0] = .82; if (car.k.length > 1) car.k[car.k.length - 2][0] = Math.min(.78, car.k[car.k.length - 2][0]); q.k.push([.84, end + 1.4, out + 1]); q.k.push([1, p.td ? fx : end - 2, out + 3, p.td ? "up" : 0]); ball.push([.78, null, end, out, 2], [.84, q]); if (p.td) dur += 1200; }
  chase(end, out, 1, 0, !p.td); [...DB, ...LB, ...W, rb, qb].forEach(a => a.k.sort((m, n) => m[0] - n[0]));
  const arc = p.kind === 6 ? [.36, .62, 8 + Math.min(20, Math.abs(end) * .6)] : 0;
  return {A, ball, arc, dur, d, x0, cam: [[0, 0], [.36, 0], [.92, Math.min(end, goal + 2)], [1, p.lost && p.td ? goal - 104 : Math.min(end, goal + 2)]]};
}
const along = (k, t) => { if (t <= k[0][0]) return [k[0][1], k[0][2], k[0][3], 0]; for (let i = 1; i < k.length; i++) if (t <= k[i][0]) { const a = k[i - 1], b = k[i], u = (t - a[0]) / (b[0] - a[0] || 1), go = Math.hypot(b[1] - a[1], b[2] - a[2]) > .3; return [lerp(a[1], b[1], u), lerp(a[2], b[2], u), go ? 0 : b[3] || a[3], go, b[1] - a[1]]; } const z = k[k.length - 1]; return [z[1], z[2], z[3], 0]; };

/* ---- sound, off until asked for ---- */
let ac, loud = false;
const beep = (f, t = .08, type = "square", v = .05, to) => { if (!loud || !ac) return; const o = ac.createOscillator(), g = ac.createGain(), n = ac.currentTime; o.type = type; o.frequency.setValueAtTime(f, n); if (to) o.frequency.linearRampToValueAtTime(to, n + t); g.gain.setValueAtTime(v, n); g.gain.linearRampToValueAtTime(0, n + t); o.connect(g).connect(ac.destination); o.start(n); o.stop(n + t); };
const roar = t => { if (!loud || !ac) return; const b = ac.createBuffer(1, ac.sampleRate * t, ac.sampleRate), c = b.getChannelData(0); for (let i = 0; i < c.length; i++) c[i] = (Math.random() * 2 - 1) * Math.sin(Math.PI * i / c.length); const s = ac.createBufferSource(), g = ac.createGain(), f = ac.createBiquadFilter(); f.type = "lowpass"; f.frequency.value = 1400; g.gain.value = .12; s.buffer = b; s.connect(f).connect(g).connect(ac.destination); s.start(); };
const tune = a => a.forEach((f, i) => setTimeout(() => beep(f, .13), i * 110));

/* ================================================================ one screen ================================================================ */
function mount(box, nick) {
  const $ = q => box.querySelector(q), cv = $("canvas"), g = cv.getContext("2d"), go = $("[data-go]"), skip = $("[data-skip]"), snd = $("[data-sound]"), pick = $("[data-sel=game]"), live = $("[aria-live]"), sheets = $("[data-box]");
  let W = 0, H = 0, YD = 7, F0 = 0, FH = 0, turf, crowd, G, N, P, S, at = -1, st, t0 = 0, spent = 0, mode = "title", raf = 0, cam = 60, run = -1, view = null, last = 0;
  const order = {};                                                        // each game's runs come round in the saved order, from a random start
  const lane = y => F0 + 8 + y / 53 * (FH - 16);

  function size() { const w = cv.clientWidth; if (!w) return false; const small = w < 640, b = small ? 224 : 186, a = small ? 240 : Math.max(330, Math.min(560, Math.round(b * w / cv.clientHeight))); if (a !== W || b !== H) { cv.width = W = a; cv.height = H = b; YD = small ? 6.5 : 7.8; F0 = small ? 62 : 56; FH = H - F0 - 18; turf = null; } return true; }
  function ground() {                                                     // the whole field once, 6 yards of grass past each end
    const w = Math.ceil(132 * YD), c = document.createElement("canvas"); c.width = w; c.height = FH; const f = c.getContext("2d"), x = y => Math.round((y + 6) * YD), [hj, , , ht] = kit(G.home), [aj, , , as] = kit(G.away);
    for (let i = -6; i < 126; i += 5) { f.fillStyle = (Math.floor((i + 6) / 5) & 1) ? "#2f8a3c" : "#287a35"; f.fillRect(x(i), 0, Math.ceil(5 * YD), FH); }
    [[0, aj, as, N[0], -1], [110, hj, ht, N[1], 1]].forEach(([y, a, b, n, s]) => { f.fillStyle = a; f.fillRect(x(y), 5, x(y + 10) - x(y), FH - 10); f.save(); f.translate(x(y + 5), FH >> 1); f.rotate(s * Math.PI / 2); const z = len(n, 3) < FH - 20 ? 3 : 2, q = document.createElement("canvas"); q.width = len(n, z) + 4; q.height = 7 * z + 4; inked(q.getContext("2d"), n, 1, 1, "#ffffff", z, 0); f.imageSmoothingEnabled = false; f.drawImage(q, -(q.width >> 1), -(q.height >> 1)); f.restore(); });
    f.fillStyle = "#e9f2ea"; f.fillRect(x(0), 3, x(120) - x(0), 2); f.fillRect(x(0), FH - 5, x(120) - x(0), 2); for (let y = 10; y <= 110; y += 5) f.fillRect(x(y), 5, y % 10 && 1 || (y === 10 || y === 110) && 3 || 1, FH - 10); f.fillRect(x(0), 3, 2, FH - 6); f.fillRect(x(120), 3, 2, FH - 6);
    for (let y = 11; y < 110; y++) if (y % 5) [.36, .64].forEach(h => f.fillRect(x(y), Math.round(FH * h), 1, 3));
    for (let y = 20; y <= 100; y += 10) { const n = String(y <= 60 ? y - 10 : 110 - y); [16, FH - 30].forEach(h => write(f, n, x(y) + 1, h, "#d9ecdc", 2, .5)); }
    turf = c;
    crowd = [0, 1].map(up => { const q = document.createElement("canvas"); q.width = 160; q.height = 26; const k = q.getContext("2d"), R = rnd(9), C = [hj, hj, ht, "#f4f6f8", aj, "#39424f"]; k.fillStyle = "#10151f"; k.fillRect(0, 0, 160, 26); for (let r = 0; r < 5; r++) for (let i = 0; i < 40; i++) { const a = i * 4 + (r & 1) * 2, b = 2 + r * 5 - (up && R() < .55 ? 2 : 0); if (!up) R(); k.fillStyle = SKIN[Math.floor(R() * 4)]; k.fillRect(a, b, 2, 2); k.fillStyle = C[Math.floor(R() * 6)]; k.fillRect(a - 0, b + 2, 3, 3); } return q; });
  }
  const sx = x => Math.round((x - cam) * YD + W / 2), look = x => { const half = W / 2 / YD; cam = Math.max(half - 5, Math.min(125 - half, x)); };
  function field(cheer, now) {
    if (!turf) ground(); const y0 = F0 - 26; for (let x = -(Math.round(cam * YD) % 160 + 160) % 160; x < W; x += 160) g.drawImage(crowd[cheer && !still.matches && Math.floor(now / 260) & 1 ? 1 : 0], x, y0);
    g.fillStyle = "#1f642b"; g.fillRect(0, F0, W, FH); g.drawImage(turf, sx(-6), F0); g.fillStyle = "#ffd23f"; [-.2, 120.2].forEach(x => { const a = sx(x), m = lane(26.5); g.fillRect(a, m - 34, 2, 34); }); }
  const post = () => { g.fillStyle = "#ffd23f"; [-.2, 120.2].forEach(x => { const a = sx(x), m = lane(26.5); g.fillRect(a - 7, m - 34, 16, 2); g.fillRect(a - 7, m - 56, 2, 22); g.fillRect(a + 7, m - 56, 2, 22); }); };
  const man = (team, away, x, y, pose, left, skin) => g.drawImage(sprite(team, away, pose, skin, left), sx(x) - 7, Math.round(y) - 15);
  const pig = (x, y) => { x = Math.round(x); y = Math.round(y); g.fillStyle = "#0b0f14"; g.fillRect(x - 3, y - 2, 7, 5); g.fillStyle = "#a4562a"; g.fillRect(x - 2, y - 1, 5, 3); g.fillStyle = "#fff"; g.fillRect(x - 1, y, 3, 1); };

  function board(p, h, a, msg) {                                           // the scoreboard above, the play below
    g.fillStyle = "#05070c"; g.fillRect(0, 0, W, F0 - 26); g.fillRect(0, H - 18, W, 18); const [hj] = kit(G.home), [aj] = kit(G.away), m = W / 2, z = 2, has = p && (p.side ? 0 : 1), big = W > 300;
    g.fillStyle = aj; g.fillRect(0, 0, 4, F0 - 26); g.fillStyle = hj; g.fillRect(W - 4, 0, 4, F0 - 26);
    write(g, big ? N[0] : G.away, 10, 5, "#f3f6fa", big ? 2 : 1); write(g, big ? N[1] : G.home, W - 10, 5, "#f3f6fa", big ? 2 : 1, 1);
    const sz = big ? 3 : 2, ax = big ? m - 62 : 10, hx = big ? m + 62 : W - 10, sy = big ? 5 : 16; write(g, String(a), ax, sy, "#ffd23f", sz, big ? 1 : 0); write(g, String(h), hx, sy, "#ffd23f", sz, big ? 0 : 1);
    if (p) { const q = p.q > 4 ? "OT" : ORD[p.q]; write(g, `${q} ${clock(p)}`, m, 5, "#f3f6fa", 1, .5); if (p.kind > 0) write(g, `${ORD[p.down]} & ${p.togo >= p.yl ? "goal" : p.togo}`, m, 16, "#b9c4d2", 1, .5); g.fillStyle = "#ffd23f"; const bx = has ? (big ? W - 16 - len(N[1], 2) - 6 : W - 17 - len(G.home)) : (big ? 16 + len(N[0], 2) : 14 + len(G.away)), by = big ? 9 : 6; g.fillRect(bx, by, 5, 5); }
    if (msg) { let s = msg; for (const [a, b] of [[/ yards?|, no gain$/g, ""], [/touchdown/, "TD"], [/^(.+) to (.+), incomplete$/, "$1 misses $2"], [N[0], G.away], [N[1], G.home], [/loss of /, "-"], [/,/g, ""]]) if (len(s) > W - 12) s = s.replace(a, b); write(g, s, m, H - 12, "#f3f6fa", 1, .5); }
  }
  function loud_(s, u) { if (!s) return; const z = len(s, W > 300 ? 5 : 3) < W - 12 ? (W > 300 ? 5 : 3) : 2, y = F0 + FH / 2 - 4 * z, h = 7 * z + 12; g.fillStyle = "#05070c"; g.fillRect(0, y - 6, W, h); g.fillStyle = "#ffd23f"; g.fillRect(0, y - 8, W, 2); g.fillRect(0, y - 6 + h, W, 2); write(g, s, W / 2 + (still.matches ? 0 : (1 - Math.min(1, u * 6)) * W), y, "#fff", z, .5); }

  function title() {
    const big = W > 300, z = big ? 5 : 4, w = 20 * z, m = W / 2, gap = big ? 60 : 26, y = big ? 34 : 44, foot = big ? 72 : 82; cam = 60; if (!turf) ground();
    g.fillStyle = "#287a35"; g.fillRect(0, 0, W, H); for (let x = -((160 - W / 2 % 160) % 160); x < W; x += 160) g.drawImage(crowd[0], x, 0); g.drawImage(turf, sx(-6), 26); g.fillStyle = "#05070c"; g.fillRect(0, H - foot, W, foot); g.fillStyle = "#ffd23f"; g.fillRect(0, H - foot - 2, W, 2);
    helmet(g, G.away, m - gap / 2 - w, y, z); helmet(g, G.home, m + gap / 2, y, z, 1); inked(g, "at", m, y + 5 * z, "#fff", big ? 3 : 2, .5);
    const ax = big ? m - gap / 2 - w / 2 : W / 4, hx = W - ax, ny = H - foot + 9, pc = v => Math.round(v * 100) + "%"; [[ax, 0], [hx, 1]].forEach(([x, i]) => { write(g, N[i], x, ny, "#f3f6fa", big ? 2 : len(N[i], 2) < W / 2 - 4 ? 2 : 1, .5); write(g, pc(G.win[i]), x, ny + (big ? 20 : 23), "#ffd23f", big ? 3 : 4, .5); });
    write(g, `wins in ${(G.sims || D.sims).toLocaleString("en-US")} simulated games`, m, ny + (big ? 48 : 58), "#b9c4d2", 1, .5);
  }
  function final() {                                                      // points by quarter
    const Z = P[P.length - 1], ot = Z.q > 4, qs = ot ? 5 : 4, big = W > 300, line = [0, 1].map(i => Array.from({length: qs}, (_, k) => P.filter(p => p.q === k + 1).reduce((s, p) => s + (i ? p.h : p.a), 0)));
    g.fillStyle = "#05070c"; g.fillRect(0, 0, W, H); const z = big ? 2 : 1, y = big ? 86 : 92, x0 = big ? 50 : 10, end = W - x0, col = k => end - (big ? 50 : 34) - (qs - 1 - k) * (big ? 40 : ot ? 21 : 25); write(g, "Final", W / 2, big ? 16 : 36, "#fff", big ? 5 : 4, .5);
    for (let k = 0; k < qs; k++) write(g, k > 3 ? "OT" : String(k + 1), col(k), y - (big ? 12 : 14), "#98a4b4", 1, 1);
    [0, 1].forEach(i => { const v = i ? Z.h1 : Z.a1, o = i ? Z.a1 : Z.h1, b = y + 6 + i * (big ? 44 : 34), c = v >= o ? "#fff" : "#98a4b4"; helmet(g, i ? G.home : G.away, x0, b - (big ? 6 : 3), big ? 2 : 1); write(g, i ? G.home : G.away, x0 + (big ? 50 : 26), b, c, big ? 2 : 1); line[i].forEach((q, k) => write(g, String(q), col(k), b, c, z, 1)); write(g, String(v), end, b - (big ? 4 : 4), v >= o ? "#ffd23f" : c, big ? 3 : 2, 1); });
    g.fillStyle = "#374459"; g.fillRect(x0, y + (big ? 35 : 26), end - x0, 1);
  }

  /* ---- scenes ---- */
  const HOLD = 700, STEP = 75, SNAP = 170;
  const span = s => s.t === "march" ? (still.matches ? 500 : SNAP + 160 + STEP * s.ps.length) : s.t === "punt" ? (still.matches ? 400 : 700) : (still.matches ? 0 : s.stage.dur) + (banner(s.p) ? HOLD + (s.p.td ? 600 : 0) : 250);
  function enter(k) { at = k; if (k >= S.length) return done(); const s = S[k]; if (s.p) s.stage = s.stage || stage(s, run * 1000 + s.i + 1); t0 = last; spent = 0; s.said = 0; if (s.t === "play") beep(220, .05); }
  function tell(s) { if (s.said) return; s.said = 1; const b = banner(s.p); if (b) { live.textContent = `${said(s.p, N, G.players)}. ${N[0]} ${s.p.a1}, ${N[1]} ${s.p.h1}.`; if (s.p.td) { tune([392, 523, 659, 784]); roar(1.6); } else if (s.p.good) { tune([523, 659]); roar(.9); } else beep(180, .25, "sawtooth", .04, 90); } }
  function frame(now) {
    const s = S[at], u = spent;
    if (s.t === "march") {
      const n = s.ps.length, k = still.matches ? n - 1 : Math.min(n - 1, Math.max(0, (u - SNAP) / STEP)), i = Math.floor(k), p = s.ps[i], q = s.ps[Math.min(n - 1, i + 1)], x = lerp(X(p), X(q), k - i), d = dirOf(s.side), O = s.side ? G.away : G.home, E = s.side ? G.home : G.away;
      look(lerp(cam, x + d * 4, still.matches ? 1 : .16)); field(0, now); const leg = still.matches ? 0 : Math.floor(now / 90), go_ = n > 1 && !still.matches, draw = [];
      [...LINE, 6, 46].forEach((y, j) => draw.push([y, O, x - d * (j > 4 ? 1 : 1.4), d < 0, j, 1])); draw.push([26.8, O, x - d * 4, d < 0, 2, 1], [29, O, x - d * 8, d < 0, 1, 1]); [18, 21.8, 25.2, 28.6, 32, 35.6].forEach((y, j) => draw.push([y, E, x + d * 1.6, d > 0, j + 1, 0])); [6, 16, 26, 37, 46].forEach((y, j) => draw.push([y, E, x + d * (j & 1 ? 5.5 : 9), d > 0, j, 0]));
      draw.sort((a, b) => a[0] - b[0]).forEach(([y, t, a, l, c]) => man(t, t === G.away, a, lane(y), go_ ? (leg + c & 1 ? "run0" : "run1") : "set", l, c & 3)); pig(sx(x), lane(26.8) - 2); post();
      const y = Math.round((X(q) - X(s.ps[0])) * d); board(p, p.h1, p.a1, n > 1 ? `${N[s.side ? 0 : 1]} drive, ${i + 1} play${i ? "s" : ""}, ${y} yard${y === 1 ? "" : "s"}` : said(p, N, G.players)); return;
    }
    const p = s.p, z = s.stage, len_ = still.matches ? 0 : s.t === "punt" ? 700 : z.dur, v = still.matches ? 1 : Math.min(1, u / len_), over = v >= 1, d = z.d, O = p.side ? G.away : G.home, E = p.side ? G.home : G.away;
    let cx = z.cam[z.cam.length - 1][1]; for (let i = 1; i < z.cam.length; i++) if (v <= z.cam[i][0]) { cx = lerp(z.cam[i - 1][1], z.cam[i][1], (v - z.cam[i - 1][0]) / (z.cam[i][0] - z.cam[i - 1][0])); break; }
    look(lerp(cam, z.x0 + d * (cx + 3), still.matches ? 1 : .2)); field(over && (p.td || p.good), now);
    if (p.kind > 2) { g.fillStyle = "#4aa3ff"; g.fillRect(sx(z.x0), F0 + 5, 1, FH - 10); if (p.togo < p.yl) { g.fillStyle = "#ffd23f"; g.fillRect(sx(z.x0 + d * p.togo), F0 + 5, 1, FH - 10); } }
    const leg = Math.floor(now / 85), put = z.A.map((a, i) => ({a, i, q: along(a.k, v)})); put.sort((a, b) => a.q[1] - b.q[1]);
    put.forEach(({a, i, q}) => { const t = a.o ? O : E, face = q[3] && Math.abs(q[4]) > 1 ? q[4] * d < 0 : (a.o ? d < 0 : d > 0); man(t, t === G.away, z.x0 + d * q[0], lane(q[1]), q[2] || (over || still.matches ? "run1" : leg + i & 1 ? "run0" : "run1"), face, a.s); });
    /* the ball: in a runner's arm, or between two marks, with a height while it flies */
    let b0 = z.ball[0], b1 = null; for (const b of z.ball) if (b[0] <= v) b0 = b; else { b1 = b; break; }
    const where = b => { if (b[1]) { const q = along(b[1].k, v); return [q[0] + .5, q[1], 6]; } return [b[2], b[3], b[4]]; }, w0 = where(b0); let bx = w0;
    if (b1 && (!b0[1] || z.arc && b0[0] >= z.arc[0] - .001)) { const e = b1[1] ? (() => { const q = along(b1[1].k, b1[0]); return [q[0], q[1], 8]; })() : where(b1), f0 = b0[1] ? (() => { const q = along(b0[1].k, b0[0]); return [q[0], q[1], 12]; })() : w0, m = (v - b0[0]) / (b1[0] - b0[0]); bx = [lerp(f0[0], e[0], m), lerp(f0[1], e[1], m), lerp(f0[2], e[2], m) + (z.arc && b0[0] >= z.arc[0] - .001 && b1[0] <= z.arc[1] + .001 ? Math.sin(Math.PI * m) * z.arc[2] : 0)]; if (bx[2] > 10) { g.fillStyle = "#174d21"; g.fillRect(sx(z.x0 + d * bx[0]) - 2, Math.round(lane(bx[1])), 5, 2); } }
    pig(sx(z.x0 + d * bx[0]), lane(bx[1]) - bx[2]); post();
    board(p, over ? p.h1 : p.h0, over ? p.a1 : p.a0, over ? said(p, N, G.players) : s.t === "punt" ? `${N[p.side ? 0 : 1]} punt` : `${N[p.side ? 0 : 1]} ball, ${spot(p, N)}`);
    if (over) { tell(s); if (s.t === "play") loud_(banner(p), (u - len_) / HOLD); }
  }
  function tick(now) {
    raf = 0; if (mode !== "on") return; if (box.closest("[hidden]")) return hold();
    spent += Math.min(60, now - (last || now)); last = now; if (spent >= span(S[at])) enter(at + 1); if (mode !== "on") return; frame(now); raf = requestAnimationFrame(tick);
  }
  const label = s => { go.textContent = s; };
  function start() { const n = G.runs.length; order[G.id] = order[G.id] === undefined ? Math.floor(Math.random() * n) : (order[G.id] + 1) % n; run = order[G.id]; P = read(G.runs[run]); S = cut(P); mode = "on"; sheets.hidden = true; last = 0; cam = X(P[0]); live.textContent = `${N[0]} at ${N[1]}, simulated game`; enter(0); label("Pause"); skip.hidden = false; beep(880, .3, "square", .03, 820); raf = raf || requestAnimationFrame(tick); }
  function hold() { mode = "held"; label("Resume"); }
  function done() { mode = "final"; skip.hidden = true; label("Play again"); final(); const Z = P[P.length - 1], T = tally(P); sheets.innerHTML = [0, 1].map(i => sheet(T[i], G.players[i], G.kickers[i], N[i], i ? G.home : G.away, i ? Z.h1 : Z.a1)).join(""); sheets.hidden = false; live.textContent = `Final. ${N[0]} ${Z.a1}, ${N[1]} ${Z.h1}.`; tune([523, 494, 440, 392]); alt(); }
  const alt = () => cv.setAttribute("aria-label", mode === "final" ? live.textContent : `${N[0]} at ${N[1]}. The ${N[0]} win ${Math.round(G.win[0] * 100)}% and the ${N[1]} ${Math.round(G.win[1] * 100)}% of ${(G.sims || D.sims).toLocaleString("en-US")} simulated games.`);
  function choose() { G = D.games.find(q => q.id === pick.value) || D.games[0]; N = [nick[G.away], nick[G.home]]; turf = null; mode = "title"; sheets.hidden = true; skip.hidden = true; label("Play"); live.textContent = ""; if (size()) title(); alt(); }
  function paint() { if (!size()) return; if (mode === "title") title(); else if (mode === "final") final(); else frame(performance.now()); }
  go.onclick = () => { if (ac && ac.state === "suspended") ac.resume(); if (mode === "on") hold(); else if (mode === "held") { mode = "on"; last = 0; label("Pause"); raf = raf || requestAnimationFrame(tick); } else start(); };
  cv.onclick = () => go.click();
  skip.onclick = () => { at = S.length; done(); go.focus({preventScroll: true}); };
  snd.onclick = () => { loud = !loud; if (loud && !ac) ac = new (window.AudioContext || window.webkitAudioContext)(); if (loud) ac.resume(); snd.setAttribute("aria-pressed", String(loud)); beep(660, .1); };
  document.addEventListener("visibilitychange", () => document.hidden && mode === "on" && hold());
  choose();
  return {paint, choose, get id() { return G.id; }, debug: {read, cut, tally, stage, X, jump: (r, k, f) => { run = r; P = read(G.runs[r]); S = cut(P); mode = "held"; enter(k); const s = S[k]; spent = f * span(s); cam = s.p ? X(s.p) : X(s.ps[0]); for (let i = 0; i < 40; i++) frame(1000); return s; }, scenes: r => cut(read(G.runs[r])).map(s => [s.t, s.p ? s.p.kind + (s.p.td ? " td" : s.p.lost ? " lost" : "") + " " + s.p.gain : s.ps.length]), time: r => { const o = run; run = r; const a = cut(read(G.runs[r])); a.forEach(s => { if (s.p) s.stage = stage(s, r * 1000 + s.i + 1); }); run = o; return a.reduce((t, s) => t + span(s), 0) / 1000; }}};
}
return {mount};
})();
