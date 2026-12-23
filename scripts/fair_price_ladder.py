"""Fair-price plan: what the prediction-market guide adds (2026-12-22). Prices and formulas only, no outcomes scored.

1. How many strikes Novig prices on both sides per prop, and how often two strikes lock in a profit.
2. Shin's house-cut method beside the two the recipes use (on a two-way price it equals subtracting the cut evenly).

    python scripts/fair_price_ladder.py
"""

import collections
import math

import nflreadpy as nfl
import numpy as np
import polars as pl

from nflbet import config
from nflbet.fairprice import core as F

sched = nfl.load_schedules([2026]).filter(pl.col("game_type") == "REG", pl.col("week").is_between(10, 15))
sch = F.Schedule(sched, (10, 15))
st = F.Store(kick=sch.kick, week=sch.week)
strikes = []
arb = []
arb_nofee = 0
pairs = 0
props = set()
arbprops = set()
wk = collections.Counter()
for s in F.novig_snapshots(config.ROOT):
    one = F.Store(kick=sch.kick, week=sch.week)
    F.load_novig(one, sch, s)
    by = collections.defaultdict(list)
    for (g, n, m, l), v in one.novig.items():
        by[(g, n, m)].append((l,) + v[-1])
    for k, v in by.items():
        v.sort()
        strikes.append(len(v))
        props.add(k)
        for i, a in enumerate(v):
            for b in v[i + 1 :]:
                pairs += 1
                if a[4] + b[5] < 1:
                    arb_nofee += 1
                c = a[2] + b[3]  # over the low line + under the high line: pays at least $1
                if c < 1:
                    arb.append(1 - c)
                    arbprops.add(k)
                    wk[sch.week[k[0]]] += 1
x = np.array(strikes)
print(
    "prop-snapshots",
    len(x),
    "props",
    len(props),
    "median strikes",
    np.median(x),
    "3+",
    (x >= 3).mean().round(3),
    "2+",
    (x >= 2).mean().round(3),
)
print(
    "pairs",
    pairs,
    "locked before fee",
    arb_nofee,
    "after fee",
    len(arb),
    "props",
    len(arbprops),
    dict(wk),
    "median gain",
    np.median(arb) if arb else None,
    "max",
    max(arb) if arb else None,
)


def shin(a, b):
    B = a + b
    lo, hi = 0, 0.5
    f = lambda z, q: (math.sqrt(z * z + 4 * (1 - z) * q * q / B) - z) / (2 * (1 - z))
    for _ in range(80):
        z = (lo + hi) / 2
        lo, hi = (z, hi) if f(z, a) + f(z, b) > 1 else (lo, z)
    return f(z, a)


for a, b in ((0.55, 0.51), (0.65, 0.41), (0.40, 0.66)):
    print(
        "q",
        a,
        b,
        "prop",
        round(a / (a + b), 4),
        "power",
        round(F.devig(1 / a, 1 / b, "power"), 4),
        "shin",
        round(shin(a, b), 4),
        "additive",
        round(a - (a + b - 1) / 2, 4),
    )
