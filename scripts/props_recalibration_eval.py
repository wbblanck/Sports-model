"""Does the player-prop projection spread out more than outcomes do? (docs/props_recalibration_preregistration.md)

    python scripts/props_recalibration_eval.py --power   # step 1: power analysis on 2018 weeks 5+ (permuted residuals)
    python scripts/props_recalibration_eval.py           # step 2: fit 2019-2023, confirm 2024-2025, run once

Writes data/backtests/props_recalibration_power.json or props_recalibration.json and docs/props_recalibration_report.md.
Seasons 2026 are never loaded."""
from __future__ import annotations

import json
import sys
from statistics import NormalDist

import numpy as np
import polars as pl

from nflbet import config
from nflbet.props import player_proj as M
from nflbet.props import recalibrate as R
from nflbet.props.core import STAT

BURN, FIT, CONFIRM = 2018, [2019, 2020, 2021, 2022, 2023], [2024, 2025]
ALPHA = 0.05
QB_ATT_FLOOR = 20.0
# market -> (positions, usage floor of the market itself; None = QB starters by pass_att usage)
MARKETS = {"pass_yds": (["QB"], None), "pass_att": (["QB"], None), "pass_int": (["QB"], None),
           "rush_yds": (["RB"], 25.0), "rec": (["WR", "TE", "RB"], 2.0), "rec_yds": (["WR", "TE", "RB"], 20.0)}
STAT_X = {m: STAT[m] for m in MARKETS}
BT = config.ROOT / "data" / "backtests"


def build_rows(st: pl.DataFrame, imp: pl.DataFrame) -> dict[str, pl.DataFrame]:
    """Projection rows per market with the registered positions and usage floors. `st`: M.stats output,
    `imp`: M.implied_points. Pre-game only: usage and factors come from strictly earlier games."""
    L = M.long(M.features(st, imp, STAT_X), STAT_X)
    starters = L.filter(pl.col("market") == "pass_att", pl.col("usage") >= QB_ATT_FLOOR).select("player_id", "season", "week")
    out = {}
    for m, (pos, floor) in MARKETS.items():
        x = L.filter(pl.col("market") == m, pl.col("pos").is_in(pos))
        x = x.join(starters, on=["player_id", "season", "week"]) if floor is None else x.filter(pl.col("usage") >= floor)
        out[m] = x
    return out


def load() -> dict[str, pl.DataFrame]:
    seasons = [BURN, *FIT, *CONFIRM]                 # 2026 is never loaded
    st = M.stats(seasons, STAT_X)
    return build_rows(st, M.implied_points(seasons))


def power() -> None:
    rows = load()
    z = NormalDist().inv_cdf(1 - ALPHA / len(MARKETS) / 2)
    n_conf = 36
    rng = np.random.default_rng(7)
    out = {"z": z, "clusters_confirm": n_conf, "markets": {}}
    for m in MARKETS:
        x = rows[m].filter(pl.col("season") == BURN)
        x = M.project(x, M.fit(x)).filter(pl.col("week") >= 5)
        params = R.fit_linear(x)
        base = R.apply_linear(x, params)                     # the fitted line; its residuals are the noise to permute
        proj, y, cl = x["proj"].to_numpy().astype(float), x["actual"].to_numpy().astype(float), x["week"].to_numpy()
        res, n_cl = y - base, len(np.unique(cl))
        mean = {pos: float(x.filter(pl.col("pos") == pos)["actual"].mean()) for pos in x["pos"].unique()}
        mu = x["pos"].replace_strict(mean, return_dtype=pl.Float64).to_numpy()
        per = {"rows_2018_wk5plus": x.height, "beta_2018": {k: v[1] for k, v in params.items()}, "power_by_true_beta": {}}
        for beta in (0.0, 0.25, 0.5, 0.75, 0.9):
            pw = []
            for _ in range(20):
                truth = mu + beta * (proj - mu)               # true relation: slope beta around the group mean
                ys = truth + rng.permutation(res)
                diff = (truth - ys) ** 2 - (proj - ys) ** 2
                se = float(np.std(R.cluster_boot(diff, cl, n=1000, seed=int(rng.integers(1e9))))) * np.sqrt(n_cl / n_conf)
                pw.append(NormalDist().cdf(float(np.mean((proj - truth) ** 2)) / se - z))
            per["power_by_true_beta"][str(beta)] = float(np.mean(pw))
        out["markets"][m] = per
        print(m, per)
    (BT / "props_recalibration_power.json").write_text(json.dumps(out, indent=1))


