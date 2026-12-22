"""Weather terms on the simulator's Part A loss (docs/gamesim_weather_preregistration.md).

Per team-game and target, the baseline prediction (offense factor + opponent defense factor, `teams.factors`) gets an additive shift from the
game's weather: logit scale for comp and int, log scale for ypc and ypr. Coefficients are fitted on explore team-games and frozen. Loss
definitions are those of `inputs_test.losses`. No simulator run.
"""
from __future__ import annotations

import math

import numpy as np
import polars as pl

from . import inputs_test as IT, teams as TM

MOD = ["comp", "int", "ypc", "ypr"]          # the four modified targets
KN_TO_MPH = 1.15078
INDOOR = ("dome", "closed")
OUTDOOR = ("outdoors", "open")
ARMS = {"B0": None, "B1": "none", "W1": "F1", "W2": "F2", "W1w": "F1w", "W1t": "F1t", "W1i": "F1i"}


# ---------------------------------------------------------------- weather table and features
def weather_table(sched: pl.DataFrame, obs: pl.DataFrame) -> pl.DataFrame:
    """sched: game_id, roof, location. obs: game_id, temp_f, wind_kn (outdoor games only). Returns game_id, indoor (0/1), wind_kn, temp_f.
    Indoor games (any site) get zeros. Outdoor games need a non-neutral site and both values; null roof is dropped."""
    s = sched.select("game_id", "roof", "location").join(obs.select("game_id", "temp_f", "wind_kn"), on="game_id", how="left")
    ind = s.filter(pl.col("roof").is_in(INDOOR)).select("game_id", pl.lit(1).alias("indoor"), pl.lit(0.0).alias("wind_kn"),
                                                        pl.lit(0.0).alias("temp_f"))
    out = s.filter(pl.col("roof").is_in(OUTDOOR), pl.col("location") != "Neutral", pl.col("temp_f").is_not_null(),
                   pl.col("wind_kn").is_not_null()).select("game_id", pl.lit(0).alias("indoor"), "wind_kn", "temp_f")
    return pl.concat([ind.with_columns(pl.col("indoor").cast(pl.Int64)), out.with_columns(pl.col("indoor").cast(pl.Int64))]).sort("game_id")


def _scurve(x, mp):
    return 1.0 / (1.0 + 1.5 ** (-(x - mp) * 10.0 / mp))


def features(indoor, wind_kn, temp_f, form: str) -> np.ndarray:
    """Design matrix (rows = team-games) for a form: 'none' (intercept only), 'F1', 'F2', and the F1 pieces 'F1w', 'F1t', 'F1i'.
    Weather columns are 0 for indoor games."""
    indoor, wind_kn, temp_f = (np.asarray(a, dtype=float) for a in (indoor, wind_kn, temp_f))
    out = indoor == 0
    one = np.ones_like(indoor)
    if form == "none":
        return one[:, None]
    if form in ("F1", "F1w", "F1t", "F1i"):
        x1 = np.where(out, wind_kn / 10.0, 0.0)
        x2 = np.where(out, (temp_f - 60.0) / 10.0, 0.0)
        cols = {"F1": [one, x1, x2, indoor], "F1w": [one, x1], "F1t": [one, x2], "F1i": [one, indoor]}[form]
        return np.stack(cols, 1)
    if form == "F2":
        x = np.clip(wind_kn * KN_TO_MPH - 5.0, 0.0, 30.0)
        sw = np.where(out, _scurve(x, 18.0), 0.0)
        sc = np.where(out, 1.0 - _scurve(np.maximum(0.0, temp_f), 32.0), 0.0)
        return np.stack([one, sw, sc, indoor], 1)
    raise ValueError(form)


