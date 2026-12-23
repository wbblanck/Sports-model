"""The 2024-2025 test of every fast model on every player-prop market it had not been scored on
(docs/props_all_models_test_preregistration.md). Each stage saves one score per model, market and player-game;
`report` does the statistics. No price is read.

    python scripts/allmodels_test.py rows                       the test's rows and outcomes
    python scripts/allmodels_test.py base                       the two comparators (frozen baselines, live engines)
    python scripts/allmodels_test.py base12                     Engine B-1.2, live for passing attempts and yards
    python scripts/allmodels_test.py mh <game inputs.parquet>   Market Hawk mean models
    python scripts/allmodels_test.py mh35 <game inputs.parquet> xgb_v3_huber_35 (needs xgboost 3.5.0 on the path)
    python scripts/allmodels_test.py proj                       P1 and recalibrated projections
    python scripts/allmodels_test.py heads B-1.0|B-1.1|B-1.2    Engine B's new heads
    python scripts/allmodels_test.py bg                         B-G
    python scripts/allmodels_test.py cmp_a                      Engine A-1.0, completions
    python scripts/allmodels_test.py arms R-props-1|CatBoost
    python scripts/allmodels_test.py sims <gamesim cache dir>   the three simulators, 2025
    python scripts/allmodels_test.py report
    python scripts/allmodels_test.py power                      smallest detectable differences, 2022-2023 rows only

--dry: test-season outcomes are replaced by 0 in every score, a few markets only, everything goes to a scratch folder.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import numpy as np
import polars as pl

import allmodels_explore as E1
import allmodels_lib as AM
import engine_test_new as TN
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, newtest as NT, scoring as S

FULL = tuple(range(2012, 2026))
TEST, TUNE = (2024, 2025), (2022, 2023)
E1.SEASONS = FULL                                   # add_counts and the frames read these seasons
MARKETS = E1.ORDER
SIX = tuple(BL.MARKETS)
HEAD_MARKETS = ("pass_cmp", "tds", "pass_td", "pass_int", "long_rec", "long_rush", "long_cmp")
SIM_MARKETS = (*SIX, *HEAD_MARKETS)
EVENT = ("tds", "pass_td", "pass_int", "long_rec", "long_rush", "long_cmp")
EXPLORE = ROOT / "data" / "cache" / "allmodels"
BT = ROOT / "data" / "backtests"
RESULT, REPORT = BT / "props_all_models_test.json", ROOT / "docs" / "props_all_models_test.md"
DRY = "--dry" in sys.argv
OUT = Path("/tmp/allmodels_test_dry") if DRY else ROOT / "data" / "cache" / "allmodels_test"
DRY_MARKETS = ("pass_cmp", "rush_yds", "tds", "pass_rush_yds", "long_cmp")
BOOT, ALPHA = 200_000, 0.05
PASS_CMP_BASE = ("completions", "attempts", 15.0)

MH = ("constant_v1", "ridge_v1", "ridge_v2", "ridge_v3", "ridge_v3_int", "ridge_v2_open", "bias2", "win10", "w6", "wins",
      "xgb_v1", "xgb_v2", "xgb_v3", "xgb_v3_shallow", "xgb_v3_deep", "xgb_v3_huber", "xgb_v3_huber_35", "elo_v1",
      "kalman_gs_v1", "bayes_od_v1", "blend_rx2", "blend_rx3", "blend_rxe3", "blend_rx", "c4", "c5", "stack_v2",
      "stack_eq_v2", "oa", "mkt", "oa_mkt", "xgb_huber_oa", "blend_oa", "lgbm", "r_lgbm")
PROJ = ("P1 projection", "recalibrated projection")
HEADS = ("B-1.0 new heads", "B-1.1 new heads", "B-1.2 new heads")
ARMS = ("R-props-1", "CatBoost")
SIMS_ = ("prop simulator", "game simulator (team volume)", "game simulator (player by player)")
SLOW = {m: MARKETS for m in ("tabpfn_v2", "tft_v1", "c1", "c2", "c3", "c6", "r_tft", "r_lgbm_tft")}
SLOW.update({"T-props-1": tuple(m for m in MARKETS if m not in ("pass_att", "pass_yds", "rush_att", "rush_yds")),
             "T-props-2": tuple(m for m in MARKETS if m not in SIX),
             "TabICLv2": tuple(m for m in MARKETS if m != "rec_yds")})


B12_LIVE = ("pass_att", "pass_yds")                 # paper_rules.md amendment 2026-12-22: B-1.2 from 2026 week 16
# Models whose inputs include Engine B's active_share as B-1.0 and B-1.1 build it, from the players who went on to play.
WHO_PLAYED = ("B-1.0 new heads", "B-1.1 new heads", "B-G", "R-props-1", "CatBoost", "game simulator (player by player)")


def live_of(market: str) -> str | None:
    """The engine the trackers use for the market today."""
    if market in B12_LIVE:
        return "B-1.2"
    if market in SIX or market in TN.COMBOS:
        return "B-1.1"
    return "A-1.0" if market in EVENT else None


def planned() -> list[tuple[str, str, str, str]]:
    """Every test of the family: (model, market, comparator, 'now' or 'later')."""
    now = [(m, k) for m in (*MH, *PROJ, *ARMS) for k in MARKETS]
    now += [(m, k) for m in HEADS for k in HEAD_MARKETS]
    now += [("B-G", k) for k in MARKETS] + [("A-1.0", "pass_cmp")]
    now += [(m, k) for m in SIMS_ for k in SIM_MARKETS]
    later = [(m, k) for m, ks in SLOW.items() for k in ks]
    out = []
    for when, pairs in (("now", now), ("later", later)):
        for m, k in pairs:
            out.append((m, k, "baseline", when))
            if live_of(k):
                out.append((m, k, "live engine", when))
    return out


# ------------------------------------------------------------------------------------------ rows, scores, files

def markets_now(all_: tuple = MARKETS) -> tuple:
    return tuple(m for m in all_ if not DRY or m in DRY_MARKETS)


_frame = None


def frame() -> pl.DataFrame:
    global _frame
    if _frame is None:
        _frame = E1.add_counts(TN.frame(FULL))
    return _frame


def rows(market: str) -> pl.DataFrame:
    return pl.read_parquet(OUT / "rows" / f"{market}.parquet")


def truth(market: str, keys: pl.DataFrame) -> np.ndarray:
    """Outcome of each key row (0 in a dry run)."""
    j = keys.select("player_id", "game_id").join(rows(market).select("player_id", "game_id", "outcome"),
                                                  on=["player_id", "game_id"], how="left", maintain_order="left")
    assert j["outcome"].null_count() == 0, f"{market}: a scored row is not a test row"
    y = j["outcome"].to_numpy().astype(float)
    return np.zeros_like(y) if DRY else y


def cdf_score(market: str, cdf: np.ndarray, y: np.ndarray) -> np.ndarray:
    if market in AM.BINARY:
        return NT.log_loss(1 - cdf[:, 0], y > 0)
    return S.crps(cdf, y)


def scored(model: str, market: str, keys: pl.DataFrame, per: np.ndarray) -> pl.DataFrame:
    assert len(per) == keys.height and np.isfinite(per).all(), (model, market)
    return keys.select("player_id", "game_id").with_columns(pl.lit(model).alias("model"), pl.lit(market).alias("market"),
                                                            pl.Series("score", per))


def save(name: str, parts: list) -> None:
    f = OUT / "scores" / f"{name}.parquet"
    f.parent.mkdir(parents=True, exist_ok=True)
    assert DRY or not f.exists(), f"{f} exists: a stage is run once"
    pl.concat(parts).write_parquet(f)
    print(f"saved {f.name}: {sum(p.height for p in parts):,} scores", flush=True)


def keys_equal(a: pl.DataFrame, b: pl.DataFrame) -> bool:
    return a.select("player_id", "game_id").equals(b.select("player_id", "game_id"))


def stage_rows() -> None:
    (OUT / "rows").mkdir(parents=True, exist_ok=True)
    for m in MARKETS:
        d, y = E1.rows_of(frame(), m)
        keep = d.with_columns(pl.Series("outcome", y)).filter(pl.col("season").is_in(TEST))
        keep.select("player_id", "game_id", "season", "week", "position", "outcome").write_parquet(OUT / "rows" / f"{m}.parquet")
        old = d.filter(pl.col("season") <= 2023)
        assert keys_equal(old, pl.read_parquet(EXPLORE / f"{m}.parquet")), f"{m}: 2012-2023 rows differ from the explore run's"
        print(f"{m}: {keep.height:,} test rows", flush=True)


# ------------------------------------------------------------------------------------------ comparators

@contextmanager
def pass_cmp_baselines():
    """Test S's simple baselines extended to completions, for the duration of the block only."""
    BL.MARKETS["pass_cmp"] = PASS_CMP_BASE
    BL.B4["pass_cmp"] = ("attempts", "team_att", "team_att", "completions")
    try:
        yield
    finally:
        del BL.MARKETS["pass_cmp"], BL.B4["pass_cmp"]


