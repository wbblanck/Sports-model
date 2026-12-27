"""Step C with the quarterback and injury layer against step C alone, 2022-2025 (docs/gamesim_next_version.md).
Descriptive: these seasons had already been used. Settings as gamesim_close_compare.py row 5 (the committed step C run), plus
the layer; writes data/backtests/gamesim_stepc_qb.parquet and .json.
Usage: PYTHONPATH=src:scripts python scripts/gamesim_stepc_qb.py <cache dir with pbp_2015..2025, schedules, injuries, snaps, players>"""
import json
import sys

import numpy as np
import polars as pl

import gamesim_close_compare as C
from nflbet.gamesim import engine as E, fix as FX, next_version as NV, rules as RU, run as R, teams as TM

BT = C.BT


def chance(d, season, week):
    """Season-week cluster bootstrap of a paired error difference (10,000 draws, seed 7); chance = share below zero."""
    cl, inv = np.unique(np.asarray(season) * 100 + np.asarray(week), return_inverse=True)
    s, n = np.bincount(inv, weights=d), np.bincount(inv)
    idx = np.random.default_rng(7).integers(0, len(cl), (10000, len(cl)))
    b = s[idx].sum(1) / n[idx].sum(1)
    return {"diff": float(d.mean()), "lo95": float(np.quantile(b, .025)), "hi95": float(np.quantile(b, .975)), "chance_helps": float((b < 0).mean())}


def main(d):
    kk = json.loads((BT / "gamesim_constants.json").read_text())
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, 2026)], how="diagonal_relaxed")
    kicks, xps = R.kick_pools(pbp)
    games = C.games_frame(d)
    gs = TM.game_stats(pbp, json.loads((BT / "gamesim_league.json").read_text()))
    fac = TM.factors(gs, kk["league"], kk["h"], kk["k"], kk["r"])
    shift = NV.qb_injury_shift(pbp, *(pl.read_parquet(f"{d}/{n}.parquet") for n in ("schedules", "injuries", "snaps", "players")))
    ext = RU.Ext(json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text()),
                 fix=FX.Fix(json.loads((BT / "gamesim_fix_2025_26.json").read_text()), far=True, pshift=False, fumble=False))
    out, _ = R.simulate_games(games, fac, E.Tables(json.loads((BT / "gamesim_league_2025_26_full.json").read_text())), kicks, xps, kk["hfa"],
                              sims=C.SIMS, seed=101, shift=shift, ext=ext)
    x = games.join(out.select("game_id", "fair", "sim_total"), on="game_id")
    x.write_parquet(BT / "gamesim_stepc_qb.parquet")
    j = pl.read_parquet(BT / "gamesim_close_row5.parquet").join(x.select("game_id", "fair", "sim_total"), on="game_id", suffix="_qb")
    assert j.height == x.height
    res, tot = j["result"].to_numpy().astype(float), j["total"].to_numpy().astype(float)
    m = np.abs(res - j["fair_qb"].to_numpy()) - np.abs(res - j["fair"].to_numpy())
    t = np.abs(tot - j["sim_total_qb"].to_numpy()) - np.abs(tot - j["sim_total"].to_numpy())
    rep = {"games": j.height, "margin": chance(m, j["season"], j["week"]), "total": chance(t, j["season"], j["week"]),
           "by_season": {s: {"margin": float(m[j["season"].to_numpy() == s].mean()), "total": float(t[j["season"].to_numpy() == s].mean())} for s in C.SEASONS}}
    (BT / "gamesim_stepc_qb.json").write_text(json.dumps(rep, indent=1))
    print(json.dumps(rep, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
