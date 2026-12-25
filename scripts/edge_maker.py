"""The edge audit on our own maker offers at Novig (strategy S47), 2026 weeks 10-15: docs/edge_audit/methodology_v1.md.

    python scripts/edge_maker.py count | run v1

The offers and the fills are those of scripts/fair_price_trades.py (Amendment 2 of docs/fair_price_preregistration.md): one 10-contract offer per player, stat,
side and game, 2, 3 or 5 cents better than the average fair price of two or more sportsbooks, open until 10 minutes before kickoff, filled only by trades
strictly below our price. So every fill already has a price edge when it was placed: all fills are the PRICE ONLY group, and the fills whose model chance is
above the price paid are the BOTH group. Known only after a fill, so a fill is not a bet we could have chosen: offers the model dislikes would simply not be
placed. One fill per player, stat and game (the first)."""
from __future__ import annotations

import glob
import sys

import nflreadpy as nfl
import numpy as np
import polars as pl

import edge_run as ER
import fair_price_rerun as X
import fair_price_trades as FT
import maker_explore as E
from fair_price_explore import Outcomes
from nflbet.audit import core as C
from nflbet.fairprice import core as F, trades as T


def fills() -> pl.DataFrame:
    sched = nfl.load_schedules([2026]).filter(pl.col("game_type") == "REG", pl.col("week").is_between(*X.WEEKS))
    sch = F.Schedule(sched, X.WEEKS)
    base = F.Store(kick=sch.kick, week=sch.week)
    F.load_books(base, sch, X.ROOT, real_times=True, close_file=False)
    F.load_open_markets(base, sch, X.ROOT)
    oc, cat = Outcomes(sched), E.catalog(sch)
    tr = pl.concat([pl.read_parquet(p) for p in sorted(glob.glob(str(X.ROOT / "data/cache/novig_trades/*.parquet")))]).filter(
        pl.col("marketId").is_in(list(cat)), pl.col("qty") > 0).with_columns(ts=pl.col("timestamp").str.to_datetime(time_zone="UTC")).sort("ts")
    held = {**{c[4]: "Over" for c in cat.values()}, **{c[5]: "Under" for c in cat.values()}}
    kick, taken = {m: base.kick[c[0]] for m, c in cat.items()}, {}
    for mid, oid, t, cost, qty in tr.filter(pl.col("side") == "TAKER").select("marketId", "outcomeId", "ts", "cost", "qty").iter_rows():
        if t < kick[mid] and oid in held:
            taken.setdefault(mid, []).append((t, held[oid], cost / qty, cost))
    ticks = sorted({float(y["price"]) for s in F.novig_snapshots(X.ROOT) for b in s["books"].values() for o in b["orders"].values() for y in o})
    ids = [{"key": c[:3], "line": c[3], "marketId": k, "over_id": c[4], "under_id": c[5]} for k, c in cat.items()]
    _, log = X.maker_b(base, oc, ids, tr, lambda e, _: T.offers(base, FT.R1, cat, taken, e, ticks))
    rows = []
    for edge, life, f in log:
        if life != "to 10 min before":
            continue
        for r in f:
            who = oc.player(r["key"][0], r["key"][1])
            rows.append({"cents": round(100 * edge), "season": 2026, "week": base.week[r["key"][0]], "game_id": r["key"][0], "player_id": who[0] if who else None, "market": r["key"][2], "line": float(r["line"]),
                         "side": r["side"], "be": float(r["price"]), "hit": r["hit"], "result": "void" if r["profit"] is None else "win" if r["profit"] > 0 else "loss",
                         "profit": 0.0 if r["profit"] is None else r["profit"] / r["price"]})
    d = pl.DataFrame(rows).drop_nulls("player_id")
    return d.sort("cents", "hit").unique(["cents", *C.PROP], keep="first", maintain_order=True)


def main() -> None:
    lock = ER.check(sys.argv[2]) if sys.argv[1] == "run" else None
    d = fills()
    ch = pl.read_parquet(ER.CACHE / "chances_2026.parquet")
    rows = []
    for (cents,), x in d.group_by(["cents"], maintain_order=True):
        for n in ["-", *sorted(ch["model"].unique())]:
            b = x.join(ch.filter(pl.col("model") == n).select("market", "game_id", "player_id", "line", "p"), on=["market", "game_id", "player_id", "line"], how="left")
            b = b.with_columns(pl.when(pl.col("side") == "under").then(1 - pl.col("p")).otherwise(pl.col("p")).alias("p"))
            for g, y in (("PRICE ONLY", b),) if n == "-" else (("BOTH", b.filter(pl.col("p") > pl.col("be"))), ("model does not like it", b.filter(pl.col("p") <= pl.col("be")))):
                r = {"offer": f"{cents} cents better than fair", "model": n, "group": g, "fills": y.height}
                if lock:
                    v = y.filter(pl.col("result") != "void")
                    r.update({"bets": v.height, "wins": int((v["result"] == "win").sum()), "break_even": v["be"].mean(), "units": v["profit"].sum(), "net_usd": 5 * (v["profit"].sum() or 0.0)})
                    if v.height:
                        r.update({k: q for k, q in C.cluster_t(v["profit"].to_numpy(), np.array(v["game_id"].to_list())).items() if k != "weeks"}, games=v["game_id"].n_unique(), label=C.label(v))
                rows.append(r)
    out = pl.DataFrame(rows, infer_schema_length=None)
    out.write_csv(ER.OUT / (f"{sys.argv[2]}_maker_results.csv" if lock else "counts_maker.csv"), float_precision=6)
    print(out.filter(pl.col("model").is_in(["-", "average of every model", "A-1.0"])).select("offer", "model", "group", "fills") if not lock else out.height)


if __name__ == "__main__":
    main()
