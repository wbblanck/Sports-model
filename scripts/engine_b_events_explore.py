"""Engine B (B-1.0, B-1.1, B-1.2) on the markets it could not forecast: completions, anytime TD, passing TDs, interceptions and
the three longest plays (docs/props_all_models_preregistration.md). Explore on 2022-2023 only.

Each version keeps its frozen volume models (saved parameters, hash-checked) and gets new heads fitted on 2018-2021, built
the way Engine B builds its own markets: completions = attempts mixed over beta-binomial catches (as receptions); touchdowns and
interceptions = a count head (NB or hurdle NB); longest plays = a quantile head (with or without a separate zero part). Head
inputs: the frozen volume design, the log of the expected volume and the player's earlier games of that statistic. As for
Engine B's own markets, the family and the tail scales are chosen on 2022-2023, so these 2022-2023 scores are partly in-sample.

    PYTHONPATH=src:scripts python scripts/engine_b_events_explore.py
"""
from __future__ import annotations

import gzip
import json
import os
import pickle
import subprocess
import sys

import numpy as np
import polars as pl
from scipy import stats

import allmodels_explore as E1
import allmodels_lib as AM
import engine_test_new as TN
from nflbet.config import ROOT
from nflbet.engine import scoring as S

VERSIONS = ("B-1.0", "B-1.1", "B-1.2")
FIT, SCORED, SIMS, SEED = (2018, 2019, 2020, 2021), (2022, 2023), 4000, 20261222
VOLS = {"tds": ("carries", "targets"), "pass_td": ("attempts",), "pass_int": ("attempts",), "long_rec": ("targets",),
        "long_rush": ("carries",), "long_cmp": ("attempts",)}
COUNTS = ("tds", "pass_td", "pass_int")
NEW = ("pass_cmp", *COUNTS, "long_rec", "long_rush", "long_cmp")
OUT_JSON = ROOT / "data" / "backtests" / "engine_b_events_explore.json"


def load_params(version: str) -> dict:
    name = f"engine_{version}_params.pkl.gz"
    shas = json.loads((TN.BT / "engine_params_sha256.json").read_text())
    assert shas[name] == TN.sha_file(TN.BT / name), f"{name} does not hash as recorded"
    with gzip.open(TN.BT / name, "rb") as f:
        P = pickle.load(f)["P"]                                  # the repo's own committed file, hash-checked above
    assert P.get("route_share", True) == (version == "B-1.0") and P.get("list_share", False) == (version == "B-1.2")
    return P


def frame(version: str) -> pl.DataFrame:
    """2018-2023 rows with outcomes and history; B-1.2 reads its own feature table for the inputs (that table leaves out some
    players who did not play, so only players who played are kept: every fit and scored row is one of them)."""
    df = E1.add_counts(TN.frame(E1.SEASONS)).filter(pl.col("season") >= min(FIT))
    if version != "B-1.2":
        return df
    b12 = pl.read_parquet(TN.N.DIR / "features" / "player_game_b12.parquet").filter(pl.col("season").is_in([*FIT, *SCORED]))
    df = df.filter(pl.col("played"))
    extra = [c for c in df.columns if c not in b12.columns]
    out = b12.join(df.select("player_id", "game_id", *extra), on=["player_id", "game_id"], how="inner")
    assert out.height == df.height, (out.height, df.height)
    return out.sort("game_id", "team", "player_id")


def history_columns(market: str) -> list[str]:
    return [f"h_y_{market}_{k}" for k in ("w8", "std", "prev")] + [f"h_n_{k}" for k in ("w8", "std", "prev")]


def inputs(M, P: dict, df: pl.DataFrame, market: str) -> np.ndarray:
    parts = [M._yard_inputs(P, df, v) for v in VOLS[market]]
    parts.append(np.nan_to_num(df.select(history_columns(market)).to_numpy().astype(float)))
    return np.column_stack(parts)


