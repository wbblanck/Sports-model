"""Old against new training of Market Hawk's 35 quick models (docs/mh_training.md). Lower score is better: log loss of "one or more" for
anytime touchdown, CRPS for the rest. No price is read.

    python scripts/mh_training_eval.py old2026 [35]      the first port's 2026 forecasts, with its own inputs and with the wind filled in for 2026 only
    python scripts/mh_training_eval.py level             which count prop types get the level step (scores of 2020-2021), added to the settings
    python scripts/mh_training_eval.py report check      2022-2023, looked at before freezing
    python scripts/mh_training_eval.py report test       2024, 2025 and 2026 weeks 1-15, once, after freezing
    python scripts/mh_training_eval.py holm              which of the 50 tests stand after Holm, from the saved test file
    python scripts/mh_training_eval.py wind              the first port in 2026 weeks 5-15 with and without the wind (descriptive)
"""
from __future__ import annotations

import json
import sys

import numpy as np
import polars as pl

import allmodels_lib as AM
import mh_training as T
from nflbet.config import ROOT

ORDER = ("pass_att", "pass_cmp", "pass_yds", "rush_att", "rush_yds", "rec", "rec_yds", "pass_rush_yds", "rush_rec_yds", "tds", "pass_td", "pass_int", "long_rec",
         "long_rush", "long_cmp")
MODELS = ("constant_v1", "ridge_v1", "ridge_v2", "ridge_v3", "ridge_v3_int", "ridge_v2_open", "bias2", "win10", "w6", "wins", "xgb_v1", "xgb_v2", "xgb_v3",
          "xgb_v3_shallow", "xgb_v3_deep", "xgb_v3_huber", "xgb_v3_huber_35", "elo_v1", "kalman_gs_v1", "bayes_od_v1", "blend_rx2", "blend_rx3", "blend_rxe3",
          "blend_rx", "c4", "c5", "stack_v2", "stack_eq_v2", "oa", "mkt", "oa_mkt", "xgb_huber_oa", "blend_oa", "lgbm", "r_lgbm")
CACHE = ROOT / "data" / "cache"
KEY = ["player_id", "game_id"]
DRAWS = 20_000


def old_forecasts(market: str, d: pl.DataFrame, wind: bool = False) -> dict:
    """The first port's saved forecasts for the rows of d; wind: 2026 with the wind filled in."""
    a = pl.read_parquet(CACHE / "allmodels" / f"{market}.parquet").filter(pl.col("season") >= 2019)
    b = pl.read_parquet(CACHE / "allmodels_test" / "mh" / f"{market}.parquet").filter(pl.col("season") >= 2024)
    c = pl.read_parquet(T.HERE / "old2026" / f"{market}.parquet") if d["season"].max() == 2026 else None
    h = [T.HERE / "old2026" / f"{market}_35.parquet"] if d["season"].max() >= 2024 else []
    out = {}
    for n in MODELS:
        parts = [a.select(*KEY, pl.col(n).cast(pl.Float64))]
        if n == "xgb_v3_huber_35":
            parts += [pl.read_parquet(f).select(*KEY, pl.col("filled" if wind else "old").cast(pl.Float64).alias(n)) for f in h]
        else:
            parts.append(b.select(*KEY, pl.col(n).cast(pl.Float64)))
            if c is not None:
                parts.append(c.select(*KEY, pl.col(f"{n}|{'filled' if wind else 'old'}").cast(pl.Float64).alias(n)))
        j = d.select(*KEY).join(pl.concat(parts), on=KEY, how="left", maintain_order="left")
        assert j.height == d.height and j[n].null_count() == 0, (market, n, j[n].null_count())
        out[n] = j[n].to_numpy()
    return out


def new_forecasts(market: str, last: int) -> pl.DataFrame:
    parts = []
    for s in range(2019, last + 1):
        f = T.HERE / ("explore" if s <= 2023 else "test")
        p, h = pl.read_parquet(f / f"{market}_{s}.parquet"), pl.read_parquet(f / f"{market}_{s}_35.parquet")
        parts.append(p.join(h.select(*KEY, "xgb_v3_huber_35"), on=KEY, how="left", maintain_order="left"))
    return T.finish(pl.concat(parts))


