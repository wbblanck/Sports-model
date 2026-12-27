"""The quicker prop models with, without and with shuffled target depth and red-zone columns
(docs/props_newinputs_preregistration.md). No price is read.

  python scripts/props_newinputs_fast.py mh|h35|b11|b12|bg|rp|cb without|with|shuffled [market ...]

mh runs under xgboost 3.4.1 (PYTHONPATH=/tmp/xgb341:src:scripts), which made the saved forecasts; h35 (xgb_v3_huber_35)
runs under 3.5.0, as its saved run did.

Each market's per-row scores of 2022-2025 are saved once to data/cache/newinputs_scores/ (resumable).

SIDES=1 reruns the same forecasts and saves each model's chance of going over DraftKings' line (amendment 1) to
data/cache/newinputs_sides/. Run b11, b12 and bg with OMP_NUM_THREADS=1: on more threads their simulations draw differently."""
from __future__ import annotations

import os
import sys
if len(sys.argv) > 1 and sys.argv[1] == "b12":
    os.environ["ENGINE_B_VERSION"] = "B-1.2"                    # must be set before the engine is imported

import json
import time
import warnings

import numpy as np
import polars as pl

import newinputs as NI

warnings.filterwarnings("ignore")
EXTRA = "data/cache/newinputs.parquet"
SAVED = "/mnt/project-files/all_models_cache_2026-12-22/test"
GAMES = "/mnt/project-files/all_models_cache_2026-12-22/mh_game_inputs_2025.parquet"
SCORED = (2022, 2023, 2024, 2025)


def table(arm: str) -> pl.DataFrame:
    extra = pl.read_parquet(EXTRA)
    if arm == "with":
        return extra
    season = extra["game_id"].str.slice(0, 4).to_numpy()
    values, rng = extra.select(NI.NAMES).to_numpy().copy(), np.random.default_rng(0)
    for s in np.unique(season):
        at = np.flatnonzero(season == s)
        values[at] = values[rng.permutation(at)]                      # whole rows move together, within a season
    return extra.with_columns([pl.Series(n, values[:, j]) for j, n in enumerate(NI.NAMES)])


SIDES = os.environ.get("SIDES") == "1"
KEEP: dict | None = None
_chances: dict = {}
_lines = None


def record(model, market, keys, kind, x) -> None:
    """x: a [rows, k] cdf ("cdf") or [rows, sims] draws ("runs"). Kept for the rows that have a line."""
    global _lines
    import newinputs_sides as NS
    if _lines is None:
        _lines = NS.lines()
    j = keys.select("player_id", "game_id").with_row_index("_i").join(
        _lines.filter(pl.col("market") == market), on=["player_id", "game_id"], how="inner")
    if not j.height:
        return
    at, line = j["_i"].to_numpy(), j["line"].to_numpy()
    p = NS.chances_from_cdf(x[at], line) if kind == "cdf" else (x[at] > line[:, None]).mean(1)
    _chances.setdefault((model, market), []).append((j.select("player_id", "game_id"), p))


def part(model, market, keys, per, dist=None) -> pl.DataFrame:
    assert len(per) == keys.height and np.isfinite(per).all(), (model, market)
    if SIDES and dist is not None:
        record(model, market, keys, *dist)
    return keys.select("player_id", "game_id").with_columns(pl.lit(model).alias("model"), pl.lit(market).alias("market"),
                                                            pl.Series("score", np.asarray(per, float)))


# ------------------------------------------------------------------------------------------ Market Hawk models

def dist_of(market: str, w: dict, mean: np.ndarray):
    """The distribution allmodels_lib.score puts around each forecast."""
    import allmodels_lib as AM
    from nflbet.engine import scoring as S
    mean = np.asarray(mean, float)
    if market in AM.COUNT_KMAX:
        return "cdf", S.nb_cdf(np.maximum(mean, 1e-3), w["size"], AM.COUNT_KMAX[market])
    return "runs", mean[:, None] + w["q"][np.searchsorted(w["edges"], mean, side="right")]


