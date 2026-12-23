"""Explore run of docs/props_all_models_preregistration.md on 2022-2023. No 2024-2025 row is loaded.

    python scripts/allmodels_explore.py <market-hawk game inputs.parquet> [market ...]

First group: the constant, ridge and XGBoost versions. Each season 2019-2023 is forecast by a fit on the seasons before
it (from 2012); the wrapper of a scored season is fitted on the forecasts of the earlier ones.
Writes docs/props_all_models_explore.md and data/backtests/props_all_models_explore.json, and keeps every forecast in
data/cache/allmodels/ for the blends.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import polars as pl

import engine_test_new as TN
from nflbet.config import ROOT
from nflbet.engine import baselines as BL
from nflbet.engine.data import nflverse as N, player_week as PW
from nflbet.gamesim.teams import FRANCHISE
import allmodels_lib as AM

SEASONS = tuple(range(2012, 2024))
FORECAST = tuple(range(2019, 2024))
SCORED = (2022, 2023)
ORIGINAL = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "passing_yards", "rush_att": "carries",
            "rush_yds": "rushing_yards", "rec": "receptions", "rec_yds": "receiving_yards"}
ORDER = ("pass_att", "pass_cmp", "pass_yds", "rush_att", "rush_yds", "rec", "rec_yds", "pass_rush_yds", "rush_rec_yds",
         "tds", "pass_td", "pass_int", "long_rec", "long_rush", "long_cmp")
NAMES = ("b3", "constant_v1", "ridge_v1", "ridge_v2", "ridge_v3", "ridge_v3_int", "ridge_v2_open", "bias2", "win10", "w6",
         "wins", "xgb_v1", "xgb_v2", "xgb_v3", "xgb_v3_shallow", "xgb_v3_deep", "xgb_v3_huber")


def add_counts(df: pl.DataFrame) -> pl.DataFrame:
    """The four counts Test N's frame does not carry (0 for a player with no stat row)."""
    have = [c for c in ORIGINAL.values() if c in df.columns]
    need = [c for c in ORIGINAL.values() if c not in have]
    pw, _ = PW.build(N.read("player_stats", list(SEASONS)), N.read("snap_counts", list(SEASONS)), N.read("players"))
    out = df.join(pw.select("player_id", "game_id", *need), on=["player_id", "game_id"], how="left", maintain_order="left")
    return out.with_columns([pl.col(c).fill_null(0) for c in need])


def rows_of(df: pl.DataFrame, market: str) -> tuple[pl.DataFrame, np.ndarray]:
    """The test's rows and outcomes: Test S's sample for its six markets (completions on the passing attempts rows), Test
    N's for the others (the two combined markets on the rows where both parts are eligible)."""
    if market in ORIGINAL:
        key = "pass_att" if market == "pass_cmp" else market
        d = df.filter(BL.eligible(df, key) & df["played"])
        return d, d[ORIGINAL[market]].fill_null(0).to_numpy().astype(float)
    d = df.filter(pl.Series(TN.sample(df, "B" if market in TN.COMBOS else "A", market)))
    return d, d[f"y_{market}"].to_numpy().astype(float)


def blocks(d: pl.DataFrame, market: str, games: pl.DataFrame) -> dict:
    g = d.select("game_id", "team").join(games, on="game_id", how="left", maintain_order="left")
    assert g["home_team"].null_count() == 0, "a row's game has no Market Hawk inputs"
    same = lambda a: np.array([FRANCHISE.get(t, t) for t in a])                 # games.csv keeps a moved team's old code
    home, away, team = same(g["home_team"]), same(g["away_team"]), same(d["team"])
    is_home = team == home
    assert np.all(is_home | (team == away)), f"team codes differ: {sorted(set(team[~(is_home | (team == away))]))}"
    P, names = AM.player_inputs(d, market)
    mh = AM.game_inputs(g, is_home)
    (G, _), (E, en), (W, wn) = mh["G"], mh["E"], mh["W"]
    inter = W * np.nan_to_num(E[:, [en.index("own_off_epa_ewm")]])
    no_depth = [j for j, n in enumerate(names) if not n.startswith("qb_chart")]
    v1 = np.hstack([P, G])
    v2 = np.hstack([v1, E])
    v3 = np.hstack([v2, W])
    out = {"v1": v1, "v2": v2, "v3": v3, "int": np.hstack([v3, inter]), "open": np.hstack([P[:, no_depth], G, E])}
    if "OA" in mh:
        OA, MKT = mh["OA"][0], mh["MKT"][0]
        out.update(oa=np.hstack([v3, OA]), mkt=np.hstack([v3, MKT]), all=np.hstack([v3, OA, MKT]))
    return out


def b3(d: pl.DataFrame, market: str) -> np.ndarray:
    """Reference only: the player's mean over the last 8 games."""
    if market in ORIGINAL:
        num = d[f"p_{ORIGINAL[market]}_w8"].fill_null(0).to_numpy().astype(float)
        return num / np.maximum(d["p_n_w8"].to_numpy(), 1)
    return d[f"h_y_{market}_w8"].fill_null(0).to_numpy().astype(float) / np.maximum(d["h_n_w8"].fill_null(0).to_numpy(), 1)


