"""Pre-game view of the B-1.2 and T-props-2 paper fills (docs/engine/paper_rules_b12_t2.md, amendment 2026-12-11 (2)). Paper only, provisional.

  python scripts/engine_preview_b12t2.py      the week of the next kickoff: each model's sides with a 0.03+ edge against the latest
                                              recorded Novig book of every game not yet started

Same machinery as scripts/engine_preview.py (latest book per contract, fresh nflverse inputs, injury snapshot at or before the book's
fetch time) and the same models and rules as scripts/engine_paper_b12t2.py. Rows of games that have started are kept as they stood at
their last pre-game run. The official fills are computed only by scripts/engine_paper_b12t2.py after the games.
Needs the T-props-2 setup (TabPFN weights), so it is run in a Claude session after each Novig recorder run, not on GitHub.
Writes data/live/engine_paper_b12t2/2026_wNN/preview.csv (current view), preview_log.csv and preview_run.json.
"""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow: B-1.2 (live default is B-1.1, model.py)
import collections
import datetime as dt
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import polars as pl

import engine_paper as EP
import engine_preview as EV
import engine_test_m as TM
from nflbet.config import ROOT
from nflbet.engine import forecast as FO, paper as PP
from nflbet.propsml import price as PR

OUT = ROOT / "data" / "live" / "engine_paper_b12t2"
MODELS = ("B12", "T2")


def forecasts(week: int, games: dict, books: pl.DataFrame, work: Path) -> dict:
    """(game_id, injury snapshot) -> run folder with forecasts.parquet (B-1.2) and forecasts_t2.parquet; fresh inputs under work/inputs."""
    names = sorted(p.name for p in EP.INJ.glob("*.json.gz"))
    need = collections.defaultdict(set)
    for g, t in books.select("game_id", "book_fetched_utc").unique().iter_rows():
        snap = FO.snapshot_at_or_before(names, games[g][1], dt.datetime.fromisoformat(t.replace("Z", "+00:00")))
        if snap is not None:
            need[g].add(snap)
    paths, r = {}, 0
    while any(need.values()):
        cut = {g: sorted(s)[0] for g, s in need.items() if s}
        run = work / f"run{r}"
        run.mkdir(parents=True, exist_ok=True)
        (run / "cutoffs.json").write_text(json.dumps({g: FO.stamp_utc(n).isoformat() for g, n in cut.items()}))
        env = {**os.environ, "PYTHONPATH": str(ROOT / "scripts")}
        rc = subprocess.run([sys.executable, str(ROOT / "scripts" / "engine_forecast.py"), str(TM.SEASON), str(week),
                             f"--book-cutoffs={run / 'cutoffs.json'}", f"--out={run}", f"--inputs={work / 'inputs'}", "--no-a", "--t2"],
                            env=env).returncode
        if rc != 0:
            raise SystemExit(f"forecaster refused for preview run {r}")
        for g, n in cut.items():
            paths[(g, n)] = run
            need[g].discard(n)
        r += 1
    return paths


def sides(week: int, games: dict, books: pl.DataFrame, paths: dict, run_utc: str) -> list[dict]:
    names = sorted(p.name for p in EP.INJ.glob("*.json.gz"))
    out, cache = [], {}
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
        h = fc.filter((pl.col("engine") == "B") & (pl.col("game_id") == gid) & (pl.col("player_id") == pid) & (pl.col("market") == market))
        t = f2.filter((pl.col("game_id") == gid) & (pl.col("player_id") == pid) & (pl.col("market") == market))
        probs = {"B12": FO.p_over(h, line) if h.height else None,
                 "T2": PR.p_over_cdf(np.array(t["cdf"][0]), line) if t.height else None}
        for e in MODELS:
            if probs[e] is None:
                continue
            f = PP.choose(side.get("Over"), side.get("Under"), probs[e])
            if f is None:
                continue
            out.append({"run_utc": run_utc, "engine": e, "week": week, "game_id": gid, "kickoff_et": games[gid][1],
                        "player_id": pid, "player": r0["player_name"], "market": market, "line": line, "side": f["side"],
                        "p": round(f["p"], 4), "all_in": round(f["all_in"], 4), "edge": round(f["edge"], 4), "cost": round(f["cost"], 4),
                        "market_id": mid, "book_stamp": r0["stamp"], "book_fetched_utc": r0["book_fetched_utc"],
                        "injury_snapshot": snap, "minutes_before_start": r0["minutes_before_start"]})
    return out


def main(now: dt.datetime | None = None) -> int:
    import nflreadpy as nr
    now = now or dt.datetime.now(dt.timezone.utc)
    week, games = EV.schedule_games(nr.load_schedules([TM.SEASON]), now)
    if week is None or week not in TM.WEEKS:
        print(f"no paper week ahead (next week {week})")
        return 0
    out = OUT / f"{TM.SEASON}_w{week:02d}"
    run_utc = now.isoformat(timespec="seconds")
    books = EV.latest_books(games, now)
    rows = []
    if books.height:
        with tempfile.TemporaryDirectory() as tmp:
            rows = sides(week, games, books, forecasts(week, games, books, Path(tmp)), run_utc)
    new = pl.DataFrame(rows, schema=EV.COLS)
    out.mkdir(parents=True, exist_ok=True)
    cur = out / "preview.csv"
    old = pl.read_csv(cur, schema=EV.COLS) if cur.exists() and cur.stat().st_size else pl.DataFrame(schema=EV.COLS)
    EV.merge(old, new, games, now).write_csv(cur)
    log = out / "preview_log.csv"
    prev = pl.read_csv(log, schema=EV.COLS) if log.exists() and log.stat().st_size else pl.DataFrame(schema=EV.COLS)
    pl.concat([prev, new], how="vertical").write_csv(log)
    (out / "preview_run.json").write_text(json.dumps({"run_utc": run_utc, "week": week, "rows": new.height,
                                                     "games_with_a_book": books["game_id"].n_unique() if books.height else 0}, indent=1) + "\n")
    print(f"week {week}: {new.height} provisional sides from {books['game_id'].n_unique() if books.height else 0} games with a book")
    return 0


if __name__ == "__main__":
    sys.exit(main())
