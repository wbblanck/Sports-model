"""Tests added by Amendment 1 of docs/fair_price_preregistration.md, and maker Part B. Research only: no pick list, no orders."""
from __future__ import annotations

import bisect
import datetime as dt
import math
from collections import defaultdict

import numpy as np

from nflbet.fairprice import core as F

MIN = dt.timedelta(minutes=1)
OUTSIDE = ("kalshi", "prophetx", "bettoredge", "dk", "fd", "pinn")
MAX_SHIFT = 0.10          # most a ladder may move a fair chance
FIRST_LAST = 10           # minutes between the two Novig books of G1


def logit(p):
    return np.log(p) - np.log1p(-np.asarray(p, dtype=float))


def expit(x):
    return 1 / (1 + np.exp(-np.asarray(x, dtype=float)))


def rounds(times) -> dict:
    """time -> index of its saved round. One round reads its books over several minutes; a new one starts 15 minutes after the first."""
    out, start, i = {}, None, -1
    for t in sorted(set(times)):
        if start is None or (t - start).total_seconds() > F.WINDOW:
            start, i = t, i + 1
        out[t] = i
    return out


# ---------------------------------------------------------------- Novig's line ladder

def ladder_shift(store: F.Store, key, p: float, l0: float, line: float, t, lo=None, hi=None) -> float | None:
    """The fair chance p of over l0, moved to `line` with the shape of Novig's prices near t. lo/hi bound the book times."""
    if l0 == line:
        return p

    def near(ln):
        rows = [b for b in store.novig.get((*key, ln), []) if abs((b[0] - t).total_seconds()) <= F.WINDOW
                and (lo is None or b[0] >= lo) and (hi is None or b[0] <= hi)]
        return min(rows, key=lambda b: abs((b[0] - t).total_seconds())) if rows else None
    a, b = near(l0), near(line)
    if a is None or b is None or abs((a[0] - b[0]).total_seconds()) > F.WINDOW:
        return None
    out = float(expit(logit(p) + logit(b[3] / (b[3] + b[4])) - logit(a[3] / (a[3] + a[4]))))
    return out if abs(out - p) <= MAX_SHIFT else None


def on_line(store, key, lines: dict, line: float, method: str, t, lo=None, hi=None) -> tuple[float, bool] | None:
    """(fair P(over line), ladder used) from one venue's read; its own line if it has it, else its nearest line moved over."""
    if line in lines:
        return F.venue_price(lines[line], method)[0], False
    for l0 in sorted(lines, key=lambda x: (abs(x - line), x)):
        p = ladder_shift(store, key, F.venue_price(lines[l0], method)[0], l0, line, t, lo, hi)
        if p is not None:
            return p, True
    return None


def ladder_fair(store, recipe: F.Recipe, key, line, at):
    """Like core.fair, but a venue on another line is moved to this one with the ladder (books at or before `at`)."""
    parts = []
    for v in recipe.venues:
        got = store.latest(v, key, at)
        p = on_line(store, key, got[1], line, recipe.method, at, hi=at) if got and got[1] else None
        if p is not None:
            parts.append((v, p[0]))
    return (sum(p for _, p in parts) / len(parts), tuple(v for v, _ in parts)) if len(parts) >= recipe.need else None


def ladder_flags(store, recipe, threshold=F.THRESHOLD, cap=F.CAP):
    """core.flags with ladder_fair."""
    orig = F.fair_sides

    def sides(s, r, key, line, at, *_):
        g = ladder_fair(s, r, key, line, at)
        return None if g is None else (g[0], 1 - g[0], g[1])
    try:
        F.fair_sides = sides
        return F.flags(store, recipe, threshold, cap)
    finally:
        F.fair_sides = orig


# ---------------------------------------------------------------- closes

def close_p(store, key, venue, line, after, method="prop", window=F.CLOSE_MIN) -> tuple[float, bool] | None:
    """(venue's closing fair P(over line), ladder used), latest read in the closing window."""
    kick = store.kick[key[0]]
    lo = max(kick - window * MIN, after + dt.timedelta(seconds=1))
    ts = store.times(venue, key)
    if not ts or not lo <= ts[-1] < kick:
        return None
    lines = store.reads[venue][key][ts[-1]]
    return on_line(store, key, lines, line, method, ts[-1], lo=after) if lines else None


def outside_close(store, key, line, after, used, window=F.CLOSE_MIN):
    """Mean closing fair P(over) over venues that did not help create the price; None if there is none."""
    got = {v: close_p(store, key, v, line, after, window=window) for v in OUTSIDE if v not in used}
    got = {v: g for v, g in got.items() if g is not None}
    if not got:
        return None
    return sum(g[0] for g in got.values()) / len(got), "+".join(got)


