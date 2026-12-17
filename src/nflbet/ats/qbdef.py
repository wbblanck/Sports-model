"""Opponent-defense adjustment of quarterback ratings (docs/qb_opp_defense_preregistration.md).

Pure functions on QB-game tables; no data is fetched here. A QB-game table has one row per quarterback and game with
columns qb, game_id, season, week, team, opp, day (days since 1970-01-01), n (dropbacks) and s (sum of EPA over them).
`opp` is the defense faced.

  qb_games_opp(pbp)            the table, from nflverse play-by-play (same rows as personnel.qb_games, plus opp)
  defense_ratings(qg, Dd, Kd)  arm P: pre-game pass-defense rating of the opponent for every QB-game
  adjust(qg, Dd, Kd, lam)      arm P: s replaced by s - lam * n * Def(opponent)
  JointRater(...)              arm J: weekly joint ridge of QB and defense effects; `.rating(qb, day)` like QBRater
  qb_level_frame, boot_draws   the QB-level tests and the week-clustered bootstrap
Everything uses only games dated strictly before the day (P) or before the first game of the week (J).
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import polars as pl

from .elo import FRANCHISE


def _day(s) -> int:
    return (dt.date.fromisoformat(str(s)[:10]) - dt.date(1970, 1, 1)).days


def qb_games_opp(pbp: pl.DataFrame) -> pl.DataFrame:
    d = pbp.filter(pl.col("season_type") == "REG", pl.col("qb_dropback") == 1, pl.col("qb_epa").is_not_null()) \
        .with_columns(pl.coalesce("passer_player_id", "rusher_player_id").alias("qb"),
                      pl.col("posteam").replace(FRANCHISE).alias("team"), pl.col("defteam").replace(FRANCHISE).alias("opp"))
    g = d.filter(pl.col("qb").is_not_null()).group_by("qb", "game_id", "game_date", "season", "week", "team", "opp") \
        .agg(pl.len().alias("n"), pl.col("qb_epa").sum().alias("s"))
    return g.with_columns(pl.col("game_date").map_elements(_day, return_dtype=pl.Int64).alias("day")).sort("day")


# ---------------------------------------------------------------- arm P
def defense_ratings(qg: pl.DataFrame, dd: float, kd: float) -> dict:
    """{(game_id, defense): Def} where Def_T(d) = sum_T w (s - L n) / (sum_T w n + kd), w = 0.5^((d - day) / dd) over all
    dropbacks against T on days strictly before d, L the league mean EPA per dropback under the same weights. Positive =
    weaker pass defense than average. A defense with no earlier game has Def 0."""
    tg = qg.group_by("game_id", "opp").agg(pl.col("day").first(), pl.col("n").sum(), pl.col("s").sum())
    day = tg["day"].to_numpy().astype(float)
    n = tg["n"].to_numpy().astype(float)
    s = tg["s"].to_numpy().astype(float)
    team = tg["opp"].to_numpy()
    gid = tg["game_id"].to_list()
    by_team = {t: np.where(team == t)[0] for t in np.unique(team)}
    out: dict = {}
    for d in np.unique(day):
        prior = day < d
        if not prior.any():
            for i in np.where(day == d)[0]:
                out[(gid[i], team[i])] = 0.0
            continue
        w = np.zeros_like(day)
        w[prior] = 0.5 ** ((d - day[prior]) / dd)
        lg = float((w * s).sum() / (w * n).sum())
        for i in np.where(day == d)[0]:
            ix = by_team[team[i]]
            ix = ix[prior[ix]]
            den = float((w[ix] * n[ix]).sum()) + kd
            out[(gid[i], team[i])] = float((w[ix] * (s[ix] - lg * n[ix])).sum() / den) if ix.size else 0.0
    return out


def adjust(qg: pl.DataFrame, dd: float, kd: float, lam: float) -> pl.DataFrame:
    """Arm P table: s_adj = s - lam * n * Def(opponent, game day), returned in column s (raw sum kept as s_raw)."""
    dr = defense_ratings(qg, dd, kd)
    de = np.array([dr[(g, o)] for g, o in zip(qg["game_id"], qg["opp"])])
    return qg.with_columns(pl.col("s").alias("s_raw"), (pl.col("s") - lam * pl.col("n") * pl.Series(de)).alias("s"))


# ---------------------------------------------------------------- arm J
class JointRater:
    """Weekly joint ridge: y_g - r0 = a_QB + b_DEF + e, weights n * 0.5^((d0 - day)/dj), rows from the four years before d0
    (d0 = first game day of the week), penalties lam_q on a and lam_d on b, defense effects averaging 0 (dropback weighted)
    through an added constraint. rating(qb, day) = r0 + a_QB from the fit before the week containing `day`; r0 for a QB
    with no rows in the window. Same interface as personnel.QBRater."""

    def __init__(self, qg: pl.DataFrame, r0: float, dj: float, lam_q: float = 200.0, lam_d: float = 600.0,
                 years: float = 4.0, constraint: bool = True):
        qg = qg.sort("day")
        self.r0, self.dj, self.lam_q, self.lam_d, self.years, self.constraint = r0, dj, lam_q, lam_d, years, constraint
        self.day = qg["day"].to_numpy().astype(float)
        self.n = qg["n"].to_numpy().astype(float)
        self.y = qg["s"].to_numpy().astype(float) / self.n
        self.qb = qg["qb"].to_numpy()
        self.opp = qg["opp"].to_numpy()
        self.wk = np.sort(qg.group_by("season", "week").agg(pl.col("day").min())["day"].to_numpy().astype(float))
        self._cache: dict = {}

    def week_start(self, day: float):
        i = int(np.searchsorted(self.wk, day, side="right")) - 1
        return None if i < 0 else float(self.wk[i])

    def fit(self, d0: float):
        if d0 in self._cache:
            return self._cache[d0]
        m = (self.day < d0) & (self.day >= d0 - 365.0 * self.years)
        if not m.any():
            self._cache[d0] = ({}, {})
            return self._cache[d0]
        w = self.n[m] * 0.5 ** ((d0 - self.day[m]) / self.dj)
        y = self.y[m] - self.r0
        qbs, qi = np.unique(self.qb[m], return_inverse=True)
        ds, di = np.unique(self.opp[m], return_inverse=True)
        nq, nd = len(qbs), len(ds)
        A = np.zeros((nq + nd, nq + nd))
        wq, wd = np.bincount(qi, w, nq), np.bincount(di, w, nd)
        A[np.arange(nq), np.arange(nq)] += wq + self.lam_q
        A[nq + np.arange(nd), nq + np.arange(nd)] += wd + self.lam_d
        np.add.at(A, (qi, nq + di), w)
        np.add.at(A, (nq + di, qi), w)
        if self.constraint:
            u = wd / wd.sum()
            A[nq:, nq:] += 1e8 * np.outer(u, u)
        rhs = np.concatenate([np.bincount(qi, w * y, nq), np.bincount(di, w * y, nd)])
        x = np.linalg.solve(A, rhs)
        self._cache[d0] = (dict(zip(qbs.tolist(), x[:nq])), dict(zip(ds.tolist(), x[nq:])))
        return self._cache[d0]

    def rating(self, qb, day: int) -> float:
        d0 = self.week_start(float(day))
        if d0 is None:
            return self.r0
        return float(self.r0 + self.fit(d0)[0].get(qb, 0.0))


# ---------------------------------------------------------------- tests
def qb_level_frame(qg_raw: pl.DataFrame, raters: dict, min_n: int = 15, first_week: int = 2) -> pl.DataFrame:
    """One row per QB-game with at least min_n dropbacks from week first_week: raw EPA per dropback `y`, weight `n`, and the
    pre-game rating of each arm in `raters` ({name: object with .rating(qb, day)})."""
    r = qg_raw.filter(pl.col("n") >= min_n, pl.col("week") >= first_week).sort("day")
    out = r.select("game_id", "qb", "season", "week", "n", (pl.col("s") / pl.col("n")).alias("y"))
    for name, rt in raters.items():
        out = out.with_columns(pl.Series(name, [rt.rating(q, d) for q, d in zip(r["qb"], r["day"])]))
    return out


def qb_level_d(y, n, r_u, r_x) -> np.ndarray:
    """Per-game dropback-weighted drop in squared error of arm X against U; the statistic is d[ix].sum() / n[ix].sum()."""
    y, n, r_u, r_x = (np.asarray(v, float) for v in (y, n, r_u, r_x))
    return n * ((y - r_u) ** 2 - (y - r_x) ** 2)


def margin_d(fair_u, fair_x, margin) -> np.ndarray:
    """Per-game |U - margin| - |X - margin| (positive = X closer), as batch 1 H4."""
    fair_u, fair_x, margin = (np.asarray(v, float) for v in (fair_u, fair_x, margin))
    return np.abs(fair_u - margin) - np.abs(fair_x - margin)


def boot_draws(stat, clusters, b: int = 2000, seed: int = 7):
    """Week-clustered bootstrap of stat(index array); returns (point, draws). Same scheme as scripts/batch1.py."""
    cl = np.asarray(clusters)
    ids = np.unique(cl)
    grp = [np.where(cl == c)[0] for c in ids]
    rng = np.random.default_rng(seed)
    draws = np.array([stat(np.concatenate([grp[j] for j in rng.integers(0, len(ids), len(ids))])) for _ in range(b)])
    return stat(np.arange(len(cl))), draws


def one_sided_p(draws) -> float:
    return float((np.asarray(draws) <= 0).mean())
