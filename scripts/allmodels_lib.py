"""The shared frame of docs/props_all_models_preregistration.md: inputs, learners, the wrapper that turns one expected
value into a distribution, and the score. Pure functions; data loading is in scripts/allmodels_explore.py.

Every model gives a mean per player-game. The wrapper is fitted only on forecasts for seasons the model had not seen:
negative binomial (fitted size) for counts; the mean plus the spread of past misses (by size of forecast) otherwise.
"""
from __future__ import annotations

import numpy as np
import polars as pl

from nflbet.engine import scoring as S
from nflbet.engine.challenger import design as D

COUNT_KMAX = {"pass_att": 90, "pass_cmp": 70, "rush_att": 60, "rec": 30, "tds": 15, "pass_td": 15, "pass_int": 15}
YARDS = ("pass_yds", "rush_yds", "rec_yds", "pass_rush_yds", "rush_rec_yds", "long_rec", "long_rush", "long_cmp")
MARKETS = (*COUNT_KMAX, *YARDS)
BINARY = ("tds",)
VOLS = {"pass_att": ("attempts",), "pass_cmp": ("attempts",), "pass_yds": ("attempts",), "pass_td": ("attempts",),
        "pass_int": ("attempts",), "long_cmp": ("attempts",), "rush_att": ("carries",), "rush_yds": ("carries",),
        "long_rush": ("carries",), "rec": ("targets",), "rec_yds": ("targets",), "long_rec": ("targets",),
        "pass_rush_yds": ("attempts", "carries"), "rush_rec_yds": ("carries", "targets"), "tds": ("attempts", "carries", "targets")}
LEAKY = ("active_share", "log_expected")     # built from who played, which a forecast does not have
BINS = 10
QS = 500                                     # quantiles of the past misses kept per bin


def player_inputs(df: pl.DataFrame, market: str, history: bool = True) -> tuple[np.ndarray, list[str]]:
    """P: Engine B's inputs for the market's volumes (without the two built from who played), plus the player's own
    earlier games of the target itself where the frame carries them (h_y_<market>_...)."""
    cols, names = [], []
    for vol in VOLS[market]:
        X, ns = D.matrix(df, vol, route_share=False, use_list_share=False)
        for j, n in enumerate(ns):
            if n.startswith(LEAKY) or n in names:
                continue
            names.append(n)
            cols.append(X[:, j])
    if history:
        for k in ("w8", "std", "prev"):
            c = f"h_y_{market}_{k}"
            if c in df.columns:
                n = np.maximum(df[f"h_n_{k}"].fill_null(0).to_numpy().astype(float), 1)
                cols.append(df[c].fill_null(0).to_numpy().astype(float) / n)
                names.append(f"hist_{k}")
    return np.column_stack(cols), names


SIGNED = ("elo_diff", "rest_diff", "elo_d", "elo_fair", "kalman", "league_margin_l256")     # home minus away: flipped on the road
GAME = ("kalman_var", "neutral", "div_game", "postseason", "is_dome", "is_retractable", "week", "league_total_l256", "level")
TEAM_G = ("elo", "pf_l8", "pa_l8", "pf_std", "pa_std", "pf_prev", "pa_prev", "gp_season", "rest")
TEAM_E = ("off_epa_l8", "def_epa_l8", "off_epa_ewm", "def_epa_ewm", "off_pass_epa_ewm", "def_pass_epa_ewm", "qb_out", "qb_epa")
WEATHER = ("wx_outdoor", "wx_wind", "wx_wind_10", "wx_cold", "wx_precip")


