"""Parts B and C of docs/gamesim_inputs_preregistration.md: game-level adjustments to the simulator's fair margin (venue home field, rest, bye,
divisional, early season) and recalibration from earlier seasons (win-probability Platt fit, margin scale)."""
from __future__ import annotations

import numpy as np
import polars as pl

K_VENUE = 32.0
REST_CAP = 7.0
TERMS = ["rest", "hbye", "abye", "div_fair", "early_fair"]


def prep(fair: pl.DataFrame, sched: pl.DataFrame) -> pl.DataFrame:
    """fair: season, week, game_id, result, neutral, fair, p_home. sched: game_id, home_rest, away_rest, div_game, stadium_id."""
    s = sched.select("game_id", "home_rest", "away_rest", "div_game", "stadium_id")
    x = fair.join(s, on="game_id", how="left").sort(["season", "week", "game_id"])
    return x.with_columns(
        (pl.col("result").cast(pl.Float64) - pl.col("fair")).alias("resid"),
        (pl.col("home_rest") - pl.col("away_rest")).clip(-REST_CAP, REST_CAP).cast(pl.Float64).alias("rest"),
        (pl.col("home_rest") >= 10).cast(pl.Float64).alias("hbye"), (pl.col("away_rest") >= 10).cast(pl.Float64).alias("abye"),
        (pl.col("div_game").cast(pl.Float64) * pl.col("fair")).alias("div_fair"),
        ((pl.col("week") <= 4).cast(pl.Float64) * pl.col("fair")).alias("early_fair"))


def venue_term(x: pl.DataFrame, k: float = K_VENUE) -> np.ndarray:
    """Walk-forward venue effect per game: n/(n+k) x (venue mean residual - league mean residual) over strictly earlier weeks, non-neutral games only."""
    season, week = x["season"].to_numpy(), x["week"].to_numpy()
    st = x["stadium_id"].to_list()
    neutral = x["neutral"].to_numpy()
    r = x["resid"].to_numpy()
    order = np.argsort(season * 100 + week, kind="stable")
    out = np.zeros(len(x))
    cnt, sm = {}, {}
    tot_n, tot_s = 0, 0.0
    i = 0
    while i < len(order):
        j = i
        key = season[order[i]] * 100 + week[order[i]]
        while j < len(order) and season[order[j]] * 100 + week[order[j]] == key:
            j += 1
        grp = order[i:j]
        lm = tot_s / tot_n if tot_n else 0.0
        for g in grp:
            if not neutral[g] and cnt.get(st[g], 0) > 0:
                n = cnt[st[g]]
                out[g] = n / (n + k) * (sm[st[g]] / n - lm)
        for g in grp:
            if not neutral[g]:
                cnt[st[g]] = cnt.get(st[g], 0) + 1
                sm[st[g]] = sm.get(st[g], 0.0) + r[g]
                tot_n += 1
                tot_s += r[g]
        i = j
    return out


def design(x: pl.DataFrame, terms=TERMS) -> np.ndarray:
    return np.column_stack([x[t].to_numpy() for t in terms]) if terms else np.zeros((x.height, 0))


def fit_terms(x: pl.DataFrame, venue: np.ndarray, terms=TERMS, use_venue=True) -> np.ndarray:
    """Least squares (no intercept) of residual (minus the venue term if used) on the terms."""
    y = x["resid"].to_numpy() - (venue if use_venue else 0.0)
    if not terms:
        return np.zeros(0)
    return np.linalg.lstsq(design(x, terms), y, rcond=None)[0]


def adjust(x: pl.DataFrame, venue: np.ndarray, beta: np.ndarray, terms=TERMS, use_venue=True) -> np.ndarray:
    return x["fair"].to_numpy() + (venue if use_venue else 0.0) + (design(x, terms) @ beta if terms else 0.0)


def platt_fit(p: np.ndarray, y: np.ndarray, iters: int = 50) -> tuple[float, float]:
    """Logistic recalibration y ~ sigmoid(a + b logit(p)), soft labels allowed, by Newton steps. Returns (a, b)."""
    z = np.log(np.clip(p, 0.02, 0.98) / (1 - np.clip(p, 0.02, 0.98)))
    X = np.column_stack([np.ones_like(z), z])
    w = np.array([0.0, 1.0])
    for _ in range(iters):
        q = 1 / (1 + np.exp(-(X @ w)))
        g = X.T @ (y - q)
        H = (X * (q * (1 - q))[:, None]).T @ X + 1e-9 * np.eye(2)
        step = np.linalg.solve(H, g)
        w = w + step
        if np.abs(step).max() < 1e-10:
            break
    return float(w[0]), float(w[1])


def platt_apply(p, a, b):
    z = np.log(np.clip(p, 0.02, 0.98) / (1 - np.clip(p, 0.02, 0.98)))
    return 1 / (1 + np.exp(-(a + b * z)))


def logloss(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def margin_scale(fair: np.ndarray, result: np.ndarray, lo=0.8, hi=1.2) -> float:
    s = float((fair * result).sum() / (fair * fair).sum())
    return min(max(s, lo), hi)
