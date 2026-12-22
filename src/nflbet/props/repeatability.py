"""Does a QB's past interception-worthy rate predict his interceptions beyond his past interception rate?
(docs/props_repeatability_preregistration.md, part A.) Attempt-level, pre-game.

Per pass attempt the predictors use only the QB's strictly EARLIER games and the league's strictly earlier weeks:
  M0  league interception rate                                              p0 = lam
  M1  shrunk past interception rate                                         p1 = (xi + m lam) / (n + m)
  M2  shrunk past interception-worthy rate scaled to interceptions          p2 = lam x ((xw + mw lamw) / (n + mw)) / lamw
  M3  blend of the two                                                      p3 = (1 - omega) p1 + omega p2
n, xi, xw are the QB's earlier attempts, interceptions and interception-worthy throws (any season from 2022);
lam, lamw are the league's pooled rates over all earlier weeks (any season from 2022). m = infinity is M0.
"""
from __future__ import annotations

import numpy as np
import polars as pl

from nflbet.props import pressure as P

M_GRID = [50.0, 100.0, 200.0, 400.0, 800.0, 1600.0, 3200.0, 1e12]
OMEGA_GRID = [round(0.1 * i, 1) for i in range(11)]
MIN_LEAGUE_PRIOR = 5000          # evaluation rows need this many earlier league attempts (burn-in weeks are history only)
CLIP = (1e-4, 0.5)

cluster_boot, boot_p, holm = P.cluster_boot, P.boot_p, P.holm


def attempts(ftn: pl.DataFrame, pbp: pl.DataFrame) -> pl.DataFrame:
    """One row per regular-season pass attempt with a complete FTN row: season, week, passer_id, play_id, iw, int."""
    p = (pbp.filter(pl.col("season_type") == "REG", pl.col("pass") == 1, pl.col("pass_attempt") == 1,
                    pl.col("qb_spike").fill_null(0) == 0, pl.col("qb_kneel").fill_null(0) == 0,
                    pl.col("passer_id").is_not_null())
         .with_columns(pl.col("play_id").cast(pl.Int64)))
    f = ftn.select(pl.col("nflverse_game_id").alias("game_id"), pl.col("nflverse_play_id").cast(pl.Int64).alias("play_id"),
                   pl.col("is_interception_worthy").cast(pl.Float64).alias("iw"))
    return (p.join(f, on=["game_id", "play_id"], how="inner").filter(pl.col("iw").is_not_null())
            .select(pl.col("season").cast(pl.Int64), pl.col("week").cast(pl.Int64), "passer_id", "play_id", "iw",
                    pl.col("interception").fill_null(0).cast(pl.Float64).alias("int")))


def with_priors(att: pl.DataFrame) -> pl.DataFrame:
    """Add n, xi, xw (the QB's earlier games), lam, lamw, n_league (league's earlier weeks) to every attempt."""
    t = (pl.col("season") * 100 + pl.col("week")).alias("t")
    games = (att.group_by("passer_id", "season", "week").agg(pl.len().cast(pl.Float64).alias("g_n"), pl.col("int").sum().alias("g_i"),
                                                            pl.col("iw").sum().alias("g_w")).with_columns(t).sort("t"))
    qb = games.with_columns(*[pl.col(c).cum_sum().shift(1).fill_null(0.0).over("passer_id").alias(o)
                              for c, o in (("g_n", "n"), ("g_i", "xi"), ("g_w", "xw"))])
    wk = (att.group_by("season", "week").agg(pl.len().cast(pl.Float64).alias("w_n"), pl.col("int").sum().alias("w_i"),
                                            pl.col("iw").sum().alias("w_w")).with_columns(t).sort("t")
          .with_columns(*[pl.col(c).cum_sum().shift(1).fill_null(0.0).alias(o) for c, o in (("w_n", "ln"), ("w_i", "li"), ("w_w", "lw"))])
          .with_columns((pl.col("li") / pl.col("ln")).alias("lam"), (pl.col("lw") / pl.col("ln")).alias("lamw"),
                        pl.col("ln").alias("n_league")))
    return (att.join(qb.select("passer_id", "season", "week", "n", "xi", "xw"), on=["passer_id", "season", "week"])
            .join(wk.select("season", "week", "lam", "lamw", "n_league"), on=["season", "week"])
            .filter(pl.col("n_league") >= MIN_LEAGUE_PRIOR))


