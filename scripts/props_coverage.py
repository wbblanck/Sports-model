"""Coverage information in the prop models' picks (docs/props_coverage_preregistration.md). Research only.

  python scripts/props_coverage.py fit      way 1's weights, from 2020-2023 (for 2024) and 2020-2024 (for 2025)
  python scripts/props_coverage.py count    picks that change sides and what the test can see; no 2024-2025 result is read
  python scripts/props_coverage.py score    the result -> data/backtests/props_coverage.json
Needs data/cache/coverage_inputs.parquet and the edge audit's cache. Way 2's chances: data/cache/coverage_refit/<arm>__<model>__<market>.parquet."""
from __future__ import annotations

import json
import sys

import numpy as np
import polars as pl

import coverage_inputs as CI
from nflbet.config import ROOT

EDGE, REFIT = ROOT / "data/cache/edge_audit", ROOT / "data/cache/coverage_refit"
OUT = ROOT / "data/backtests"
MARKETS = {"rec": "receptions", "rec_yds": "receiving_yards", "pass_yds": "passing_yards"}
K = ["game_id", "player_id"]
B, SHUFFLES, CLIP = 20_000, 200, 1e-3
AVERAGE, REFIT_AVERAGE = "average of every model", "average of the refitted models"
MIX = "props mix (2025 only)"
logit = lambda p: np.log(np.clip(p, CLIP, 1 - CLIP) / (1 - np.clip(p, CLIP, 1 - CLIP)))  # noqa: E731
sig = lambda z: 1 / (1 + np.exp(-z))  # noqa: E731


def inputs() -> pl.DataFrame:
    return pl.read_parquet(ROOT / "data/cache/coverage_inputs.parquet")


def design(keys: pl.DataFrame, x: pl.DataFrame, market: str) -> np.ndarray:
    j = keys.select(K).join(x, on=K, how="left", maintain_order="left")
    assert j["cv_missing"].null_count() == 0, "a prop without a coverage row"
    return np.column_stack([CI.matchup(j, market), j["cv_man"].to_numpy(), j["cv_two"].to_numpy()])


# ---------------------------------------------------------------- way 1's weights

def training(market: str) -> tuple[pl.DataFrame, np.ndarray, np.ndarray]:
    """Rows of 2020-2024 with ridge_v3's chance of going over the middle of its own forecast, and whether the player did."""
    import allmodels_explore as E1
    import allmodels_lib as AM
    from nflbet.engine import scoring as S
    frame = pl.read_parquet(EDGE / "frame.parquet").filter(pl.col("season").is_between(2019, 2024))
    d, y = E1.rows_of(frame, market)
    m = d.select(K).join(pl.read_parquet(ROOT / f"data/cache/allmodels_test/mh/{market}.parquet").select(*K, "ridge_v3"), on=K, how="left",
                         maintain_order="left")["ridge_v3"].to_numpy()
    season = d["season"].to_numpy()
    keep, off, hit = [], [], []
    for s in range(2020, 2025):
        past, now = (season < s) & np.isfinite(m), np.flatnonzero((season == s) & np.isfinite(m))
        w = AM.fit_wrapper(market, m[past], y[past])
        if market in AM.COUNT_KMAX:
            cdf = S.nb_cdf(np.maximum(m[now], 1e-3), w["size"], AM.COUNT_KMAX[market])
            k = np.abs(1 - cdf - 0.5).argmin(1)
            line, p = k + 0.5, 1 - cdf[np.arange(len(k)), k]
        else:
            runs = m[now][:, None] + w["q"][np.searchsorted(w["edges"], m[now], side="right")]
            line = np.maximum(np.floor(np.median(runs, 1)), 0) + 0.5
            p = (runs > line[:, None]).mean(1)
        keep.append(now)
        off.append(logit(p))
        hit.append((y[now] > line).astype(float))
    return d[np.concatenate(keep).tolist()], np.concatenate(off), np.concatenate(hit)