def mh(market: str, arm: str) -> list:
    import allmodels_explore as E1
    import allmodels_explore2 as E2
    import allmodels_explore3 as E3
    import allmodels_lib as AM
    import allmodels_test as AT
    d, y = E1.rows_of(AT.frame(), market)
    X, season = E1.blocks(d, market, pl.read_parquet(GAMES)), d["season"].to_numpy()
    saved = d.select("player_id", "game_id").join(pl.read_parquet(f"{SAVED}/mh/{market}.parquet"), on=["player_id", "game_id"],
                                                  how="left", maintain_order="left")
    used = season >= 2019
    fitted = [n for n in AT.MH if n not in ("constant_v1", "elo_v1", "kalman_gs_v1", "bayes_od_v1", "stack_v2", *E2.BLENDS,
                                            "blend_oa", "r_lgbm", "xgb_v3_huber_35")]
    preds = {n: np.full(d.height, np.nan) for n in (*fitted, "blend_oa", "r_lgbm")}
    keep = E1.FORECAST
    for s in range(2019, 2026):
        te = season == s
        for n, v in E1.forecast(d, y, X, s).items():
            if v is not None and n in preds:
                preds[n][te] = v
        E1.FORECAST = (s,)
        try:
            extra = E3.forecasts(d, y, X, E3.MAIN)
        finally:
            E1.FORECAST = keep
        for n in E3.MAIN:
            preds[n][te] = extra[n][te]
        preds["bias2"][te] = E1.bias2(d, y, preds["ridge_v3"], s)
    if arm == "without":                                              # known answer: the saved forecasts
        gaps = {n: float(np.nanmax(np.abs(preds[n][used] - saved[n].to_numpy()[used]) / (1 + np.abs(y[used]).mean()))) for n in preds if n in saved.columns}
        worst = max(gaps, key=gaps.get)
        print(f"  {market}: largest gap to the saved forecasts {gaps[worst]:.2e} of a typical value ({worst})", flush=True)
    for n in ("elo_v1", "kalman_gs_v1"):                              # no inputs: the saved forecasts
        preds[n] = saved[n].to_numpy().astype(float)
        assert np.isfinite(preds[n][used]).all(), (market, n)
    for n, parts in E2.BLENDS.items():
        preds[n] = np.mean([preds[p] for p in parts], axis=0)
    F = np.column_stack([preds[p] for p in E2.STACK])
    preds["stack_v2"] = np.full(d.height, np.nan)
    preds["stack_v2"][season == 2019] = F[season == 2019].mean(axis=1)
    for s in range(2020, 2026):
        past = (season >= 2019) & (season < s)
        preds["stack_v2"][season == s] = F[season == s] @ AM.simplex_weights(F[past], y[past])
    if KEEP is not None:                                             # the forecasts themselves, for scripts/newinputs_week.py
        KEEP[market] = (d.select("player_id", "game_id"), preds)
        return []
    out = []
    for n, v in preds.items():
        if n in ("elo_v1", "kalman_gs_v1"):
            continue
        for s in SCORED:
            past = (season >= 2019) & (season < s)
            w = AM.fit_wrapper(market, v[past], y[past])
            out.append(part(n, market, d.filter(pl.col("season") == s), AM.score(market, w, v[season == s], y[season == s]),
                            dist_of(market, w, v[season == s]) if SIDES else None))
    return out


def h35(market: str, arm: str) -> list:
    import allmodels_explore as E1
    import allmodels_explore3 as E3
    import allmodels_lib as AM
    import allmodels_test as AT
    d, y = E1.rows_of(AT.frame(), market)
    X, season = E1.blocks(d, market, pl.read_parquet(GAMES)), d["season"].to_numpy()
    v = np.full(d.height, np.nan)
    for s in range(2019, 2026):
        v[season == s] = AM.xgb(X["v3"][season < s], y[season < s], X["v3"][season == s], **E3.HUBER)
    if KEEP is not None:
        KEEP[market] = (d.select("player_id", "game_id"), {"xgb_v3_huber_35": v})
        return []
    out = []
    for s in SCORED:
        past = (season >= 2019) & (season < s)
        w = AM.fit_wrapper(market, v[past], y[past])
        out.append(part("xgb_v3_huber_35", market, d.filter(pl.col("season") == s), AM.score(market, w, v[season == s], y[season == s]),
                        dist_of(market, w, v[season == s]) if SIDES else None))
    return out


