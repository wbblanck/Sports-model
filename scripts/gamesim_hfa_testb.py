"""Test B of docs/gamesim_hfa_refit_preregistration.md: simulator fair margin with the home-field constant fitted on the
five seasons before each scored season (2022-2025) against the committed 2016-2020 constant, same seed, configuration
G3 as in scripts/gamesim_confirm.py, weeks 2-18, snapshot data only. Constants frozen in
data/backtests/gamesim_hfa_recent.json before this runs. Writes docs/gamesim_hfa_refit_results.md and
data/backtests/gamesim_hfa_testb.json. Run once.

Usage: python scripts/gamesim_hfa_testb.py <cache dir>"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
import gamesim_hfa_refit as H  # noqa: E402

from nflbet import config  # noqa: E402
from nflbet.gamesim import engine as E, personnel as P, run as R, teams as TM  # noqa: E402

SCORED = [2022, 2023, 2024, 2025]
BOOT = 10_000
SEED = 20261217
SIMS = 1000


def boot_ci(x: np.ndarray, cl: np.ndarray, level=0.95, seed=SEED, b=BOOT):
    """Percentile bootstrap of the mean, resampling whole clusters (season x week)."""
    ids = np.unique(cl)
    grp = [np.where(cl == c)[0] for c in ids]
    rng = np.random.default_rng(seed)
    bs = np.empty(b)
    for i in range(b):
        ix = np.concatenate([grp[j] for j in rng.integers(0, len(ids), len(ids))])
        bs[i] = x[ix].mean()
    a = (1 - level) / 2
    boot_ci.last = bs
    return float(np.quantile(bs, a)), float(np.quantile(bs, 1 - a))


def boot_p(bs: np.ndarray) -> float:
    """Two-sided percentile-bootstrap p-value for a mean difference of 0 (added after the first run, same resamples)."""
    return float(min(1.0, 2 * min((bs <= 0).mean(), (bs >= 0).mean())))


def main(d: str):
    rec = json.loads((config.ROOT / "data" / "backtests" / "gamesim_hfa_recent.json").read_text())
    k = json.loads((config.ROOT / "data" / "backtests" / "gamesim_constants.json").read_text())
    h_old = k["hfa"]
    T = json.loads((config.ROOT / "data" / "backtests" / "gamesim_league.json").read_text())
    tb = E.Tables(T)
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, 2026)], how="diagonal_relaxed")
    kicks, xps = R.kick_pools(pbp)
    gs = TM.game_stats(pbp, T)
    fac = TM.factors(gs, k["league"], k["h"], k["k"], k["r"])
    sched = pl.read_parquet(f"{d}/schedules.parquet").filter(pl.col("season") <= 2025)
    qg = P.qb_games(pbp)
    pk = k["personnel"]
    rater = P.QBRater(qg, pk["replacement"])
    qbd = P.qb_delta(sched, qg, rater)
    inj = P.injury_loss(pl.read_parquet(f"{d}/injuries.parquet"), pl.read_parquet(f"{d}/snaps.parquet"),
                        pl.read_parquet(f"{d}/players.parquet"), sched)
    rows = []
    for s in SCORED:
        games = H.games(d, s, s).filter(pl.col("week") >= 2)
        inp = P.inputs(qbd, inj, sched).filter(pl.col("game_id").is_in(games["game_id"].implode()))
        shift = P.shifts(inp, pk["coefs"])
        h_s = rec["windows"][f"S{s}"]["hfa"]
        fo, _ = R.simulate_games(games, fac, tb, kicks, xps, h_old, sims=SIMS, seed=101, shift=shift)
        fn, _ = R.simulate_games(games, fac, tb, kicks, xps, h_s, sims=SIMS, seed=101, shift=shift)
        x = games.join(fo.select("game_id", pl.col("fair").alias("f_old")), on="game_id") \
            .join(fn.select("game_id", pl.col("fair").alias("f_new")), on="game_id")
        x = x.with_columns(pl.lit(h_s).alias("h_new"))
        rows.append(x)
        print(s, "h_old", round(h_old, 4), "h_new", round(h_s, 4), "games", x.height, flush=True)
    x = pl.concat(rows).filter(~pl.col("neutral"))
    r = x["result"].to_numpy().astype(float)
    fo_, fn_ = x["f_old"].to_numpy().astype(float), x["f_new"].to_numpy().astype(float)
    cl = (x["season"] * 100 + x["week"]).to_numpy()
    diff = (r - fn_) ** 2 - (r - fo_) ** 2
    lo, hi = boot_ci(diff, cl)
    pval = boot_p(boot_ci.last)
    res = {"n": int(len(r)), "p_two_sided": pval, "mean_loss_diff_new_minus_old": float(diff.mean()), "ci95": [lo, hi],
           "verdict": "new better" if hi < 0 else ("new worse" if lo > 0 else "indistinguishable"),
           "mean_error_old": float((r - fo_).mean()), "mean_error_new": float((r - fn_).mean()),
           "mean_shift_new_minus_old": float((fn_ - fo_).mean()), "h_old": h_old,
           "h_by_season": {str(s): rec["windows"][f"S{s}"]["hfa"] for s in SCORED}, "by_season": {}}
    for s in SCORED:
        m = (x["season"] == s).to_numpy()
        res["by_season"][str(s)] = {"n": int(m.sum()), "mean_loss_diff": float(diff[m].mean()),
                                    "mean_error_old": float((r - fo_)[m].mean()), "mean_error_new": float((r - fn_)[m].mean())}
    (config.ROOT / "data" / "backtests" / "gamesim_hfa_testb.json").write_text(json.dumps(res, indent=1))
    L = ["# Home-field constant refit: Test B result (run once)", "",
         "Pre-registration: docs/gamesim_hfa_refit_preregistration.md (with Amendment 1). Constants: data/backtests/gamesim_hfa_recent.json, frozen before this run.", "",
         f"Non-neutral games, 2022-2025 weeks 2-18, n = {res['n']}. Loss = squared error of the fair margin against the result; difference = h_new minus h_old (negative = refit better).", "",
         f"- Mean loss difference **{res['mean_loss_diff_new_minus_old']:+.3f}**, 95% interval {lo:+.3f} to {hi:+.3f} (10,000 week-cluster resamples). Two-sided bootstrap p = {pval:.3f}. Reading: **{res['verdict']}**.",
         f"- Mean error (result minus fair margin): h_old {res['mean_error_old']:+.3f}, h_new {res['mean_error_new']:+.3f}; mean shift in fair margin (new minus old) {res['mean_shift_new_minus_old']:+.3f} points.",
         f"- h_old {h_old:.4f}; h by season: " + ", ".join(f"{s} {v:.4f}" for s, v in res["h_by_season"].items()), "",
         "| Season | Games | Mean loss diff | Mean error old | Mean error new |", "|---|---|---|---|---|"]
    L += [f"| {s} | {v['n']} | {v['mean_loss_diff']:+.3f} | {v['mean_error_old']:+.3f} | {v['mean_error_new']:+.3f} |" for s, v in res["by_season"].items()]
    (config.ROOT / "docs" / "gamesim_hfa_refit_results.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main(sys.argv[1])
