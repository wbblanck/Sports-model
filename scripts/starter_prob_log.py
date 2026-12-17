"""Prospective log of the starter probability (docs/starter_probability_preregistration.md, "Prospective log").

  python scripts/starter_prob_log.py <season> <week> [--out DIR]

Run by hand before kickoffs (no schedule). Saves, for every game of the week that has not kicked off at snapshot time,
each candidate quarterback's probability from the frozen constants (data/backtests/starter_prob_constants.json), the
features and the ESPN status behind it, with the snapshot time. Record only: no margin forecast, no pick, no outcome.
Inputs read: the season's play-by-play of earlier games (dropback shares), the schedule, the ESPN injuries endpoint.
"""
from __future__ import annotations

import csv
import datetime as dt
import json
import sys
from pathlib import Path

import nflreadpy as nfl
import numpy as np
import polars as pl

from nflbet import config
from nflbet.ats import elo as E
from nflbet.gamesim import personnel as P, starter_prob as S
from nflbet.sources import injuries as I

C = json.loads((config.ROOT / "data" / "backtests" / "starter_prob_constants.json").read_text())


def espn_flags(season: int, week: int) -> tuple[dict, list]:
    """{(season, week, team, gsis): (out, quest)} for quarterbacks, from the live ESPN endpoint, plus the raw rows."""
    inj = I.parse(I.fetch()).filter(pl.col("espn_pos") == "QB")
    pl_ = nfl.load_players().select(pl.col("espn_id").cast(pl.Utf8), pl.col("gsis_id"), pl.col("latest_team")) \
        .filter(pl.col("espn_id").is_not_null(), pl.col("gsis_id").is_not_null()).unique("espn_id")
    j = inj.join(pl_, on="espn_id", how="left")
    flags, raw = {}, []
    for r in j.iter_rows(named=True):
        raw.append(r)
        if r["gsis_id"] and r["latest_team"]:
            team = E.FRANCHISE.get(r["latest_team"], r["latest_team"])
            flags[(season, week, team, r["gsis_id"])] = (r["status"] in S.OUT_STATUS, r["status"] in S.QUEST_STATUS)
    return flags, raw


def main(season: int, week: int, out_dir: Path):
    now = dt.datetime.now(dt.timezone.utc)
    sched = nfl.load_schedules([season]).filter(pl.col("game_type") == "REG", pl.col("week") == week)
    pbp = nfl.load_pbp([season])
    qg = P.qb_games(pbp)
    cands = S.Cands(qg, P.QBRater(qg, 0.0))
    flags, raw = espn_flags(season, week)
    w, b = np.array(C["w"]), C["b_other"]
    rows, skipped = [], []
    for g in sched.iter_rows(named=True):
        ko = S.kickoff_utc(g["gameday"], g["gametime"])
        if ko <= now:
            skipped.append(g["game_id"])
            continue
        day = P._day(g["gameday"])
        for side in ("home", "away"):
            team = E.FRANCHISE.get(g[f"{side}_team"], g[f"{side}_team"])
            ids, X = cands.candidates(team, season, day, week, flags)
            p = S.softmax_p(X, w, b)
            for q, x, pj in zip(ids + ["OTHER"], X, p):
                rows.append({"snapshot_utc": now.isoformat(timespec="seconds"), "season": season, "week": week, "game_id": g["game_id"],
                             "kickoff_utc": ko.isoformat(timespec="minutes"), "team": team, "side": side, "candidate": q,
                             "p": round(float(pj), 6), **dict(zip(S.FEATS, [float(v) for v in x]))})
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    out_dir.mkdir(parents=True, exist_ok=True)
    f = out_dir / f"{season}_wk{week:02d}_{stamp}.csv"
    if rows:
        with open(f, "w", newline="") as fh:
            wr = csv.DictWriter(fh, fieldnames=list(rows[0]))
            wr.writeheader()
            wr.writerows(rows)
    (out_dir / f"{season}_wk{week:02d}_{stamp}_espn_qb.json").write_text(json.dumps(raw, indent=1, default=str))
    print(f"{len(rows)} candidate rows for {len({r['game_id'] for r in rows})} games; skipped (kicked off): {skipped}; ESPN QB rows {len(raw)}")


if __name__ == "__main__":
    out = Path(sys.argv[sys.argv.index("--out") + 1]) if "--out" in sys.argv else config.ROOT / "data" / "starter_prob"
    main(int(sys.argv[1]), int(sys.argv[2]), out)
