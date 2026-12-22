"""FTN charting inputs vs the simulator's team numbers (docs/ftn_sim_preregistration.md).

Per team-game FTN counts, pre-game recency-weighted FTN rates (same half-life, prior size and season carry-over as the simulator's team
numbers, `teams.py`), and four out-of-sample tests of whether adding one FTN rate improves the prediction of a team-game outcome beyond the
simulator's existing offense and defense numbers. Pre-game information only: a rate never includes the game it predicts.
"""
from __future__ import annotations

import numpy as np
import polars as pl

H, K, R = 8.0, 8.0, 0.7                      # the simulator's constants (teams.py), not tuned here
# FTN rate -> (numerator column, denominator column), per entity ("off" = offense team, "def" = defense team)
RATES = {"blitz_def": ("nb", "db", "def"), "pa_off": ("pa", "db", "off"), "catch_off": ("catch", "tg", "off")}
# test name -> (outcome kind, success column, trials column, existing offense factor, existing defense factor, FTN rate, side of the FTN rate)
TESTS = {
    "T1_sack_blitz": ("logit", "sack", "db", "osack", "dsack", "blitz_def", "opp"),
    "T2_comp_blitz": ("logit", "comp", "natt", "ocomp", "dcomp", "blitz_def", "opp"),
    "T3_ypc_playaction": ("wls", "comp_y", "comp", "oypc", "dypc", "pa_off", "team"),
    "T4_comp_catchable": ("logit", "comp", "natt", "ocomp", "dcomp", "catch_off", "team"),
}


def ftn_counts(j: pl.DataFrame) -> tuple[pl.DataFrame, pl.DataFrame]:
    """j: scrimmage plays joined to FTN (no accepted-penalty rows). Returns (offense table keyed game_id, team; defense table keyed game_id, team)."""
    f = lambda c: pl.col(c).fill_null(False)  # noqa: E731
    sk = (pl.col("sack").fill_null(0) == 1)
    sc = (pl.col("qb_scramble").fill_null(0) == 1) & ~sk
    d = j.filter(~pl.col("is_pen")).with_columns(sk.alias("sk"), sc.alias("sc"))
    db = pl.col("is_db")
    att = db & ~pl.col("sk") & ~pl.col("sc")
    tgt = att & ~f("is_throw_away")
    g = d.group_by("game_id", "posteam", "defteam").agg(
        db.sum().alias("db"), (db & (pl.col("n_blitzers").fill_null(0) >= 1)).sum().alias("nb"),
        (db & f("is_play_action")).sum().alias("pa"), tgt.sum().alias("tg"), (tgt & f("is_catchable_ball")).sum().alias("catch"))
    off = g.select("game_id", pl.col("posteam").alias("team"), "db", "nb", "pa", "tg", "catch")
    dfn = g.select("game_id", pl.col("defteam").alias("team"), "db", "nb")
    return off, dfn


def pre_rates(tab: pl.DataFrame, num: str, den: str, league: float, mean_den: float, order: pl.DataFrame) -> pl.DataFrame:
    """tab: one row per (season, week, game_id, team) with columns num, den. Returns pre-game rate for each such row:
    recency-weighted (half-life H games within the season) with a prior worth K games at league + R x (last season's final estimate - league).
    Strictly earlier games only. `order` supplies season and week for each game_id."""
    t = tab.join(order, on="game_id", how="left").sort("season", "week")
    out, prior = [], {}
    kn = K * mean_den
    for season in sorted(t["season"].unique().to_list()):
        s = t.filter(pl.col("season") == season)
        hist: dict = {}

        def est(team):
            xs = hist.get(team, [])
            n = len(xs)
            w = np.array([0.5 ** ((n - 1 - i) / H) for i in range(n)])
            p0 = league + R * (prior.get(team, league) - league)
            nu = float(sum(wi * x[0] for wi, x in zip(w, xs)))
            de = float(sum(wi * x[1] for wi, x in zip(w, xs)))
            return (nu + kn * p0) / (de + kn)

        for week in sorted(s["week"].unique().to_list()):
            g = s.filter(pl.col("week") == week)
            pre = {r["team"]: est(r["team"]) for r in g.iter_rows(named=True)}
            for r in g.iter_rows(named=True):
                out.append({"season": season, "week": week, "game_id": r["game_id"], "team": r["team"], "pre": pre[r["team"]]})
            for r in g.iter_rows(named=True):
                hist.setdefault(r["team"], []).append((r[num], r[den]))
        prior = {tm: est(tm) for tm in hist}
    return pl.DataFrame(out)


def fit_logit(X, y, n, iters=60, ridge=1e-8):
    """Binomial logistic regression (y successes of n trials), Newton's method."""
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        p = 1 / (1 + np.exp(-X @ b))
        g = X.T @ (y - n * p) - ridge * b
        Hh = (X * (n * p * (1 - p))[:, None]).T @ X + ridge * np.eye(X.shape[1])
        st = np.linalg.solve(Hh, g)
        b += st
        if np.abs(st).max() < 1e-10:
            break
    return b


def fit_wls(X, y, w, ridge=1e-8):
    A = (X * w[:, None]).T @ X + ridge * np.eye(X.shape[1])
    return np.linalg.solve(A, (X * w[:, None]).T @ y)


def loglik(X, b, y, n):
    """Per-row binomial log-likelihood without the constant binomial coefficient."""
    z = X @ b
    return y * z - n * np.logaddexp(0, z)


def row_scores(kind, Xb, Xf, bb, bf, y, n):
    """Per-row improvement of the full model over the baseline (positive = FTN term helps). logit: log-likelihood; wls: squared error x weight."""
    if kind == "logit":
        return loglik(Xf, bf, y, n) - loglik(Xb, bb, y, n)
    return n * ((y - Xb @ bb) ** 2 - (y - Xf @ bf) ** 2)


def design(df: pl.DataFrame, offc: str, defc: str, extra: str):
    one = np.ones(df.height)
    Xb = np.c_[one, df[offc].to_numpy(), df["opp_" + defc].to_numpy()]
    return Xb, np.c_[Xb, df[extra].to_numpy()]


def cluster_interval(score: np.ndarray, clusters: np.ndarray, weight: np.ndarray, tail: float, reps: int = 4000, seed: int = 7):
    """Mean improvement per unit weight with a cluster bootstrap interval (two-sided, `tail` in each end)."""
    cl, inv = np.unique(clusters, return_inverse=True)
    cs, cw = np.bincount(inv, weights=score), np.bincount(inv, weights=weight)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(cl), (reps, len(cl)))
    est = cs[idx].sum(1) / cw[idx].sum(1)
    return float(cs.sum() / cw.sum()), float(np.quantile(est, tail)), float(np.quantile(est, 1 - tail))


# ---- play-action input for the simulator (docs/ftn_pa_preregistration.md); off unless a caller passes the shift to the engine inputs
PA_COEF = 5.446181607864076        # yards per completion per unit of centered play-action rate, T3 fit on 2022-23 (data/backtests/ftn_sim_test_confirm.json)


def pa_shift(pa_pre: pl.DataFrame, ypc_league: float, coef: float = PA_COEF) -> dict:
    """{(game_id, team): {"ypc": shift}}: log yards-per-completion shift = coef x centered pre-game play-action rate / league yards per completion.
    pa_pre has game_id, team and pa_off (pre-game rate minus the frozen 2022-23 league rate). Same format as the personnel shifts (`run.chunk_inputs`)."""
    return {(r["game_id"], r["team"]): {"ypc": coef * r["pa_off"] / ypc_league} for r in pa_pre.iter_rows(named=True)}
