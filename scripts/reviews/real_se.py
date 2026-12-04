"""Review check: game-level bootstrap standard errors of the real per-game measures used in the TD diagnosis (the pre-registration
used no standard error). Same filters as gamesim_td_diag.real_stats, computed per game, games resampled 4,000 times.
Usage: PYTHONPATH=src python scripts/reviews/real_se.py <cache dir>"""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config

d = sys.argv[1]
base = json.loads((config.ROOT / "data" / "backtests" / "gamesim_td_diag.json").read_text())
sim = base["sim"]
tdf = pl.col("touchdown").fill_null(0) == 1
BK = {"g13": (1, 3), "g46": (4, 6), "x2150": (21, 50), "x5199": (51, 99)}


def per_game(p):
    scr = p.filter(pl.col("down").is_not_null(), pl.col("yardline_100").is_not_null(), pl.col("play_type").is_in(["pass", "run", "no_play"]),
                   ~((pl.col("play_type") == "no_play") & (pl.col("penalty").fill_null(0) == 0)), pl.col("two_point_attempt").fill_null(0) == 0)
    snaps = scr.filter(pl.col("play_type") != "no_play")
    rp = p.filter(pl.col("play_type").is_in(["run", "pass"]))
    cols = {"td_all": p.filter(tdf).select("game_id", "play_id").unique().group_by("game_id").len().rename({"len": "td_all"}),
            "td_scr": rp.filter(tdf, pl.col("td_team") == pl.col("posteam")).group_by("game_id").len().rename({"len": "td_scr"})}
    for nm, (lo, hi) in BK.items():
        b = snaps.filter(pl.col("yardline_100") >= lo, pl.col("yardline_100") <= hi)
        cols[nm + "_n"] = b.group_by("game_id").len().rename({"len": nm + "_n"})
        cols[nm + "_td"] = b.filter(tdf, pl.col("td_team") == pl.col("posteam"), pl.col("play_type").is_in(["run", "pass"])).group_by("game_id").len().rename({"len": nm + "_td"})
    g = p.select("game_id").unique()
    for c in cols.values():
        g = g.join(c, on="game_id", how="left")
    return g.fill_null(0)


out = {}
for nm in ("2025", "2026wk1-12"):
    p = pl.read_parquet(f"{d}/pbp_{nm[:4]}.parquet").filter(pl.col("season_type") == "REG")
    if nm != "2025":
        p = p.filter(pl.col("week") <= 12)
    g = per_game(p)
    keys = [c for c in g.columns if c != "game_id"]
    A = g.select(keys).to_numpy().astype(float)
    rng = np.random.default_rng(1)
    idx = rng.integers(0, len(A), (4000, len(A)))
    bs = A[idx].mean(1)
    pt = A.mean(0)
    out[nm] = {}
    print(nm, len(A), "games; real point values must equal the repo's gamesim_td_diag.json")
    for j, k in enumerate(keys):
        se = float(bs[:, j].std())
        assert abs(pt[j] - base[nm][k]) < 1e-9, (k, pt[j], base[nm][k])
        out[nm][k] = {"real": float(pt[j]), "se": se, "sim": sim[k], "gap_in_se": float((pt[j] - sim[k]) / se)}
        print("  %-9s real %.3f se %.3f sim %.3f gap/se %+.1f" % (k, pt[j], se, sim[k], (pt[j] - sim[k]) / se))
json.dump(out, open(config.ROOT / "data" / "backtests" / "review_real_se.json", "w"), indent=1)