def choose_baseline(market: str, fit: pl.DataFrame, tune: pl.DataFrame, kmax: int) -> dict:
    """Test S's rule: constants and sizes from 2018-2021, the baseline with the lowest CRPS on 2022-2023."""
    col = BL.MARKETS[market][0]
    const = BL.fit(fit, market)
    y, yt = fit[col].to_numpy().astype(float), tune[col].to_numpy().astype(float)
    size = {n: S.fit_nb_size(m, y) for n, m in BL.means(fit, market, const).items()}
    score = {n: float(S.crps(S.nb_cdf(m, size[n], kmax), yt).mean()) for n, m in BL.means(tune, market, const).items()}
    best = min(score, key=score.get)
    return {"chosen": best, "size": size[best], "constants": const, "tune_crps": score}


def pass_cmp_baseline(d: pl.DataFrame | None = None) -> dict:
    d = frame() if d is None else d
    part = lambda seasons: d.filter(pl.col("season").is_in(seasons) & BL.eligible(d, "pass_att") & pl.col("played"))
    with pass_cmp_baselines():
        return choose_baseline("pass_cmp", part((2018, 2019, 2020, 2021)), part(TUNE), AM.COUNT_KMAX["pass_cmp"])


def baseline_rows(market: str, d: pl.DataFrame) -> np.ndarray:
    """The frozen baseline's CDF for the rows of d."""
    import engine_b_tune as T
    if market in SIX:
        b = json.loads((BT / "engine_baselines.json").read_text())["markets"][market]
        ch = b["chosen"]
        return S.nb_cdf(BL.means(d, market, b["constants"])[ch], b["baselines"][ch]["size"], T.KMAX[market])
    if market == "pass_cmp":
        b = pass_cmp_baseline()
        with pass_cmp_baselines():
            return S.nb_cdf(BL.means(d, market, b["constants"])[b["chosen"]], b["size"], AM.COUNT_KMAX[market])
    b = json.loads((BT / "engine_test_new_baselines.json").read_text())[f"{'B' if market in TN.COMBOS else 'A'}|{market}"]
    return TN.baseline_cdf(d, market, b["chosen"], b["constants"])


def b11_runs():
    """Engine B-1.1's joint runs on 2024-2025, drawn as in its Test S."""
    import engine_b_events_explore as EV
    import engine_b_tune as T
    import engine_test_s_b as SB
    from nflbet.engine.challenger import joint as J, model as M
    assert M.VERSION == "B-1.1"
    P = EV.load_params("B-1.1")
    df = T.load(TEST)
    runs, _ = J.simulate(P, P["rho"], df, T.masks(df), SB.SIMS, np.random.default_rng(SB.SEED))
    return runs, df, T.masks(df)


