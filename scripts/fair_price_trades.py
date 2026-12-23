"""Fair-price test with Novig's price taken from its public trades (Amendment 2 of docs/fair_price_preregistration.md).
2026 weeks 10-15; needs scripts/maker_fetch.py first. Exploratory: nothing here is a result.

  python scripts/fair_price_trades.py        # writes docs/fair_price_trades_tables.md
"""
from __future__ import annotations

import datetime as dt
import glob
import math
import multiprocessing as mp
from collections import Counter

import fair_price_rerun as X
import maker_explore as E
import nflreadpy as nfl
import numpy as np
import polars as pl
from fair_price_explore import Outcomes, table
from fair_price_rerun import pc

from nflbet.fairprice import amend1 as A
from nflbet.fairprice import core as F
from nflbet.fairprice import trades as T

OUT = X.ROOT / "docs/fair_price_trades_tables.md"
R1 = F.RECIPES[0]


def store_of(min_stake=0.0) -> F.Store:
    st = F.Store(kick=BASE.kick, week=BASE.week, reads=BASE.reads)
    T.fill_store(st, CAT, BETS, min_stake)
    return st


def flags_for(arg: dict):
    kw = dict(arg)
    recipe, stake = kw.pop("recipe", R1), kw.pop("stake", 0.0)
    rows, aside, others = X.run_flags(store_of(stake) if stake else ST, OC, recipe, **kw)
    for r in rows:
        ok = r["novig_close_p"] is not None and r["novig_gap_s"] >= T.APART
        r["clv_novig"] = r["novig_close_p"] / r["cost"] - 1 if ok else None
    return rows, aside, others


def job(name):
    kind, arg = JOBS[name]
    if kind == "flags":
        return flags_for(arg)
    m = T.matched(ST, arg)
    return T.g1_rows(ST, m), A.g2_rows(ST, m, OC.y), {k: {ln: T.thin(v) for ln, v in x.items()} for k, x in m.items()} if arg is R1 else None


# slowest first, so the four workers finish together
JOBS = {**{("g", r.name): ("g", r) for r in F.RECIPES_A1 if r.method != "worst"},
        **{("flags", r.name): ("flags", {"recipe": r}) for r in reversed(F.RECIPES_A1)},
        **{("variant", n): ("flags", kw) for n, kw in {
            "Only bets of $5 or more": {"stake": 5.0}, "Closing window 60 min": {"close_window": 60}, "Threshold 2%": {"threshold": .02},
            "Threshold 5%": {"threshold": .05}, "Freshness 5 min": {"window": 300}, "Freshness 30 min": {"window": 1800}}.items()}}

HEAD = [*X.HEAD, "CLV against Novig's own later close, % [95%]"]


def row(name, rows, aside, others):
    c = [r for r in rows if r["clv_novig"] is not None]
    return [*X.flag_row(name, rows, aside, others), f"{len(c)}: " + pc(A.game_boot([r["clv_novig"] for r in c], [r["game_id"] for r in c]) if c else None)]