# ---------------------------------------------------------------- baseline table
def _lo(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def base_table(gs: pl.DataFrame, fac: pl.DataFrame, lg: dict) -> pl.DataFrame:
    """One row per team-game with, for each modified target t: n_t trials, y_t successes (rates) or observed log yield (yards), b_t baseline
    prediction on its scale. Same joins as `inputs_test.losses`."""
    f_o = fac.select("game_id", "team", *[c for c in fac.columns if c.startswith("o")])
    f_d = fac.select("game_id", pl.col("team").alias("opp"), *[c for c in fac.columns if c.startswith("d")])
    x = gs.join(f_o, on=["game_id", "team"], how="inner").join(f_d, on=["game_id", "opp"], how="inner")
    out = {"season": x["season"].to_numpy(), "week": x["week"].to_numpy(), "game_id": x["game_id"].to_list(), "team": x["team"].to_list()}
    for f, (a, b) in TM.RATES.items():
        if f not in MOD:
            continue
        out["n_" + f] = x[b].to_numpy().astype(float)
        out["y_" + f] = x[a].to_numpy().astype(float)
        out["b_" + f] = math.log(lg[f] / (1 - lg[f])) + x["o" + f].to_numpy() + x["d" + f].to_numpy()
    for f, (a, b) in TM.YARDS.items():
        if f not in MOD:
            continue
        n = x[b].to_numpy().astype(float)
        y = x[a].to_numpy().astype(float)
        out["n_" + f] = n
        out["y_" + f] = np.where(n > 0, np.log(np.maximum(y / np.maximum(n, 1), IT.YARD_FLOOR)), 0.0)
        out["b_" + f] = math.log(lg[f]) + x["o" + f].to_numpy() + x["d" + f].to_numpy()
    return pl.DataFrame(out)


def attach_weather(T: pl.DataFrame, W: pl.DataFrame) -> pl.DataFrame:
    """Keep team-games whose game has a weather row (identical rows for every arm)."""
    return T.join(W, on="game_id", how="inner")


# ---------------------------------------------------------------- fit and loss
def is_rate(t):
    return t in TM.RATES


def fit(T: pl.DataFrame, t: str, X: np.ndarray, mask: np.ndarray | None = None) -> np.ndarray:
    """Coefficients for target t on the rows of T (optionally masked). Rates: logistic regression with the baseline as offset. Yards: weighted
    least squares of the log-yield residual with the unit counts as weights."""
    n, y, b = T["n_" + t].to_numpy(), T["y_" + t].to_numpy(), T["b_" + t].to_numpy()
    keep = n > 0
    if mask is not None:
        keep &= mask
    n, y, b, X = n[keep], y[keep], b[keep], X[keep]
    k = X.shape[1]
    if not is_rate(t):
        W = n[:, None] * X
        return np.linalg.solve(X.T @ W + 1e-10 * np.eye(k), W.T @ (y - b))
    beta = np.zeros(k)
    for _ in range(100):
        p = 1 / (1 + np.exp(-(b + X @ beta)))
        g = X.T @ (y - n * p)
        H = (X * (n * p * (1 - p))[:, None]).T @ X + 1e-10 * np.eye(k)
        step = np.linalg.solve(H, g)
        beta = beta + step
        if np.max(np.abs(step)) < 1e-10:
            break
    return beta


def loss_rows(T: pl.DataFrame, t: str, eta: np.ndarray) -> np.ndarray:
    """Per team-game loss for target t given the shift eta (nan where there are no trials)."""
    n, y, b = T["n_" + t].to_numpy(), T["y_" + t].to_numpy(), T["b_" + t].to_numpy()
    if is_rate(t):
        p = np.clip(1 / (1 + np.exp(-(b + eta))), 1e-9, 1 - 1e-9)
        return np.where(n > 0, -(y * np.log(p) + (n - y) * np.log(1 - p)), np.nan)
    return np.where(n > 0, n * (y - b - eta) ** 2, np.nan)


def design(T: pl.DataFrame, form: str) -> np.ndarray:
    return features(T["indoor"].to_numpy(), T["wind_kn"].to_numpy(), T["temp_f"].to_numpy(), form)


def fit_arm(T: pl.DataFrame, form: str, mask=None) -> dict:
    X = design(T, form)
    return {t: fit(T, t, X, mask).tolist() for t in MOD}


def arm_losses(T: pl.DataFrame, form: str | None, coefs: dict | None) -> pl.DataFrame:
    """Loss columns for the four targets (+ season, week, game_id, team). form None = B0 (no shift)."""
    cols = {c: T[c] for c in ("season", "week", "game_id", "team")}
    X = None if form is None else design(T, form)
    for t in MOD:
        eta = np.zeros(T.height) if form is None else X @ np.asarray(coefs[t])
        cols[t] = loss_rows(T, t, eta)
    return pl.DataFrame(cols)


# ---------------------------------------------------------------- statistics
def cluster_boot(new: pl.DataFrame, base: pl.DataFrame, seasons, tail: float, weeks=(2, 18), reps: int = 4000, seed: int = 7,
                 targets=MOD) -> dict:
    """Mean over `targets` of the percent change in loss (new vs base), season-week cluster bootstrap. Negative = new has lower loss. Adds a
    two-sided bootstrap p (shares get +1/(reps+1))."""
    keep = (new["season"].is_in(list(seasons)) & (new["week"] >= weeks[0]) & (new["week"] <= weeks[1])).to_numpy()
    cl = new["season"].to_numpy()[keep] * 100 + new["week"].to_numpy()[keep]
    ucl, inv = np.unique(cl, return_inverse=True)
    sn = np.stack([np.bincount(inv, weights=np.nan_to_num(new[t].to_numpy()[keep]), minlength=len(ucl)) for t in targets])
    sb = np.stack([np.bincount(inv, weights=np.nan_to_num(base[t].to_numpy()[keep]), minlength=len(ucl)) for t in targets])

    def pct(a, b):
        return 100.0 * (np.divide(a, b, out=np.ones_like(a, dtype=float), where=b > 0) - 1.0)

    pe = pct(sn.sum(1), sb.sum(1))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(ucl), (reps, len(ucl)))
    est = np.array([pct(sn[:, i].sum(1), sb[:, i].sum(1)) for i in idx])
    m = est.mean(1)
    p = min(1.0, 2 * min(((m >= 0).sum() + 1) / (reps + 1), ((m <= 0).sum() + 1) / (reps + 1)))
    return {"per_target": dict(zip(targets, pe.tolist())), "mean": float(pe.mean()),
            "interval": [float(np.quantile(m, tail)), float(np.quantile(m, 1 - tail))], "p": float(p), "n_clusters": int(len(ucl)),
            "per_target_interval": {t: [float(np.quantile(est[:, j], tail)), float(np.quantile(est[:, j], 1 - tail))] for j, t in enumerate(targets)}}