def scores(market: str, f: np.ndarray, y: np.ndarray, season: np.ndarray, seasons: tuple, level: bool = False) -> np.ndarray:
    """Per row score of the scored seasons (NaN elsewhere); spread, and the level line if asked, from earlier seasons' forecasts."""
    out = np.full(len(y), np.nan)
    for s in seasons:
        past, te = season < s, season == s
        g = f
        if level:
            a, b = T.straighten(f[past], y[past])
            g = np.maximum(a + b * f, 1e-3)
        out[te] = AM.score(market, AM.fit_wrapper(market, g[past], y[past]), g[te], y[te])
    return out


def old2026(only35: bool) -> None:
    import allmodels_explore as E1
    import allmodels_explore2 as E2
    import allmodels_explore3 as E3
    import allmodels_test as A
    df = pl.read_parquet(T.FRAME)
    A._frame = df
    was, now = pl.read_parquet(ROOT / "data/cache/edge_audit/mh_game_inputs_2026.parquet"), pl.read_parquet(T.INPUTS)
    (T.HERE / "old2026").mkdir(parents=True, exist_ok=True)
    for m in ORDER:
        d, y = E1.rows_of(df, m)
        season = d["season"].to_numpy()
        X = E1.blocks(d, m, was)
        F = E1.blocks(d, m, now)
        for k in F:                                                  # learned from the same rows as before; only 2026's own weather differs
            F[k][season < 2026] = X[k][season < 2026]
        got = {}
        if only35:
            for s in (2024, 2025, 2026):
                tr, te = season < s, season == s
                for lab, Z in (("old", X), ("filled", F)):
                    got.setdefault(lab, np.full(d.height, np.nan))[te] = AM.xgb(Z["v3"][tr], y[tr], Z["v3"][te], **E3.HUBER)
            keep = season >= 2024
            d.filter(pl.Series(keep)).select(*KEY).with_columns(pl.Series(n, v[keep]) for n, v in got.items()).write_parquet(T.HERE / "old2026" / f"{m}_35.parquet")
            print(m, flush=True)
            continue
        te = season == 2026
        saved = pl.concat([pl.read_parquet(CACHE / "allmodels" / f"{m}.parquet").filter(pl.col("season") >= 2019).select(*KEY, "ridge_v3", *E2.STACK[:2], "ridge_v2", "xgb_v2"),
                           pl.read_parquet(CACHE / "allmodels_test/mh" / f"{m}.parquet").filter(pl.col("season") >= 2024).select(*KEY, "ridge_v3", *E2.STACK[:2], "ridge_v2", "xgb_v2")])
        past = d.select(*KEY).join(saved, on=KEY, how="left", maintain_order="left")
        rate = A.ratings(m, d, y)
        for lab, Z in (("old", X), ("filled", F)):
            p = {n: v for n, v in E1.forecast(d, y, Z, 2026).items() if v is not None}
            E1.FORECAST, keep = (2026,), E1.FORECAST
            p |= {n: v[te] for n, v in E3.forecasts(d, y, Z, E3.MAIN).items()}
            E1.FORECAST = keep
            p |= {n: v[te] for n, v in rate.items()}
            base = past["ridge_v3"].to_numpy().astype(float).copy()
            base[te] = p["ridge_v3"]
            p["bias2"] = E1.bias2(d, y, base, 2026)
            p |= {n: np.mean([p[q] for q in parts], axis=0) for n, parts in E2.BLENDS.items()}
            P = past.select(E2.STACK).to_numpy().astype(float)
            ok = (season >= 2019) & (season < 2026)
            p["stack_v2"] = np.column_stack([p[q] for q in E2.STACK]) @ AM.simplex_weights(P[ok], y[ok])
            got |= {f"{n}|{lab}": np.asarray(v, float) for n, v in p.items()}
        d.filter(pl.Series(te)).select(*KEY).with_columns(pl.Series(n, v) for n, v in got.items()).write_parquet(T.HERE / "old2026" / f"{m}.parquet")
        print(m, len(got), flush=True)


