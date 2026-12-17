"""nfeloqb's quarterback rating as a drop-in for our QB rating in the frozen Elo + QB
(docs/nfeloqb_term_preregistration.md). Helpers only; scripts/nfeloqb_term.py runs the test.

No nfelo code is used. The published state table (player_id, last_game_date, current_value, value_pre) is read at run
time by the script and never committed."""
from __future__ import annotations

import numpy as np
import polars as pl

from nflbet.gamesim import personnel as P

DAY = 86400


class NQBRater:
    """rating(qb, day): `current_value` (state after the game) from the quarterback's last row dated strictly before
    `day` (days since 1970); the debut level if he has no earlier row. Same call signature as QBRater."""

    def __init__(self, states: pl.DataFrame, debut: float):
        self.debut = float(debut)
        self.by: dict = {}
        s = states.select("player_id", "day", "current_value").sort("day", maintain_order=True)
        tmp: dict = {}
        for q, d, v in zip(s["player_id"], s["day"], s["current_value"]):
            tmp.setdefault(q, ([], []))
            tmp[q][0].append(d)
            tmp[q][1].append(v)
        self.by = {q: (np.array(a, dtype=np.int64), np.array(b, dtype=float)) for q, (a, b) in tmp.items()}

    def rating(self, qb, day: int) -> float:
        e = self.by.get(qb)
        if e is None:
            return self.debut
        i = int(np.searchsorted(e[0], day, side="left"))
        return float(e[1][i - 1]) if i else self.debut


def with_day(states: pl.DataFrame) -> pl.DataFrame:
    return states.with_columns(pl.col("last_game_date").cast(pl.Utf8).map_elements(P._day, return_dtype=pl.Int64).alias("day"))


def debut_level(states: pl.DataFrame, fit_seasons: list[int]) -> float:
    """Mean `value_pre` over each quarterback's first row, kept where that row's season is a fit season."""
    first = states.sort("day", maintain_order=True).group_by("player_id", maintain_order=True).first()
    return float(first.filter(pl.col("last_game_season").is_in(fit_seasons))["value_pre"].mean())


def pick_vintage(commit_times: list[tuple[str, int]], day: int, max_age_days: int = 8):
    """Newest copy committed before 00:00 UTC of `day` (days since 1970) and at most `max_age_days` older than it.
    commit_times: [(sha, unix seconds)]. Returns the sha or None."""
    t0 = day * DAY
    ok = [(ct, sha) for sha, ct in commit_times if ct < t0]
    if not ok:
        return None
    ct, sha = max(ok)
    return sha if t0 - ct <= max_age_days * DAY else None


def slope_boot(y, z, cl, B: int = 2000, seed: int = 7):
    """Least-squares slope of y on z through the origin, with week-clustered bootstrap draws.
    Returns (slope, draws); slope is nan when z is identically 0."""
    y, z = np.asarray(y, float), np.asarray(z, float)
    ids, inv = np.unique(np.asarray(cl), return_inverse=True)
    sxy, sxx = np.bincount(inv, z * y), np.bincount(inv, z * z)
    if sxx.sum() <= 0:
        return float("nan"), np.full(B, np.nan)
    idx = np.random.default_rng(seed).integers(0, len(ids), (B, len(ids)))
    num, den = sxy[idx].sum(1), sxx[idx].sum(1)
    return float(sxy.sum() / sxx.sum()), np.where(den > 0, num / np.where(den > 0, den, 1), np.nan)


def mean_boot(v, cl, B: int = 2000, seed: int = 7):
    v = np.asarray(v, float)
    ids, inv = np.unique(np.asarray(cl), return_inverse=True)
    s, n = np.bincount(inv, v), np.bincount(inv).astype(float)
    idx = np.random.default_rng(seed).integers(0, len(ids), (B, len(ids)))
    return float(s.sum() / n.sum()), s[idx].sum(1) / n[idx].sum(1)


def holm(pvals: dict, alpha: float = 0.05) -> dict:
    """Holm over one-sided p-values: {name: (threshold, passed)}; stops at the first failure."""
    order = sorted(pvals, key=lambda k: pvals[k])
    m, out, alive = len(order), {}, True
    for i, k in enumerate(order):
        thr = alpha / (m - i)
        alive = alive and pvals[k] <= thr
        out[k] = (thr, alive)
    return out
