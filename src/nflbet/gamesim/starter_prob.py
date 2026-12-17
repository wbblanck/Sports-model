"""Quarterback who plays, as a probability (docs/starter_probability_preregistration.md).

Pure functions plus loaders over the nflverse cache. Everything about a game uses rows dated before it. A candidate's
features are `share`, `last`, `out`, `quest` (status-only set); the model is a conditional logit with an OTHER candidate;
the mixture forecast averages batch 1 Elo + QB over home and away candidate pairs.
"""
from __future__ import annotations

import datetime as dt
from math import erf, log, pi, sqrt
from zoneinfo import ZoneInfo

import numpy as np
import polars as pl
from scipy.optimize import minimize

from nflbet.ats import elo as E
from nflbet.gamesim import personnel as P

FEATS = ["share", "last", "out", "quest"]
MAX_C, WINDOW, LAMBDA, FLOOR = 5, 4, 1.0, 1e-9
OUT_STATUS = {"Out", "Doubtful", "Injured Reserve", "Suspension", "Physically Unable to Perform"}
QUEST_STATUS = {"Questionable", "Day-To-Day"}


def kickoff_utc(gameday, gametime) -> dt.datetime:
    h, m = (int(x) for x in str(gametime or "13:00").split(":")[:2])
    d = dt.date.fromisoformat(str(gameday)[:10])
    return dt.datetime(d.year, d.month, d.day, h, m, tzinfo=ZoneInfo("America/New_York")).astimezone(dt.UTC)


def injury_flags(inj: pl.DataFrame, sched: pl.DataFrame) -> tuple[dict, int]:
    """{(season, week, team, gsis): (out, quest)} from the last QB row per player-week not stamped after the game's
    kickoff (timing guard); rows with no game status are skipped, rows with no timestamp are kept (2025 has none).
    Returns the map and the number of rows dropped by the guard."""
    ko = {}
    for r in sched.iter_rows(named=True):
        t = kickoff_utc(r["gameday"], r["gametime"])
        for side in ("home", "away"):
            ko[(int(r["season"]), int(r["week"]), E.FRANCHISE.get(r[f"{side}_team"], r[f"{side}_team"]))] = t
    q = inj.filter(pl.col("position") == "QB", pl.col("gsis_id").is_not_null()).sort("date_modified", nulls_last=False)
    out, dropped = {}, 0
    for r in q.iter_rows(named=True):
        key = (int(r["season"]), int(r["week"]), E.FRANCHISE.get(r["team"], r["team"]))
        if key not in ko or r["report_status"] is None:  # practice-only rows carry no game status
            continue
        if r["date_modified"] is not None and r["date_modified"] > ko[key]:
            dropped += 1
            continue
        st = r["report_status"]
        out[key + (r["gsis_id"],)] = (st in OUT_STATUS, st in QUEST_STATUS)
    return out, dropped


class Cands:
    """Per-team candidate sets built from the per-QB-game table (`personnel.qb_games`)."""

    def __init__(self, qg: pl.DataFrame, rater: P.QBRater):
        self.rater = rater
        self.by = {}
        for t, s, day, gid, q, n in zip(qg["team"], qg["season"], qg["day"], qg["game_id"], qg["qb"], qg["n"]):
            self.by.setdefault(t, {}).setdefault((int(day), gid, int(s)), []).append((q, int(n)))
        self._base = {}

    def prev(self, team, day):
        return sorted(k for k in self.by.get(team, {}) if k[0] < day)

    def base_rating(self, team, day):
        """Dropback-weighted rating of the previous 4 games' quarterbacks (batch 1 convention, any season)."""
        if (team, day) not in self._base:
            plays = [x for k in self.prev(team, day)[-WINDOW:] for x in self.by[team][k]]
            self._base[(team, day)] = (sum(self.rater.rating(q, day) * n for q, n in plays) / sum(n for _, n in plays)
                                       if plays else None)
        return self._base[(team, day)]

    def delta(self, team, day, qb):
        b = self.base_rating(team, day)
        return 0.0 if b is None else self.rater.rating(qb, day) - b

    def candidates(self, team, season, day, week, flags):
        """(ids, X) where X has one row per id plus a last row of zeros for OTHER; ids may be empty."""
        prev = [k for k in self.prev(team, day) if k[2] == season][-WINDOW:]
        cnt = {}
        for k in prev:
            for q, n in self.by[team][k]:
                cnt[q] = cnt.get(q, 0) + n
        tot = sum(cnt.values())
        last = {}
        if prev:
            for q, n in self.by[team][prev[-1]]:
                last[q] = last.get(q, 0) + n
        top_last = min((q for q in last if last[q] == max(last.values())), default=None)
        inj_q = [k[3] for k in flags if k[:3] == (season, week, team)]
        ids = sorted(set(cnt) | set(inj_q), key=lambda q: (-cnt.get(q, 0), q))[:MAX_C]
        X = [[cnt.get(q, 0) / tot if tot else 0.0, float(q == top_last)] + [float(v) for v in flags.get((season, week, team, q), (False, False))]
             for q in ids]
        return ids, np.array(X + [[0.0] * len(FEATS)], float)

    def realized(self, team, gid):
        for k, v in self.by.get(team, {}).items():
            if k[1] == gid:
                tot = sum(n for _, n in v)
                return {q: n / tot for q, n in v}
        return {}


