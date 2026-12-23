"""Paper fills at Novig for Engine B-1.2 ("B12") and T-props-2 ("T2") for one 2026 week (docs/engine/paper_rules_b12_t2.md).
Paper only, labeled unvalidated. Same book choice, injury-snapshot rule, size, fee, edge bar and grading as
docs/engine/paper_rules.md (scripts/engine_paper.py); only the forecasts differ.

  python scripts/engine_paper_b12t2.py 14     fills and grades week 14 -> data/live/engine_paper_b12t2/2026_w14/fills.csv,
                                              then data/live/engine_paper_b12t2/summary.json

The week's nflverse inputs (cut to games before the week) are saved once under 2026_wNN/inputs and reused. Forecasts come from
scripts/engine_forecast.py --book-cutoffs --no-a --t2, one run per set of injury snapshots the books need.
"""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
import collections
import datetime as dt
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import polars as pl

import engine_forecast as FE
import engine_novig_quotes as NQ
import engine_paper as EP
import engine_test_m as TM
from nflbet.config import ROOT
from nflbet.engine import forecast as FO, paper as PP
from nflbet.engine.data import nflverse as N, player_week as PW
from nflbet.engine.features import facts as F
from nflbet.propsml import price as PR
from nflbet.sources import ids

OUT = ROOT / "data" / "live" / "engine_paper_b12t2"
PORTFOLIOS = ("B12", "T2")
SEASON = 2026


def games_of(week: int, inputs: Path) -> dict:
    """game_id -> (game key 'BUF|NYJ', kickoff ET) from the saved schedule, as engine_paper.game_ids does from a manifest."""
    cur = FE.fetch_current(SEASON, week, inputs)
    targets = FO.target_games(F.games(cur["sched"]), SEASON, week)
    out = {}
    for gid, ko in targets.select("game_id", "kickoff").unique(maintain_order=True).iter_rows():
        _, _, away, home = gid.split("_")
        out[gid] = (ids.game_key(NQ.fix(away), NQ.fix(home)), ko)
    return out


def forecasts_for(games: dict, books: pl.DataFrame, run_dir: Path, inputs: Path, week: int) -> dict:
    """(game_id, injury snapshot) -> run folder holding forecasts.parquet (B-1.2) and forecasts_t2.parquet."""
    names = sorted(p.name for p in EP.INJ.glob("*.json.gz"))
    need = collections.defaultdict(set)
    for g, t in books.select("game_id", "book_fetched_utc").unique().iter_rows():
        snap = FO.snapshot_at_or_before(names, games[g][1], dt.datetime.fromisoformat(t.replace("Z", "+00:00")))
        if snap is not None:
            need[g].add(snap)
    paths, r = {}, 0
    while any(need.values()):
        cut = {g: sorted(s)[0] for g, s in need.items() if s}
        run = run_dir / f"run{r}"
        run.mkdir(parents=True, exist_ok=True)
        (run / "cutoffs.json").write_text(json.dumps({g: FO.stamp_utc(n).isoformat() for g, n in cut.items()}, indent=1))
        env = {**os.environ, "PYTHONPATH": str(ROOT / "scripts")}
        rc = subprocess.run([sys.executable, str(ROOT / "scripts" / "engine_forecast.py"), str(SEASON), str(week),
                             f"--book-cutoffs={run / 'cutoffs.json'}", f"--out={run}", f"--inputs={inputs}", "--no-a", "--t2"],
                            env=env).returncode
        if rc != 0:
            raise SystemExit(f"forecaster refused for paper run {r}")
        for g, n in cut.items():
            paths[(g, n)] = run
            need[g].discard(n)
        r += 1
    return paths


def p_over_t2(f2: pl.DataFrame, gid: str, pid: str, market: str, line: float):
    h = f2.filter((pl.col("game_id") == gid) & (pl.col("player_id") == pid) & (pl.col("market") == market))
    return PR.p_over_cdf(np.array(h["cdf"][0]), line) if h.height else None


