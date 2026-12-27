"""The audit's spreads and totals without Novig prices saved more than 6 hours before kickoff (docs/edge_audit/amendments.md, 2026-12-24).

The audit compared Novig's last saved look, sometimes days old, with the last price ESPN shows for DraftKings, which knows later news. Same rules, chances and results
otherwise; changes no locked file and gives no new verdict.

    python scripts/edge_games_fresh.py    -> data/backtests/edge_audit/games_fresh_prices.csv.gz, every strategy and model, good price and model"""
from __future__ import annotations

import gzip
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

os.environ.setdefault("POLARS_MAX_THREADS", "1")
import polars as pl  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
import edge_games as EG  # noqa: E402
from nflbet.audit import core as C  # noqa: E402
from nflbet.config import ROOT  # noqa: E402

SCHED, HOURS = Path("/tmp/gm/schedules.parquet"), 6
OUT = ROOT / "data/backtests/edge_audit/games_fresh_prices.csv.gz"
PERIODS = {"2014-2024": pl.col("season") <= 2024, "2022-2026": pl.col("season") >= 2022, "2014-2026": pl.lit(True), "2026": pl.col("season") == 2026}
SHOW = ("bets", "wins", "losses", "pushes", "units", "roi", "lo", "hi", "p", "weeks")


def fresh(q: pl.DataFrame, sched: pl.DataFrame, hours: float | None = HOURS) -> pl.DataFrame:
    """Drops exchange quotes older than `hours` at kickoff; sportsbook quotes carry no time and stay. Then the audit's screen on the house cut and the chance."""
    ko = pl.concat_str("gameday", pl.lit(" "), "gametime").str.to_datetime("%Y-%m-%d %H:%M", strict=False).dt.replace_time_zone("America/New_York").dt.convert_time_zone("UTC")
    if hours is not None:
        q = q.join(sched.select("game_id", ko.alias("ko")), on="game_id", how="left").filter((pl.col("src") != "novig") | ((pl.col("ko") - pl.col("t")).dt.total_seconds() <= hours * 3600)).drop("ko")
    a, b = 1 / pl.col("over"), 1 / pl.col("under")
    return q.filter((a + b - 1).is_between(-0.02, 0.10, closed="left"), (a / (a + b)).is_between(0.35, 0.65))


def offers(hours: float | None) -> pl.DataFrame:
    sched = pl.read_parquet(SCHED)
    o = C.offers(fresh(pl.read_parquet(EG.CACHE / "game_quotes.parquet").with_columns(pl.col("line").cast(pl.Float64)), sched, hours))
    return EG.facts(o, sched).filter(~pl.col("venue").is_in(EG.NOT_BETTABLE), pl.col("n_ind") >= 1)


def part(names: list[str]) -> list[dict]:
    y, rows, sets = EG.results(pl.read_parquet(SCHED)), [], {"as audited": offers(None), "fresh": offers(HOURS)}
    c = pl.concat([pl.scan_parquet(EG.CACHE / f"chances_games{x}.parquet").filter(pl.col("model").is_in(names)).collect() for x in ("", "_part2")], how="diagonal")
    for m in names:
        for v, o in sets.items():
            d = EG.with_model(o, c.filter(pl.col("model") == m)).filter(pl.col("p").is_not_null())
            for s, rule in EG.STRATEGIES.items():
                b = C.settle(C.pick(d.filter(rule), "BOTH"), y).filter(pl.col("result") != "void")
                for k, e in PERIODS.items():
                    r = C.summary(b.filter(e), boot=False)
                    rows.append({"strategy": s, "model": m, "prices": v, "seasons": k, **{x: r.get(x) for x in SHOW}, "label": C.label(b.filter(e))})
    return rows


def main() -> int:
    names = sorted({m for x in ("", "_part2") for m in pl.scan_parquet(EG.CACHE / f"chances_games{x}.parquet").select(pl.col("model").unique()).collect()["model"]})
    with ProcessPoolExecutor(4, mp_context=get_context("spawn")) as ex:                 # polars hangs in a forked process
        rows = [r for p in ex.map(part, [names[i::4] for i in range(4)]) for r in p]
    d = pl.DataFrame(rows, infer_schema_length=None).sort("strategy", "model", "prices", "seasons").with_columns(pl.col("units", "roi", "lo", "hi", "p").round(6))
    old = pl.concat([pl.read_csv(ROOT / f"data/backtests/edge_audit/{v}_games_results.csv", infer_schema_length=None).filter(pl.col("group") == "BOTH").select("strategy", "model", "all_bets", "all_roi") for v in ("v3", "v3bp2")]).unique(["strategy", "model"], keep="first")
    j = d.filter(pl.col("prices") == "as audited", pl.col("seasons") == "2014-2026").join(old, on=["strategy", "model"])
    bad = j.filter((pl.col("bets") != pl.col("all_bets")) | ((pl.col("roi") - pl.col("all_roi")).abs() > 1e-5)).height
    assert j.height == len(names) * len(EG.STRATEGIES) and not bad, f"{bad} rows do not repeat the audit"
    OUT.write_bytes(gzip.compress(d.write_csv().encode(), mtime=0))
    print(d.height, "rows; the audit's own", j.height, "rows repeated exactly")
    return 0


if __name__ == "__main__":
    sys.exit(main())
