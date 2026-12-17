"""Part A of docs/gamesim_inputs_preregistration.md: how the simulator's team factors are built (half-life, windows, offseason carry, prior weight),
judged by how well the pre-game factors predict each team-game's observed rates and yards. No simulator run."""
from __future__ import annotations

import math

import numpy as np
import polars as pl

from . import teams as TM

TARGETS = ["sack", "scr", "int", "comp", "ypc", "ypr", "proe"]
YARD_FLOOR = 0.5
H_GRID = [2, 4, 8, 16, 32]
R_GRID = [0.3, 0.5, 0.7, 0.85, 1.0]
K_GRID = [4, 8, 16]
BASE = (8.0, 8.0, 0.7)       # h, k, r


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def losses(gs: pl.DataFrame, fac: pl.DataFrame, lg: dict) -> pl.DataFrame:
    """Per team-game loss for each target (null where the game has no trial for the target). gs from teams.game_stats, fac from teams.factors."""
    f_o = fac.select("game_id", "team", *[c for c in fac.columns if c.startswith("o")])
    f_d = fac.select("game_id", pl.col("team").alias("opp"), *[pl.col(c).alias(c) for c in fac.columns if c.startswith("d")])
    x = gs.join(f_o, on=["game_id", "team"], how="inner").join(f_d, on=["game_id", "opp"], how="inner")
    out = {"season": x["season"].to_numpy(), "week": x["week"].to_numpy(), "game_id": x["game_id"].to_list(), "team": x["team"].to_list()}
    for f, (a, b) in TM.RATES.items():
        s, n = x[a].to_numpy().astype(float), x[b].to_numpy().astype(float)
        p = 1 / (1 + np.exp(-(math.log(lg[f] / (1 - lg[f])) + x["o" + f].to_numpy() + x["d" + f].to_numpy())))
        p = np.clip(p, 1e-9, 1 - 1e-9)
        out[f] = np.where(n > 0, -(s * np.log(p) + (n - s) * np.log(1 - p)), np.nan)
        out[f + "_w"] = n
    for f, (a, b) in TM.YARDS.items():
        y, n = x[a].to_numpy().astype(float), x[b].to_numpy().astype(float)
        obs = np.where(n > 0, np.log(np.maximum(y / np.maximum(n, 1), YARD_FLOOR)), 0.0)
        pred = math.log(lg[f]) + x["o" + f].to_numpy() + x["d" + f].to_numpy()
        out[f] = np.where(n > 0, n * (obs - pred) ** 2, np.nan)
        out[f + "_w"] = n
    pn = x["p_n"].to_numpy().astype(float)
    po, pe = x["p_obs"].to_numpy().astype(float), x["p_exp"].to_numpy().astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        a_obs = _logit(po / pn) - _logit(pe / pn)
    out["proe"] = np.where(pn > 0, (a_obs - x["oproe"].to_numpy()) ** 2, np.nan)
    out["proe_w"] = pn
    return pl.DataFrame(out)


def combine_windows(facs: list[pl.DataFrame]) -> pl.DataFrame:
    """A2: average the factor columns of several runs (same rows, same order)."""
    base = facs[0]
    cols = [c for c in base.columns if c[0] in "od" and c not in ("opp",)]
    out = base.clone()
    for c in cols:
        out = out.with_columns(pl.Series(c, np.mean([f[c].to_numpy() for f in facs], axis=0)))
    return out


def total_loss(L: pl.DataFrame, seasons, weeks=(2, 18)) -> dict:
    d = L.filter(pl.col("season").is_in(list(seasons)), pl.col("week") >= weeks[0], pl.col("week") <= weeks[1])
    return {t: float(np.nansum(d[t].to_numpy())) for t in TARGETS}


def pct_change(new: dict, base: dict) -> dict:
    return {t: 100.0 * (new[t] / base[t] - 1.0) for t in TARGETS}


def select_h(losses_by_h: dict) -> dict:
    """losses_by_h {h: {target: loss}} -> {target: h with the lowest loss} (ties go to the smaller h)."""
    return {t: min(sorted(losses_by_h), key=lambda h: losses_by_h[h][t]) for t in TARGETS}


def select_rk(losses_by_rk: dict) -> dict:
    return {t: min(sorted(losses_by_rk), key=lambda rk: losses_by_rk[rk][t]) for t in TARGETS}


def assemble(by_cfg: dict, cfg_of_target: dict) -> pl.DataFrame:
    """Per-target loss columns taken from different runs: by_cfg {config: losses DataFrame}, cfg_of_target {target: config}. Rows must align."""
    ref = next(iter(by_cfg.values()))
    cols = {c: ref[c] for c in ("season", "week", "game_id", "team")}
    for t in TARGETS:
        L = by_cfg[cfg_of_target[t]]
        cols[t] = L[t]
        cols[t + "_w"] = L[t + "_w"]
    return pl.DataFrame(cols)


def cluster_pct_interval(new: pl.DataFrame, base: pl.DataFrame, seasons, tail: float, weeks=(2, 18), reps: int = 4000, seed: int = 7):
    """Mean over targets of the percent change in loss (new vs base) with a season-week cluster bootstrap interval. Negative = new predicts better."""
    keep = (new["season"].is_in(list(seasons)) & (new["week"] >= weeks[0]) & (new["week"] <= weeks[1])).to_numpy()
    cl = (new["season"].to_numpy()[keep] * 100 + new["week"].to_numpy()[keep])
    ucl, inv = np.unique(cl, return_inverse=True)
    sn = np.stack([np.bincount(inv, weights=np.nan_to_num(new[t].to_numpy()[keep]), minlength=len(ucl)) for t in TARGETS])
    sb = np.stack([np.bincount(inv, weights=np.nan_to_num(base[t].to_numpy()[keep]), minlength=len(ucl)) for t in TARGETS])
    def pct(a, b):
        return 100.0 * (np.divide(a, b, out=np.ones_like(a, dtype=float), where=b > 0) - 1.0)    # 0 change where the baseline loss is 0

    pe = pct(sn.sum(1), sb.sum(1))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(ucl), (reps, len(ucl)))
    est = np.array([pct(sn[:, i].sum(1), sb[:, i].sum(1)) for i in idx])       # reps x targets
    mean_est = est.mean(1)
    return {"per_target": dict(zip(TARGETS, pe.tolist())), "mean": float(pe.mean()),
            "interval": [float(np.quantile(mean_est, tail)), float(np.quantile(mean_est, 1 - tail))],
            "per_target_interval": {t: [float(np.quantile(est[:, j], tail)), float(np.quantile(est[:, j], 1 - tail))] for j, t in enumerate(TARGETS)}}