def softmax_p(X: np.ndarray, w: np.ndarray, b: float) -> np.ndarray:
    z = X @ w
    z[-1] += b  # OTHER intercept (X's last row is zeros)
    z = z - z.max()
    e = np.exp(z)
    return e / e.sum()


def fit(sets: list, lam: float = LAMBDA) -> tuple[np.ndarray, float]:
    """sets: list of (X, y) with y the soft label over X's rows (sums to 1). Penalised weighted log likelihood."""
    k = len(FEATS)

    def f(th):
        w, b = th[:k], th[k]
        s = lam * float(w @ w)
        for X, y in sets:
            s -= float(y @ np.log(np.maximum(softmax_p(X, w, b), FLOOR)))
        return s

    r = minimize(f, np.zeros(k + 1), method="L-BFGS-B")
    return r.x[:k], float(r.x[k])


def label(ids, shares: dict) -> np.ndarray:
    y = np.zeros(len(ids) + 1)
    for q, s in shares.items():
        if q in ids:
            y[ids.index(q)] += s
        else:
            y[-1] += s
    return y


def cross_entropy(y: np.ndarray, p: np.ndarray) -> float:
    return float(-(y * np.log(np.maximum(p, FLOOR))).sum())


def single_dist(n_rows: int, pick_row: int | None, h: float) -> np.ndarray:
    """Distribution that names one candidate: h on the pick, the rest spread equally over the other rows."""
    p = np.full(n_rows, (1 - h) / max(n_rows - 1, 1))
    if pick_row is not None:
        p[pick_row] = h
    return p


# ---------- margin forecasts
def norm_cdf(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


def pair_fairs(base_d, level, b, q, dh, da):
    """fair margin for each (home candidate, away candidate): batch 1 `elo_frame` arithmetic."""
    d = base_d + q * (np.asarray(dh)[:, None] - np.asarray(da)[None, :])
    mh, ma = E.means(d.ravel(), np.full(d.size, level), b)
    return (mh - ma).reshape(d.shape)


def mixture(fair: np.ndarray, wh: np.ndarray, wa: np.ndarray, result: float, sigma: float) -> dict:
    """Forecast mean, density at the result and home win probability for a probability-weighted pair set."""
    w = np.outer(wh, wa)
    mean = float((w * fair).sum())
    dens = float((w * np.exp(-0.5 * ((result - fair) / sigma) ** 2) / (sigma * sqrt(2 * pi))).sum())
    win = float(sum(w[i, j] * norm_cdf(fair[i, j] / sigma) for i in range(w.shape[0]) for j in range(w.shape[1])))
    return {"mean": mean, "logdens": log(max(dens, FLOOR)), "win": win}


def boot_p(diff, B: int = 10000, seed: int = 7) -> tuple[float, float, float]:
    """One-sided p for 'mean(diff) > 0' by resampling games with replacement: share of resamples with mean <= 0,
    plus the mean and the lower 95% bound (5th percentile)."""
    d = np.asarray(diff, float)
    rng = np.random.default_rng(seed)
    m = d[rng.integers(0, len(d), (B, len(d)))].mean(axis=1)
    return float((m <= 0).mean()), float(d.mean()), float(np.percentile(m, 5))