def stage_base() -> None:
    parts = []
    n_frame = TN.frame(TEST)          # the eight new markets' baselines as Test N computed them: player history from 2023
    for m in MARKETS:
        source = frame() if m in SIX or m == "pass_cmp" else n_frame
        d = rows(m).select("player_id", "game_id").join(source, on=["player_id", "game_id"], how="left", maintain_order="left")
        assert d["season"].null_count() == 0, m
        cdf = baseline_rows(m, d)
        parts.append(scored("baseline", m, d, cdf_score(m, cdf, truth(m, d))))
    runs, df, masks = b11_runs()
    record = json.loads((BT / "engine_test_s_B-1.1.json").read_text())["markets"]
    for m in SIX:
        d = df.filter(pl.Series(masks[m]))
        y = d[BL.MARKETS[m][0]].to_numpy().astype(float)
        mine = float(S.crps_samples(runs[m], y).mean())                    # reproduces numbers already recorded in Test S
        base_d = d.select("player_id", "game_id").join(frame(), on=["player_id", "game_id"], how="left", maintain_order="left")
        theirs = float(S.crps(baseline_rows(m, base_d), y).mean())
        r = record[m]
        print(f"{m}: B-1.1 {mine:.4f} (Test S {r['engine_crps']:.4f}), baseline {theirs:.4f} (Test S {r['baseline_crps']:.4f}), "
              f"rows {d.height} (Test S {r['n']})", flush=True)
        assert d.height == r["n"] == rows(m).height and abs(mine - r["engine_crps"]) < 1e-3 and abs(theirs - r["baseline_crps"]) < 1e-3, m
        if m not in B12_LIVE:
            parts.append(scored("B-1.1 live", m, d, S.crps_samples(runs[m], truth(m, d))))
    old = pl.read_csv(TN.ROWS)
    for m in (*TN.COMBOS, *EVENT):
        e = "B" if m in TN.COMBOS else "A"
        t = old.filter((pl.col("engine") == e) & (pl.col("market") == m))
        d = rows(m).select("player_id", "game_id").join(t, on=["player_id", "game_id"], how="left", maintain_order="left")
        assert d["engine_score"].null_count() == 0 and t.height == d.height, f"{m}: rows differ from Test N's"
        same = rows(m).select("player_id", "game_id", "outcome").join(n_frame, on=["player_id", "game_id"], how="left",
                                                                        maintain_order="left")
        real = cdf_score(m, baseline_rows(m, same), same["outcome"].to_numpy().astype(float))        # already recorded
        gap = np.abs(real - d["baseline_score"].to_numpy())
        print(f"{m}: baseline as recorded in Test N, largest row difference {gap.max():.1e}", flush=True)
        assert gap.max() < 1e-6, f"{m}: baseline differs from Test N's"
        per = np.zeros(d.height) if DRY else d["engine_score"].to_numpy()
        parts.append(scored(f"{live_of(m)} live", m, d, per))
    save("base", parts)


def stage_base12() -> None:
    """Engine B-1.2, today's engine for passing attempts and yards, drawn as in its own Test S (no week 1 rows)."""
    if os.environ.get("ENGINE_B_VERSION") != "B-1.2":
        subprocess.run([sys.executable, *sys.argv], check=True, env={**os.environ, "ENGINE_B_VERSION": "B-1.2"})
        return
    import engine_b_events_explore as EV
    import engine_b_tune as T
    import engine_test_s_b as SB
    from nflbet.engine.challenger import joint as J, model as M
    assert M.VERSION == "B-1.2"
    P = EV.load_params("B-1.2")
    df = T.load(TEST)
    masks = T.masks(df)
    runs, _ = J.simulate(P, P["rho"], df, masks, SB.SIMS, np.random.default_rng(SB.SEED))
    # Test S recorded B-1.2 with week 1 in it; after amendment 2026-12-09 (2) it has none. The weeks 2-18 figures are
    # the ones recorded beside T-props-2's confirm run.
    record = json.loads((BT / "props_tabpfn_T-props-2_confirm.json").read_text())["markets"]
    parts = []
    for m in B12_LIVE:
        d = df.filter(pl.Series(masks[m]))
        got = float(S.crps_samples(runs[m], d[BL.MARKETS[m][0]].to_numpy().astype(float)).mean())     # already recorded
        n, want = record[m]["n"], record[m]["crps"]["B-1.2"]
        print(f"{m}: B-1.2 {got:.4f} (recorded {want:.4f}), rows {d.height} (recorded {n})", flush=True)
        assert d.height == n and abs(got - want) < 1e-3, m
        assert set(zip(d["player_id"], d["game_id"])) <= set(zip(rows(m)["player_id"], rows(m)["game_id"])), f"{m}: extra rows"
        print(f"{m}: {rows(m).height - d.height} test rows have no B-1.2 forecast (week 1, or not on its list)", flush=True)
        parts.append(scored("B-1.2 live", m, d, S.crps_samples(runs[m], truth(m, d))))
    save("base12", parts)


# ------------------------------------------------------------------------------------------ mean models

def wrapped(model: str, market: str, d: pl.DataFrame, v: np.ndarray, y: np.ndarray) -> pl.DataFrame:
    """Wrapper fitted on the model's forecasts of 2019 to the season before; scored on each test season."""
    season = d["season"].to_numpy()
    out = []
    for s in TEST:
        past = (season >= 2019) & (season < s)
        assert np.isfinite(v[past]).all() and np.isfinite(v[season == s]).all(), (model, market, s)
        w = AM.fit_wrapper(market, v[past], y[past])
        keys = d.filter(pl.col("season") == s)
        out.append(scored(model, market, keys, AM.score(market, w, v[season == s], truth(market, keys))))
    return pl.concat(out)


def tune_score(market: str, season: np.ndarray, v: np.ndarray, y: np.ndarray) -> float:
    per = np.full(len(y), np.nan)
    for s in TUNE:
        past = (season >= 2019) & (season < s)
        per[season == s] = AM.score(market, AM.fit_wrapper(market, v[past], y[past]), v[season == s], y[season == s])
    return float(per[np.isin(season, TUNE)].mean())


def ratings(market: str, d: pl.DataFrame, y: np.ndarray) -> dict:
    """elo_v1, kalman_gs_v1 and bayes_od_v1 at the settings chosen on 2019-2021."""
    import allmodels_explore2 as E2
    chosen = json.loads(E2.RATING_JSON.read_text())[market]
    sample = d.select("player_id", "game_id", "season", "position").with_columns(pl.Series("outcome", y))
    h, yh = E2.history(frame(), market, sample)
    at = sample.select("player_id", "game_id").join(h.select("player_id", "game_id").with_row_index("i"),
                                                     on=["player_id", "game_id"], how="left", maintain_order="left")["i"]
    assert at.null_count() == 0
    at = at.to_numpy()
    game, season, player, opp = (h[c].to_numpy() for c in ("game_id", "season", "player_id", "opponent"))
    week = season * 100 + h["week"].to_numpy()
    use, prior = np.ones(h.height, bool), E2.priors(h, sample)
    g = {n: chosen[n]["chosen"] for n in ("elo_v1", "kalman_gs_v1", "bayes_od_v1")}
    out = {"elo_v1": AM.elo_means(game, season, player, opp, yh, use, prior, *g["elo_v1"]),
           "kalman_gs_v1": AM.kalman_means(game, season, player, yh, use, prior, *g["kalman_gs_v1"], 1.0)[0],
           "bayes_od_v1": AM.bayes_means(week, player, opp, yh, use, prior, E2.CHOOSE[0] * 100, *g["bayes_od_v1"])}
    return {n: np.where(d["season"].to_numpy() >= E1.FORECAST[0], v[at], np.nan) for n, v in out.items()}


