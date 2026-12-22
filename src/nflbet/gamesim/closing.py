"""Simulator vs closing spread and total (docs/gamesim_close_compare_preregistration.md). Descriptive metrics with season-week cluster bootstrap intervals."""
from __future__ import annotations

import numpy as np
import polars as pl

from ..props import core as PC

SPREAD_T = (0.5, 1.0, 1.5, 2.0, 3.0)
TOTAL_T = (1.0, 1.5, 2.0, 3.0)


def _clusters(x: pl.DataFrame) -> np.ndarray:
    return (x["season"].to_numpy() * 100 + x["week"].to_numpy()).astype(int)


def boot_mean(v: np.ndarray, cl: np.ndarray, reps=4000, seed=7, tail=0.025):
    if len(v) == 0:
        return None, None, None
    u, inv = np.unique(cl, return_inverse=True)
    s, n = np.bincount(inv, weights=v, minlength=len(u)), np.bincount(inv, minlength=len(u)).astype(float)
    idx = np.random.default_rng(seed).integers(0, len(u), (reps, len(u)))
    est = s[idx].sum(1) / np.maximum(n[idx].sum(1), 1)
    return float(v.mean()), float(np.quantile(est, tail)), float(np.quantile(est, 1 - tail))


def coef_interval(y, close, pred, cl, reps=4000, seed=7, tail=0.025):
    """Coefficient b on (pred - close) in y = a + c*close + b*(pred - close), cluster bootstrap."""
    X = np.c_[np.ones_like(close), close, pred - close]
    full = float(np.linalg.lstsq(X, y, rcond=None)[0][2])
    u, inv = np.unique(cl, return_inverse=True)
    groups = [np.where(inv == i)[0] for i in range(len(u))]
    rng = np.random.default_rng(seed)
    est = np.empty(reps)
    for r in range(reps):
        ix = np.concatenate([groups[i] for i in rng.integers(0, len(u), len(u))])
        est[r] = np.linalg.lstsq(X[ix], y[ix], rcond=None)[0][2]
    return full, float(np.quantile(est, tail)), float(np.quantile(est, 1 - tail))


def _px(v):
    v = np.asarray(v, float)
    return np.where(np.isnan(v), -110.0, v)


def side_bets(sim, line, actual, odds_a, odds_b, t):
    """Bet side A (sim above the line: home / over) or side B at the quoted prices when |sim - line| >= t. Returns (mask, pnl, won, push)."""
    sel = np.abs(sim - line) >= t
    a = (sim > line)[sel]
    act, ln = actual[sel], line[sel]
    won = np.where(a, act > ln, act < ln)
    push = act == ln
    px = np.where(a, _px(odds_a)[sel], _px(odds_b)[sel])
    pnl = np.where(push, 0.0, PC.profit(px, won.astype(float)))
    return sel, pnl, won, push


def _bet_row(sel, pnl, won, push, cl):
    n = int(sel.sum())
    if n == 0:
        return {"n": 0}
    c = cl[sel]
    m, lo, hi = boot_mean(pnl, c)
    np_ = ~push
    return {"n": n, "pushes": int(push.sum()), "win_rate": float(won[np_].mean()) if np_.any() else None, "roi": m, "roi_lo": lo, "roi_hi": hi}


def spread_metrics(x: pl.DataFrame) -> dict:
    cl = _clusters(x)
    f, c, m = (x[k].to_numpy().astype(float) for k in ("fair", "spread_line", "result"))
    out = {"n": x.height, "mae_sim": float(np.abs(f - m).mean()), "mae_close": float(np.abs(c - m).mean()), "by_season": {}, "bets": {}}
    for s in sorted(set(x["season"].to_list())):
        y = x.filter(pl.col("season") == s)
        out["by_season"][int(s)] = {"n": y.height, "mae_sim": float((y["fair"] - y["result"]).abs().mean()), "mae_close": float((y["spread_line"] - y["result"]).abs().mean())}
    out["t1"] = dict(zip(("coef", "lo", "hi"), coef_interval(m, c, f, cl)))
    for t in SPREAD_T:
        out["bets"][str(t)] = _bet_row(*side_bets(f, c, m, x["home_spread_odds"].to_numpy(), x["away_spread_odds"].to_numpy(), t), cl)
    return out


def total_metrics(x: pl.DataFrame) -> dict:
    cl = _clusters(x)
    f, c, m = (x[k].to_numpy().astype(float) for k in ("sim_total", "total_line", "total"))
    out = {"n": x.height, "mean_sim": float(f.mean()), "mean_close": float(c.mean()), "mean_actual": float(m.mean()),
           "mae_sim": float(np.abs(f - m).mean()), "mae_close": float(np.abs(c - m).mean()), "bets": {}}
    out["t1"] = dict(zip(("coef", "lo", "hi"), coef_interval(m, c, f, cl)))
    for t in TOTAL_T:
        out["bets"][str(t)] = _bet_row(*side_bets(f, c, m, x["over_odds"].to_numpy(), x["under_odds"].to_numpy(), t), cl)
    return out