def game_inputs(table: pl.DataFrame, is_home: np.ndarray) -> dict[str, tuple[np.ndarray, list[str]]]:
    """G, E and W from the player's side. table: one Market Hawk game row per player row (NaN = unknown)."""
    home = np.asarray(is_home, bool)
    col = lambda c: table[c].cast(pl.Float64).to_numpy().astype(float)
    side = lambda c, own: np.where(home == own, col(f"home_{c}"), col(f"away_{c}"))
    G = [(np.where(home, 1.0, -1.0) * col(c), c) for c in SIGNED] + [(col(c), c) for c in GAME]
    G += [(side(c, True), f"own_{c}") for c in TEAM_G] + [(side(c, False), f"opp_{c}") for c in TEAM_G]
    G.append((home.astype(float), "is_home"))
    E = [(side(c, True), f"own_{c}") for c in TEAM_E] + [(side(c, False), f"opp_{c}") for c in TEAM_E]
    W = [(col(c), c) for c in WEATHER]
    pack = lambda L: (np.column_stack([a for a, _ in L]), [n for _, n in L])
    return {"G": pack(G), "E": pack(E), "W": pack(W)}


# ------------------------------------------------------------------------------------------ learners

ALPHAS = (1.0, 10.0, 100.0, 1000.0, 10000.0)
XGB = dict(n_estimators=100, max_depth=3, learning_rate=0.03, subsample=0.8, colsample_bytree=0.8, min_child_weight=20,
           reg_lambda=1.0, tree_method="hist", random_state=0, n_jobs=4, objective="reg:squarederror")     # Market Hawk's


def ridge(X, y, seasons, Xnew, weight=None) -> np.ndarray:
    """Market Hawk's ridge: median impute with indicators, standardize; penalty chosen on the last training season."""
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    make = lambda a: make_pipeline(SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True),
                                   StandardScaler(), Ridge(alpha=a))
    w = np.ones(len(y)) if weight is None else weight
    val = seasons == seasons.max()
    fit = lambda a, m: make(a).fit(X[m], y[m], ridge__sample_weight=w[m])
    best = min(ALPHAS, key=lambda a: float(((fit(a, ~val).predict(X[val]) - y[val]) ** 2).mean())) if (~val).any() else ALPHAS[2]
    return fit(best, np.ones(len(y), bool)).predict(Xnew)


def xgb(X, y, Xnew, **params) -> np.ndarray:
    from xgboost import XGBRegressor
    p = dict(XGB, **params)
    if p["objective"] == "reg:pseudohubererror":
        p.setdefault("base_score", float(np.mean(y)))          # its gradients are bounded: start at the training mean
    return XGBRegressor(**p).fit(X, y).predict(Xnew)


def position_mean(y, pos, pos_new) -> np.ndarray:
    """constant_v1: the training mean of the position (all rows where the position has none)."""
    m = {p: float(y[pos == p].mean()) for p in np.unique(pos)}
    return np.array([m.get(p, float(y.mean())) for p in pos_new])


# ------------------------------------------------------------------------------------------ wrapper and score

def fit_wrapper(market: str, mean: np.ndarray, y: np.ndarray) -> dict:
    """From out-of-sample forecasts and outcomes of earlier seasons."""
    mean, y = np.asarray(mean, float), np.asarray(y, float)
    if market in COUNT_KMAX:
        return {"size": S.fit_nb_size(np.maximum(mean, 1e-3), y)}
    edges = np.unique(np.quantile(mean, np.arange(1, BINS) / BINS))
    b = np.searchsorted(edges, mean, side="right")
    res, q = y - mean, (np.arange(QS) + 0.5) / QS
    pool = np.quantile(res, q)
    return {"edges": edges, "q": np.stack([np.quantile(res[b == i], q) if (b == i).sum() >= 100 else pool
                                           for i in range(len(edges) + 1)])}


def score(market: str, w: dict, mean: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Per row: log loss of "one or more" for anytime touchdown, else CRPS. Lower is better."""
    mean, y = np.asarray(mean, float), np.asarray(y, float)
    if market in COUNT_KMAX:
        cdf = S.nb_cdf(np.maximum(mean, 1e-3), w["size"], COUNT_KMAX[market])
        if market in BINARY:
            p = np.clip(1 - cdf[:, 0], 1e-6, 1 - 1e-6)
            hit = (y > 0).astype(float)
            return -(hit * np.log(p) + (1 - hit) * np.log(1 - p))
        return S.crps(cdf, y)
    x = mean[:, None] + w["q"][np.searchsorted(w["edges"], mean, side="right")]
    return S.crps_samples(x, y)