def stage_mh(inputs: str) -> None:
    import allmodels_explore2 as E2
    import allmodels_explore3 as E3
    games = pl.read_parquet(inputs)
    parts, kept = [], OUT / "mh"
    kept.mkdir(parents=True, exist_ok=True)
    main_names = ("oa", "mkt", "oa_mkt", "xgb_huber_oa", "blend_oa", "lgbm", "r_lgbm")
    for m in markets_now():
        t0 = time.time()
        d, y = E1.rows_of(frame(), m)
        X, season = E1.blocks(d, m, games), d["season"].to_numpy()
        cache = pl.read_parquet(EXPLORE / f"{m}.parquet")
        old = season <= 2023
        assert keys_equal(d.filter(pl.Series(old)), cache)
        preds = {n: np.full(d.height, np.nan) for n in MH if n != "xgb_v3_huber_35"}
        for n in preds:
            preds[n][old] = cache[n].to_numpy()
        again = E1.forecast(d, y, X, 2023)                      # known answer: today's code gives the explore numbers
        E1.FORECAST, keep = (2023,), E1.FORECAST
        try:
            again.update({n: v[season == 2023] for n, v in E3.forecasts(d, y, X, E3.MAIN).items() if n in main_names})
        finally:
            E1.FORECAST = keep
        for n in [n for n in again if n in preds and again[n] is not None]:
            gap = float(np.abs(again[n] - preds[n][season == 2023]).max())
            assert gap < 1e-3, f"{m} {n}: 2023 forecast differs from the explore run by {gap}"
        for s in TEST:
            te = season == s
            for n, v in E1.forecast(d, y, X, s).items():
                if v is not None:
                    preds[n][te] = v
            E1.FORECAST, keep = (s,), E1.FORECAST
            try:
                extra = E3.forecasts(d, y, X, E3.MAIN)
            finally:
                E1.FORECAST = keep
            for n in main_names:
                preds[n][te] = extra[n][te]
            preds["bias2"][te] = E1.bias2(d, y, preds["ridge_v3"], s)
        for n, v in ratings(m, d, y).items():
            done = old & (season >= 2019)
            assert np.allclose(v[done], preds[n][done], atol=1e-6), f"{m} {n}: ratings differ from the explore run"
            preds[n][~old] = v[~old]
        for n, names in E2.BLENDS.items():
            preds[n][~old] = np.mean([preds[p][~old] for p in names], axis=0)
        F = np.column_stack([preds[p] for p in E2.STACK])
        for s in TEST:
            past = (season >= 2019) & (season < s)
            preds["stack_v2"][season == s] = F[season == s] @ AM.simplex_weights(F[past], y[past])
        d.select("player_id", "game_id", "season").with_columns([pl.Series(n, v) for n, v in preds.items()]).write_parquet(kept / f"{m}.parquet")
        parts += [wrapped(n, m, d, v, y) for n, v in preds.items()]
        print(f"{m}: {len(preds)} models ({time.time() - t0:.0f} s)", flush=True)
    save("mh", parts)


def stage_mh35(inputs: str) -> None:
    import allmodels_explore3 as E3
    import xgboost
    assert xgboost.__version__ == "3.5.0", xgboost.__version__
    games = pl.read_parquet(inputs)
    parts = []
    for m in markets_now():
        t0 = time.time()
        d, y = E1.rows_of(frame(), m)
        X, season = E1.blocks(d, m, games), d["season"].to_numpy()
        cache = pl.read_parquet(EXPLORE / f"{m}.parquet")
        v = np.full(d.height, np.nan)
        v[season <= 2023] = cache["xgb_v3_huber_35"].to_numpy()
        for s in (2023, *TEST):
            tr, te = season < s, season == s
            got = AM.xgb(X["v3"][tr], y[tr], X["v3"][te], **E3.HUBER)
            if s == 2023:
                assert float(np.abs(got - v[te]).max()) < 1e-3, f"{m}: 2023 forecast differs from the explore run"
            else:
                v[te] = got
        parts.append(wrapped("xgb_v3_huber_35", m, d, v, y))
        print(f"{m} ({time.time() - t0:.0f} s)", flush=True)
    save("mh35", parts)


def stage_proj() -> None:
    import allmodels_projection as AP
    from nflbet.props import player_proj as PP
    recal = AP.usage([2012, 2013, *AP.RECAL_SEASONS]).filter(pl.col("season").is_in(AP.RECAL_SEASONS))
    params_r = PP.fit(recal)
    c = AP.recalibration_c(recal, params_r)
    print("recalibration c:", c, flush=True)
    by_season = {}
    for s in (*E1.FORECAST, *TEST):
        t = AP.usage([s - 2, s - 1, s])
        by_season[s] = (t.filter(pl.col("season") == s), PP.fit(t.filter(pl.col("season") == s - 1)), t.filter(pl.col("season") == s - 1))
    record = json.loads(AP.OUT_JSON.read_text())
    parts = []
    for m in markets_now():
        d, y = E1.rows_of(frame(), m)
        season = d["season"].to_numpy()
        preds = {n: np.full(d.height, np.nan) for n in PROJ}
        for s, (table, params, fit) in by_season.items():
            te = season == s
            r = d.filter(pl.col("season") == s).select("player_id", pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32), "position")
            preds["P1 projection"][te], _ = AP.forecast(r, table, fit, params, m)
            preds["recalibrated projection"][te], _ = AP.forecast(r, table, recal, params_r, m, c[m])
        for n, v in preds.items():
            got = tune_score(m, season, v, y)
            assert abs(got - record[m][n]) < 1e-3, f"{m} {n}: 2022-23 score {got} differs from the recorded {record[m][n]}"
            parts.append(wrapped(n, m, d, v, y))
        print(f"{m}: done", flush=True)
    save("proj", parts)


# ------------------------------------------------------------------------------------------ Engine B heads, B-G, ridge, CatBoost

def engine_frame(version: str) -> pl.DataFrame:
    import engine_b_events_explore as EV
    EV.SCORED = (*TUNE, *TEST)
    return EV.frame(version)