def predict(d: pl.DataFrame, m: float, mw: float, omega: float) -> dict[str, np.ndarray]:
    n, xi, xw, lam, lamw = (d[c].to_numpy().astype(float) for c in ("n", "xi", "xw", "lam", "lamw"))
    p0 = lam
    p1 = (xi + m * lam) / (n + m)
    p2 = lam * ((xw + mw * lamw) / (n + mw)) / lamw
    p3 = (1 - omega) * p1 + omega * p2
    return {k: np.clip(v, *CLIP) for k, v in (("M0", p0), ("M1", p1), ("M2", p2), ("M3", p3))}


def loss(p: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Per-attempt log loss."""
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def fit(d: pl.DataFrame) -> dict:
    """m, mw, omega minimizing log loss on `d` (ties: the larger m / mw, the smaller omega = more shrinkage)."""
    y = d["int"].to_numpy().astype(float)
    best1 = min((float(loss(predict(d, m, 1e12, 0.0)["M1"], y).mean()), -m, m) for m in M_GRID)
    best2 = min((float(loss(predict(d, 1e12, mw, 1.0)["M3"], y).mean()), -mw, mw) for mw in M_GRID)
    m, mw = best1[2], best2[2]
    om = min((float(loss(predict(d, m, mw, o)["M3"], y).mean()), o) for o in OMEGA_GRID)[1]
    return {"m": m, "mw": mw, "omega": om}


def cluster_ids(d: pl.DataFrame) -> np.ndarray:
    """One cluster per QB-season."""
    return (d["passer_id"] + "_" + d["season"].cast(pl.Utf8)).to_numpy()


def evaluate(att: pl.DataFrame, fit_seasons=(2022, 2023), confirm_seasons=(2024, 2025), alpha: float = 0.05) -> dict:
    """The registered tests on an attempts frame (see `attempts`). A: shrunk past interception rate beats the league rate.
    B: adding the interception-worthy rate beats the interception rate alone. C: the interception-worthy rate alone beats
    the interception rate alone. Differences are challenger minus null log loss (negative = challenger better)."""
    d = with_priors(att)
    tr, co = d.filter(pl.col("season").is_in(list(fit_seasons))), d.filter(pl.col("season").is_in(list(confirm_seasons)))
    prm = fit(tr)
    y = co["int"].to_numpy().astype(float)
    pr = predict(co, prm["m"], prm["mw"], prm["omega"])
    ll = {k: loss(v, y) for k, v in pr.items()}
    diffs = {"A": ll["M1"] - ll["M0"], "B": ll["M3"] - ll["M1"], "C": ll["M2"] - ll["M1"]}
    cl, season = cluster_ids(co), co["season"].to_numpy()
    res, pv = {}, {}
    for k, dv in diffs.items():
        bs = cluster_boot(dv, cl)
        pv[k] = boot_p(bs)
        res[k] = {"diff": float(dv.mean()), "ci95": [float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))], "p": pv[k],
                  "diff_by_season": {str(s): float(dv[season == s].mean()) for s in confirm_seasons}}
    rej = holm(pv, alpha)
    cond = {"A": prm["m"] < 1e11, "B": prm["omega"] > 0, "C": True}
    for k, r in res.items():
        r["holm_reject"], r["condition_on_fit"] = rej[k], bool(cond[k])
        r["passes"] = bool(cond[k] and r["diff"] < 0 and rej[k])
    return {"fit": prm, "n_fit": tr.height, "n_confirm": co.height, "n_clusters_confirm": int(len(np.unique(cl))),
            "mean_log_loss": {k: float(v.mean()) for k, v in ll.items()},
            "ints_actual": float(y.sum()), "ints_predicted": {k: float(v.sum()) for k, v in pr.items()}, "tests": res}