def logistic(X: np.ndarray, off: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """(weights, standard errors); an intercept is fitted beside them and not used, so a model's own level stays."""
    A, b = np.column_stack([X, np.ones(len(X))]), np.zeros(X.shape[1] + 1)
    for _ in range(50):
        p = sig(off + A @ b)
        H = (A * (p * (1 - p))[:, None]).T @ A + 1e-9 * np.eye(len(b))
        step = np.linalg.solve(H, A.T @ (y - p))
        b += step
        if np.abs(step).max() < 1e-10:
            break
    return b[:-1], np.sqrt(np.diag(np.linalg.inv(H)))[:-1]


def weights(market: str, train, x: pl.DataFrame) -> dict:
    d, off, y = train
    X, s = design(d, x, market), d["season"].to_numpy()
    return {t: logistic(X[s < t], off[s < t], y[s < t]) for t in (2024, 2025)}


# ---------------------------------------------------------------- the lines and the models' chances

def outcomes(market: str) -> pl.DataFrame:
    return (pl.scan_parquet(EDGE / "frame.parquet").filter(pl.col("season").is_in([2024, 2025]), pl.col("played"))
            .select(*K, pl.col(MARKETS[market]).fill_null(0).cast(pl.Float64).alias("y")).collect())


def offers(market: str) -> pl.DataFrame:
    return pl.read_parquet(EDGE / "offers_old.parquet").filter(pl.col("market") == market, pl.col("season").is_in([2024, 2025]))


def dk_lines(o: pl.DataFrame) -> pl.DataFrame:
    """One row per player and game at DraftKings' line, with each side's break-even chance there."""
    at = o.filter(pl.col("venue") == "DraftKings", pl.col("line") == pl.col("dk_line"))
    d = at.pivot(on="side", index=["season", "week", *K, "line"], values="be").sort("season", "week", *K)
    assert not d.select(K).is_duplicated().any()
    return d


def chances(market: str) -> pl.DataFrame:
    d = [pl.read_parquet(EDGE / f).select("model", "market", *K, "line", "p") for f in ("chances_old.parquet", "chances_old_part2.parquet")]
    d.append(pl.read_parquet("/tmp/tabfm_chances.parquet").select("model", "market", *K, "line", "p"))
    d = pl.concat(d, how="vertical_relaxed").filter(pl.col("market") == market, pl.col("game_id").str.slice(0, 4).is_in(["2024", "2025"]))
    return d.pivot(on="model", index=[*K, "line"], values="p").sort(*K, "line")


# ---------------------------------------------------------------- scores

class Weeks:
    """Whole weeks resampled, the same draws for every score."""

    def __init__(self, season, week):
        ids, self.inv = np.unique(np.asarray(season) * 100 + np.asarray(week), return_inverse=True)
        self.k = len(ids)
        self.pick = np.random.default_rng(0).integers(0, self.k, (B, self.k))

    def ratio(self, num, den) -> dict:
        n, d = np.bincount(self.inv, num, self.k), np.bincount(self.inv, den, self.k)
        x = n[self.pick].sum(1) / np.maximum(d[self.pick].sum(1), 1e-9)
        up, same = float((x > 0).mean()), float((x == 0).mean())
        return {"diff": float(n.sum() / max(d.sum(), 1e-9)), "chance_up": up + same / 2, "lo": float(np.quantile(x, 0.025)), "hi": float(np.quantile(x, 0.975)),
                "p": min(1.0, 2 * (min(up, 1 - up - same) + same) + 1 / B)}


def sides(d: pl.DataFrame, over: np.ndarray, p0: np.ndarray, p1: np.ndarray) -> dict:
    """Pick the side at DraftKings' line: without (p0) and with (p1)."""
    ok = np.isfinite(p0) & np.isfinite(p1)
    d, over, p0, p1 = d.filter(pl.Series(ok)), over[ok], p0[ok], p1[ok]
    w = Weeks(d["season"], d["week"])
    a, b = (p0 > 0.5) == over, (p1 > 0.5) == over
    be = d.select("over", "under").to_numpy().astype(float)

    def money(p, right):
        c = np.where(p > 0.5, be[:, 0], be[:, 1])
        return np.where(right, 1 / c - 1, -1.0)
    m0, m1 = money(p0, a), money(p1, b)
    both = np.isfinite(m0) & np.isfinite(m1)
    ll = lambda p: -np.where(over, np.log(np.clip(p, CLIP, 1)), np.log(np.clip(1 - p, CLIP, 1)))  # noqa: E731
    r = w.ratio(100.0 * (b.astype(float) - a), np.ones(len(a)))
    return r | {"n": len(a), "without": 100 * float(a.mean()), "with": 100 * float(b.mean()), "changed": int(((p0 > 0.5) != (p1 > 0.5)).sum()),
                "under": 100 * float((~over).mean()), "return_without": 100 * float(m0[both].mean()), "return_with": 100 * float(m1[both].mean()),
                "log_loss_change": w.ratio(ll(p1) - ll(p0), np.ones(len(a)))}


def moved_line(o: pl.DataFrame, col: str) -> pl.DataFrame:
    """As f1, with the other books' lines moved to the bet's line by the audit's table (edge_x). Added after the first scoring, because two other
    books almost never post the same yardage line; reported only."""
    p = pl.when(pl.col("side") == "under").then(1 - pl.col(col)).otherwise(pl.col(col))
    q = o.filter("bettable", pl.col("nx") >= 2, pl.col("edge_x") > 0, pl.col(col).is_not_nan(), p > pl.col("be"))
    return q.sort(["edge_x", "venue", "side", "line"], descending=[True, False, False, False]).unique(K, keep="first", maintain_order=True)


def f1(o: pl.DataFrame, col: str) -> pl.DataFrame:
    """Rule F1's bets: a price better than the other books' fair price on all four methods, two or more of them, and the model above break-even."""
    fair = ["fair_proportional", "fair_additive", "fair_power", "fair_shin"]
    p = pl.when(pl.col("side") == "under").then(1 - pl.col(col)).otherwise(pl.col(col))
    q = o.filter("bettable", pl.col("n_ind") >= 2, pl.min_horizontal(fair) > pl.col("be"), pl.col(col).is_not_nan(), p > pl.col("be"))
    return q.with_columns((pl.mean_horizontal(fair) / pl.col("be") - 1).alias("_e")).sort(["_e", "venue", "side", "line"], descending=[True, False, False, False]).unique(K, keep="first", maintain_order=True)


def settle(b: pl.DataFrame, y: pl.DataFrame) -> dict:
    b = b.join(y, on=K, how="inner").filter(pl.col("y") != pl.col("line")).with_columns(((pl.col("y") > pl.col("line")) == (pl.col("side") == "over")).alias("won"))
    if not b.height:
        return {"bets": 0}
    gain = np.where(b["won"], 1 / b["be"].to_numpy() - 1, -1.0)
    r = Weeks(b["season"], b["week"]).ratio(100 * gain, np.ones(b.height))
    return {"bets": b.height, "won": 100 * float(b["won"].mean()), "return": r["diff"], "lo": r["lo"], "hi": r["hi"]}


def shift(keys: pl.DataFrame, x: pl.DataFrame, market: str, w: dict) -> np.ndarray:
    season, X = keys["game_id"].str.slice(0, 4).cast(pl.Int64).to_numpy(), design(keys, x, market)
    return np.where(season == 2024, X @ w[2024][0], X @ w[2025][0])


def add_mix(ch: pl.DataFrame, o: pl.DataFrame, market: str, z: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The frozen props mix without and with the shift on its simulator part, 2025 only."""
    from nflbet.gamesim import mix_live as ML
    nv = ch.select(*K, "line").join(o.select(*K, "line", "nv_dk").drop_nulls().unique([*K, "line"], keep="first", maintain_order=True), on=[*K, "line"], how="left",
                                    maintain_order="left")["nv_dk"].cast(pl.Float64).to_numpy().astype(float)
    s = ch["game_sim_props"].cast(pl.Float64).to_numpy().astype(float)
    ok = np.isfinite(nv) & np.isfinite(s) & (ch["game_id"].str.slice(0, 4) == "2025").to_numpy()
    out = np.full((2, len(s)), np.nan)
    mk = [market] * int(ok.sum())
    out[0, ok], out[1, ok] = ML.mix(mk, nv[ok], s[ok]), ML.mix(mk, nv[ok], sig(logit(s[ok]) + z[ok]))
    return out[0], out[1]


def way1(market: str, train, x: pl.DataFrame):
    o, ch, w = offers(market), chances(market), weights(market, train, x)
    z = shift(ch, x, market, w)
    names = [c for c in ch.columns if c not in (*K, "line")]
    P = {n: ch[n].cast(pl.Float64).to_numpy().astype(float) for n in names}
    pairs = {n: (p, np.where(np.isfinite(p), sig(logit(p) + z), np.nan)) for n, p in P.items()}
    pairs[MIX] = add_mix(ch, o, market, z)
    return o, ch.select(*K, "line"), pairs, w


def way2(market: str, arm: str, keys: pl.DataFrame) -> dict:
    """{model: (refitted without, refitted with/shuffled)} on way 1's lines, and their average."""
    out = {}
    for f in sorted(REFIT.glob(f"{arm}__*__{market}.parquet")):
        a, b = (keys.join(pl.read_parquet(g), on=[*K, "line"], how="left", maintain_order="left")["p"].cast(pl.Float64).to_numpy().astype(float)
                for g in (REFIT / f.name.replace(arm, "without", 1), f))
        out[f.name.split("__")[1]] = (a, b)
    if out:
        out[REFIT_AVERAGE] = tuple(sig(np.mean([logit(v[i]) for v in out.values()], axis=0)) for i in (0, 1))
    return out


def at_dk(d: pl.DataFrame, keys: pl.DataFrame, p: np.ndarray) -> np.ndarray:
    return d.join(keys.with_columns(pl.Series("p", p)), on=[*K, "line"], how="left", maintain_order="left")["p"].to_numpy().astype(float)


def count() -> None:
    out, x = {}, inputs()
    for m in MARKETS:
        o, keys, pairs, w = way1(m, training(m), x)
        d = dk_lines(o)
        out[m] = {"weights": {str(t): {"b": w[t][0].tolist(), "se": w[t][1].tolist()} for t in w}}
        for name, table in (("way 1", pairs), ("way 2", way2(m, "with", keys))):
            for n in (AVERAGE, REFIT_AVERAGE):
                if n in table:
                    a, b = (at_dk(d, keys, p) for p in table[n])
                    ok = np.isfinite(a) & np.isfinite(b)
                    c = int(((a[ok] > 0.5) != (b[ok] > 0.5)).sum())
                    out[m][name] = {"lines": int(ok.sum()), "picks_changed": c, "visible_change_points": 280 * c ** 0.5 / int(ok.sum()),
                                    "typical_move_points": 100 * float(np.abs(a[ok] - b[ok]).mean())}
    print(json.dumps(out, indent=1))
    (OUT / "props_coverage_freeze.json").write_text(json.dumps(out, indent=1))


def score() -> None:
    x, res = inputs(), {}
    shuffles = [CI.shuffled(x, 1 + i) for i in range(SHUFFLES)]
    for m in MARKETS:
        train = training(m)
        o, keys, pairs, w = way1(m, train, x)
        y = outcomes(m)
        d = dk_lines(o).join(y, on=K, how="inner").filter(pl.col("y") != pl.col("line")).sort("season", "week", *K)
        over = (d["y"] > d["line"]).to_numpy()
        r = {"way 1": {}, "way 2": {}, "way 2 shuffled": {}}
        tables = {"way 1": pairs, "way 2": way2(m, "with", keys), "way 2 shuffled": way2(m, "shuffled", keys)}
        for way, table in tables.items():
            for n, (a, b) in table.items():
                v = sides(d, over, at_dk(d, keys, a), at_dk(d, keys, b))
                if way != "way 2 shuffled":
                    q = o.join(keys.with_columns(pl.Series("_a", a), pl.Series("_b", b)), on=[*K, "line"], how="left", maintain_order="left").with_columns(
                        pl.col("_a").fill_null(float("nan")), pl.col("_b").fill_null(float("nan")))
                    v["price_and_model"] = {"without": settle(f1(q, "_a"), y), "with": settle(f1(q, "_b"), y)}
                    v["moved_line"] = {"without": settle(moved_line(q, "_a"), y), "with": settle(moved_line(q, "_b"), y)}
                r[way][n] = v
        models = [n for n in pairs if not n.startswith("average")]
        base = {n: at_dk(d, keys, pairs[n][0]) for n in (*models, AVERAGE)}
        ups, avg = [], []
        for s in shuffles:                                             # way 1 with rows moved between players, weights fitted again
            z = shift(d, s, m, weights(m, train, s))
            gain = {n: np.nanmean(np.where(np.isfinite(p), ((sig(logit(p) + z) > 0.5) == over).astype(float) - ((p > 0.5) == over), np.nan)) for n, p in base.items() if n != MIX}
            avg.append(float(100 * gain.pop(AVERAGE)))
            ups.append(int(sum(v > 0 for v in gain.values())))
        r["way 1 shuffled"] = {"models": len(models) - 1, "models_up": ups, "average_change": avg}
        r["weights"] = {str(t): {"b": w[t][0].tolist(), "se": w[t][1].tolist()} for t in w}
        res[m] = r
        print(m, "done", flush=True)
    rows = [(m, way, n) for m in MARKETS for way, n in (("way 1", AVERAGE), ("way 2", REFIT_AVERAGE)) if n in res[m][way]]
    floor = 0.0
    for i, (m, way, n) in enumerate(sorted(rows, key=lambda k: res[k[0]][k[1]][k[2]]["p"])):
        floor = max(floor, min(1.0, (len(rows) - i) * res[m][way][n]["p"]))
        res[m][way][n]["p_holm"] = floor
    (OUT / "props_coverage.json").write_text(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    if sys.argv[1] == "fit":
        for m in MARKETS:
            for t, (b, se) in weights(m, training(m), inputs()).items():
                print(m, t, "b", np.round(b, 3), "se", np.round(se, 3))
    else:
        {"count": count, "score": score}[sys.argv[1]]()