# ------------------------------------------------------------------------------------------ Engine B, B-G

_engine = {}


def engine(name: str) -> dict:
    """Refit once per process: the version's family on 2018-2021, tails on 2022-2023, its frozen correlations."""
    if _engine:
        return _engine
    import allmodels_test as AT
    import engine_b_events_explore as EV
    import engine_b_tune as T
    from nflbet.engine.challenger import model as M
    version = "B-1.2" if name == "b12" else "B-1.1"
    assert M.VERSION == version
    fit, tune, test = T.load(T.FIT), T.load(AT.TUNE), T.load(AT.TEST)
    df = AT.engine_frame(version)
    if name == "bg":
        import engine_bg_events_explore as BG
        fc = pl.read_csv(AT.BT / "game_ridge_v2_forecasts_2018_2025.csv")
        BG.with_game_columns()
        fit, tune, test, df = (BG.attach(f, fc) for f in (fit, tune, test, df))
    P = M.fit_tails(M.fit(fit), tune)
    if name == "bg":
        import engine_bg_events_explore as BG
        record = json.loads(BG.OUT_JSON.read_text())
    else:
        record = json.loads(EV.OUT_JSON.read_text())
    _engine.update(P=P, eras=(tune, test), df=df, label="B-G" if name == "bg" else version,
                   rho=EV.load_params(version)["rho"], record=record)
    return _engine


def engine_market(name: str, market: str) -> list:
    import allmodels_explore as E1
    import allmodels_test as AT
    import engine_b_tune as T
    import engine_test_new as TN
    import engine_test_s_b as SB
    from nflbet.engine import forecast as FO, newtest as NT, scoring as S
    from nflbet.engine.challenger import joint as J, model as M
    from nflbet.engine import baselines as BL
    e = engine(name)
    P, out = e["P"], []
    if market in AT.SIX and name != "bg":
        for k, f in enumerate(e["eras"]):
            masks = T.masks(f)
            if ("runs", k) not in e:
                e[("runs", k)] = J.simulate(P, e["rho"], f, masks, SB.SIMS, np.random.default_rng(SB.SEED))[0]
            d = f.filter(pl.Series(masks[market]))
            out.append(part(e["label"], market, d, S.crps_samples(e[("runs", k)][market], d[BL.MARKETS[market][0]].to_numpy().astype(float)),
                            ("runs", e[("runs", k)][market])))
        return out
    if market in AT.SIX:
        i = AT.SIX.index(market)
        for f in e["eras"]:
            d = f.filter(pl.Series(M.sample(f, market)))
            x = M.simulate(P, d, market, 4000, np.random.default_rng([1, i]))
            out.append(part(e["label"], market, d, S.crps_samples(x, d[BL.MARKETS[market][0]].to_numpy().astype(float)), ("runs", x)))
        return out
    if market in TN.COMBOS:
        for f in e["eras"]:
            masks = T.masks(f)
            runs, _ = J.simulate(P, e["rho"], f, masks, SB.SIMS, np.random.default_rng(SB.SEED))
            sub, arr = FO.combine(f, masks, runs, market)
            d, y = E1.rows_of(AT.frame(), market)
            keys = d.select("player_id", "game_id").with_columns(pl.Series("outcome", y))
            j = sub.select("player_id", "game_id").with_row_index("r").join(keys, on=["player_id", "game_id"], how="inner", maintain_order="left")
            out.append(part(e["label"], market, j, NT.score_samples(market, arr[j["r"].to_numpy()], j["outcome"].to_numpy().astype(float)),
                            ("runs", arr[j["r"].to_numpy()])))
        return out
    chosen = e["record"][e["label"]][market]["chosen"]
    for seasons in (AT.TUNE, AT.TEST):
        d, y = E1.rows_of(e["df"].filter(pl.col("season").is_in(seasons)), market)
        kind, x = AT.head_cdf_or_runs(P, e["df"], market, chosen, d)
        out.append(part(e["label"], market, d, AT.dist_score(market, kind, x, y), (kind, x)))
    return out


