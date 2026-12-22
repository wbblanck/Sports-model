"""Metrics for docs/gamesim_open_preregistration.md (simulator vs the Tuesday opening line). Pure functions: no I/O.

Conventions: margin and spread are from the home side, home favored positive (nflverse `spread_line`). A bet is graded
against the number it was placed at; a push returns 0. Prices are -110 unless a price array is passed."""
from __future__ import annotations

import numpy as np

TEAM_MAP = {"OAK": "LV", "SD": "LAC", "STL": "LA", "LAR": "LA"}
B = 10000
SEED = 7


def map_team(t: str) -> str:
    return TEAM_MAP.get(t, t)


def game_key(season: int, week: int, home: str, away: str) -> str:
    return f"{season}_{int(week):02d}_{map_team(away)}_{map_team(home)}"


def profit(price, won):
    """Profit per 1 unit staked at American price(s)."""
    price = np.asarray(price, float)
    win = np.where(price < 0, 100.0 / np.abs(price), price / 100.0)
    return np.where(np.asarray(won, bool), win, -1.0)


def ols_last(y, cols):
    """Coefficient on the last column of an OLS of y on [1, cols...]."""
    X = np.column_stack([np.ones(len(y))] + list(cols))
    return float(np.linalg.lstsq(X, y, rcond=None)[0][-1])


def boot(stat, cl, B=B, seed=SEED):
    """Cluster bootstrap: resample clusters with replacement; returns the array of statistics."""
    ids = np.unique(cl)
    grp = [np.where(cl == c)[0] for c in ids]
    rng = np.random.default_rng(seed)
    return np.array([stat(np.concatenate([grp[j] for j in rng.integers(0, len(ids), len(ids))])) for _ in range(B)])


def summarize(est, bs):
    """One-sided p for 'statistic > 0' with the +1 rule, and a 95% two-sided percentile interval."""
    p = (1 + int((bs <= 0).sum())) / (len(bs) + 1)
    return {"est": float(est), "p": float(p), "lo": float(np.quantile(bs, 0.025)), "hi": float(np.quantile(bs, 0.975))}


def slope_test(y, x_ref, x_diff, cl, B=B):
    """y = a + c*x_ref + b*x_diff; statistic b. Returns summarize(...) plus n."""
    f = lambda ix: ols_last(y[ix], [x_ref[ix], x_diff[ix]])  # noqa: E731
    out = summarize(f(np.arange(len(y))), boot(f, cl, B))
    out["n"] = int(len(y))
    return out


def move_test(close, open_, fair, cl, B=B):
    """(close - open) = a + b*(fair - open); statistic b."""
    d = fair - open_
    f = lambda ix: ols_last((close - open_)[ix], [d[ix]])  # noqa: E731
    out = summarize(f(np.arange(len(d))), boot(f, cl, B))
    out["n"] = int(len(d))
    return out


def _px(price, sel, first, a, b):
    """Scalar price, or a (first-side prices, second-side prices) pair of full-length arrays; NaN falls back to -110."""
    if np.isscalar(price):
        return np.full(sel.sum(), price)
    p1, p2 = (np.asarray(v, float)[sel] for v in price)
    px = np.where(first, p1, p2)
    return np.where(np.isnan(px), -110.0, px)


def spread_bets(line, fair, result, t=1.5, price=-110.0):
    """Bet the simulator's side at `line` when |fair - line| >= t. Returns (sel, pnl, won, push)."""
    sel = np.abs(fair - line) >= t
    home = (fair > line)[sel]
    m, c = result[sel], line[sel]
    won = np.where(home, m > c, m < c)
    push = m == c
    pnl = np.where(push, 0.0, profit(_px(price, sel, home, 'h', 'a'), won))
    return sel, pnl, won, push


def total_bets(line, sim_total, actual, t=1.5, price=-110.0):
    sel = np.abs(sim_total - line) >= t
    over = (sim_total > line)[sel]
    a, c = actual[sel], line[sel]
    won = np.where(over, a > c, a < c)
    push = a == c
    pnl = np.where(push, 0.0, profit(_px(price, sel, over, 'o', 'u'), won))
    return sel, pnl, won, push


def bet_test(sel, pnl, won, push, cl, B=B):
    """Mean profit per bet with a cluster bootstrap one-sided p and 95% interval; also counts."""
    cls = cl[sel]
    n = int(sel.sum())
    out = {"n": n, "weeks": int(len(np.unique(cls))), "cover": float(won[~push].mean()) if (~push).any() else None}
    if n == 0:
        return {**out, "est": None, "p": None, "lo": None, "hi": None}
    out.update(summarize(pnl.mean(), boot(lambda ix: pnl[ix].mean(), cls, B)))
    return out


def clv_toward_bet(open_, close, fair, is_total=False):
    """Closing-line value in points toward the bet side, for games with |fair - open| > 0 (side = sign of fair - open)."""
    return np.sign(fair - open_) * (close - open_)
