"""Level calibration of the yardage projection (docs/props_calibration_preregistration.md).

    python scripts/props_calibration_eval.py --power     # step 1: power analysis on 2018 only
    python scripts/props_calibration_eval.py             # step 2: fit 2019-2023, judge once on 2026 weeks 4-18 (refuses before week 18)
    python scripts/props_calibration_eval.py --interim   # descriptive only: whatever 2026 weeks exist; no verdict, not the registered run

Writes data/backtests/props_calibration[_power|_interim].json and docs/props_calibration_report.md (registered run only)."""
from __future__ import annotations

import json
import sys
from statistics import NormalDist

import numpy as np
import polars as pl

from nflbet import config
from nflbet.props import calibration as C, pbp_columns as B, player_proj as M, pressure as P
from nflbet.props.core import STAT

BURN, FIT, JUDGE, SEEN, EXPLORED = 2018, [2019, 2020, 2021, 2022, 2023], 2026, [2022, 2023], [2024, 2025]
FIRST_WEEK, LAST_WEEK = 4, 18
MARKETS = ["pass_yds", "rush_yds", "rec_yds"]
STAT_X = {m: STAT[m] for m in MARKETS}
ALPHA, FLOOR = 0.05, 0.005
BT = config.ROOT / "data" / "backtests"


def rows(seasons: list[int]) -> pl.DataFrame:
    st = M.stats(seasons, STAT_X)
    return B.floor_rows(M.long(M.features(st, M.implied_points(seasons), STAT_X), STAT_X))


def power() -> None:
    x = rows([BURN])
    x = M.project(x, M.fit(x)).filter(pl.col("week") >= 5)
    z = NormalDist().inv_cdf(1 - ALPHA / len(MARKETS) / 2)
    n_conf, rng, out = LAST_WEEK - FIRST_WEEK + 1, np.random.default_rng(7), {"z": z, "clusters_judge": LAST_WEEK - FIRST_WEEK + 1, "tests": {}}
    for m in MARKETS:
        r = x.filter(pl.col("market") == m)
        proj, y, cl = r["proj"].to_numpy().astype(float), r["actual"].to_numpy().astype(float), r["week"].to_numpy()
        res, n_cl = y - proj, len(np.unique(cl))
        per = {"rows_2018_wk5plus": r.height, "by_effect": {}}
        for eff in (-0.075, -0.05, -0.03, -0.015, 0.03):
            pw = []
            for _ in range(20):
                truth = proj * np.exp(eff)
                ys = truth + rng.permutation(res)
                diff = (ys - truth) ** 2 - (ys - proj) ** 2
                se = float(np.std(P.cluster_boot(diff, cl, n=1000, seed=int(rng.integers(1e9))))) * np.sqrt(n_cl / n_conf)
                pw.append(NormalDist().cdf(float(np.mean((truth - proj) ** 2)) / se - z))
            per["by_effect"][str(eff)] = float(np.mean(pw))
        out["tests"][m] = per
        print(m, per)
    (BT / "props_calibration_power.json").write_text(json.dumps(out, indent=1))