def add_closes(store, recipe, rows, window=F.CLOSE_MIN):
    """Adds the outside close (T1), the old close with ladder (T1 old, T2) and Novig's close to flagged or comparison sides."""
    method = "prop" if recipe.method == "worst" else recipe.method
    for r in rows:
        key, used = (r["game_id"], r["nkey"], r["market"]), r["venues"].split("+")
        out = outside_close(store, key, r["line"], r["flag_utc"], used, window)
        r["out_p"] = F.side_p(out[0], r["side"]) if out else None
        r["out_venues"] = out[1] if out else None
        r["clv_out"] = r["out_p"] / r["cost"] - 1 if out else None
        own = [close_p(store, key, v, r["line"], r["flag_utc"], method, window) for v in used]
        full = all(g is not None for g in own)
        r["close_p"] = F.side_p(sum(g[0] for g in own) / len(own), r["side"]) if full else None
        r["ladder_close"] = full and any(g[1] for g in own)
        r["clv"] = r["close_p"] / r["cost"] - 1 if full else None
        kick = store.kick[key[0]]
        lo = max(kick - window * MIN, r["flag_utc"] + dt.timedelta(seconds=1))
        late = [b for b in store.novig.get((*key, r["line"]), []) if lo <= b[0] < kick]
        r["novig_gap_s"] = (max(late)[0] - r["flag_utc"]).total_seconds() if late else None
        nov = F.side_p(max(late)[3] / (max(late)[3] + max(late)[4]), r["side"]) if late else None
        r["novig_close_p"] = nov
        r["t2"] = (nov - r["novig_p"]) - (r["ref_p"] - r["close_p"]) if full and nov is not None else None
    return rows


def _rounds_by_prop(store) -> dict:
    times = defaultdict(list)
    for key, books in store.novig.items():
        times[key[:3]] += [b[0] for b in books]
    return {k: rounds(v) for k, v in times.items()}


def unflagged(store, recipe, flagged_keys: set, threshold=F.THRESHOLD) -> list[dict]:
    """Every side with a fair price that never reached the threshold, at its first such Novig book, line closest to 50%."""
    first = {}
    rd = _rounds_by_prop(store)
    for (gid, nkey, market, line), books in store.novig.items():
        for t, co, cu, ao, au in sorted(books):
            got = F.fair_sides(store, recipe, (gid, nkey, market), line, t)
            if got is None:
                continue
            for side, cost, avg, p in (("over", co, ao, got[0]), ("under", cu, au, got[1])):
                k = (gid, nkey, market, side)
                if cost >= 1 or k in flagged_keys or p / cost - 1 >= threshold:
                    continue
                nov = avg / (ao + au)
                rank = (rd[(gid, nkey, market)][t], abs(nov - 0.5), line)
                if k not in first or rank < first[k][0]:
                    first[k] = (rank, {"game_id": gid, "week": store.week[gid], "nkey": nkey, "market": market, "line": line, "side": side,
                                       "flag_utc": t, "cost": cost, "novig_p": nov, "ref_p": p, "venues": "+".join(got[2]),
                                       "edge": p / cost - 1})
            if max(co, cu) < 1:                      # with trade prices only one side is on offer at a time
                break
    return [r for _, r in first.values()]


def cell(r) -> tuple:
    return r["week"], r["market"], min(int(r["novig_p"] * 10), 9)


def matched_diff(flags, others, col="clv_out", n=10_000, seed=0) -> dict | None:
    """Mean of flags minus mean of unflagged sides in the same week, market and price band; games resampled."""
    f = [r for r in flags if r[col] is not None]
    o = [r for r in others if r[col] is not None]
    cells = sorted({cell(r) for r in f} & {cell(r) for r in o})
    f, o = [r for r in f if cell(r) in cells], [r for r in o if cell(r) in cells]
    if not f:
        return None
    games = sorted({r["game_id"] for r in f + o})
    gi, ci = {g: i for i, g in enumerate(games)}, {c: i for i, c in enumerate(cells)}
    s = np.zeros((4, len(games), len(cells)))                  # flag sum, flag n, other sum, other n
    for k, rows in ((0, f), (2, o)):
        for r in rows:
            s[k, gi[r["game_id"]], ci[cell(r)]] += r[col]
            s[k + 1, gi[r["game_id"]], ci[cell(r)]] += 1

    def stat(w):                                                # w: draws x games
        fs, fn, os, on = (w @ s[k] for k in range(4))
        ok = on > 0
        base = np.divide(os, on, out=np.zeros_like(os), where=ok)
        num, den = ((fs - fn * base) * ok).sum(1), (fn * ok).sum(1)
        return np.divide(num, den, out=np.full(len(num), np.nan), where=den > 0)
    draws = np.random.default_rng(seed).multinomial(len(games), np.full(len(games), 1 / len(games)), n).astype(float)
    return {**_summ(stat(np.ones((1, len(games))))[0], stat(draws)), "n": len(f), "others": len(o), "games": len({r["game_id"] for r in f})}


