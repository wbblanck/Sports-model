"""Second group of docs/props_all_models_preregistration.md on 2022-2023: the rating models (elo, Kalman, Bayes) and the
blends and stacks that need only models already run. Run scripts/allmodels_explore.py first.

    python scripts/allmodels_explore2.py

Rating settings are chosen on forecasts of 2019-2021 (every setting tried is logged), then 2022-2023 is scored.
Adds its rows to data/backtests/props_all_models_explore.json and rewrites docs/props_all_models_explore.md.
"""
from __future__ import annotations

import json
import sys
import time
from itertools import product

import numpy as np
import polars as pl

import allmodels_explore as E1
import allmodels_lib as AM
import engine_test_new as TN
from nflbet.config import ROOT
from nflbet.engine import registry

CHOOSE = (2019, 2020, 2021)
ELO = list(product((0.03, 0.07, 0.12, 0.2, 0.3, 0.45), (0.0, 0.01, 0.03), (0.15, 0.35, 0.6)))       # k, k_opp, reg
KALMAN = list(product((0.003, 0.01, 0.03, 0.1), (0.2, 0.6, 2.0), (0.5, 0.8, 0.95, 0.99)))            # q, p0, rho (noise = 1)
BAYES = list(product((0.3, 1.0, 3.0, 8.0, 20.0), (3.0, 10.0, 40.0, 150.0, 600.0), (4.0, 8.0, 17.0, 34.0, np.inf)))   # lam_p, lam_o, half-life
BLENDS = {"blend_rx2": ("ridge_v3", "xgb_v2"), "blend_rx3": ("ridge_v3", "xgb_v3"), "blend_rxe3": ("ridge_v3", "xgb_v3", "elo_v1"),
          "blend_rx": ("ridge_v3", "xgb_v3_huber"), "c4": ("xgb_v3", "xgb_v3_huber", "xgb_v3_shallow"),
          "c5": ("ridge_v3", "xgb_v3", "xgb_v3_huber", "xgb_v3_shallow"), "stack_eq_v2": ("elo_v1", "kalman_gs_v1", "ridge_v2", "xgb_v2")}
STACK = ("elo_v1", "kalman_gs_v1", "ridge_v2", "xgb_v2")
NEW = ("elo_v1", "kalman_gs_v1", "bayes_od_v1", *BLENDS, "stack_v2")
OUT_JSON = ROOT / "data" / "backtests" / "props_all_models_explore.json"
RATING_JSON = ROOT / "data" / "backtests" / "props_all_models_ratings_log.json"


def history(df: pl.DataFrame, market: str, sample: pl.DataFrame) -> tuple[pl.DataFrame, np.ndarray]:
    """Every played row of the positions that take the market, in kickoff order, with its outcome."""
    positions = sorted(set(registry.load()["pass_cmp" if market == "pass_cmp" else market].positions) | set(sample["position"].unique()))
    d = df.filter(pl.col("played") & pl.col("position").is_in(positions)).sort("kickoff", "game_id", "player_id")
    y = d[E1.ORIGINAL[market] if market in E1.ORIGINAL else f"y_{market}"].fill_null(0).to_numpy().astype(float)
    return d, y


def priors(d: pl.DataFrame, sample: pl.DataFrame) -> np.ndarray:
    """Starting level of a row: the mean outcome of its position among the test's rows of earlier seasons."""
    s, pos, y = (sample[c].to_numpy() for c in ("season", "position", "outcome"))
    ds, dp = d["season"].to_numpy(), d["position"].to_numpy()
    out = np.empty(d.height)
    for season in np.unique(ds):
        past = s < season if (s < season).any() else s == s.min()
        for p in np.unique(dp[ds == season]):
            m = past & (pos == p)
            out[(ds == season) & (dp == p)] = y[m].mean() if m.any() else y[past].mean()
    return out