def head_cdf_or_runs(P: dict, df: pl.DataFrame, market: str, chosen: str, new: pl.DataFrame) -> tuple[str, np.ndarray]:
    """One new head for the rows `new`: fitted on 2018-2021 (yard tails on the 2022-2023 rows, frozen there)."""
    import engine_b_events_explore as EV
    from nflbet.engine.challenger import counts as C, design as D, model as M, yardage as Y
    i = EV.NEW.index(market)
    if market == "pass_cmp":
        fit = df.filter(pl.Series(M.sample(df, "pass_att")) & pl.col("season").is_in(EV.FIT))
        return "cdf", np.cumsum(EV.completions(M, P, C, fit, new), axis=1)
    fit = df.filter(pl.Series(EV.fit_rows(M, df, market)))
    X, Xn = EV.inputs(M, P, fit, market), EV.inputs(M, P, new, market)
    yf = fit[f"y_{market}"].to_numpy().astype(float)
    if market in EV.COUNTS:
        vol = EV.VOLS[market][-1]
        pmf = EV.count_heads(C, D, X, yf, fit["position"].to_numpy(), D.instability(fit, vol), Xn, new["position"].to_numpy(),
                             D.instability(new, vol), AM.COUNT_KMAX[market])[chosen]
        return "cdf", np.cumsum(pmf, axis=1)
    tune, yt = E1.rows_of(df.filter(pl.col("season").is_in(TUNE)), market)
    rng = np.random.default_rng([EV.SEED, i])
    return "runs", EV.yard_heads(C, D, Y, X, yf, EV.inputs(M, P, tune, market), yt, Xn, rng)[chosen]