def main(interim: bool) -> None:
    x = rows([BURN, *FIT, *EXPLORED, JUDGE])
    last = x.filter(pl.col("season") == JUDGE)["week"].max() or 0
    if not interim and last < LAST_WEEK:
        sys.exit(f"2026 data end at week {last}; the registered run waits for week {LAST_WEEK}. Use --interim for a descriptive look.")
    params = M.fit(x.filter(pl.col("season").is_in(FIT)))
    x = M.project(x.filter(pl.col("season") >= FIT[0]), params)
    res, pv = {}, {}
    for m in MARKETS:
        tr = x.filter(pl.col("market") == m, pl.col("season").is_in(FIT))
        k = C.fit_k(tr["proj"].to_numpy(), tr["actual"].to_numpy())
        by = {}
        for s in FIT:
            t = tr.filter(pl.col("season") == s)
            by[str(s)] = C.fit_k(t["proj"].to_numpy(), t["actual"].to_numpy())
        z = x.filter(pl.col("market") == m, pl.col("season") == JUDGE, pl.col("week") >= FIRST_WEEK, pl.col("week") <= LAST_WEEK)
        a_, p_ = z["actual"].to_numpy().astype(float), z["proj"].to_numpy().astype(float)
        diff = (C.adjust(p_, k) - a_) ** 2 - (p_ - a_) ** 2
        bs = P.cluster_boot(diff, z["week"].to_numpy())
        pv[m] = P.boot_p(bs)
        desc = {}
        for lab, ss in (("seen_2022_23", SEEN), ("explored_2024_25", EXPLORED)):
            d = x.filter(pl.col("market") == m, pl.col("season").is_in(ss))
            pa, ya = d["proj"].to_numpy().astype(float), d["actual"].to_numpy().astype(float)
            desc[lab] = {"n": d.height, "mse_current": float(np.mean((pa - ya) ** 2)), "mse_adjusted": float(np.mean((C.adjust(pa, k) - ya) ** 2)),
                         "sum_actual_over_sum_proj": float(ya.sum() / pa.sum())}
        res[m] = {"k": k, "k_by_fit_season": by, "n": z.height, "mse_current": float(np.mean((p_ - a_) ** 2)), "mse_adjusted": float(np.mean((C.adjust(p_, k) - a_) ** 2)),
                  "diff": float(diff.mean()), "rel_improvement": float(-diff.mean() / np.mean((p_ - a_) ** 2)), "ci95": [float(np.quantile(bs, .025)), float(np.quantile(bs, .975))],
                  "p": pv[m], "sum_actual_over_sum_proj": float(a_.sum() / p_.sum()), "descriptive": desc}
    bias = {}
    for m in MARKETS:
        d = x.filter(pl.col("market") == m, pl.col("season") <= 2025, pl.col("week") >= FIRST_WEEK)
        q = d["usage"].quantile
        cuts = [q(0.25), q(0.5), q(0.75)]
        d = d.with_columns(pl.col("usage").cut(cuts, labels=["q1", "q2", "q3", "q4"]).alias("uq"),
                           pl.col("week").cut([8, 13], labels=["4-8", "9-13", "14-18"]).alias("wk"))
        bias[m] = {c: {str(k): float(a / b) for k, a, b in d.group_by(c).agg(pl.col("actual").sum(), pl.col("proj").sum()).iter_rows()} for c in ("uq", "wk")}
    rej = P.holm(pv, ALPHA)
    for m, r in res.items():
        r["holm_reject"] = rej[m]
        r["passes"] = bool(r["k"] != 0.0 and r["diff"] < 0 and rej[m] and r["rel_improvement"] >= FLOOR)
    out = {"bias_by_group_2019_2025": bias, "params": params, "last_week_2026": int(last), "interim": interim, "judge": res}
    (BT / ("props_calibration_interim.json" if interim else "props_calibration.json")).write_text(json.dumps(out, indent=1, default=str))
    L = ["# Projection level calibration: judged on 2026 weeks 4-18" + (" (INTERIM, descriptive, not the registered run)" if interim else ""), "",
         "Pre-registration: docs/props_calibration_preregistration.md. k fitted on 2019-2023; (a, b) fitted on 2019-2023; squared-error difference, week-clustered bootstrap, Holm over 3 at 0.05, floor 0.5% relative improvement.", "",
         "| Market | k | Rows | MSE current | MSE adjusted | Diff (95% interval) | Relative gain | p | Holm | Verdict | sum actual / sum projected |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for m, r in res.items():
        L.append(f"| {m} | {r['k']:+.3f} | {r['n']:,} | {r['mse_current']:.3f} | {r['mse_adjusted']:.3f} | {r['diff']:+.3f} ({r['ci95'][0]:+.3f} to {r['ci95'][1]:+.3f}) | "
                 f"{r['rel_improvement']:+.2%} | {r['p']:.4f} | {'reject' if r['holm_reject'] else 'keep'} | **{'PASS' if r['passes'] else 'FAIL'}** | {r['sum_actual_over_sum_proj']:.3f} |")
    print("\n".join(L))
    if not interim:
        (config.ROOT / "docs" / "props_calibration_report.md").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    power() if "--power" in sys.argv else main("--interim" in sys.argv)