# ---------------------------------------------------------------- statistics by game

def _summ(point, draws) -> dict:
    d = draws[np.isfinite(draws)]
    return {"mean": float(point), "lo": float(np.quantile(d, .025)), "hi": float(np.quantile(d, .975)), "se": float(d.std()),
            "p": float((1 + (d <= 0).sum()) / (len(d) + 1))}


def _draws(games, n, seed):
    names, idx = np.unique(np.asarray(games), return_inverse=True)
    w = np.random.default_rng(seed).multinomial(len(names), np.full(len(names), 1 / len(names)), n)
    return names, idx, w.astype(float)


def _bygame(x, idx, g):
    return np.bincount(idx, weights=x, minlength=g)


def game_boot(values, games, n=10_000, seed=0) -> dict | None:
    if len(set(games)) < 2:
        return None
    x = np.asarray(values, float)
    names, idx, w = _draws(games, n, seed)
    s, c = _bygame(x, idx, len(names)), _bygame(np.ones(len(x)), idx, len(names))
    return {**_summ(x.mean(), (w @ s) / (w @ c)), "n": len(x), "games": len(names)}


def slope_boot(x, y, games, n=10_000, seed=0, intercept=True) -> dict | None:
    if len(set(games)) < 5:
        return None
    x, y = np.asarray(x, float), np.asarray(y, float)
    names, idx, w = _draws(games, n, seed)
    m = [_bygame(v, idx, len(names)) for v in (np.ones(len(x)), x, y, x * x, x * y)]

    def b(c, sx, sy, sxx, sxy):
        return (sxy - sx * sy / c) / (sxx - sx * sx / c) if intercept else sxy / sxx
    return {**_summ(b(*(v.sum() for v in m)), b(*(w @ v for v in m))), "n": len(x), "games": len(names)}


