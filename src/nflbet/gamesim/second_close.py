"""Simulator against a second closing line (docs/second_close_preregistration.md).

Pure functions plus a loader for nfelomarket_data `Data/lines.csv`. The file is never committed; 2026 rows are dropped at load."""
from __future__ import annotations

import numpy as np
import polars as pl

from ..quant import stats as ST
from . import closing as CL

REPS, SEED = 4000, 7
TO_THEIRS = {"LV": "OAK", "LA": "LAR"}          # our team code -> nfelomarket_data code
SEASONS = (2022, 2023, 2024, 2025)
FLAT = -110.0
LINES_COLS = ["game_id", "season", "home_spread_last", "home_spread_last_price", "away_spread_last_price", "home_spread_last_source",
              "home_spread_last_timestamp", "total_line_last", "under_price_last", "over_price_last", "total_line_last_source",
              "total_line_last_timestamp"]


def their_game_id(gid: str) -> str:
    y, w, away, home = gid.split("_")
    return f"{y}_{w}_{TO_THEIRS.get(away, away)}_{TO_THEIRS.get(home, home)}"


def load_lines(path: str) -> pl.DataFrame:
    """Read the file, keep seasons 2022-2025 and only the columns this test uses. 2026 rows are dropped here and never inspected."""
    df = pl.read_csv(path, columns=LINES_COLS, infer_schema_length=100000, schema_overrides={"season": pl.Int64})
    return df.filter(pl.col("season").is_in(list(SEASONS))).drop("season")


def join_close(x: pl.DataFrame, lines: pl.DataFrame) -> pl.DataFrame:
    """Join the saved frame to lines.csv. Every game must match: a miss raises."""
    j = x.with_columns(pl.col("game_id").map_elements(their_game_id, return_dtype=pl.String).alias("_tid")).join(
        lines.rename({"game_id": "_tid"}), on="_tid", how="left", maintain_order="left")
    miss = j.filter(pl.col("home_spread_last").is_null() | pl.col("total_line_last").is_null())
    if miss.height:
        raise ValueError(f"{miss.height} games missing a lines.csv close: {miss['game_id'].to_list()[:10]}")
    return j.drop("_tid")


def with_alt_close(j: pl.DataFrame, quoted: bool) -> pl.DataFrame:
    """Frame whose spread_line / total_line (and odds) are the lines.csv close; sign flipped to home-favored positive.
    quoted=False uses flat -110 on both sides; quoted=True uses lines.csv prices where present, -110 otherwise."""
    h, a, o, u = (pl.col(c).cast(pl.Float64) for c in ("home_spread_last_price", "away_spread_last_price", "over_price_last", "under_price_last"))
    fill = (lambda e: e.fill_null(FLAT)) if quoted else (lambda e: pl.lit(FLAT))
    return j.with_columns((-pl.col("home_spread_last")).alias("spread_line"), pl.col("total_line_last").alias("total_line"),
                          fill(h).alias("home_spread_odds"), fill(a).alias("away_spread_odds"), fill(o).alias("over_odds"), fill(u).alias("under_odds"))


def flat_prices(x: pl.DataFrame) -> pl.DataFrame:
    return x.with_columns([pl.lit(FLAT).alias(c) for c in ("home_spread_odds", "away_spread_odds", "over_odds", "under_odds")])


def quoted_fallbacks(j: pl.DataFrame) -> dict:
    n = j.height
    return {"spread_price_missing": int(j.select(pl.col("home_spread_last_price").is_null() | pl.col("away_spread_last_price").is_null()).sum().item()),
            "total_price_missing": int(j.select(pl.col("over_price_last").is_null() | pl.col("under_price_last").is_null()).sum().item()), "games": n}


# ---- shared-resample machinery -------------------------------------------------------------------------------------
class Shared:
    """One set of cluster resample indices (season-week), reused for both closes and every statistic."""

    def __init__(self, x: pl.DataFrame, reps=REPS, seed=SEED):
        cl = (x["season"].to_numpy() * 100 + x["week"].to_numpy()).astype(int)
        self.u, self.inv = np.unique(cl, return_inverse=True)
        self.ncl, self.reps = len(self.u), reps
        self.idx = np.random.default_rng(seed).integers(0, self.ncl, (reps, self.ncl))
        self.season = x["season"].to_numpy()

    def roi(self, sim, line, actual, odds_a, odds_b, t):
        sel, pnl, won, push = CL.side_bets(sim, line, actual, odds_a, odds_b, t)
        s = np.bincount(self.inv[sel], weights=pnl, minlength=self.ncl)
        n = np.bincount(self.inv[sel], minlength=self.ncl).astype(float)
        full = float(s.sum() / max(n.sum(), 1))
        boot = s[self.idx].sum(1) / np.maximum(n[self.idx].sum(1), 1)
        per_season = {int(k): int((self.season[sel] == k).sum()) for k in SEASONS}
        return full, boot, int(sel.sum()), per_season

    def t1(self, y, close, pred):
        X = np.c_[np.ones_like(close), close, pred - close]
        xtx, xty = np.zeros((self.ncl, 3, 3)), np.zeros((self.ncl, 3))
        for i in range(self.ncl):
            m = self.inv == i
            xtx[i], xty[i] = X[m].T @ X[m], X[m].T @ y[m]
        full = float(np.linalg.solve(xtx.sum(0), xty.sum(0))[2])
        boot = np.linalg.solve(xtx[self.idx].sum(1), xty[self.idx].sum(1)[..., None])[:, 2, 0]
        return full, boot