def level() -> None:
    """One decision per count prop type: does the level step lower the 35 models' average score on 2020-2021?"""
    set_ = json.loads(T.SETTINGS.read_text())
    for m in AM.COUNT_KMAX:
        d = new_forecasts(m, 2021)
        y, s = d["outcome"].to_numpy(), d["season"].to_numpy()
        v = {k: float(np.mean([np.nanmean(scores(m, d[n].to_numpy(), y, s, (2020, 2021), k == "level")) for n in MODELS])) for k in ("as is", "level")}
        set_[m]["level"] = {"chosen": min(v, key=v.get), "tried": v}
        print(m, set_[m]["level"], flush=True)
    T.SETTINGS.write_text(json.dumps(set_, separators=(",", ":")) + "\n")


def compare(seasons: tuple) -> dict:
    """Per model and prop type: week sums of old and new scores."""
    set_ = json.loads(T.SETTINGS.read_text())
    out = {}
    for m in ORDER:
        d = new_forecasts(m, max(seasons))
        y, s, k = d["outcome"].to_numpy(), d["season"].to_numpy(), d["season"].to_numpy() * 100 + d["week"].to_numpy()
        old, straight = old_forecasts(m, d), set_[m].get("level", {}).get("chosen") == "level"
        for n in MODELS:
            a, b = scores(m, old[n], y, s, seasons), scores(m, d[n].to_numpy(), y, s, seasons, straight)
            r = pl.DataFrame({"week": k, "old": a, "new": b}).filter(pl.col("old").is_not_nan()).group_by("week").agg(pl.len().alias("n"), pl.col("old").sum(), pl.col("new").sum())
            out[n, m] = {w: (c, o, e) for w, c, o, e in r.rows()}
        print(m, flush=True)
    return out