# ------------------------------------------------------------------------------------------ R-props-1, CatBoost

def rp(market: str, model: str = "R-props-1") -> list:
    import allmodels_explore as E1
    import allmodels_test as AT
    import arms_events_explore as AE
    import engine_b_tune as T
    from nflbet.engine import baselines as BL
    from nflbet.engine.challenger import design as D, model as M
    if "df" not in _engine:
        _engine.update(df=AT.engine_frame("B-1.1"), six=(T.load(T.FIT), T.load(AT.TUNE), T.load(AT.TEST)))
    df, out = _engine["df"], []
    if market in AT.SIX:
        prep = lambda f: f.filter(pl.Series(BL.eligible(f, market).to_numpy() & f["played"].to_numpy()))
        fit, tune, test = (prep(f) for f in _engine["six"])
        X = lambda f: D.matrix(f, M.VOLUME[market], False)[0]
        col, kmax = BL.MARKETS[market][0], T.KMAX[market]
    else:
        fit = df.filter(pl.Series(AE.fit_rows(df, market, False)))
        tune, _ = E1.rows_of(df.filter(pl.col("season").is_in(AT.TUNE)), market)
        test, _ = E1.rows_of(df.filter(pl.col("season").is_in(AT.TEST)), market)
        X = lambda f: AE.inputs(f, market, False)
        col, kmax = AE.outcome(market), AE.KMAX[market]
    Xfit, yfit, Xt, Xd = X(fit), fit[col].to_numpy().astype(float), X(tune), X(test)
    cdf = AE.forecast(model, Xfit, yfit, fit["season"].to_numpy(), np.vstack([Xt, Xd]), kmax)
    for f, c in ((tune, cdf[:len(Xt)]), (test, cdf[len(Xt):])):
        out.append(part(model, market, f, AT.cdf_score(market, c, f[col].to_numpy().astype(float)), ("cdf", c)))
    return out


def main() -> int:
    name, arm = sys.argv[1], sys.argv[2]
    assert name in ("mh", "h35", "b11", "b12", "bg", "rp", "cb") and arm in ("without", "with", "shuffled")
    if arm != "without":
        NI.patch(table(arm))
    import allmodels_test as AT
    if name in ("mh", "h35"):
        import xgboost
        assert xgboost.__version__ == ("3.4.1" if name == "mh" else "3.5.0"), xgboost.__version__
    for m in sys.argv[3:] or AT.MARKETS:
        path = AT.ROOT / "data" / "cache" / "newinputs_scores" / f"{name}_{arm}_{m}.parquet"
        done = AT.ROOT / "data" / "cache" / "newinputs_sides_done" / f"{name}_{arm}_{m}"
        if done.exists() if SIDES else path.exists():
            continue
        t0 = time.time()
        parts = mh(m, arm) if name == "mh" else h35(m, arm) if name == "h35" else rp(m) if name == "rp" else rp(m, "CatBoost") if name == "cb" else engine_market(name, m)
        if SIDES:                                                    # the same forecasts as the saved scores, then the chances
            import newinputs_sides as NS
            key = ["player_id", "game_id", "model"]
            j = pl.concat(parts).join(pl.read_parquet(path).select(*key, pl.col("score").alias("saved")), on=key, how="inner")
            gap = float((j["score"] - j["saved"]).abs().max())
            print(f"  {name} {arm} {m}: rerun against saved scores, largest row gap {gap:.1e} on {j.height:,} rows", flush=True)
            for (model, market), got in _chances.items():
                NS.save(model, arm, market, pl.concat([k for k, _ in got]), np.concatenate([p for _, p in got]))
            _chances.clear()
            done.parent.mkdir(parents=True, exist_ok=True)
            done.touch()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            pl.concat(parts).write_parquet(path)
        print(f"{name} {arm} {m}: done ({time.time() - t0:.0f} s)", flush=True)
    print("DONE", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
