"""Explore step of docs/gamesim_wintotal_prior_preregistration.md: seasons 2017-2021 only (2015-2016 history). Fits arms A, B, B0 coefficients,
chooses the win-total variant by leave-one-season-out, reports in-sample explore diagnostics and the power inputs. Writes data/backtests/wintotal_explore.json
(the frozen coefficients for the confirm). Refuses to overwrite an existing output.
Win-total rows after 2021 are dropped before any computation.
Usage: PYTHONPATH=src python scripts/wintotal_explore.py <cache dir> <win_totals.csv> <upstream commit sha>"""
import json
import sys
from statistics import NormalDist

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, inputs_test as IT, run as R, teams as TM, wintotal as WT

BT = config.ROOT / "data" / "backtests"
EXPLORE = [2017, 2018, 2019, 2020, 2021]
HOLM_TAIL = 0.05 / 4 / 2          # first Holm step in the family of 4 primary tests, two-sided
MARGIN_WEEKS = (1, 6)


def pct(new, base):
    return float(np.mean(list(IT.pct_change(new, base).values())))


def main(d, csv, sha):
    out_f = BT / "wintotal_explore.json"
    if out_f.exists():
        sys.exit("explore output exists")
    k = json.loads((BT / "gamesim_constants.json").read_text())
    T = json.loads((BT / "gamesim_league.json").read_text())
    lg = k["league"]
    wt = WT.load_win_totals(csv).filter(pl.col("season") <= 2021)
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, 2022)], how="diagonal_relaxed")
    gs = TM.game_stats(pbp, T)
    teams = sorted(gs["team"].unique().to_list())
    base_fac, raw = WT.factors_with_prior(gs, lg, 8.0, 8.0, 0.7)
    base_L = IT.losses(gs, base_fac, lg)
    fs = WT.season_factors(gs, lg)
    zvs = {v: WT.z_values(wt, v) for v in ("z", "zp")}

    # variant choice: leave one explore season out, arm A
    loso = {}
    for v, zv in zvs.items():
        res = []
        for s in EXPLORE:
            c = WT.fit(WT.build_rows(fs, raw, zv, set(EXPLORE) - {s}), "A")
            fac, _ = WT.factors_with_prior(gs, lg, 8.0, 8.0, 0.7, {s: WT.prior_from_fit(c, "A", zv, raw, s, teams)})
            res.append(pct(IT.total_loss(IT.losses(gs, fac, lg), [s]), IT.total_loss(base_L, [s])))
            print("loso", v, s, round(res[-1], 3), flush=True)
        loso[v] = {"per_season": res, "mean": float(np.mean(res))}
    chosen = "z" if loso["z"]["mean"] <= loso["zp"]["mean"] else "zp"          # a tie goes to z
    zv = zvs[chosen]

    arms, facs, coefs = {}, {"baseline": base_fac}, {}
    for arm in ("A", "B", "B0"):
        c = WT.fit(WT.build_rows(fs, raw, zv, set(EXPLORE)), arm)
        coefs[arm] = c
        fac, _ = WT.factors_with_prior(gs, lg, 8.0, 8.0, 0.7, {s: WT.prior_from_fit(c, arm, zv, raw, s, teams) for s in range(2017, 2022)})
        facs[arm] = fac
        L = IT.losses(gs, fac, lg)
        arms[arm] = {"explore_in_sample": IT.cluster_pct_interval(L, base_L, EXPLORE, HOLM_TAIL),
                     "weeks_1": IT.cluster_pct_interval(L, base_L, EXPLORE, HOLM_TAIL, weeks=(1, 1)),
                     "weeks_2_6": IT.cluster_pct_interval(L, base_L, EXPLORE, HOLM_TAIL, weeks=(2, 6))}
        print("arm", arm, arms[arm]["explore_in_sample"]["mean"], arms[arm]["explore_in_sample"]["interval"], flush=True)
    z_ = NormalDist().inv_cdf(1 - HOLM_TAIL)
    mde_f = z_ + NormalDist().inv_cdf(0.8)
    power = {"holm_tail": HOLM_TAIL}
    for arm in ("A", "B"):
        lo, hi = arms[arm]["explore_in_sample"]["interval"]
        se_ex = (hi - lo) / (2 * z_)
        se_cf = se_ex * (len(EXPLORE) / 4) ** 0.5            # same weeks per season, 4 confirm seasons
        power["partA_" + arm] = {"se_explore": se_ex, "se_confirm_est": se_cf, "min_detectable_pct_change_80pct": mde_f * se_cf}

    # early-season fair margin (G2 configuration, 1,000 simulations, seed 101), explore seasons, in-sample
    sched = pl.read_parquet(f"{d}/schedules.parquet").filter(pl.col("game_type") == "REG", pl.col("season").is_in(EXPLORE),
                                                           pl.col("week") >= MARGIN_WEEKS[0], pl.col("week") <= MARGIN_WEEKS[1], pl.col("result").is_not_null())
    games = sched.select("season", "week", "game_id", "home_team", "away_team", "result", (pl.col("location") == "Neutral").alias("neutral"))
    tb = E.Tables(T)
    kicks, xps = R.kick_pools(pbp)
    fair = {}
    for name, fac in facs.items():
        if name == "B0":
            continue
        o, _m = R.simulate_games(games, fac, tb, kicks, xps, k["hfa"], sims=1000, seed=101)
        fair[name] = o.select("game_id", pl.col("fair").alias(name))
        print("fair", name, flush=True)
    fx = games.join(fair["baseline"], on="game_id")
    for name in ("A", "B"):
        fx = fx.join(fair[name], on="game_id")
    res = fx["result"].to_numpy()
    cl = fx["season"].to_numpy() * 100 + fx["week"].to_numpy()
    margin = {}
    for name in ("A", "B"):
        diff = np.abs(res - fx["baseline"].to_numpy()) - np.abs(res - fx[name].to_numpy())        # positive = arm closer to the result
        m, lo, hi = cluster_interval(diff, cl, HOLM_TAIL)
        sd = float(diff.std(ddof=1))
        margin[name] = {"mean_improvement": m, "interval": [lo, hi], "sd_per_game": sd, "n_games": int(len(diff)),
                        "mae_baseline": float(np.abs(res - fx["baseline"].to_numpy()).mean()), "mae_arm": float(np.abs(res - fx[name].to_numpy()).mean())}
        se_cf = sd / np.sqrt(372)                             # confirm: 372 games in weeks 1-6 of 2022-2025 (schedule snapshot)
        power["margin_" + name] = {"sd_per_game": sd, "se_confirm_est": float(se_cf), "min_detectable_points_80pct": float(mde_f * se_cf)}
    out = {"upstream_commit": sha, "variant_choice": {"loso": loso, "chosen": chosen}, "coefficients": coefs, "partA_explore": arms,
           "margin_explore_weeks_1_6": margin, "power": power,
           "note": "explore diagnostics are in-sample (coefficients fitted on the same seasons); frozen coefficients are for the confirm"}
    out_f.write_text(json.dumps(out, indent=1))
    print("chosen variant", chosen, "loso", {v: round(x["mean"], 3) for v, x in loso.items()})
    print("margin explore", {a: (round(v["mean_improvement"], 3), [round(x, 3) for x in v["interval"]]) for a, v in margin.items()})
    print("power", json.dumps(power, indent=1))


def cluster_interval(score, clusters, tail, reps=4000, seed=7):
    """Mean of score with a cluster bootstrap interval (two-sided, `tail` per end); same formula as ftn_test.cluster_interval (x3edr9 branch)."""
    cl, inv = np.unique(clusters, return_inverse=True)
    cs, cw = np.bincount(inv, weights=score), np.bincount(inv)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(cl), (reps, len(cl)))
    est = cs[idx].sum(1) / cw[idx].sum(1)
    return float(cs.sum() / cw.sum()), float(np.quantile(est, tail)), float(np.quantile(est, 1 - tail))


if __name__ == "__main__":
    main(*sys.argv[1:])