def dist_score(market: str, kind: str, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    return cdf_score(market, x, y) if kind == "cdf" else NT.score_samples(market, x, y)


def heads(model: str, P: dict, df: pl.DataFrame, record: dict) -> list:
    import engine_b_events_explore as EV
    parts = []
    for m in markets_now(HEAD_MARKETS):
        chosen = record[m]["chosen"]
        tune, yt = E1.rows_of(df.filter(pl.col("season").is_in(TUNE)), m)
        kind, x = head_cdf_or_runs(P, df, m, chosen, tune)                                    # known answer
        got = float((EV.count_score(m, np.diff(x, prepend=0, axis=1), yt) if kind == "cdf" else NT.score_samples(m, x, yt)).mean())
        assert abs(got - record[m]["score"]) < 0.001 * record[m]["score"], f"{model} {m}: 2022-23 score {got}, recorded {record[m]['score']}"
        d, _ = E1.rows_of(df.filter(pl.col("season").is_in(TEST)), m)
        assert set(zip(d["player_id"], d["game_id"])) == set(zip(rows(m)["player_id"], rows(m)["game_id"])), f"{model} {m}: rows"
        parts.append(scored(model, m, d, dist_score(m, *head_cdf_or_runs(P, df, m, chosen, d), truth(m, d))))
        print(f"{model} {m}: 2022-23 reproduced ({got:.4f}), {d.height} test rows", flush=True)
    return parts


def stage_heads(version: str) -> None:
    import engine_b_events_explore as EV
    if version == "B-1.2" and os.environ.get("ENGINE_B_VERSION") != version:
        subprocess.run([sys.executable, *sys.argv], check=True, env={**os.environ, "ENGINE_B_VERSION": version})
        return
    from nflbet.engine.challenger import model as M
    assert M.VERSION == ("B-1.2" if version == "B-1.2" else "B-1.1")
    record = json.loads(EV.OUT_JSON.read_text())[version]
    save(f"heads_{version}", heads(f"{version} new heads", EV.load_params(version), engine_frame(version), record))


def stage_bg() -> None:
    import engine_b_tune as T
    import engine_bg_events_explore as BG
    import engine_b_events_explore as EV
    import engine_test_s_b as SB
    from nflbet.engine import forecast as FO
    from nflbet.engine.challenger import joint as J, model as M
    fc = pl.read_csv(BT / "game_ridge_v2_forecasts_2018_2025.csv")
    BG.with_game_columns()
    P = M.fit(BG.attach(T.load(T.FIT), fc))
    df = BG.attach(engine_frame("B-1.1"), fc)
    parts = heads("B-G", P, df, json.loads(BG.OUT_JSON.read_text())["B-G"])
    tune = BG.attach(T.load(TUNE), fc)
    P = M.fit_tails(P, tune)
    record = json.loads((BT / "props_game_ridge_explore.json").read_text())["main"]
    test = BG.attach(T.load(TEST), fc)
    assert float(test["g_total"].is_null().mean()) < 0.02, "too many rows without a game forecast"
    for i, m in enumerate(SIX):
        if DRY and m not in DRY_MARKETS:
            continue
        col = BL.MARKETS[m][0]
        d = tune.filter(pl.Series(M.sample(tune, m)))
        x = M.simulate(P, d, m, 4000, np.random.default_rng([1, i]))
        got = float(S.crps_samples(x, d[col].to_numpy()).mean())
        print(f"B-G {m}: 2022-23 {got:.4f}, recorded {record[m]['crps_bg']:.4f}", flush=True)
        assert abs(got - record[m]["crps_bg"]) < 0.002 * record[m]["crps_bg"], m
        d = test.filter(pl.Series(M.sample(test, m)))
        x = M.simulate(P, d, m, 4000, np.random.default_rng([1, i]))
        parts.append(scored("B-G", m, d, S.crps_samples(x, truth(m, d))))
    rho = EV.load_params("B-1.1")["rho"]                  # the combined markets: B-G's margins, B-1.1's frozen correlations
    masks = T.masks(test)
    runs, _ = J.simulate(P, rho, test, masks, SB.SIMS, np.random.default_rng(SB.SEED))
    for m in markets_now(TN.COMBOS):
        sub, arr = FO.combine(test, masks, runs, m)
        j = rows(m).select("player_id", "game_id").join(sub.select("player_id", "game_id").with_row_index("r"),
                                                        on=["player_id", "game_id"], how="left", maintain_order="left")
        assert j["r"].null_count() == 0, f"B-G has no runs for some {m} rows"
        parts.append(scored("B-G", m, j, NT.score_samples(m, arr[j["r"].to_numpy()], truth(m, j))))
    save("bg", parts)


def stage_cmp_a() -> None:
    """Engine A-1.0's completions, from the same seeded runs as its Test N (scripts/engine_test_new.py run_a)."""
    import engine_a_events as AE
    P = TN.load_params()
    a, ev = P["engine_A-1.0_params.pkl.gz"], P["engine_A-1.0_events_params.pkl.gz"]
    sums, ptab = TN.EVT.tables(a["pools"], ev["flags"], seed=0)
    hist = AE.hist_table(list(TEST))
    df = TN.frame(TEST).with_row_index("_i")
    want = rows("pass_cmp").select("player_id", "game_id")
    mask = df.join(want.with_columns(pl.lit(True).alias("w")), on=["player_id", "game_id"], how="left",
                   maintain_order="left")["w"].fill_null(False).to_numpy()
    at, runs_c, runs_a = [], [], []
    for (gid,), game in df.group_by(["game_id"], maintain_order=True):
        sides = [r for _, r in game.group_by(["team"], maintain_order=True)]
        seed = int.from_bytes(str(gid).encode(), "little") % (2 ** 32)
        rng, ev_rng = np.random.default_rng([0, seed]), np.random.default_rng([1, seed])
        index = TN.VENV.draw_index(a["P"]["env"], TN.SIMS, rng)
        for side, r in enumerate(sides):
            res = TN.EVT.simulate(a["P"], ev["EV"], sums, ptab, r.drop("_i"), hist, TN.SIMS, rng, ev_rng, index, side)
            i = r["_i"].to_numpy()
            keep = mask[i]
            if keep.any():
                at.append(i[keep])
                runs_c.append(res[1]["completions"][keep])
                runs_a.append(res[1]["attempts"][keep])
    at = np.concatenate(at)
    d = df[at.tolist()]
    assert d.height == rows("pass_cmp").height
    att = d.select("player_id", "game_id").join(frame().select("player_id", "game_id", "attempts"), on=["player_id", "game_id"],
                                                how="left", maintain_order="left")["attempts"]
    got = float(S.crps_samples(np.concatenate(runs_a), att.to_numpy()).mean())
    rec = json.loads((BT / "engine_test_s_A-1.0.json").read_text())["markets"]["pass_att"]
    print(f"known answer, attempts CRPS: {got:.4f} (Test S recorded {rec['engine_crps']:.4f}, other random draws)", flush=True)
    assert abs(got - rec["engine_crps"]) < 0.02 * rec["engine_crps"]
    save("cmp_a", [scored("A-1.0", "pass_cmp", d, S.crps_samples(np.concatenate(runs_c), truth("pass_cmp", d)))])


def stage_arms(model: str) -> None:
    import arms_events_explore as AE
    import engine_b_events_explore as EV
    import engine_b_tune as T
    from nflbet.engine.challenger import design as D, model as M
    df = engine_frame("B-1.1")
    fit6 = T.load(T.FIT)
    tune6, test6 = T.load(TUNE), T.load(TEST)
    if model == "R-props-1":
        record = {m: v["crps"]["R-props-1"] for m, v in json.loads((BT / "props_ridge_tabpfn_explore.json").read_text())["markets"].items()}
    else:
        record = None
    parts = []
    for m in markets_now():
        t0 = time.time()
        if m in SIX:
            prep = lambda f: (f.filter(pl.Series(BL.eligible(f, m).to_numpy() & f["played"].to_numpy())))
            fit, tune, d = prep(fit6), prep(tune6), prep(test6)
            X = lambda f: D.matrix(f, M.VOLUME[m], False)[0]
            col, kmax = BL.MARKETS[m][0], T.KMAX[m]
        else:
            fit = df.filter(pl.Series(AE.fit_rows(df, m, False)))
            tune, _ = E1.rows_of(df.filter(pl.col("season").is_in(TUNE)), m)
            d, _ = E1.rows_of(df.filter(pl.col("season").is_in(TEST)), m)
            X = lambda f: AE.inputs(f, m, False)
            col, kmax = AE.outcome(m), AE.KMAX[m]
        yf = fit[col].to_numpy().astype(float)
        Xt, Xd = X(tune), X(d)
        cdf = AE.forecast(model, X(fit), yf, fit["season"].to_numpy(), np.vstack([Xt, Xd]), kmax)
        got = float(cdf_score(m, cdf[:len(Xt)], tune[col].to_numpy().astype(float)).mean())
        want = None
        if m not in SIX:
            want = json.loads((EXPLORE / "arms" / f"{model}_{m}.json").read_text())["score"]
        elif record:
            want = record[m]
        elif model == "CatBoost":
            want = json.loads((BT / "props_bakeoff.json").read_text())["markets"][m]["crps"]["C-props-1"]
        print(f"{model} {m}: 2022-23 {got:.4f}, recorded {want:.4f} ({time.time() - t0:.0f} s)", flush=True)
        assert abs(got - want) < 0.002 * want, f"{model} {m}: does not reproduce"
        parts.append(scored(model, m, d, cdf_score(m, cdf[len(Xt):], truth(m, d))))
    save(f"arms_{model}", parts)


# ------------------------------------------------------------------------------------------ simulators (2025)

def stage_sims(cache: str) -> None:
    import engine_test_new2 as N2
    import gamesim_players as GPL
    import gamesim_props_dist as GD
    import sim_events as SE
    from nflbet.gamesim import players as PL, props as GP
    from nflbet.gamesim.teams import FRANCHISE
    from nflbet.props import sim as PS
    want = {}                                                       # (player_id, week) -> {market: (game_id)}
    for m in SIM_MARKETS:
        for p, g, w in rows(m).filter(pl.col("season") == 2025).select("player_id", "game_id", "week").iter_rows():
            want.setdefault((p, w), {})[m] = g
    sim = PS.Simulator(fit_season=2024, seasons=[2023, 2024, 2025])
    stats = SE.td_stats([2024, 2025])
    k = json.loads(SE.CONFIG.read_text())["chosen_k"]
    by_k = {v: SE.rates(stats, 2024, v) for v in set(k.values())}
    fit24 = {pos[0]: g for pos, g in stats.filter(pl.col("season") == 2024).group_by("pos")}
    fallbacks = []

    def rates_of(pid, week, pos):
        key = (pid, 2025, week)
        if key in by_k[k["rush"]]:
            return {n: by_k[v][key][n] for n, v in k.items()}
        fallbacks.append(key)                       # no stat row that week: the same formula on his earlier games
        h = (stats.filter((pl.col("player_id") == pid) & ((pl.col("season") < 2025) | (pl.col("week") < week)))
             .sort("season", "week").tail(PS.ROLL))
        g = fit24[pos]
        return {n: float((h[a].sum() + k[n] * g[a].sum() / max(g[b].sum(), 1.0)) / (h[b].sum() + k[n]))
                for n, (a, b) in SE.RATES.items()}

    store = {n: {m: {} for m in SIM_MARKETS} for n in SIMS_}

    def keep(name, key, smp):
        for m in want.get(key, {}):
            if m in smp:
                store[name][m][key] = np.asarray(smp[m], float)

    inputs = list(PS.inputs(sim.pg, sim.sched, 2025, sim.pos_mean, sim.dfac).iter_rows(named=True))
    rng, erng = np.random.default_rng(11), np.random.default_rng([20261222, 2])
    for r in inputs:
        key = (r["player_id"], r["week"])
        if key not in want:
            continue
        smp = PS.simulate_row(r, sim.vol, sim.pools, rng, w=sim.w)
        smp.update(SE.add_events(smp, r, rates_of(*key, r["pos"]), sim.pools, erng))
        keep(SIMS_[0], key, smp)
    size = json.loads((BT / "gamesim_props_dist.json").read_text())["chosen"]
    out, att, car = GD.volumes(cache)
    idx = {}
    for i, (s, w, h, a) in enumerate(zip(out["season"], out["week"], out["home_team"], out["away_team"])):
        idx[(s, w, h)], idx[(s, w, a)] = (i, 0), (i, 1)
    rng, erng = np.random.default_rng(31), np.random.default_rng([20261222, 3])
    for r in inputs:
        key = (r["player_id"], r["week"])
        gi = idx.get((2025, r["week"], FRANCHISE.get(r["team"], r["team"])))
        if key not in want or gi is None:
            continue
        smp = GP.simulate_row_vol(r, att[gi[0], :, gi[1]], car[gi[0], :, gi[1]], sim.pools, rng, "nb", size)
        smp.update(SE.add_events(smp, r, rates_of(*key, r["pos"]), sim.pools, erng))
        keep(SIMS_[1], key, smp)
    c = json.loads((BT / "gamesim_players_c.json").read_text())["chosen"]
    St = GPL.setup(cache, [2025])
    g, res, pairs, _, _ = GPL.run(St, 2025, 10000, float(c), seed=505)
    gidx = {}
    for i, (w, h, a) in enumerate(zip(g["week"], g["home_team"], g["away_team"])):
        gidx[(w, h)], gidx[(w, a)] = (i, 0), (i, 1)
    team = {(r["player_id"], r["week"]): FRANCHISE.get(r["team"], r["team"]) for r in St["rows"].iter_rows(named=True)}
    for key in want:
        gi = gidx.get((key[1], team.get(key)))
        if gi is None:
            continue
        smp = PL.player_samples(res[gi[0]], pairs[gi[0]], gi[1], key[0])
        ev = SE.play_events(res[gi[0]], pairs[gi[0]], gi[1], key[0])
        smp.update(ev)
        keep(SIMS_[2], key, smp)
    parts = []
    for name in SIMS_:
        for m in markets_now(SIM_MARKETS):
            have = store[name][m]
            total = rows(m).filter(pl.col("season") == 2025)
            d = total.filter(pl.Series([(p, w) in have for p, w in total.select("player_id", "week").iter_rows()], dtype=pl.Boolean))
            y = truth(m, d)
            per = np.array([NT.score_samples(m, have[(p, w)][None, :], y[i:i + 1])[0]
                            for i, (p, w) in enumerate(d.select("player_id", "week").iter_rows())])
            parts.append(scored(name, m, d, per))
            print(f"{name} {m}: {d.height} of {total.height} rows", flush=True)
    print(f"rates built from earlier games for {len(fallbacks)} player-weeks without a stat row", flush=True)
    save("sims", parts)


# ------------------------------------------------------------------------------------------ statistics

_picks: dict = {}


def boot(diff: np.ndarray, week: np.ndarray) -> tuple[float, float, float]:
    """(two-sided p, 2.5% and 97.5% of the resampled means), resampling whole weeks."""
    ids, inv = np.unique(week, return_inverse=True)
    sums, counts = np.bincount(inv, weights=diff), np.bincount(inv).astype(float)
    if len(ids) not in _picks:
        _picks[len(ids)] = np.random.default_rng(0).integers(0, len(ids), size=(BOOT, len(ids)))
    pick = _picks[len(ids)]
    m = sums[pick].sum(axis=1) / counts[pick].sum(axis=1)
    p = min(1.0, 2 * (min((m <= 0).sum(), (m >= 0).sum()) + 1) / (BOOT + 1))
    lo, hi = np.quantile(m, [0.025, 0.975])
    return float(p), float(lo), float(hi)


def holm(p: dict, family: int, alpha: float = ALPHA) -> set:
    """Holm's rejections when the family has `family` tests and those not in p are not run yet (counted as p = 1)."""
    assert family >= len(p)
    out = set()
    for i, key in enumerate(sorted(p, key=p.get)):
        if p[key] > alpha / (family - i):
            break
        out.add(key)
    return out


def stage_report() -> None:
    assert DRY or not RESULT.exists(), "the result exists: the report is written once"
    plan = planned()
    scores = pl.concat([pl.read_parquet(f) for f in sorted((OUT / "scores").glob("*.parquet"))])
    assert scores.select("model", "market", "player_id", "game_id").is_unique().all()
    weeks = {m: rows(m).select("player_id", "game_id", (pl.col("season") * 100 + pl.col("week")).alias("week")) for m in markets_now()}
    table = {(k[0], k[1]): g.select("player_id", "game_id", "score") for k, g in scores.group_by(["model", "market"])}
    res, p = {}, {}
    for model, m, comp, when in plan:
        if when == "later" or m not in weeks or (DRY and (model, m) not in table):
            continue
        other = "baseline" if comp == "baseline" else f"{live_of(m)} live"
        mine = table[(model, m)]
        if other == "B-1.2 live":                       # B-1.2 has no week 1 game and only players on its list
            mine = mine.join(table[(other, m)], on=["player_id", "game_id"], how="semi")
        j = mine.join(table[(other, m)].rename({"score": "other"}), on=["player_id", "game_id"], how="inner").join(
            weeks[m], on=["player_id", "game_id"], how="inner")
        assert j.height == mine.height, (model, m, comp)
        diff = (j["score"] - j["other"]).to_numpy()
        pv, lo, hi = boot(diff, j["week"].to_numpy())
        key = f"{model}|{m}|{comp}"
        p[key] = pv
        res[key] = {"model": model, "market": m, "against": comp, "rows": j.height, "weeks": int(j["week"].n_unique()),
                    "score": float(j["score"].mean()), "other": float(j["other"].mean()), "diff": float(diff.mean()),
                    "interval95": [lo, hi], "p": pv}
    missing = [(a, b, c) for a, b, c, w in plan if w == "now" and f"{a}|{b}|{c}" not in res]
    assert DRY or not missing, f"planned tests without scores: {missing[:5]}"
    rejected = holm(p, len(plan))
    for key, r in res.items():
        r["verdict"] = "NOT SHOWN" if key not in rejected else "PASS" if r["diff"] < 0 else "WORSE"
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    out = {"commit": head, "family": len(plan), "run_now": len(res), "bootstrap": BOOT, "alpha": ALPHA, "tests": res}
    result, report = (OUT / "result.json", OUT / "report.md") if DRY else (RESULT, REPORT)
    result.write_text(json.dumps(out, indent=1) + "\n")
    report.write_text(markdown(out))
    n = {v: sum(r["verdict"] == v for r in res.values()) for v in ("PASS", "WORSE", "NOT SHOWN")}
    print(f"{len(res)} of {len(plan)} planned tests run: {n}", flush=True)


def markdown(out: dict) -> str:
    res = out["tests"]
    L = ["# Every fast model on every player-prop market, 2024-2025", "",
         "Rules: `docs/props_all_models_test_preregistration.md`. Written by `scripts/allmodels_test.py report`. No price is used.",
         f"Score: log loss for anytime touchdown, CRPS for every other market; lower is better. Holm over {out['family']:,} tests "
         f"({out['run_now']:,} run now, the slow models' are counted but not run), {out['alpha']} two-sided, "
         f"{out['bootstrap']:,} week-clustered resamples.",
         "PASS: the model's score is lower and the difference survives Holm. WORSE: higher and survives. NOT SHOWN: neither.",
         "† One of the model's inputs is built from which players went on to play, which a forecast does not know.", ""]
    for m in MARKETS:
        mine = [r for r in res.values() if r["market"] == m]
        if not mine:
            continue
        by = {}
        for r in mine:
            by.setdefault(r["model"], {})[r["against"]] = r
        live = live_of(m)
        note = (" B-1.2 forecasts no week 1 game and only players on its list, so that comparison has fewer rows. Its difference is taken on those rows, so it is not the gap between the two scores shown." if live == "B-1.2" else
                " B-1.1 has the † input too." if live == "B-1.1" else "")
        L += [f"## {m}", "", f"Comparators: the frozen simple baseline" + (f" and Engine {live} (live today).{note}" if live else " (no engine is live for this market)."), "",
              "| Model | Rows | Score | Baseline | Difference (95%) | Verdict |" + (f" {live} | Difference (95%) | Verdict |" if live else ""),
              "|---|---|---|---|---|---|" + ("---|---|---|" if live else "")]
        for name, r in sorted(by.items(), key=lambda t: t[1]["baseline"]["diff"] / max(t[1]["baseline"]["other"], 1e-9)):
            def cell(x):
                return f"{x['other']:.4f} | {x['diff']:+.4f} ({x['interval95'][0]:+.4f} to {x['interval95'][1]:+.4f}) | {x['verdict']}"
            b = r["baseline"]
            L.append(f"| {name}{' (2025 only)' if b['weeks'] <= 18 else ''}{' †' if name in WHO_PLAYED else ''} | {b['rows']:,} | {b['score']:.4f} | {cell(b)} |"
                     + (f" {cell(r['live engine'])} |" if live else ""))
        L.append("")
    return "\n".join(L) + "\n"


def stage_power() -> None:
    """Smallest detectable difference (80% power) at the first Holm step, from ridge_v3's 2022-2023 rows."""
    M_ = len(planned())
    level = ALPHA / M_
    d = E1.add_counts(TN.frame(tuple(range(2012, 2024))))
    out = {}
    for m in MARKETS:
        c = pl.read_parquet(EXPLORE / f"{m}.parquet")
        season, y, v = c["season"].to_numpy(), c["outcome"].to_numpy().astype(float), c["ridge_v3"].to_numpy()
        per = np.full(c.height, np.nan)
        for s in TUNE:
            past = (season >= 2019) & (season < s)
            per[season == s] = AM.score(m, AM.fit_wrapper(m, v[past], y[past]), v[season == s], y[season == s])
        use = np.isin(season, TUNE)
        t = c.filter(pl.Series(use)).select("player_id", "game_id", "season", "week")
        rowsm = t.select("player_id", "game_id").join(d, on=["player_id", "game_id"], how="left", maintain_order="left")
        if m == "pass_cmp":
            b = pass_cmp_baseline(d)
            with pass_cmp_baselines():
                cdf = S.nb_cdf(BL.means(rowsm, m, b["constants"])[b["chosen"]], b["size"], AM.COUNT_KMAX[m])
        else:
            cdf = baseline_rows(m, rowsm)
        base = cdf_score(m, cdf, y[use])
        week = (t["season"] * 100 + t["week"]).to_numpy()
        diff = per[use] - base
        out[m] = {"baseline": float(base.mean()), "ridge_v3": float(per[use].mean()),
                  "detectable": NT.mde(diff, week, level), "detectable_at_0.05": NT.mde(diff, week, ALPHA)}
        print(f"| {m} | {out[m]['baseline']:.4f} | {out[m]['detectable']:.4f} | {100 * out[m]['detectable'] / out[m]['baseline']:.1f}% | "
              f"{out[m]['detectable_at_0.05']:.4f} |", flush=True)
    print(f"family {M_}, first Holm level {level:.2e}, smallest possible p {2 / (BOOT + 1):.2e}")


def main() -> int:
    args = [a for a in sys.argv[1:] if a != "--dry"]
    if not args:
        print(__doc__)
        return 2
    stage, rest = args[0], args[1:]
    if not DRY and stage != "power":
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "scripts", "src", "docs", "data/backtests", "tests", "config"],
                               capture_output=True, text=True, cwd=ROOT).stdout.strip()        # new files count too
        if dirty or RESULT.exists():
            print(f"REFUSED: result exists={RESULT.exists()}, uncommitted changes={bool(dirty)}")
            return 1
    {"rows": stage_rows, "base": stage_base, "base12": stage_base12, "mh": stage_mh, "mh35": stage_mh35, "proj": stage_proj, "heads": stage_heads,
     "bg": stage_bg, "cmp_a": stage_cmp_a, "arms": stage_arms, "sims": stage_sims, "report": stage_report,
     "power": stage_power}[stage](*rest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
