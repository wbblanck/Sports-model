"""The whole next version against the older simulator with the quarterback and injury layer, 2022-2025 (docs/gamesim_next_version.md).
Descriptive: these seasons had already been used. Each season's inputs take their league level from the season before.
Writes data/backtests/gamesim_next_vs_older.parquet and .json. The win-total file is never committed.
Usage: PYTHONPATH=src:scripts python scripts/gamesim_next_vs_older.py <cache dir> <dir with ftn_charting_2022..2025> <win_totals.csv>"""
import json
import sys

import numpy as np
import polars as pl

import gamesim_close_compare as C
from gamesim_package_run import z
from gamesim_stepc_qb import chance
from nflbet.gamesim import next_version as NV, package as PK

BT = C.BT
SIMS = C.SIMS


def main(cache, ftn_dir, csv):
    pbp = pl.concat([pl.read_parquet(f"{cache}/pbp_{s}.parquet") for s in range(2015, 2026)], how="diagonal_relaxed")
    ftn = pl.concat([pl.read_parquet(f"{ftn_dir}/ftn_charting_{s}.parquet") for s in C.SEASONS], how="diagonal_relaxed")
    zv = z(csv)
    games = C.games_frame(cache)
    qb = NV.qb_injury_shift(pbp, *(pl.read_parquet(f"{cache}/{n}.parquet") for n in ("schedules", "injuries", "snaps", "players")))
    pa = NV.play_action_shift(pbp.filter(pl.col("season") >= 2022), ftn)
    old, _ = NV.older_simulate(games, pbp, qb, sims=SIMS)
    x = games.join(old.select("game_id", "fair", "sim_total"), on="game_id")
    row3 = pl.read_parquet(BT / "gamesim_close_row3.parquet").select("game_id", "fair", "sim_total")
    j = x.join(row3, on="game_id", suffix="_row3")
    assert j.height == x.height and (j["fair"] - j["fair_row3"]).abs().max() == 0 and (j["sim_total"] - j["sim_total_row3"]).abs().max() == 0, \
        "older_simulate does not reproduce the committed run"
    new = []
    for s in C.SEASONS:
        inp = PK.build(pbp.filter(pl.col("season") <= s), s - 1, zv)
        out, _ = NV.simulate(games.filter(pl.col("season") == s), inp, pa, qb, sims=SIMS)
        new.append(out.select("game_id", "fair", "sim_total"))
        print(s, "done", flush=True)
    x = x.join(pl.concat(new), on="game_id", suffix="_new")
    assert x.height == games.height
    x.write_parquet(BT / "gamesim_next_vs_older.parquet")
    rep = report(x)
    (BT / "gamesim_next_vs_older.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


def report(x):
    """x: season, week, result, total, then fair and sim_total for the older arm and fair_new, sim_total_new for the next version."""
    res, tot, season = x["result"].to_numpy().astype(float), x["total"].to_numpy().astype(float), x["season"].to_numpy()
    err = {}
    for arm, fair, st in (("older", "fair", "sim_total"), ("next", "fair_new", "sim_total_new")):
        t = x[st].to_numpy() - tot
        level = np.array([np.median(t[season != s]) for s in season])          # the arm's usual miss in the other three seasons
        err[arm] = {"margin": np.abs(res - x[fair].to_numpy()), "total": np.abs(t), "total_level_removed": np.abs(t - level)}
    rep = {"games": x.height, "sims": SIMS, "mean_miss": {a: {k: float(v.mean()) for k, v in e.items()} for a, e in err.items()}, "next_minus_older": {}}
    for name, keys in (("margin", ("margin",)), ("total", ("total",)), ("total_level_removed", ("total_level_removed",)),
                       ("margin_plus_total_level_removed", ("margin", "total_level_removed"))):
        d = sum(err["next"][k] - err["older"][k] for k in keys)
        r = chance(d, x["season"], x["week"])
        rep["next_minus_older"][name] = r | {"per_game_sd": float(d.std(ddof=1))}
    return rep


if __name__ == "__main__":
    main(*sys.argv[1:4])
