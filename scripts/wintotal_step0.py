"""Step 0 of docs/gamesim_wintotal_prior_preregistration.md: structure and counts only. Prints no line value except per-season sums and the .5 share.
Usage: python scripts/wintotal_step0.py <win_totals.csv> <upstream commit sha> <schedules.parquet> <out.json>
The upstream file is never committed (no licence file upstream); only this summary and the file's SHA-256 are."""
import hashlib
import json
import sys

import polars as pl

FRANCHISE = {"STL": "LA", "LAR": "LA", "SD": "LAC", "OAK": "LV", "JAC": "JAX", "WSH": "WAS"}


def main(csv, sha, sched, out):
    raw = open(csv, "rb").read()
    wt = pl.read_csv(csv)
    wt = wt.select([c for c in wt.columns if c in ("season", "team", "line", "over_odds", "under_odds", "source", "source_date")])
    wt = wt.with_columns(pl.col("team").replace(FRANCHISE))
    sc = pl.read_parquet(sched).filter(pl.col("game_type") == "REG")
    res = {"upstream_commit": sha, "sha256": hashlib.sha256(raw).hexdigest(), "rows": wt.height, "columns": wt.columns,
           "nulls": {c: int(wt[c].null_count()) for c in wt.columns}, "duplicates": int(wt.height - wt.select("season", "team").unique().height), "seasons": {}}
    sched_teams = {s: set(sc.filter(pl.col("season") == s)["home_team"].unique().to_list()) | set(sc.filter(pl.col("season") == s)["away_team"].unique().to_list()) for s in sc["season"].unique().to_list()}
    sched_teams = {s: {FRANCHISE.get(t, t) for t in v} for s, v in sched_teams.items()}
    for s in sorted(wt["season"].unique().to_list()):
        w = wt.filter(pl.col("season") == s)
        d = {"teams": w["team"].n_unique(), "sum_line": float(w["line"].sum()), "share_half": float((w["line"] * 2 % 2 == 1).mean()),
             "sources": sorted(w["source"].unique().to_list()), "source_dates": sorted(w["source_date"].unique().to_list())}
        if s in sched_teams:
            d["teams_equal_schedule"] = set(w["team"].to_list()) == sched_teams[s]
            d["games_per_team"] = 16 if s <= 2020 else 17  # rule: the 2022 file has 271 games (cancelled game)
            d["first_kickoff_gameday"] = str(sc.filter(pl.col("season") == s)["gameday"].min())
        res["seasons"][int(s)] = d
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps({k: v for k, v in res.items() if k != "seasons"}, indent=1))
    for s, d in res["seasons"].items():
        print(s, d["teams"], d.get("teams_equal_schedule"), d.get("games_per_team"), d["sum_line"], round(d["share_half"], 2), d["sources"], d["source_dates"][:2], d.get("first_kickoff_gameday"))


if __name__ == "__main__":
    main(*sys.argv[1:])