def main() -> None:
    rows = load()
    res, pv = {}, {}
    for m in MARKETS:
        x = rows[m]
        tr = x.filter(pl.col("season").is_in(FIT))
        x = M.project(x, M.fit(tr))
        tr = x.filter(pl.col("season").is_in(FIT))
        params = R.fit_linear(tr)
        co = x.filter(pl.col("season").is_in(CONFIRM))
        a, p, j = (co["actual"].to_numpy().astype(float), co["proj"].to_numpy().astype(float), R.apply_linear(co, params))
        cl = (co["season"] * 100 + co["week"]).to_numpy()
        diff = (j - a) ** 2 - (p - a) ** 2
        bs = R.cluster_boot(diff, cl)
        pv[m] = R.boot_p(bs)
        k = R.level_only(tr)
        lv = co["pos"].replace_strict(k, default=1.0, return_dtype=pl.Float64).to_numpy() * p
        terc = np.digitize(p, np.quantile(p, [1 / 3, 2 / 3]))
        res[m] = {"n_fit": tr.height, "n": co.height, "params": {q: list(v) for q, v in params.items()}, "level_k": k,
                  "mse_current": float(np.mean((p - a) ** 2)), "mse_adjusted": float(np.mean((j - a) ** 2)),
                  "mse_level_only": float(np.mean((lv - a) ** 2)), "diff": float(diff.mean()),
                  "ci95": [float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))], "p": pv[m],
                  "mae_current": float(np.mean(np.abs(p - a))), "mae_adjusted": float(np.mean(np.abs(j - a))),
                  "bias_current": float(np.mean(a - p)),
                  "diff_by_season": {str(s): float(diff[co["season"].to_numpy() == s].mean()) for s in CONFIRM},
                  "tercile_mean_proj_actual": [[float(p[terc == i].mean()), float(a[terc == i].mean())] for i in range(3)],
                  "slope_actual_on_proj_confirm": float(np.polyfit(p, a, 1)[0])}
    rej = R.holm(pv, ALPHA)
    for m, r in res.items():
        r["holm_reject"] = rej[m]
        r["over_reacts_in_fit"] = bool(all(v[1] < 1.0 for v in r["params"].values()))
        r["beats_level_only"] = bool(r["mse_adjusted"] < r["mse_level_only"])      # descriptive label, not part of the verdict
        r["passes"] = bool(r["over_reacts_in_fit"] and r["diff"] < 0 and rej[m])
    out = {"fit": FIT, "confirm": CONFIRM, "tests": res}
    (BT / "props_recalibration.json").write_text(json.dumps(out, indent=1, default=str))
    L = ["# Linear recalibration of the prop projection: confirm 2024-2025", "",
         "Pre-registration: docs/props_recalibration_preregistration.md. (a, b) and (alpha, beta) fitted on 2019-2023. Metric: squared error of "
         "adjusted minus current projection (negative = recalibration helps); week-clustered bootstrap, Holm over 6 markets at 0.05.", "",
         "| Market | Rows | MSE current | MSE adjusted | MSE level only | Diff (95% interval) | p | Holm | Verdict | beta by group |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for m, r in res.items():
        L.append(f"| {m} | {r['n']:,} | {r['mse_current']:.4f} | {r['mse_adjusted']:.4f} | {r['mse_level_only']:.4f} | "
                 f"{r['diff']:+.5f} ({r['ci95'][0]:+.5f} to {r['ci95'][1]:+.5f}) | {r['p']:.4f} | "
                 f"{'reject' if r['holm_reject'] else 'keep'} | **{'PASS' if r['passes'] else 'FAIL'}** | "
                 + ", ".join(f"{q} {v[1]:.2f}" for q, v in r["params"].items()) + " |")
    (config.ROOT / "docs" / "props_recalibration_report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    power() if "--power" in sys.argv else main()