def forecast(d, y, X, s) -> dict:
    """Forecasts of season s from a fit on the seasons before it."""
    season = d["season"].to_numpy()
    pos = d["position"].to_numpy()
    tr, te = season < s, season == s
    yt, st = y[tr], season[tr]
    out = {"b3": None, "constant_v1": AM.position_mean(yt, pos[tr], pos[te])}
    for name, k in (("ridge_v1", "v1"), ("ridge_v2", "v2"), ("ridge_v3", "v3"), ("ridge_v3_int", "int"), ("ridge_v2_open", "open")):
        out[name] = AM.ridge(X[k][tr], yt, st, X[k][te])
    last10 = st >= s - 10
    out["win10"] = AM.ridge(X["v3"][tr][last10], yt[last10], st[last10], X["v3"][te])
    out["w6"] = AM.ridge(X["v3"][tr], yt, st, X["v3"][te], weight=0.5 ** ((s - st) / 6.0))
    lo, hi = np.quantile(yt, [0.01, 0.99])
    out["wins"] = AM.ridge(X["v3"][tr], np.clip(yt, lo, hi), st, X["v3"][te])
    for name, k, params in (("xgb_v1", "v1", {}), ("xgb_v2", "v2", {}), ("xgb_v3", "v3", {}),
                            ("xgb_v3_shallow", "v3", dict(max_depth=2, n_estimators=200)),
                            ("xgb_v3_deep", "v3", dict(max_depth=4, n_estimators=300, learning_rate=0.02)),
                            ("xgb_v3_huber", "v3", dict(objective="reg:pseudohubererror", huber_slope=10.0))):
        out[name] = AM.xgb(X[k][tr], yt, X[k][te], **params)
    return out


def bias2(d, y, base: np.ndarray, s: int) -> np.ndarray:
    """ridge_v3 of season s plus its average miss over the two seasons before and this one's earlier weeks, by position."""
    season, week, pos = d["season"].to_numpy(), d["week"].to_numpy(), d["position"].to_numpy()
    have = ~np.isnan(base)
    out = base[season == s].copy()
    wk, ps = week[season == s], pos[season == s]
    for w in np.unique(wk):
        past = have & (((season >= s - 2) & (season < s)) | ((season == s) & (week < w)))
        for p in np.unique(ps):
            m = past & (pos == p)
            if m.any():
                out[(wk == w) & (ps == p)] += float((y[m] - base[m]).mean())
    return out


def run_market(df, games, market) -> tuple[dict, pl.DataFrame]:
    d, y = rows_of(df, market)
    X = blocks(d, market, games)
    season = d["season"].to_numpy()
    preds = {n: np.full(d.height, np.nan) for n in NAMES}
    preds["b3"] = b3(d, market)
    for s in FORECAST:
        f = forecast(d, y, X, s)
        for n, v in f.items():
            if v is not None:
                preds[n][season == s] = v
        preds["bias2"][season == s] = bias2(d, y, preds["ridge_v3"], s)
    res = {}
    for n in NAMES:
        per = np.full(d.height, np.nan)
        for s in SCORED:
            past = (season >= FORECAST[0]) & (season < s)
            w = AM.fit_wrapper(market, preds[n][past], y[past])
            per[season == s] = AM.score(market, w, preds[n][season == s], y[season == s])
        m = np.isin(season, SCORED)
        res[n] = float(per[m].mean())
    keep = d.select("player_id", "game_id", "season", "week", "position").with_columns(
        pl.Series("outcome", y), *[pl.Series(n, v) for n, v in preds.items()])
    return {"rows": int(np.isin(season, SCORED).sum()), "score": res}, keep


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    games = pl.read_parquet(sys.argv[1])
    assert int(games["season"].max()) <= max(SEASONS), "explore inputs must stop at 2023"
    markets = sys.argv[2:] or list(ORDER)
    df = add_counts(TN.frame(SEASONS))
    cache = ROOT / "data" / "cache" / "allmodels"
    cache.mkdir(parents=True, exist_ok=True)
    out = {}
    for m in markets:
        t0 = time.time()
        out[m], keep = run_market(df, games, m)
        keep.write_parquet(cache / f"{m}.parquet")
        best = min(out[m]["score"], key=out[m]["score"].get)
        print(f"{m}: {out[m]['rows']} rows, best {best} {out[m]['score'][best]:.4f}, b3 {out[m]['score']['b3']:.4f} "
              f"({time.time() - t0:.0f} s)", flush=True)
    if len(markets) < len(ORDER):
        return 0
    L = ["# Every model on every market: explore on 2022-2023 (first group)", "",
         "`scripts/allmodels_explore.py`. Log loss for anytime touchdown, CRPS for the rest; lower is better. 2022-2023 only,",
         "so **these are not test results**. b3 is a reference (mean of the last 8 games), not a model.", "",
         "| Model | " + " | ".join(ORDER) + " |", "|" + "---|" * (len(ORDER) + 1)]
    for n in NAMES:
        L.append(f"| {n} | " + " | ".join(f"{out[m]['score'][n]:.4f}" for m in ORDER) + " |")
    L.append("| rows | " + " | ".join(f"{out[m]['rows']:,}" for m in ORDER) + " |")
    (ROOT / "docs" / "props_all_models_explore.md").write_text("\n".join(L) + "\n")
    (ROOT / "data" / "backtests" / "props_all_models_explore.json").write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