def run_market(df: pl.DataFrame, market: str) -> tuple[dict, dict]:
    cache = ROOT / "data" / "cache" / "allmodels" / f"{market}.parquet"
    sample = pl.read_parquet(cache)
    y_s, season_s = sample["outcome"].to_numpy(), sample["season"].to_numpy()
    d, y = history(df, market, sample)
    at = sample.select("player_id", "game_id").join(d.select("player_id", "game_id").with_row_index("i"),
                                                     on=["player_id", "game_id"], how="left", maintain_order="left")["i"]
    assert at.null_count() == 0, "a test row is not in the rating history"
    at = at.to_numpy()
    game, season, player, opp = (d[c].to_numpy() for c in ("game_id", "season", "player_id", "opponent"))
    week = season * 100 + d["week"].to_numpy()
    use, prior = np.ones(d.height, bool), priors(d, sample)
    choose = np.isin(season_s, CHOOSE)
    miss = lambda mean: float(((y_s[choose] - mean[at][choose]) ** 2).mean())
    log, preds = {}, {}
    for name, grid, run in (
            ("elo_v1", ELO, lambda g: AM.elo_means(game, season, player, opp, y, use, prior, *g)),
            ("kalman_gs_v1", KALMAN, lambda g: AM.kalman_means(game, season, player, y, use, prior, *g, 1.0)[0]),
            ("bayes_od_v1", BAYES, lambda g: AM.bayes_means(week, player, opp, y, use, prior, CHOOSE[0] * 100, *g))):
        tried = [(miss(mean := run(g)), g, mean) for g in grid]
        best = min(tried, key=lambda t: t[0])
        preds[name] = np.where(season_s >= E1.FORECAST[0], best[2][at], np.nan)
        log[name] = {"chosen": list(best[1]), "tried": [[list(g), round(m, 5)] for m, g, _ in tried]}
    have = {**{n: sample[n].to_numpy() for n in E1.NAMES}, **preds}
    for name, parts in BLENDS.items():
        have[name] = np.mean([have[p] for p in parts], axis=0)
    F = np.column_stack([have[p] for p in STACK])
    have["stack_v2"] = np.full(len(y_s), np.nan)
    have["stack_v2"][season_s == E1.FORECAST[0]] = F[season_s == E1.FORECAST[0]].mean(axis=1)      # nothing earlier to fit on
    log["stack_v2"] = {}
    for s in E1.FORECAST[1:]:
        past = (season_s >= E1.FORECAST[0]) & (season_s < s)
        w = AM.simplex_weights(F[past], y_s[past])
        have["stack_v2"][season_s == s] = F[season_s == s] @ w
        log["stack_v2"][str(s)] = dict(zip(STACK, np.round(w, 3).tolist()))
    res = {}
    for n in NEW:
        per = np.full(len(y_s), np.nan)
        for s in E1.SCORED:
            past = (season_s >= E1.FORECAST[0]) & (season_s < s)
            wr = AM.fit_wrapper(market, have[n][past], y_s[past])
            per[season_s == s] = AM.score(market, wr, have[n][season_s == s], y_s[season_s == s])
        res[n] = float(per[np.isin(season_s, E1.SCORED)].mean())
    sample.with_columns([pl.Series(n, have[n]) for n in NEW]).write_parquet(cache)
    return res, log


def main() -> int:
    df = E1.add_counts(TN.frame(E1.SEASONS))
    out = json.loads(OUT_JSON.read_text())
    logs = {}
    for m in E1.ORDER:
        t0 = time.time()
        res, logs[m] = run_market(df, m)
        out[m]["score"].update(res)
        best = min(res, key=res.get)
        print(f"{m}: best of group {best} {res[best]:.4f} ({time.time() - t0:.0f} s)", flush=True)
    names = [n for n in (*E1.NAMES, *NEW)]
    L = ["# Every model on every market: explore on 2022-2023", "",
         "`scripts/allmodels_explore.py` and `allmodels_explore2.py`. Log loss for anytime touchdown, CRPS for the rest;",
         "lower is better. 2022-2023 only, so **these are not test results**. b3 is a reference (mean of the last 8 games), not a",
         f"model. {len(names) - 1} of the 48 Market Hawk models so far.", "",
         "| Model | " + " | ".join(E1.ORDER) + " |", "|" + "---|" * (len(E1.ORDER) + 1)]
    for n in names:
        L.append(f"| {n} | " + " | ".join(f"{out[m]['score'][n]:.4f}" for m in E1.ORDER) + " |")
    L.append("| rows | " + " | ".join(f"{out[m]['rows']:,}" for m in E1.ORDER) + " |")
    (ROOT / "docs" / "props_all_models_explore.md").write_text("\n".join(L) + "\n")
    OUT_JSON.write_text(json.dumps(out, indent=1) + "\n")
    RATING_JSON.write_text(json.dumps(logs) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
