"""Unused play-by-play columns vs player-prop projections (docs/pbp_columns_preregistration.md).

    python scripts/pbp_columns_eval.py --power   # step 1: power analysis on 2018 only (burn-in season)
    python scripts/pbp_columns_eval.py           # step 2: train 2019-2021, confirm 2022-2023, run once

Writes data/backtests/pbp_columns_power.json or data/backtests/pbp_columns.json and docs/pbp_columns_report.md."""
from __future__ import annotations

import json
import sys
from statistics import NormalDist

import numpy as np
import polars as pl

from nflbet import config
from nflbet.props import pbp_columns as B
from nflbet.props import player_proj as M
from nflbet.props import pressure as P
from nflbet.props.core import STAT

BURN, TRAIN, CONFIRM = 2018, [2019, 2020, 2021], [2022, 2023]
HIST_FROM = 2016                                   # schedules for head-coach tenure
MARKETS = ["pass_yds", "rush_yds", "rec_yds"]
STAT_X = {m: STAT[m] for m in MARKETS}
ALPHA = 0.05
PBP_COLS = ["season", "week", "season_type", "posteam", "defteam", "play_type", "down", "qtr", "score_differential", "no_huddle",
            "pass_length", "run_location", "qb_scramble"]


def load_factors(seasons: list[int]) -> tuple[list[pl.DataFrame], dict]:
    import nflreadpy as nfl

    pbp = nfl.load_pbp(seasons=seasons).select(PBP_COLS)
    sched = nfl.load_schedules(seasons=list(range(HIST_FROM, max(seasons) + 1)))
    tabs = [B.rate_factors(B.tempo_tg(pbp), "tempo"), B.rate_factors(B.deep_tg(pbp), "deep"), B.rate_factors(B.outside_tg(pbp), "outside")]
    tu, nc = B.turf(sched), B.new_coach(sched)
    s = tu.filter(pl.col("season").is_in(seasons))
    meta = {"turf_team_games": s.height, "turf_missing_surface": int(s["missing"].sum()), "turf_share": float(s["X_turf"].mean()),
            "teams_in_pbp": sorted(set(pbp["posteam"].drop_nulls().to_list()) | set(pbp["defteam"].drop_nulls().to_list()))}
    return tabs + [tu, nc], meta


def rows(seasons: list[int]) -> tuple[pl.DataFrame, dict]:
    """Projection rows for the registered markets, positions and floors, with all factors attached."""
    st = M.stats(seasons, STAT_X)
    L = M.long(M.features(st, M.implied_points(seasons), STAT_X), STAT_X)
    L = B.floor_rows(L)
    tabs, meta = load_factors(seasons)
    x = B.attach(L, tabs)
    nc = x.filter(pl.col("season").is_in(CONFIRM + TRAIN))
    meta["newcoach_share"] = float(nc["X_newcoach"].mean()) if nc.height else None
    return x, meta


def fit_ab(x: pl.DataFrame) -> dict:
    return M.fit(x)


def power() -> None:
    x, meta = rows([BURN])
    x = M.project(x, fit_ab(x)).filter(pl.col("week") >= 5)
    z = NormalDist().inv_cdf(1 - ALPHA / len(B.TESTS) / 2)
    n_cl_conf = 36
    out = {"meta": meta, "z": z, "clusters_confirm": n_cl_conf, "tests": {}}
    rng = np.random.default_rng(7)
    for tid, (g, m, key) in B.TESTS.items():
        r = x.filter(pl.col("market") == m)
        proj, y = r["proj"].to_numpy().astype(float), r["actual"].to_numpy().astype(float)
        a, b = B.log_terms(r, key)
        res, cl = y - proj, r["week"].to_numpy()
        n_cl = len(np.unique(cl))
        grid = (-0.3, -0.2, -0.1, -0.05, 0.05, 0.1, 0.2, 0.3) if b is None else (-1.5, -1.0, -0.75, -0.5, -0.25, 0.25, 0.5, 0.75, 1.0, 1.5)
        per = {"n_rows_2018_wk5plus": r.height, "sd_factor": float(np.std(a)), "share_X1": float(np.mean(a)) if b is None else None,
               "sd_residual": float(np.std(res)), "by_effect": {}}
        for eff in grid:
            pw, mu = [], []
            for _ in range(20):
                truth = proj * np.exp(eff * a)
                ys = truth + rng.permutation(res)
                diff = (ys - truth) ** 2 - (ys - proj) ** 2
                se = float(np.std(P.cluster_boot(diff, cl, n=1000, seed=int(rng.integers(1e9))))) * np.sqrt(n_cl / n_cl_conf)
                pw.append(NormalDist().cdf(float(np.mean((truth - proj) ** 2)) / se - z))
                mu.append(float(diff.mean()))
            per["by_effect"][str(eff)] = {"power": float(np.mean(pw)), "mean_diff": float(np.mean(mu))}
        lim = 0.1 if b is None else 0.5
        per["underpowered"] = bool(all(v["power"] < 0.5 for k, v in per["by_effect"].items() if abs(float(k)) <= lim))
        out["tests"][tid] = per
    (config.ROOT / "data" / "backtests" / "pbp_columns_power.json").write_text(json.dumps(out, indent=1))
    for tid, per in out["tests"].items():
        print(tid, "rows", per["n_rows_2018_wk5plus"], "underpowered" if per["underpowered"] else "ok",
              {k: round(v["power"], 2) for k, v in per["by_effect"].items()})