def paired_p(full: float, boot: np.ndarray) -> float:
    """Two-sided percentile-bootstrap p of a difference, (count + 1) / (reps + 1) smoothing, capped at 1."""
    r = len(boot)
    lo, hi = (int((boot <= 0).sum()) + 1) / (r + 1), (int((boot >= 0).sum()) + 1) / (r + 1)
    return float(min(1.0, 2 * min(lo, hi)))


def primary(first: pl.DataFrame, alt: pl.DataFrame, sh: Shared, t: float = 1.5) -> dict:
    """The four paired differences (alternate minus first close) at flat -110, with Holm and the side conditions."""
    out, boots, ok = {}, {}, {}
    def col(x, k): return x[k].to_numpy().astype(float)
    for name, kind in (("H1", "spread"), ("H2", "total")):
        res = []
        for x in (first, alt):
            if kind == "spread":
                res.append(sh.roi(col(x, "fair"), col(x, "spread_line"), col(x, "result"), col(x, "home_spread_odds"), col(x, "away_spread_odds"), t))
            else:
                res.append(sh.roi(col(x, "sim_total"), col(x, "total_line"), col(x, "total"), col(x, "over_odds"), col(x, "under_odds"), t))
        (f1, b1, n1, s1), (f2, b2, n2, s2) = res
        out[name] = {"stat": f"{kind} T3 ROI at t={t}", "first": f1, "alt": f2, "diff": f2 - f1, "n_first": n1, "n_alt": n2, "per_season_first": s1, "per_season_alt": s2}
        boots[name] = b2 - b1
        ok[name] = min(n1, n2) >= 30 and min(list(s1.values()) + list(s2.values())) >= 20
    for name, kind in (("H3", "spread"), ("H4", "total")):
        res = []
        for x in (first, alt):
            if kind == "spread":
                res.append(sh.t1(col(x, "result"), col(x, "spread_line"), col(x, "fair")))
            else:
                res.append(sh.t1(col(x, "total"), col(x, "total_line"), col(x, "sim_total")))
        (f1, b1), (f2, b2) = res
        out[name] = {"stat": f"{kind} T1 coefficient", "first": f1, "alt": f2, "diff": f2 - f1}
        boots[name] = b2 - b1
        ok[name] = True
    for k in out:
        d, b = out[k]["diff"], boots[k]
        out[k]["lo"], out[k]["hi"] = float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))
        out[k]["se"] = float(b.std(ddof=1))
        out[k]["mdd_80"] = float((ST_Z_HOLM_SMALLEST + 0.8416212335729143) * out[k]["se"])
        out[k]["p"] = paired_p(d, b)
        out[k]["ok"] = bool(ok[k])
    hl = ST.holm_levels({k: out[k]["p"] for k in out}, 0.05, ok=ok)
    for k, (lvl, rej) in hl.items():
        out[k]["holm_level"], out[k]["reject"] = lvl, bool(rej)
    return out


ST_Z_HOLM_SMALLEST = 2.2414027276049473      # z for one-sided 0.0125 (= two-sided 0.025)


def ols_boot(y, X, cl, reps=REPS, seed=SEED):
    """All OLS coefficients with season-week cluster bootstrap 95% intervals."""
    u, inv = np.unique(cl, return_inverse=True)
    groups = [np.where(inv == i)[0] for i in range(len(u))]
    full = np.linalg.lstsq(X, y, rcond=None)[0]
    rng = np.random.default_rng(seed)
    est = np.empty((reps, X.shape[1]))
    for r in range(reps):
        ix = np.concatenate([groups[i] for i in rng.integers(0, len(u), len(u))])
        est[r] = np.linalg.lstsq(X[ix], y[ix], rcond=None)[0]
    return full, np.quantile(est, 0.025, axis=0), np.quantile(est, 0.975, axis=0)


def fixed_bet_set(x: pl.DataFrame, sel_close: np.ndarray, grade_close: np.ndarray, kind: str, t: float, cl: np.ndarray) -> dict:
    """Pick sides with |fair - sel_close| >= t and grade them at grade_close, flat -110. Pushes excluded from rates, return 0."""
    f = x["fair" if kind == "spread" else "sim_total"].to_numpy().astype(float)
    m = x["result" if kind == "spread" else "total"].to_numpy().astype(float)
    sel = np.abs(f - sel_close) >= t
    a = (f > sel_close)[sel]
    act, ln = m[sel], grade_close[sel]
    won = np.where(a, act > ln, act < ln)
    push = act == ln
    pnl = np.where(push, 0.0, np.where(won, 100 / 110, -1.0))
    return _row(sel, pnl, won, push, cl)


def _row(sel, pnl, won, push, cl):
    n = int(sel.sum())
    if n == 0:
        return {"n": 0}
    m, lo, hi = CL.boot_mean(pnl, cl[sel])
    np_ = ~push
    return {"n": n, "pushes": int(push.sum()), "win_rate": float(won[np_].mean()) if np_.any() else None, "roi": m, "roi_lo": lo, "roi_hi": hi}