def holm_verdicts(res: dict, alpha: float = 0.05) -> dict:
    """res {name: {'mean', 'p'}} -> {name: 'pass' | 'worse' | 'inconclusive'} (Holm over the family, ordered by p; stop at the first failure)."""
    order = sorted(res, key=lambda k: res[k]["p"])
    m = len(order)
    out = {k: "inconclusive" for k in order}
    for i, k in enumerate(order):
        if res[k]["p"] <= alpha / (m - i):
            out[k] = "pass" if res[k]["mean"] < 0 else ("worse" if res[k]["mean"] > 0 else "inconclusive")
        else:
            break
    return out


def min_detectable(se_explore: float, n_explore: int, n_confirm: int, tail: float, power: float = 0.8) -> float:
    from statistics import NormalDist
    nd = NormalDist()
    return (nd.inv_cdf(1 - tail) + nd.inv_cdf(power)) * se_explore * math.sqrt(n_explore / n_confirm)


# ---------------------------------------------------------------- history adjustment (arm W1h)
def adjust_history(gs: pl.DataFrame, W: pl.DataFrame, coefs: dict, form: str = "F1") -> pl.DataFrame:
    """Remove the fitted weather part (intercept excluded) from past games: int (odds scaled), comp_y and run_y (yards scaled). The completion
    column is left alone because yards per catch shares it as its denominator (Amendment 2)."""
    x = gs.join(W, on="game_id", how="left")
    X = features(x["indoor"].fill_null(0).to_numpy(), x["wind_kn"].fill_null(0.0).to_numpy(), x["temp_f"].fill_null(60.0).to_numpy(), form)
    shift = {t: X[:, 1:] @ np.asarray(coefs[t])[1:] for t in MOD}
    has = x["indoor"].is_not_null().to_numpy()
    att = x["att"].to_numpy().astype(float)
    s = x["int"].to_numpy().astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        p = np.where(att > 0, s / np.maximum(att, 1), 0.0)
    e = np.exp(-shift["int"])
    s2 = att * p * e / (1 - p + p * e)
    gs2 = gs.with_columns(pl.Series("int", np.where(has, s2, s)),
                          pl.Series("comp_y", np.where(has, x["comp_y"].to_numpy() * np.exp(-shift["ypc"]), x["comp_y"].to_numpy())),
                          pl.Series("run_y", np.where(has, x["run_y"].to_numpy() * np.exp(-shift["ypr"]), x["run_y"].to_numpy())))
    return gs2
