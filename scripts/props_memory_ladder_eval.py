"""Part B of docs/props_repeatability_preregistration.md: how far back should each prop market look?

    python scripts/props_memory_ladder_eval.py --power   # step 1: power analysis on 2018 weeks 5+
    python scripts/props_memory_ladder_eval.py           # step 2: tune on 2019-2023, confirm 2024-2025, run once

The projection's usage (and opponent allowance) is an exponentially weighted mean with a half-life of HALF_LIFE = 4 games.
Here the half-life is tuned per market on the fit seasons and compared with 4 on the confirm seasons. Rows are fixed by the
half-life 4 floors, so every model scores the same rows. 2026 is never loaded."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from statistics import NormalDist

import numpy as np
import polars as pl

from nflbet import config
from nflbet.props import player_proj as M
from nflbet.props import recalibrate as R

ROOT = Path(__file__).resolve().parents[1]
BURN, FIT, CONFIRM = 2018, [2019, 2020, 2021, 2022, 2023], [2024, 2025]
HL_GRID = [2.0, 4.0, 8.0, 16.0, 32.0, 64.0, 1000.0]
CURRENT = 4.0
ALPHA = 0.05
BT = config.ROOT / "data" / "backtests"
KEY = ["player_id", "season", "week"]


def _recal():
    spec = importlib.util.spec_from_file_location("props_recalibration_eval", ROOT / "scripts" / "props_recalibration_eval.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def collect(st: pl.DataFrame, imp: pl.DataFrame, grid: list[float] = HL_GRID) -> dict[float, dict[str, pl.DataFrame]]:
    """Rows per half-life and market, restricted to the rows the current half-life (4) selects that every half-life on the grid can score, sorted alike."""
    rc = _recal()
    saved, out = M.HALF_LIFE, {}
    try:
        for h in grid:
            M.HALF_LIFE = h
            out[h] = rc.build_rows(st, imp)
    finally:
        M.HALF_LIFE = saved
    for m in out[CURRENT]:                                         # rows every half-life can score (the current one's floors, minus rare nulls)
        keys = out[CURRENT][m].select(KEY)
        for h in grid:
            keys = keys.join(out[h][m].select(KEY), on=KEY, how="inner")
        for h in grid:
            out[h][m] = out[h][m].join(keys, on=KEY, how="inner").sort(KEY)
    return out


def ladder(rows: dict[float, dict[str, pl.DataFrame]], fit_seasons: list[int], confirm_seasons: list[int],
           alpha: float = ALPHA) -> dict:
    res, pv = {}, {}
    for m in rows[CURRENT]:
        x0 = rows[CURRENT][m]
        if not (x0["season"].is_in(fit_seasons).any() and x0["season"].is_in(confirm_seasons).any()):
            continue                                              # a market with no rows in a period is not tested
        fit_mse, proj = {}, {}
        for h, by in rows.items():
            x = by[m]
            tr = x.filter(pl.col("season").is_in(fit_seasons))
            px = M.project(x, M.fit(tr))
            proj[h] = px
            t = px.filter(pl.col("season").is_in(fit_seasons))
            fit_mse[h] = float(np.mean((t["proj"].to_numpy() - t["actual"].to_numpy()) ** 2))
        best = min(rows, key=lambda h: (fit_mse[h], abs(np.log(h / CURRENT))))
        co = {h: proj[h].filter(pl.col("season").is_in(confirm_seasons)) for h in (CURRENT, best)}
        a = co[CURRENT]["actual"].to_numpy().astype(float)
        pc, pb = co[CURRENT]["proj"].to_numpy().astype(float), co[best]["proj"].to_numpy().astype(float)
        diff = (pb - a) ** 2 - (pc - a) ** 2
        cl = (co[CURRENT]["season"] * 100 + co[CURRENT]["week"]).to_numpy()
        bs = R.cluster_boot(diff, cl)
        pv[m] = R.boot_p(bs)
        tr = proj[CURRENT].filter(pl.col("season").is_in(fit_seasons))
        const = tr.group_by("pos").agg(pl.col("actual").mean().alias("c"))
        cmap = dict(zip(const["pos"].to_list(), const["c"].to_list()))
        cst = co[CURRENT]["pos"].replace_strict(cmap, default=float(tr["actual"].mean()), return_dtype=pl.Float64).to_numpy()
        lin = R.apply_linear(co[CURRENT], R.fit_linear(tr))
        res[m] = {"best_half_life": best, "fit_mse_by_half_life": {str(h): v for h, v in fit_mse.items()}, "n": len(a),
                  "mse_current": float(np.mean((pc - a) ** 2)), "mse_tuned": float(np.mean((pb - a) ** 2)),
                  "mse_constant_by_group": float(np.mean((cst - a) ** 2)), "mse_current_linear_recal": float(np.mean((lin - a) ** 2)),
                  "diff": float(diff.mean()), "ci95": [float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))], "p": pv[m],
                  "diff_by_season": {str(s): float(diff[co[CURRENT]["season"].to_numpy() == s].mean()) for s in confirm_seasons}}
    rej = R.holm(pv, alpha)
    for m, r in res.items():
        r["holm_reject"] = rej[m]
        r["passes"] = bool(r["best_half_life"] != CURRENT and r["diff"] < 0 and rej[m])
    return res


def power() -> None:
    rc = _recal()
    st = M.stats([BURN], rc.STAT_X)
    imp = M.implied_points([BURN])
    rows = collect(st, imp, [CURRENT, 8.0, 16.0, 32.0])
    z = NormalDist().inv_cdf(1 - ALPHA / len(rc.MARKETS) / 2)
    n_conf, rng = 36, np.random.default_rng(7)
    out = {"z": z, "clusters_confirm": n_conf, "markets": {}}
    for m in rc.MARKETS:
        base = M.project(rows[CURRENT][m], M.fit(rows[CURRENT][m])).filter(pl.col("week") >= 5)
        cl, per = base["week"].to_numpy(), {"rows_2018_wk5plus": base.height, "power_by_true_half_life": {}}
        n_cl = len(np.unique(cl))
        for h in (8.0, 16.0, 32.0):
            x = M.project(rows[h][m], M.fit(rows[h][m])).filter(pl.col("week") >= 5)
            p4, truth = base["proj"].to_numpy().astype(float), x["proj"].to_numpy().astype(float)
            res = (x["actual"].to_numpy() - truth).astype(float)
            pw = []
            for _ in range(20):
                ys = truth + rng.permutation(res)
                diff = (truth - ys) ** 2 - (p4 - ys) ** 2
                se = float(np.std(R.cluster_boot(diff, cl, n=1000, seed=int(rng.integers(1e9))))) * np.sqrt(n_cl / n_conf)
                pw.append(NormalDist().cdf(float(np.mean((p4 - truth) ** 2)) / se - z))
            per["power_by_true_half_life"][str(h)] = float(np.mean(pw))
        out["markets"][m] = per
        print(m, per)
    (BT / "props_memory_ladder_power.json").write_text(json.dumps(out, indent=1))


def main() -> None:
    rc = _recal()
    seasons = [BURN, *FIT, *CONFIRM]
    rows = collect(M.stats(seasons, rc.STAT_X), M.implied_points(seasons))
    res = ladder(rows, FIT, CONFIRM)
    (BT / "props_memory_ladder.json").write_text(json.dumps({"fit": FIT, "confirm": CONFIRM, "tests": res}, indent=1, default=str))
    L = ["# Tuned memory (half-life) vs the current 4 games: confirm 2024-2025", "",
         "Pre-registration: docs/props_repeatability_preregistration.md, part B. Half-life tuned on 2019-2023. Metric: squared error, tuned minus current "
         "(negative = tuned better); week-clustered bootstrap, Holm over 6 markets at 0.05.", "",
         "| Market | Tuned half-life | Rows | MSE current | MSE tuned | Diff (95% interval) | p | Holm | Verdict | MSE constant | MSE current + linear recal |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for m, r in res.items():
        L.append(f"| {m} | {r['best_half_life']:g} | {r['n']:,} | {r['mse_current']:.4f} | {r['mse_tuned']:.4f} | {r['diff']:+.5f} "
                 f"({r['ci95'][0]:+.5f} to {r['ci95'][1]:+.5f}) | {r['p']:.4f} | {'reject' if r['holm_reject'] else 'keep'} | "
                 f"**{'PASS' if r['passes'] else 'FAIL'}** | {r['mse_constant_by_group']:.4f} | {r['mse_current_linear_recal']:.4f} |")
    (config.ROOT / "docs" / "props_memory_ladder_report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    print(json.dumps(res, indent=1, default=str))


if __name__ == "__main__":
    power() if "--power" in sys.argv else main()
