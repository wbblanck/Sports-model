"""Part A of docs/maker_preregistration.md: what makers earned on Novig NFL props, 2026 weeks 10-15 (exploration).
Needs scripts/maker_fetch.py first. Writes docs/maker_explore_tables.md.

    python scripts/maker_explore.py
"""
import datetime as dt
import glob
import gzip
import json
import sys
from pathlib import Path

import nflreadpy as nfl
import polars as pl

from nflbet import config
from nflbet.engine import contracts as K
from nflbet.engine import registry
from nflbet.fairprice import core as F
from nflbet.fairprice import maker as M

sys.path.insert(0, str(Path(__file__).parent))
from fair_price_explore import Outcomes

WEEKS = (10, 15)
FEE_FROM = dt.datetime(2026, 12, 1, 5, tzinfo=dt.UTC)      # midnight ET, Dec 1


def catalog(sch: F.Schedule) -> dict:
    """marketId -> (game_id, player key, market, line, over id, under id), from every saved Novig catalog."""
    by_type, out = registry.by_novig_type(), {}
    for d in sorted(glob.glob(str(config.ROOT / "data/live/novig_books/*"))):
        try:
            ev = {e["eventId"]: e for e in json.loads(gzip.decompress(Path(d, "events.json.gz").read_bytes()))}
            mk = json.loads(gzip.decompress(Path(d, "markets.json.gz").read_bytes()))
        except FileNotFoundError:
            continue
        for m in mk:
            if m.get("marketId") in out or m.get("marketType") not in by_type:
                continue
            c, _ = K.match_novig(m, ev.get(m.get("eventId")), by_type)
            if c is None or c.market not in F.SIX or not c.starts_ms:
                continue
            gid = sch.game_id(c.game, dt.datetime.fromtimestamp(c.starts_ms / 1000, F.UTC))
            if gid:
                out[m["marketId"]] = (gid, c.player_key, c.market, float(c.line), c.over_id, c.under_id)
    return out


def load(sch, sched) -> tuple[pl.DataFrame, list[str]]:
    cat, oc = catalog(sch), Outcomes(sched)
    rows, void = [], 0
    for mid, (gid, nkey, market, line, oid, uid) in cat.items():
        y = oc.y(gid, nkey, market)
        void += y is None
        rows += [{"marketId": mid, "outcomeId": i, "held": h, "game_id": gid, "week": sch.week[gid], "market": market,
                  "kick": sch.kick[gid], "over": None if y is None else int(y > line)} for i, h in ((oid, "Over"), (uid, "Under"))]
    key = pl.DataFrame(rows, infer_schema_length=None)
    tr = pl.concat([pl.read_parquet(p) for p in sorted(glob.glob(str(config.ROOT / "data/cache/novig_trades/*.parquet")))])
    tr = tr.with_columns(ts=pl.col("timestamp").str.to_datetime(time_zone="UTC"))
    lo, hi = min(sch.kick.values()) - dt.timedelta(days=3), max(sch.kick.values())
    inside = tr.filter(pl.col("ts").is_between(lo, hi), pl.col("side") == "MAKER")
    j = tr.join(key, on=["marketId", "outcomeId"], how="inner").with_columns(
        mins=(pl.col("kick") - pl.col("ts")).dt.total_seconds() / 60)
    pre = j.filter(pl.col("mins") > 0, pl.col("side") == "MAKER")
    hit = inside.filter(pl.col("marketId").is_in(list(cat)))
    notes = [f"Catalog props matched: {len(cat):,} ({void:,} void or not gradeable).",
             (f"Maker rows in the six markets, any time: {inside.height:,}; in a matched market: {hit.height:,}; "
              f"before kickoff: {pre.height:,} ({pre['qty'].sum():,.0f} contracts).")]
    return j, notes


def cell(s, k):
    if s is None:
        return "-"
    ci = s.get(k + "_ci")
    return f"{s[k]:+.2f}" + (f" [{ci[0]:+.2f}, {ci[1]:+.2f}]" if ci else "")


def table(m: pl.DataFrame, title: str, col: str) -> list[str]:
    head = ("| Group | Maker rows | Props | Games | Contracts | Profit, c per contract (all) | Profit, c (10 max) | "
            "Profit per $100 staked (10 max) | Move to close, c (all) | Move to close, c (10 max) |")
    out = [f"\n## {title}\n", head, "|" + "---|" * 10]
    for g in sorted(m[col].unique().to_list(), key=str):
        d = m.filter(pl.col(col) == g)
        a, b = M.summary(d, "profit", "w_all"), M.summary(d, "profit", "w_small")
        c, e = M.summary(d, "move", "w_all"), M.summary(d, "move", "w_small")
        n = (f"{a['rows']:,} | {a['props']:,} | {a['games']} | {a['contracts']:,.0f}" if a else "0 | 0 | 0 | 0")
        out.append(f"| {g} | {n} | {cell(a, 'cents')} | {cell(b, 'cents')} | {cell(b, 'per100')} | {cell(c, 'cents')} | {cell(e, 'cents')} |")
    return out


def main():
    sched = nfl.load_schedules([2026]).filter(pl.col("game_type") == "REG", pl.col("week").is_between(*WEEKS))
    sch = F.Schedule(sched, WEEKS)
    j, notes = load(sch, sched)
    m = M.prepare(j).with_columns(
        everything=pl.lit("All"),
        fee=pl.when(pl.col("ts") >= FEE_FROM).then(pl.lit("from Dec 1")).otherwise(pl.lit("before Dec 1")),
        band=pl.col("price").cut([.2, .4, .6, .8], labels=["1: under 20c", "2: 20-40c", "3: 40-60c", "4: 60-80c", "5: 80c+"]).cast(pl.String),
        when=pl.col("mins").cut([60, 360, 1440], labels=["1: under 1 h", "2: 1-6 h", "3: 6-24 h", "4: over 24 h"]).cast(pl.String),
        size=pl.col("qty").cut([10, 100], labels=["1: up to 10", "2: 10-100", "3: over 100"]).cast(pl.String))
    out = ["# Makers on Novig NFL props: explore tables", "", ("Exploration on 2026 weeks 10-15 (docs/maker_preregistration.md, "
           "Part A). Nothing here is a pass or a fail. Ranges are 95%, resampling games. A contract pays $1."), "",
           "- Before any fee, takers earned the exact opposite of makers. Week 12 covers 6 of 16 games (gap in our saved Novig catalogs)."] + [f"- {n}" for n in notes]
    for title, col in (("All makers", "everything"), ("By week", "week"), ("Before and after the pregame taker fee", "fee"), ("By market", "market"),
                       ("By side the maker held", "held"), ("By maker's price", "band"), ("By time to kickoff", "when"),
                       ("By trade size (contracts)", "size")):
        out += table(m, title, col)
    b = m.with_columns(move=pl.when(pl.col("move").is_not_null()).then(pl.col("move_mid")))
    c, e = M.summary(b, "move", "w_all"), M.summary(b, "move", "w_small")
    out += ["\n## Added after seeing the tables: a close that balances both directions\n",
            ("The registered close averages every late trade, so it leans toward whichever side takers were buying. This version averages "
             "late Over buys and late Under buys separately, then takes the midpoint. It needs both, so fewer props qualify.\n"),
            f"All makers: {cell(c, 'cents')} c weighted by contracts, {cell(e, 'cents')} c with the 10-contract cap ({c['props']:,} props)."]
    (config.ROOT / "docs/maker_explore_tables.md").write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