def main() -> None:
    x, meta = rows([BURN, *TRAIN, *CONFIRM])
    tr = x.filter(pl.col("season").is_in(TRAIN))
    params = fit_ab(tr)
    x = M.project(x.filter(pl.col("season").is_in(TRAIN + CONFIRM)), params)
    res, pv, fits = {}, {}, {}
    for tid, (g, m, key) in B.TESTS.items():
        zt = x.filter(pl.col("market") == m, pl.col("season").is_in(TRAIN))
        fits[tid] = B.fit(zt, key)
        z = x.filter(pl.col("market") == m, pl.col("season").is_in(CONFIRM))
        a_, p_ = z["actual"].to_numpy().astype(float), z["proj"].to_numpy().astype(float)
        j = B.adjust(z, key, fits[tid])
        cl = (z["season"] * 100 + z["week"]).to_numpy()
        diff = (j - a_) ** 2 - (p_ - a_) ** 2
        bs = P.cluster_boot(diff, cl)
        pv[tid] = P.boot_p(bs)
        f1, f2 = B.log_terms(z, key)
        res[tid] = {"group": g, "market": m, "par": fits[tid], "n": z.height, "mse_current": float(np.mean((p_ - a_) ** 2)),
                    "mse_adjusted": float(np.mean((j - a_) ** 2)), "diff": float(diff.mean()),
                    "ci95": [float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))], "p": pv[tid],
                    "mae_current": float(np.mean(np.abs(p_ - a_))), "mae_adjusted": float(np.mean(np.abs(j - a_))),
                    "bias_current": float(np.mean(a_ - p_)),
                    "sd_factor": float(np.std(f1)) if f2 is None else [float(np.std(f1)), float(np.std(f2))],
                    "share_X1": float(np.mean(f1)) if f2 is None else None,
                    "diff_by_season": {str(s): float(diff[z["season"].to_numpy() == s].mean()) for s in CONFIRM}}
    rej = P.holm(pv, ALPHA)
    for tid, r in res.items():
        r["holm_reject"] = rej[tid]
        r["passes"] = bool(r["par"] != (0.0, 0.0) and r["diff"] < 0 and rej[tid])
    out = {"meta": meta, "params": params, "fits": fits, "confirm": res}
    (config.ROOT / "data" / "backtests" / "pbp_columns.json").write_text(json.dumps(out, indent=1, default=str))
    L = ["# Unused play-by-play columns vs prop projections: confirm 2022-2023", "",
         "Pre-registration: docs/pbp_columns_preregistration.md. (a, b) and each test's factor parameters fitted on 2019-2021. Metric: squared "
         "error of adjusted minus current projection (negative = the column helps); week-clustered bootstrap, Holm over 12 tests at 0.05.", "",
         "| Test | Parameters (c, d) or (e) | Rows | MSE current | MSE adjusted | Diff (95% interval) | p | Holm | Verdict | MAE current / adjusted |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for tid, r in res.items():
        L.append(f"| {tid} | ({r['par'][0]:+.2f}, {r['par'][1]:+.2f}) | {r['n']:,} | {r['mse_current']:.3f} | {r['mse_adjusted']:.3f} | "
                 f"{r['diff']:+.4f} ({r['ci95'][0]:+.4f} to {r['ci95'][1]:+.4f}) | {r['p']:.4f} | "
                 f"{'reject' if r['holm_reject'] else 'keep'} | **{'PASS' if r['passes'] else 'FAIL'}** | "
                 f"{r['mae_current']:.3f} / {r['mae_adjusted']:.3f} |")
    (config.ROOT / "docs" / "pbp_columns_report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    power() if "--power" in sys.argv else main()