def six_markets(books: pl.DataFrame) -> pl.DataFrame:
    """The books also hold the event and combined markets of the tenth exception (week 15 on). This record covers the six only."""
    return books.filter(pl.col("market").is_in(list(FO.MARKETS))) if books.height else books


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    week = int(sys.argv[1])
    out = OUT / f"{SEASON}_w{week:02d}"
    inputs = out / "inputs"
    games = games_of(week, inputs)
    EP.game_ids = lambda w: games                       # books are matched to this week's games, with no Test M manifest
    books = EP.last_books(week)
    books = six_markets(books)
    now = dt.datetime.now(dt.timezone.utc)                  # a game that has not kicked off has no final book and no result: leave it out
    played = [g for g, (_, ko) in games.items() if FO.kickoff_utc(ko) <= now]
    books = books.filter(pl.col("game_id").is_in(played)) if books.height else books
    fills = []
    if books.height:
        paths = forecasts_for(games, books, out / "forecasts", inputs, week)
        names = sorted(p.name for p in EP.INJ.glob("*.json.gz"))
        import nflreadpy as nr
        pw, _ = PW.graded(nr.load_player_stats([SEASON]), nr.load_snap_counts([SEASON]), N.read("players"))
        pw = pw.filter(pl.col("week") == week)
        cache = {}
        for (mid,), c in books.group_by(["market_id"], maintain_order=True):
            r0 = c.row(0, named=True)
            gid, pid, market = r0["game_id"], r0["player_id"], r0["market"]
            snap = FO.snapshot_at_or_before(names, games[gid][1], dt.datetime.fromisoformat(r0["book_fetched_utc"].replace("Z", "+00:00")))
            run = paths.get((gid, snap))
            if run is None:
                continue
            if run not in cache:
                cache[run] = (pl.read_parquet(run / "forecasts.parquet"), pl.read_parquet(run / "forecasts_t2.parquet"))
            fc, f2 = cache[run]
            side = {r["side"]: r for r in c.iter_rows(named=True)}
            line = float(r0["line"])
            y_row = pw.filter((pl.col("player_id") == pid) & (pl.col("game_id") == gid))
            y = int(y_row[FO.MARKETS[market]][0]) if y_row.height else None
            h = fc.filter((pl.col("engine") == "B") & (pl.col("game_id") == gid) & (pl.col("player_id") == pid) & (pl.col("market") == market))
            probs = {"B12": FO.p_over(h, line) if h.height else None, "T2": p_over_t2(f2, gid, pid, market, line)}
            for e in PORTFOLIOS:
                if probs[e] is None:
                    continue
                f = PP.choose(side.get("Over"), side.get("Under"), probs[e])
                if f is None:
                    continue
                res, profit = PP.settle(f["side"], line, y, f["cost"])
                fills.append({"engine": e, "week": week, "game_id": gid, "player_id": pid, "player": r0["player_name"],
                              "market": market, "line": line, "side": f["side"], "p": round(f["p"], 4),
                              "all_in": round(f["all_in"], 4), "edge": round(f["edge"], 4), "cost": round(f["cost"], 4),
                              "market_id": mid, "book_stamp": r0["stamp"], "book_fetched_utc": r0["book_fetched_utc"],
                              "injury_snapshot": snap, "minutes_before_start": r0["minutes_before_start"],
                              "result": res, "profit": round(profit, 4)})
    out.mkdir(parents=True, exist_ok=True)
    schema = {"engine": pl.Utf8, "week": pl.Int64, "game_id": pl.Utf8, "player_id": pl.Utf8, "player": pl.Utf8,
              "market": pl.Utf8, "line": pl.Float64, "side": pl.Utf8, "p": pl.Float64, "all_in": pl.Float64,
              "edge": pl.Float64, "cost": pl.Float64, "market_id": pl.Utf8, "book_stamp": pl.Utf8, "book_fetched_utc": pl.Utf8,
              "injury_snapshot": pl.Utf8, "minutes_before_start": pl.Float64, "result": pl.Utf8, "profit": pl.Float64}
    pl.DataFrame(fills, schema=schema).write_csv(out / "fills.csv")
    (out / "books.json").write_text(json.dumps({"contracts_with_a_book": books["market_id"].n_unique() if books.height else 0,
                                                "games_with_a_book": books["game_id"].n_unique() if books.height else 0}, indent=1) + "\n")
    EP.OUT, TM.ENGINES = OUT, PORTFOLIOS                 # the same summary as the existing portfolios, written beside these fills
    print(EP.summary(interval_from=0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
