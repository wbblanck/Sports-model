"""How far apart are the ways to remove the house cut on the two-way prop prices we saved? Prices only, no results.

    python scripts/devig_compare.py
"""
import nflreadpy as nfl
import numpy as np
import polars as pl
from scipy.stats import norm

from nflbet import config
from nflbet.fairprice import core as F


def solve(f, lo, hi):
    """Root of a function that falls as its argument rises, elementwise."""
    for _ in range(80):
        mid = (lo + hi) / 2
        up = f(mid) > 0
        lo, hi = np.where(up, mid, lo), np.where(up, hi, mid)
    return (lo + hi) / 2


def methods(a, b):
    """a, b: implied chances of over and under (1 / decimal odds). Returns fair P(over) by method."""
    s, one = a + b, np.ones_like(a)
    shin_p = lambda z, q: (np.sqrt(z * z + 4 * (1 - z) * q * q / s) - z) / (2 * (1 - z))
    z = solve(lambda z: shin_p(z, a) + shin_p(z, b) - 1, 0 * one, 0.5 * one)
    k = solve(lambda k: a ** k + b ** k - 1, 0.01 * one, 100 * one)
    ratio = lambda c, q: q / (c + q - c * q)
    c = solve(lambda c: ratio(c, a) + ratio(c, b) - 1, 0.01 * one, 100 * one)
    return {"proportional": a / s, "additive": a - (s - 1) / 2, "Shin": shin_p(z, a), "power": a ** k, "odds ratio": ratio(c, a),
            "probit": norm.cdf((norm.ppf(a) - norm.ppf(b)) / 2)}


def main():
    sched = nfl.load_schedules([2026]).filter(pl.col("game_type") == "REG", pl.col("week").is_between(10, 15))
    sch = F.Schedule(sched, (10, 15))
    st = F.Store(kick=sch.kick, week=sch.week)
    F.load_books(st, sch, config.ROOT)
    q = {(v, 1 / o, 1 / u) for v in ("dk", "fd", "pinn") for k in st.reads.get(v, {})
         for lines in st.reads[v][k].values() for ps in lines.values() for o, u in ps}
    print("venues in store:", {v: len(x) for v, x in st.reads.items()}, "distinct quotes:", len(q))
    a, b = (np.array([x[i] for x in sorted(q)]) for i in (1, 2))
    keep = a + b > 1
    a, b = a[keep], b[keep]
    p = methods(a, b)
    base = p["proportional"]
    fav = np.maximum(base, 1 - base)
    print("quotes", len(a), "median house cut", round(100 * np.median(a + b - 1), 2))
    for n, x in p.items():
        d = 100 * np.abs(x - base)
        far = d[fav > 0.6]
        print(f"{n:13s} vs proportional: mean {d.mean():.3f} pts, 95th pct {np.percentile(d, 95):.3f}, max {d.max():.3f}; "
              f"favorites over 60% (n={len(far)}): mean {far.mean():.3f}")
    print("largest Shin - additive difference:", np.abs(p["Shin"] - p["additive"]).max())
    print("largest odds ratio - probit difference, pts:", round(100 * np.abs(p["odds ratio"] - p["probit"]).max(), 3))
    worst = np.min(np.vstack(list(p.values())), axis=0)
    print("worst case (lowest of the six for the over) vs proportional, mean pts:", round(100 * (base - worst).mean(), 3))


if __name__ == "__main__":
    main()
