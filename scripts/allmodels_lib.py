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
    out = {"G": pack(G), "E": pack(E), "W": pack(W)}
    if "mkt_diff" in table.columns:
        pair = lambda h, a, name: [(np.where(home, col(h), col(a)), f"own_{name}"), (np.where(home, col(a), col(h)), f"opp_{name}")]
        OA = [x for tag in ("all", "pass") for k in ("off", "def") for x in pair(f"oa_{tag}_h_{k}", f"oa_{tag}_a_{k}", f"oa_{tag}_{k}")]
        MKT = [(np.where(home, 1.0, -1.0) * col("mkt_diff"), "mkt_diff"), (col("mkt_tot_sum"), "mkt_tot_sum"),
               *pair("mkt_h", "mkt_a", "mkt"), *pair("mkt_tot_h", "mkt_tot_a", "mkt_tot")]
        out.update(OA=pack(OA), MKT=pack(MKT))
    return out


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


# ------------------------------------------------------------------------------------------ rating models
# Rows are in kickoff order. A game's forecasts are all made before any of its outcomes is used. `use` marks the rows
# whose outcomes update the ratings (the player played). The starting level of a player is prior[row].

def _games(game: np.ndarray):
    start = 0
    for i in range(1, len(game) + 1):
        if i == len(game) or game[i] != game[start]:
            yield range(start, i)
            start = i


def elo_means(game, season, player, opp, y, use, prior, k: float, k_opp: float, reg: float) -> np.ndarray:
    """A rating per player plus one per opponent, both moved by the miss after each game."""
    r, a, last_p, last_a = {}, {}, {}, {}
    out = np.empty(len(y))
    for rows in _games(game):
        s = season[rows.start]
        for i in rows:
            p, o = player[i], opp[i]
            if p not in r:
                r[p] = prior[i]
            elif last_p[p] != s:
                r[p] = prior[i] + (r[p] - prior[i]) * (1 - reg) ** (s - last_p[p])
            if o not in a:
                a[o] = 0.0
            elif last_a[o] != s:
                a[o] *= (1 - reg) ** (s - last_a[o])
            last_p[p] = last_a[o] = s
            out[i] = r[p] + a[o]
        for i in rows:
            if use[i]:
                e = y[i] - out[i]
                r[player[i]] += k * e
                a[opp[i]] += k_opp * e
    return out


def kalman_means(game, season, player, y, use, prior, q: float, p0: float, rho: float, s2: float) -> tuple[np.ndarray, float]:
    """The player's level as a drifting value seen with noise. q: drift per game, p0: variance of a new player and of
    one season's drift, rho: share of the distance from the position mean kept between seasons, s2: noise. All variances
    are multiples of s2 = 1 except s2 itself. Returns forecasts and the mean squared one-step miss over used rows."""
    x, P, last = {}, {}, {}
    out = np.empty(len(y))
    for rows in _games(game):
        s = season[rows.start]
        for i in rows:
            p = player[i]
            if p not in x:
                x[p], P[p] = prior[i], p0
            elif last[p] != s:
                d = rho ** (s - last[p])
                x[p] = prior[i] + d * (x[p] - prior[i])
                P[p] = d * d * P[p] + p0 * (1 - d * d)
            else:
                P[p] += q
            last[p] = s
            out[i] = x[p]
        for i in rows:
            if use[i]:
                p = player[i]
                gain = P[p] / (P[p] + s2)
                x[p] += gain * (y[i] - x[p])
                P[p] *= 1 - gain
    miss = (y - out)[use]
    return out, float((miss ** 2).mean())


def bayes_means(week, player, opp, y, use, prior, forecast_from: int, lam_p: float, lam_o: float,
                half_life: float = np.inf, sweeps: int = 3) -> np.ndarray:
    """position mean + player effect + opponent effect with normal priors (penalties lam = noise / prior variance),
    refit before each week on every earlier row, warm-started; a row's weight halves every half_life game weeks, which
    lets the effects drift. week: season * 100 + week. NaN before forecast_from."""
    _, p = np.unique(player, return_inverse=True)
    _, o = np.unique(opp, return_inverse=True)
    a, d = np.zeros(p.max() + 1), np.zeros(o.max() + 1)
    res = y - prior
    out = np.full(len(y), np.nan)
    _, clock = np.unique(week, return_inverse=True)                   # game weeks, counted across seasons
    for w in np.unique(week[week >= forecast_from]):
        past = (week < w) & use
        pp, po, r = p[past], o[past], res[past]
        g = 0.5 ** ((clock[week == w][0] - clock[past]) / half_life)
        np_, no_ = np.bincount(pp, weights=g, minlength=len(a)), np.bincount(po, weights=g, minlength=len(d))
        for _ in range(sweeps):
            a = np.bincount(pp, weights=g * (r - d[po]), minlength=len(a)) / (np_ + lam_p)
            d = np.bincount(po, weights=g * (r - a[pp]), minlength=len(d)) / (no_ + lam_o)
        now = week == w
        out[now] = prior[now] + a[p[now]] + d[o[now]]
    return out


def simplex_weights(F: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Non-negative weights summing to 1 that minimise squared error (every set of active columns tried)."""
    from itertools import combinations
    best, bw = np.inf, None
    n = F.shape[1]
    for size in range(1, n + 1):
        for cols in combinations(range(n), size):
            A = F[:, cols]
            K = np.zeros((size + 1, size + 1))
            K[:size, :size], K[:size, size], K[size, :size] = A.T @ A, 1, 1
            sol = np.linalg.lstsq(K, np.r_[A.T @ y, 1.0], rcond=None)[0][:size]
            if (sol < -1e-9).any():
                continue
            sse = float(((A @ sol - y) ** 2).sum())
            if sse < best:
                best, bw = sse, np.zeros(n)
                bw[list(cols)] = np.clip(sol, 0, None)
    return bw / bw.sum()