def weight_boot(fair, novig, y, games, n=10_000, seed=0) -> dict:
    """G2: the b in P(over) = expit(logit novig + b (logit fair - logit novig)), with games resampled."""
    base, x, y = logit(np.asarray(novig)), logit(np.asarray(fair)) - logit(np.asarray(novig)), np.asarray(y, float)
    names, idx, w = _draws(games, n, seed)

    def fit(wg):                                                 # wg: draws x games
        b = np.zeros(len(wg))
        rw = wg[:, idx]
        for _ in range(25):
            p = expit(base + b[:, None] * x)
            g, h = (rw * (y - p) * x).sum(1), (rw * p * (1 - p) * x * x).sum(1)
            step = np.clip(g / np.maximum(h, 1e-12), -5, 5)
            b += step
            if np.abs(step).max() < 1e-7:
                break
        return b
    draws = np.concatenate([fit(c) for c in np.array_split(w, max(1, n * len(x) // 4_000_000))])
    return {**_summ(fit(np.ones((1, len(names))))[0], draws), "n": len(x), "games": len(names)}


# ---------------------------------------------------------------- G1, G2, speed

def matched(store, recipe) -> dict:
    """(game, player, market) -> {line: [(time, fair P(over), Novig no-vig P(over))]} at every Novig book with a fair price."""
    out = defaultdict(dict)
    for (gid, nkey, market, line), books in store.novig.items():
        got = []
        for t, _, _, ao, au in sorted(books):
            g = F.fair(store, recipe, (gid, nkey, market), line, t)
            if g:
                got.append((t, g[0], ao / (ao + au)))
        if got:
            out[(gid, nkey, market)][line] = got
    return out


def g1_rows(store, m: dict) -> list[dict]:
    rows = []
    for key, lines in m.items():
        best = None
        for line, got in lines.items():
            t, f, nv = got[0]
            last = max(store.novig[(*key, line)])
            if (last[0] - t).total_seconds() < FIRST_LAST * 60:
                continue
            end = next((g for g in reversed(got) if g[0] == last[0]), None)
            cand = (t, abs(nv - .5), line, {"game_id": key[0], "week": store.week[key[0]], "market": key[2], "gap": f - nv,
                                            "novig_move": last[3] / (last[3] + last[4]) - nv, "fair_move": end[1] - f if end else None,
                                            "hours": (last[0] - t).total_seconds() / 3600})
            if best is None or cand[1:3] < best[1:3]:
                best = cand
        if best:
            rows.append(best[3])
    return rows


def g1_clean_rows(store, m: dict) -> list[dict]:
    """G1 without shared noise: the gap uses the first Novig book, the move starts at the next book (1+ minute later). A one-off
    odd price in the first book would otherwise enter the gap and the move together and look like Novig coming back."""
    rows = []
    for key, lines in m.items():
        best = None
        for line, got in lines.items():
            t, f, nv = got[0]
            later = [b for b in sorted(store.novig[(*key, line)]) if (b[0] - t).total_seconds() >= 60]
            if len(later) < 2:
                continue
            a, b = (x[3] / (x[3] + x[4]) for x in (later[0], later[-1]))
            cand = (abs(nv - .5), line, {"game_id": key[0], "gap": f - nv, "clean": b - a, "same": b - nv})
            if best is None or cand[:2] < best[:2]:
                best = cand
        if best:
            rows.append(best[2])
    return rows


def g2_rows(store, m: dict, y_of) -> list[dict]:
    rows = []
    for key, lines in m.items():
        last = {line: got[-1] for line, got in lines.items()}
        rd = rounds(x[0] for x in last.values())
        _, _, line, f, nv = min((-rd[t], abs(nv - .5), line, f, nv) for line, (t, f, nv) in last.items())
        y = y_of(*key)
        if y is not None and y != line:
            rows.append({"game_id": key[0], "week": store.week[key[0]], "market": key[2], "fair": f, "novig": nv, "y": int(y > line)})
    return rows


def speed_rows(m: dict) -> list[dict]:
    return [{"game_id": key[0], "h": (b[0] - a[0]).total_seconds() / 3600, "g0": a[1] - a[2], "g1": b[1] - b[2],
             "fair": b[1] - a[1], "novig": b[2] - a[2]}
            for key, lines in m.items() for got in lines.values() for i, a in enumerate(got) for b in got[i + 1:]]


def half_life(rows: list[dict]) -> tuple[float, float]:
    """(hours for half the gap to close, share left at time zero) from later gap = a x exp(-k h) x earlier gap, least squares."""
    h, x, y = (np.array([r[c] for r in rows]) for c in ("h", "g0", "g1"))
    best = None
    for k in np.concatenate([[0], np.geomspace(1e-4, 20, 600)]):
        z = np.exp(-k * h) * x
        a = (z @ y) / (z @ z)
        sse = ((y - a * z) ** 2).sum()
        if best is None or sse < best[0]:
            best = (sse, k, a)
    return (math.log(2) / best[1] if best[1] else math.inf), float(best[2])


# ---------------------------------------------------------------- maker Part B

def offers(store, recipe, books: list[dict], edge: float, ticks: list[float]) -> list[dict]:
    """One resting offer per player, market, side and game: the first Novig book where fair - edge is at least the best bid."""
    cand = defaultdict(list)
    for b in books:
        cand[b["key"]].append(b)
    out = []
    for key, bs in cand.items():
        done = set()
        near = {(b["line"], b["t"]): x for b in bs for x in store.novig.get((*key, b["line"]), []) if x[0] == b["t"]}
        rd = rounds(b["t"] for b in bs)

        def rank(b, near=near, rd=rd):
            q = near.get((b["line"], b["t"]))
            return rd[b["t"]], abs(q[3] / (q[3] + q[4]) - .5) if q else 1, b["line"]
        for b in sorted(bs, key=rank):
            if len(done) == 2 or (b["line"], b["t"]) not in near:
                continue
            g = F.fair(store, recipe, key, b["line"], b["t"])
            if g is None:
                continue
            for side in ("over", "under"):
                p = F.side_p(g[0], side)
                i = bisect.bisect_right(ticks, p - edge + 1e-9) - 1
                if side in done or i < 0 or (b[f"bid_{side}"] is not None and ticks[i] < b[f"bid_{side}"]):
                    continue
                done.add(side)
                out.append({"key": key, "game_id": key[0], "line": b["line"], "t": b["t"], "side": side, "price": ticks[i], "fair": p,
                            "marketId": b["marketId"], "outcomeId": b[f"{side}_id"]})
    return out


def fill(trades: list[tuple], price: float, start, end, need=10.0, at_price=False):
    """When `need` contracts have been bought by makers below `price` (at_price: or at it) after start, up to end; else None.
    trades: (time, price, contracts) of MAKER rows of the same outcome, in time order."""
    got = 0.0
    for t, p, q in trades:
        if start < t <= end and (p < price - 1e-9 or (at_price and p <= price + 1e-9)):
            got += q
            if got >= need - 1e-9:
                return t
    return None
