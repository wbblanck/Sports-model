"""Playing-surface mismatch term (docs/surface_mismatch_preregistration.md). Pure functions over a schedule frame; no outcome is read here
except in `fit` and `cluster_boot`, which take residuals as arguments."""
from __future__ import annotations

from bisect import bisect_left

import numpy as np
import polars as pl

NATURAL, ARTIFICIAL = "N", "A"
ARTIFICIAL_NAMES = {"astroplay", "a_turf"}


def surface_class(s):
    """Registered rule: natural if the lower-cased, stripped string contains 'grass'; artificial if it contains 'turf' or is astroplay/a_turf;
    blank/None = unknown (None). Any other non-blank string raises: it must be reported and the rule amended before anything is read."""
    if s is None:
        return None
    v = str(s).strip().lower()
    if v == "":
        return None
    if "grass" in v:
        return NATURAL
    if "turf" in v or v in ARTIFICIAL_NAMES:
        return ARTIFICIAL
    raise ValueError(f"unmapped surface string {s!r}")


def _key(season, week):
    return int(season) * 100 + int(week)


def usual_before(history_keys, history_cls, q, window=8):
    """Usual class from the last `window` known-class home games strictly before key q (history sorted by key). Majority; tie -> most recent. None if none."""
    pos = bisect_left(history_keys, q)
    last = history_cls[max(0, pos - window):pos]
    if not last:
        return None
    a = sum(1 for c in last if c == ARTIFICIAL)
    n = len(last) - a
    return ARTIFICIAL if a > n else NATURAL if n > a else last[-1]


def features(sched: pl.DataFrame, window: int = 8) -> pl.DataFrame:
    """One row per schedule game: game_id, game_cls, home_usual, away_usual, HT, AT, M, M_NA, M_AN (see the registration). Uses only home games
    strictly earlier than the game by (season, week) for each team's usual surface; the game's own surface only enters M's condition."""
    rows = sched.select("game_id", "season", "week", "home_team", "away_team", "location", "surface").sort(["season", "week", "game_id"]).to_dicts()
    hist: dict[str, tuple[list, list]] = {}
    for r in rows:
        r["cls"] = surface_class(r["surface"])
        if r["location"] != "Neutral" and r["cls"] is not None:
            k, c = hist.setdefault(r["home_team"], ([], []))
            k.append(_key(r["season"], r["week"]))
            c.append(r["cls"])
    out = []
    for r in rows:
        q = _key(r["season"], r["week"])
        hu = usual_before(*hist.get(r["home_team"], ([], [])), q, window)
        au = usual_before(*hist.get(r["away_team"], ([], [])), q, window)
        neutral = r["location"] == "Neutral"
        known = (not neutral) and r["cls"] is not None and hu is not None and au is not None
        m = known and r["cls"] == hu and au != hu
        out.append({"game_id": r["game_id"], "game_cls": r["cls"], "home_usual": hu, "away_usual": au,
                    "HT": float(hu == ARTIFICIAL) if not neutral else 0.0, "AT": float(au == ARTIFICIAL) if not neutral else 0.0,
                    "M": float(m), "M_NA": float(m and hu == NATURAL), "M_AN": float(m and hu == ARTIFICIAL)})
    return pl.DataFrame(out)


def features_lookahead(sched: pl.DataFrame) -> pl.DataFrame:
    """nfelohfa-style comparator (NOT valid for forecasting): a team's local surface = its most-played home class in the same season, later games included."""
    rows = sched.select("game_id", "season", "home_team", "away_team", "location", "surface").to_dicts()
    cnt: dict = {}
    for r in rows:
        c = surface_class(r["surface"])
        if r["location"] != "Neutral" and c is not None:
            cnt.setdefault((r["season"], r["home_team"]), {"N": 0, "A": 0})[c] += 1

    def local(season, team):
        d = cnt.get((season, team))
        return None if d is None or d["N"] == d["A"] else (ARTIFICIAL if d["A"] > d["N"] else NATURAL)
    out = []
    for r in rows:
        c = surface_class(r["surface"])
        hl, al = local(r["season"], r["home_team"]), local(r["season"], r["away_team"])
        neutral = r["location"] == "Neutral"
        m = (not neutral) and c is not None and hl is not None and al is not None and c == hl and al != hl
        out.append({"game_id": r["game_id"], "HT_la": float((hl == ARTIFICIAL) and not neutral), "AT_la": float((al == ARTIFICIAL) and not neutral), "M_la": float(m)})
    return pl.DataFrame(out)


def design(x: pl.DataFrame, cols) -> np.ndarray:
    return np.column_stack([x[c].to_numpy().astype(float) for c in cols])


def fit(x: pl.DataFrame, cols) -> np.ndarray:
    """Least squares, no intercept, of resid on the columns."""
    return np.linalg.lstsq(design(x, cols), x["resid"].to_numpy(), rcond=None)[0]


def predict(x: pl.DataFrame, cols, beta, base=None) -> np.ndarray:
    return (x["fair"].to_numpy() if base is None else base) + design(x, cols) @ np.asarray(beta)


def cluster_boot(score: np.ndarray, clusters: np.ndarray, reps: int = 4000, seed: int = 7):
    """Season-week cluster bootstrap of the mean of per-game `score`. Returns (mean, lo95, hi95, two-sided p, bootstrap std)."""
    cl, inv = np.unique(clusters, return_inverse=True)
    cs, cn = np.bincount(inv, weights=score), np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(cl), (reps, len(cl)))
    est = cs[idx].sum(1) / cn[idx].sum(1)
    p = min(1.0, 2 * min(((est <= 0).sum() + 1) / (reps + 1), ((est >= 0).sum() + 1) / (reps + 1)))
    return float(cs.sum() / cn.sum()), float(np.quantile(est, 0.025)), float(np.quantile(est, 0.975)), float(p), float(est.std())


def coef_boot(x: pl.DataFrame, cols, which: int, reps: int = 2000, seed: int = 7):
    """Season-week cluster bootstrap of one fitted coefficient (refit on resampled clusters). Returns (estimate, lo95, hi95, std)."""
    cl = (x["season"].to_numpy() * 100 + x["week"].to_numpy())
    u, inv = np.unique(cl, return_inverse=True)
    groups = [np.where(inv == i)[0] for i in range(len(u))]
    X, y = design(x, cols), x["resid"].to_numpy()
    rng = np.random.default_rng(seed)
    est = []
    for _ in range(reps):
        pick = rng.integers(0, len(u), len(u))
        ii = np.concatenate([groups[i] for i in pick])
        est.append(np.linalg.lstsq(X[ii], y[ii], rcond=None)[0][which])
    est = np.array(est)
    b = np.linalg.lstsq(X, y, rcond=None)[0][which]
    return float(b), float(np.quantile(est, 0.025)), float(np.quantile(est, 0.975)), float(est.std())