def fit_rows(M, df: pl.DataFrame, market: str) -> np.ndarray:
    m = np.zeros(df.height, bool)
    for v in VOLS[market]:
        m |= M.sample(df, M.ELIG[v])
    return m & df["season"].is_in(FIT).to_numpy()


def count_heads(C, D, X, y, pos, inst, Xnew, posnew, instnew, kmax: int) -> dict:
    """{family: [rows, kmax + 1] pmf} for the new rows."""
    scale = D.Scaler(X)
    Z, Znew = scale(X), scale(Xnew)
    k = np.arange(kmax + 1)[None, :]
    out = {}
    mu, r = C.nb_params(C.fit_nb(Z, y, pos, inst), Znew, posnew, instnew)
    out["nb"] = stats.nbinom.pmf(k, r[:, None], (r / (r + mu))[:, None])
    some = y > 0
    zero = C.logit_prob(C.fit_logit(Z, (y == 0).astype(float)), Znew)[:, None]
    mu, r = C.nb_params(C.fit_nb(Z[some], y[some], pos[some], inst[some]), Znew, posnew, instnew)
    nb = stats.nbinom.pmf(k, r[:, None], (r / (r + mu))[:, None])
    pmf = (1 - zero) * np.where(k > 0, nb, 0) / np.maximum(1 - nb[:, :1], 1e-12)
    pmf[:, 0] = zero[:, 0]
    out["hurdle"] = pmf
    return {n: p / p.sum(axis=1, keepdims=True) for n, p in out.items()}


def count_score(market: str, pmf: np.ndarray, y: np.ndarray) -> np.ndarray:
    cdf = np.cumsum(pmf, axis=1)
    if market in AM.BINARY:
        p = np.clip(1 - cdf[:, 0], 1e-6, 1 - 1e-6)
        hit = (y > 0).astype(float)
        return -(hit * np.log(p) + (1 - hit) * np.log(1 - p))
    return S.crps(cdf, y)


def yard_heads(C, D, Y, X, y, Xtail, ytail, Xnew, rng) -> dict:
    """{family: [rows, SIMS] runs} for the new rows; tail scales from (Xtail, ytail)."""
    scale = D.Scaler(X)
    Z, Zt, Zn = scale(X), scale(Xtail), scale(Xnew)
    out = {}
    model = Y.fit(Z, y)
    tails = Y.fit_tails(Y.predict(model, Zt), ytail)
    out["quantile"] = Y.draw(rng, Y.predict(model, Zn), tails, SIMS)
    some = y != 0
    nz = Y.fit(Z[some], y[some])
    tails = Y.fit_tails(Y.predict(nz, Zt[ytail != 0]), ytail[ytail != 0])
    p0 = C.logit_prob(C.fit_logit(Z, (~some).astype(float)), Zn)[:, None]
    runs = Y.draw(rng, Y.predict(nz, Zn), tails, SIMS)
    out["quantile+zero"] = np.where(rng.random(runs.shape) < p0, 0, runs)
    return out


def completions(M, P: dict, C, fit: pl.DataFrame, new: pl.DataFrame) -> np.ndarray:
    """[rows, attempts grid] pmf of completions: the receptions construction with attempts and completions."""
    def hist(d):
        c = d["p_completions_w8"].to_numpy() + d["p_completions_prev"].to_numpy()
        a = d["p_attempts_w8"].to_numpy() + d["p_attempts_prev"].to_numpy()
        return c.astype(float), a.astype(float)

    hc, ha = hist(fit)
    pos = fit["position"].to_numpy()
    prior = C.catch_prior(hc, ha, pos)
    c = C.fit_catch(fit["completions"].to_numpy(), fit["attempts"].to_numpy(), hc, ha, pos, prior)
    pa = M.count_pmf(P, new, "attempts")
    hc, ha = hist(new)
    p = np.clip(C.catch_rate(hc, ha, new["position"].to_numpy(), c["prior"], c["m"]), 0.02, 0.98)[:, None]
    r = np.arange(pa.shape[1])[None, :]
    out = np.zeros_like(pa)
    for t in range(pa.shape[1]):
        out += pa[:, t:t + 1] * stats.betabinom.pmf(r, t, p * c["kappa"], (1 - p) * c["kappa"])
    return out / out.sum(axis=1, keepdims=True)