def summarize(got: dict, seasons: tuple, models: tuple = MODELS) -> dict:
    """Change in score, percent (negative = new is better), with whole weeks drawn together. A row of the table is the plain average over its
    prop types (or models)."""
    weeks = sorted({w for v in got.values() for w in v})
    pairs = list(got)
    A = np.zeros((2, len(pairs), len(weeks)))
    for i, p in enumerate(pairs):
        for j, w in enumerate(weeks):
            A[:, i, j] = got[p].get(w, (0, 0.0, 0.0))[1:]
    rng = np.random.default_rng(0)
    yr = np.array([w // 100 for w in weeks])
    W = np.zeros((DRAWS, len(weeks)))
    for y in np.unique(yr):
        W[:, yr == y] = rng.multinomial((yr == y).sum(), np.full((yr == y).sum(), 1 / (yr == y).sum()), DRAWS)
    change = lambda w: 100 * (A[1] @ w.T / (A[0] @ w.T) - 1)
    point, draws = change(np.ones((1, len(weeks))))[:, 0], change(W)

    def line(mask):
        p, x = float(point[mask].mean()), draws[mask].mean(0)
        return {"change_pct": round(p, 3), "low": round(float(np.quantile(x, 0.025)), 3), "high": round(float(np.quantile(x, 0.975)), 3), "se": round(float(x.std()), 3),
                "chance_better": round(float((x < 0).mean()), 4), "p_two_sided": round(float(2 * min((x < 0).mean(), (x > 0).mean()) + 1 / DRAWS), 5)}
    m_, k_ = np.array([p[0] for p in pairs]), np.array([p[1] for p in pairs])
    out = {"seasons": seasons, "weeks": len(weeks), "all": line(np.ones(len(pairs), bool)), "model": {n: line(m_ == n) for n in models}, "market": {m: line(k_ == m) for m in ORDER if (k_ == m).any()},
           "pair": {f"{n}|{m}": line((m_ == n) & (k_ == m)) | {"old": round(sum(v[1] for v in got[n, m].values()) / sum(v[0] for v in got[n, m].values()), 5), "rows": sum(v[0] for v in got[n, m].values())} for n, m in pairs}}
    if len(seasons) > 1:
        out["season"] = {}
        for y in seasons:
            c = 100 * (A[1][:, yr == y].sum(1) / A[0][:, yr == y].sum(1) - 1)
            out["season"][str(y)] = {"all": round(float(c.mean()), 3), "model": {n: round(float(c[m_ == n].mean()), 3) for n in models}, "market": {m: round(float(c[k_ == m].mean()), 3) for m in ORDER if (k_ == m).any()}}
    return out


def report(which: str) -> None:
    seasons = {"check": (2022, 2023), "test": (2024, 2025, 2026)}[which]
    r = summarize(compare(seasons), seasons)
    (ROOT / "data" / "backtests" / f"mh_training_{which}.json").write_text(json.dumps(r, separators=(",", ":")) + "\n")
    show = lambda n, v: print(f"{n:18s} {v['change_pct']:+7.2f}%  [{v['low']:+.2f}, {v['high']:+.2f}]  chance better {v['chance_better']:.3f}  p {v['p_two_sided']:.4f}")
    show("ALL", r["all"])
    for g in ("market", "model"):
        for n, v in r[g].items():
            show(n, v)
    print("pairs better:", sum(v["change_pct"] < 0 for v in r["pair"].values()), "of", len(r["pair"]), {y: v["all"] for y, v in r["season"].items()})


def holm() -> None:
    """The one family of docs/mh_training.md: 35 models and 15 prop types at 0.05."""
    f = ROOT / "data" / "backtests" / "mh_training_test.json"
    r = json.loads(f.read_text())
    p = {n: v["p_two_sided"] for g in ("model", "market") for n, v in r[g].items()}
    order, stand = sorted(p, key=p.get), []
    for i, n in enumerate(order):
        if p[n] > 0.05 / (len(p) - i):
            break
        stand.append(n)
    r["holm"] = {"tests": len(p), "stand": len(stand), "do_not": [n for n in p if n not in stand]}
    f.write_text(json.dumps(r, separators=(",", ":")) + "\n")
    print(r["holm"])


def wind() -> None:
    """Same fitted models, same spread; only the weather of the 2026 outdoor games that had no wind differs."""
    num = lambda c: pl.col(c).cast(pl.Float64).fill_nan(None)
    was = pl.read_parquet(ROOT / "data/cache/edge_audit/mh_game_inputs_2026.parquet")
    gap = was.filter(pl.col("season") == 2026, pl.col("wx_outdoor") == 1, num("wx_wind").is_null(), pl.col("game_week") <= 15)["game_id"].to_list()
    out = {"games": len(gap), "market": {}}
    for m in ORDER:
        d = new_forecasts(m, 2026)
        s, y = d["season"].to_numpy(), d["outcome"].to_numpy()
        a, b, k = old_forecasts(m, d), old_forecasts(m, d, True), d["game_id"].is_in(gap).to_numpy()
        moved, change = [n for n in MODELS if np.abs(a[n][k] - b[n][k]).max() > 1e-9], []
        for n in moved:
            w = AM.fit_wrapper(m, a[n][s < 2026], y[s < 2026])
            change.append(100 * (AM.score(m, w, b[n][k], y[k]).mean() / AM.score(m, w, a[n][k], y[k]).mean() - 1))
        pct = lambda names: round(float(100 * (np.mean([b[n][k].mean() for n in names]) / np.mean([a[n][k].mean() for n in names]) - 1)), 2)
        out["market"][m] = {"rows": int(k.sum()), "models moved": len(moved), "average of 35 forecast pct": pct(MODELS), "ridge_v3 forecast pct": pct(["ridge_v3"]), "score of moved models pct": round(float(np.mean(change)), 3)}
        print(m, out["market"][m], flush=True)
    v = [x["score of moved models pct"] for x in out["market"].values()]
    out["score pct"], out["props better"] = round(float(np.mean(v)), 3), sum(x < 0 for x in v)
    print(out["games"], out["score pct"], out["props better"])
    (ROOT / "data" / "backtests" / "mh_training_wind.json").write_text(json.dumps(out, indent=1) + "\n")


if __name__ == "__main__":
    if sys.argv[1] == "old2026":
        old2026("35" in sys.argv)
    elif sys.argv[1] in ("level", "holm", "wind"):
        {"level": level, "holm": holm, "wind": wind}[sys.argv[1]]()
    else:
        report(sys.argv[2])