def main() -> None:
    global BASE, CAT, BETS, ST, OC
    sched = nfl.load_schedules([2026]).filter(pl.col("game_type") == "REG", pl.col("week").is_between(*X.WEEKS))
    sch = F.Schedule(sched, X.WEEKS)
    BASE = F.Store(kick=sch.kick, week=sch.week)
    F.load_books(BASE, sch, X.ROOT, real_times=True, close_file=False)
    F.load_open_markets(BASE, sch, X.ROOT)
    OC, CAT = Outcomes(sched), E.catalog(sch)
    tr = pl.concat([pl.read_parquet(p) for p in sorted(glob.glob(str(X.ROOT / "data/cache/novig_trades/*.parquet")))]).filter(
        pl.col("marketId").is_in(list(CAT)), pl.col("qty") > 0).with_columns(ts=pl.col("timestamp").str.to_datetime(time_zone="UTC")).sort("ts")
    held = {**{c[4]: "Over" for c in CAT.values()}, **{c[5]: "Under" for c in CAT.values()}}
    kick = {m: BASE.kick[c[0]] for m, c in CAT.items()}
    BETS = {}
    for mid, oid, t, cost, qty in tr.filter(pl.col("side") == "TAKER").select("marketId", "outcomeId", "ts", "cost", "qty").iter_rows():
        if t < kick[mid] and oid in held:
            BETS.setdefault(mid, []).append((t, held[oid], cost / qty, cost))
    ST = store_of()
    with mp.get_context("fork").Pool(4) as pool:                 # workers use no polars, which can hang after a fork
        done = dict(zip(JOBS, pool.map(job, list(JOBS), chunksize=1), strict=True))

    n_bets, n_px = sum(map(len, BETS.values())), sum(map(len, ST.novig.values()))
    text = [f"# Fair-price test with Novig's public trades, 2026 weeks {X.WEEKS[0]}-{X.WEEKS[1]}",
            ("Written by `scripts/fair_price_trades.py`. Rules: Amendment 2 in [fair_price_preregistration.md](fair_price_preregistration.md). **Exploratory, a second look at used weeks: "
             "nothing here is a result.** Ranges are 95%, resampling games."),
            f"Pregame bets matched to a prop: {n_bets:,}. Moments with a Novig price (both sides bet within 15 minutes, screen passed): {n_px:,}."]
    rows = []
    for r in F.RECIPES_A1:
        if r.method == "worst":
            continue
        g1, g2, m = done[("g", r.name)]
        gm = [x["game_id"] for x in g1]
        s = [A.slope_boot([x["gap"] for x in g1], [x[k] for x in g1], gm) for k in ("clean", "same")]
        w = A.weight_boot(*([x[k] for x in g2] for k in ("fair", "novig", "y", "game_id")))
        d = A.game_boot([F.log_loss(x["fair"], x["y"]) - F.log_loss(x["novig"], x["y"]) for x in g2], [x["game_id"] for x in g2])
        rows.append([r.name, r.method, "+".join(r.venues), len(g1), len(set(gm)), pc(s[0], 1), pc(s[1], 1), w["n"], w["games"], pc(w, 1), pc(d, 1, 5)])
        if r is R1:
            keep = g1, g2, m, s[0], w
    text += ["## G1 and G2, every recipe", ("G1: Novig's move per 1 point of gap; above zero = Novig moves toward the sportsbooks. The last G1 column counts Novig's first price twice and is shown only "
             "to size that flaw. G2: weight on the fair price; 0 = Novig's price is enough, 1 = the fair price is enough. Log loss: below zero = the fair price predicts better."),
             table(["Recipe", "House cut", "Venues", "G1 props", "Games", "G1 slope [95%]", "Flawed G1 [95%]", "G2 props", "Games", "G2 weight [95%]", "Log loss, fair minus Novig [95%]"], rows)]
    g1, g2, m, a1, w1 = keep
    split = []
    for key in ("week", "market"):
        for v in sorted({x[key] for x in g2}):
            x, z = [q for q in g1 if q[key] == v], [q for q in g2 if q[key] == v]
            b = A.slope_boot(*([q[k] for q in x] for k in ("gap", "clean", "game_id")))
            w = A.weight_boot(*([q[k] for q in z] for k in ("fair", "novig", "y", "game_id")), n=4000) if len({q["game_id"] for q in z}) >= 5 else None
            split.append([f"{key} {v}", len(x), pc(b, 1), len(z), pc(w, 1)])
    sp = A.speed_rows(m)
    text += [f"Gap on G1 props: standard deviation {100 * np.std([x['gap'] for x in g1]):.2f} points, mean {100 * np.mean([x['gap'] for x in g1]):+.2f} (over). Median time from the gap to the last price: "
             f"{np.median([x['hours'] for x in g1]):.1f} hours.", table(["R1 split", "G1 props", "G1 slope [95%]", "G2 props", "G2 weight [95%]"], split),
             "## How fast a gap closes (R1)", "The first price's noise enters every line here, so part of the closing is only noise fading.", X.speed_table(sp)]

    rows = [row(f"{r.name} ({r.method})", *done[("flags", r.name)]) for r in F.RECIPES_A1]
    text += ["## Flags by recipe", table(HEAD, rows)]
    main_rows, _, others = done[("flags", "R1")]
    rows = [row(n, *done[(k, n)]) for k, n in JOBS if k == "variant"]
    for cap in (1, 3, 5):
        n, kept = Counter(), []
        for r in sorted(main_rows, key=lambda r: r["flag_utc"]):
            n[r["game_id"]] += 1
            if n[r["game_id"]] <= cap:
                kept.append(r)
        rows.append(row(f"At most {cap} flag{'s' if cap > 1 else ''} a game", kept, [], others))
    text += ["## Variants of R1", table(HEAD, rows)]
    rows = []
    for label, key in (("week", lambda r: r["week"]), ("market", lambda r: r["market"]), ("side", lambda r: r["side"]),
                       ("time", lambda r: "3+ hours before" if r["minutes_before"] >= 180 else "under 3 hours")):
        rows += [row(f"{label}: {v}", [r for r in main_rows if key(r) == v], [], [r for r in others if label == "time" or key(r) == v]) for v in sorted({key(r) for r in main_rows}, key=str)]
    text += ["## R1 split", table(HEAD, rows)]

    ticks = sorted({float(y["price"]) for s in F.novig_snapshots(X.ROOT) for b in s["books"].values() for o in b["orders"].values() for y in o})
    ids = [{"key": c[:3], "line": c[3], "marketId": k, "over_id": c[4], "under_id": c[5]} for k, c in CAT.items()]
    text += ["## Our own maker offers on the larger set (R1 fair price)", ("One 10-contract offer ($10 of payout) per player, market, side and game, placed at the first sportsbook read with a fair price. "
             "A fill needs 10 contracts traded strictly below our price."), X.maker_b(BASE, OC, ids, tr, lambda e, _: T.offers(BASE, R1, CAT, BETS, e, ticks))[0]]

    t1, t2r = A.matched_diff(main_rows, others), [r for r in main_rows if r["t2"] is not None]
    t2 = A.game_boot([r["t2"] for r in t2r], [r["game_id"] for r in t2r]) if t2r else None
    pw = []
    for n, b, sc in (("G1 slope", a1, 1), ("G2 weight", w1, 1), ("T1, %", t1, 100), ("T2, points", t2, 100)):
        if b and b["games"] >= X.FEW:
            se = b["se"] * math.sqrt(b["games"] / 272)
            pw.append([n, b["games"], f"{sc * b['se']:.3f}", f"{sc * se:.3f}", f"{sc * (2.241 + .842) * se:.2f}"])
        else:
            pw.append([n, b["games"] if b else 0, "too few games to say", "", ""])
    text += ["## What a full 2027 season could detect", "Assumes each of 272 games gives as many props as a game did here. 80% power, one-sided 0.05/4.",
             table(["Test", "Games here", "Standard error here", "With 272 games", "Smallest effect found 80% of the time"], pw)]
    OUT.write_text("\n\n".join(text) + "\n")
    print(OUT.read_text())


if __name__ == "__main__":
    main()