def child(version: str, given: tuple | None = None) -> dict:
    """given: (parameters, frame) of another Engine B variant (B-G) in place of the version's saved ones."""
    from nflbet.engine.challenger import counts as C, design as D, model as M, yardage as Y
    assert M.VERSION == ("B-1.2" if version == "B-1.2" else "B-1.1")
    P, df = given if given else (load_params(version), frame(version))
    res = {}
    for i, market in enumerate(NEW):
        rng = np.random.default_rng([SEED, i])
        d, y = E1.rows_of(df.filter(pl.col("season").is_in(SCORED)), market)
        ref = pl.read_parquet(ROOT / "data" / "cache" / "allmodels" / f"{market}.parquet", columns=["player_id", "game_id", "season"])
        ref = ref.filter(pl.col("season").is_in(SCORED))
        assert set(zip(d["player_id"], d["game_id"])) == set(zip(ref["player_id"], ref["game_id"])), f"{market}: not the shared rows"
        if market == "pass_cmp":
            fit = df.filter(pl.Series(M.sample(df, "pass_att")) & pl.col("season").is_in(FIT))
            pmf = completions(M, P, C, fit, d)
            res[market] = {"rows": d.height, "chosen": "beta-binomial", "score": float(S.crps(np.cumsum(pmf, axis=1), y).mean())}
            continue
        fit = df.filter(pl.Series(fit_rows(M, df, market)))
        X, Xn = inputs(M, P, fit, market), inputs(M, P, d, market)
        yf = fit[f"y_{market}"].to_numpy().astype(float)
        if market in COUNTS:
            vol = VOLS[market][-1]
            pmfs = count_heads(C, D, X, yf, fit["position"].to_numpy(), D.instability(fit, vol), Xn, d["position"].to_numpy(),
                               D.instability(d, vol), AM.COUNT_KMAX[market])
            all_scores = {n: float(count_score(market, p, y).mean()) for n, p in pmfs.items()}
        else:
            runs = yard_heads(C, D, Y, X, yf, Xn, y, Xn, rng)
            all_scores = {n: float(S.crps_samples(r, y).mean()) for n, r in runs.items()}
        best = min(all_scores, key=all_scores.get)
        res[market] = {"rows": d.height, "chosen": best, "score": all_scores[best], "tried": all_scores}
        print(f"{version} {market}: " + ", ".join(f"{n} {v:.4f}" for n, v in all_scores.items()), flush=True)
    return res


def main() -> int:
    if len(sys.argv) == 4 and sys.argv[1] == "--child":
        res = child(sys.argv[2])
        with open(sys.argv[3], "w") as f:
            json.dump(res, f)
        return 0
    out = {}
    for version in VERSIONS:
        env = {k: v for k, v in os.environ.items() if k != "ENGINE_B_VERSION"}
        if version == "B-1.2":
            env["ENGINE_B_VERSION"] = version
        tmp = ROOT / "data" / "cache" / "allmodels" / f"events_{version}.json"
        if not tmp.exists():
            subprocess.run([sys.executable, __file__, "--child", version, str(tmp)], check=True, env=env, cwd=ROOT)
        out[version] = json.loads(tmp.read_text())
        print(version, {m: (r["chosen"], round(r["score"], 4)) for m, r in out[version].items()}, flush=True)
    ref = json.loads((ROOT / "data" / "backtests" / "props_all_models_explore.json").read_text())
    for version, res in out.items():
        for m, r in res.items():
            assert r["rows"] == ref[m]["rows"], (version, m, r["rows"], ref[m]["rows"])
    OUT_JSON.write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
