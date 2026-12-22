"""Team tempo for the game simulator (docs/gamesim_tempo_preregistration.md).

Tempo of an offense in a game = seconds actually taken per scrimmage snap divided by the seconds the league table
(`league.clock`: clock stops or runs x situation) expects for the same snaps, relative to the league's pace to date.
Pre-game factors use the same recency / prior / offseason-carry structure as `teams.factors`.
"""
from __future__ import annotations

import math

import numpy as np
import polars as pl

from . import league as L
from .teams import FRANCHISE

KEYS = ["season", "week", "game_id"]


def team_game_seconds(pbp: pl.DataFrame, T: dict, neutral: bool = False) -> pl.DataFrame:
    """One row per offense team-game: obs (seconds taken), exp (table seconds for the same snaps), n (snaps).
    Snaps are regular-season scrimmage snaps (`league.scrimmage`) whose next play is in the same quarter, gap 0-60 s,
    the same definition as `league.clock`. neutral=True keeps only quarters 1-3 with |score difference| <= 8."""
    p = pbp.filter(pl.col("season_type") == "REG").sort("game_id", "play_id").with_columns(
        (pl.col("game_seconds_remaining") - pl.col("game_seconds_remaining").shift(-1).over("game_id")).alias("dt"),
        pl.col("qtr").shift(-1).over("game_id").alias("qn"))
    p = L.scrimmage(p).filter(pl.col("qn") == pl.col("qtr"), pl.col("dt").is_between(0, 60))
    if neutral:
        p = p.filter(pl.col("qtr") <= 3, pl.col("score_differential").abs() <= 8)
    stop = ((p["incomplete_pass"].fill_null(0) == 1) | (p["touchdown"].fill_null(0) == 1) | (p["interception"].fill_null(0) == 1)
            | (p["fumble_lost"].fill_null(0) == 1) | p["is_pen"]).to_numpy().astype(int)
    g, hs, q, sd = (p[c].to_numpy() for c in ("game_seconds_remaining", "half_seconds_remaining", "qtr", "score_differential"))
    sit = np.where((q == 2) & (hs <= 120), 3, np.where((q >= 4) & (g <= 300), np.where(sd < 0, 1, 2), 0))
    exp = np.array(T["secs"])[stop, sit]
    p = p.with_columns(pl.Series("exp", exp), pl.col("posteam").replace(FRANCHISE).alias("team"),
                       pl.col("defteam").replace(FRANCHISE).alias("opp"))
    return p.group_by(*KEYS, "team", "opp").agg(pl.col("dt").sum().alias("obs"), pl.col("exp").sum().alias("exp"),
                                                pl.len().alias("n")).sort([*KEYS, "team"])


def league_to_date(tg: pl.DataFrame) -> pl.DataFrame:
    """Per (season, week): league ratio obs/exp and mean expected seconds per team-game over all strictly earlier weeks
    (1.0 and the week's own mean expected seconds before any history exists)."""
    w = tg.group_by("season", "week").agg(pl.col("obs").sum().alias("o"), pl.col("exp").sum().alias("e"),
                                          pl.len().alias("m")).sort("season", "week")
    rows, co, ce, cm = [], 0.0, 0.0, 0
    for s, wk, o, e, m in w.iter_rows():
        rows.append({"season": s, "week": wk, "lam": co / ce if ce > 0 else 1.0, "nbar": ce / cm if cm > 0 else e / m})
        co, ce, cm = co + o, ce + e, cm + m
    return pl.DataFrame(rows)


def tempo_factors(tg: pl.DataFrame, h: float, k: float, r: float) -> pl.DataFrame:
    """Pre-game log tempo factors per team-game: otempo (the team's offense) and dtempo (what its defense does to the
    opponent's snaps), centered on the league's pace to date, using only earlier games."""
    lg = league_to_date(tg)
    x = tg.join(lg, on=["season", "week"]).with_columns((pl.col("obs") / pl.col("lam")).alias("c"))
    rows, prior = [], {}
    for season in sorted(x["season"].unique().to_list()):
        s = x.filter(pl.col("season") == season)
        ho: dict = {}
        hd: dict = {}

        def est(team, hist, side, nbar):
            xs = hist.get(team, [])
            n = len(xs)
            w = np.array([0.5 ** ((n - 1 - i) / h) for i in range(n)]) if n else np.zeros(0)
            pr = math.exp(prior.get(team, {}).get(side, 0.0))
            num = sum(wi * c for wi, (e, c) in zip(w, xs)) + k * nbar * pr
            den = sum(wi * e for wi, (e, c) in zip(w, xs)) + k * nbar
            return math.log(num / den)

        for week in sorted(s["week"].unique().to_list()):
            g = s.filter(pl.col("week") == week)
            nbar = float(g["nbar"][0])
            for row in g.iter_rows(named=True):
                rows.append({"season": season, "week": week, "game_id": row["game_id"], "team": row["team"],
                             "otempo": est(row["team"], ho, "o", nbar), "dtempo": est(row["team"], hd, "d", nbar)})
            for row in g.iter_rows(named=True):
                ho.setdefault(row["team"], []).append((row["exp"], row["c"]))
                hd.setdefault(row["opp"], []).append((row["exp"], row["c"]))
        nb = float(s["nbar"][-1])
        prior = {t: {"o": r * est(t, ho, "o", nb), "d": r * est(t, hd, "d", nb)} for t in set(ho) | set(hd)}
    return pl.DataFrame(rows)


def realized(tg: pl.DataFrame) -> pl.DataFrame:
    """Per team-game realized centered log ratio (the oracle arm; uses the game's own outcomes by design)."""
    lg = league_to_date(tg)
    x = tg.join(lg, on=["season", "week"]).filter(pl.col("exp") > 0, pl.col("obs") > 0)
    return x.select(*KEYS, "team", "exp", (pl.col("obs") / (pl.col("exp") * pl.col("lam"))).log().alias("lrho"))


def grid_loss(tg: pl.DataFrame, grid, seasons, min_week: int = 2) -> list[dict]:
    """Explore loss per (h, k, r): snap-expected-seconds-weighted squared error of log rho against the pre-game offense
    factor; 'zero' = loss with factor 0."""
    rz = realized(tg).filter(pl.col("season").is_in(seasons), pl.col("week") >= min_week)
    out = []
    for h_, k_, r_ in grid:
        f = tempo_factors(tg, h_, k_, r_)
        j = rz.join(f.select(*KEYS, "team", "otempo"), on=[*KEYS, "team"])
        wt = j["exp"].to_numpy()
        out.append({"h": h_, "k": k_, "r": r_, "loss": float((wt * (j["lrho"].to_numpy() - j["otempo"].to_numpy()) ** 2).sum() / wt.sum()),
                    "zero": float((wt * j["lrho"].to_numpy() ** 2).sum() / wt.sum())})
    return out


def game_arrays(games: pl.DataFrame, fac: pl.DataFrame, with_def: bool = False) -> np.ndarray:
    """(G, 2) log multipliers (home offense, away offense) from per-team-game factors; with_def adds the opposing
    defense's dtempo. games: game_id, home_team, away_team (our codes). Missing factor rows count as 0."""
    f = fac.select("game_id", "team", "otempo", "dtempo")
    g = games.with_columns(pl.col("home_team").replace(FRANCHISE), pl.col("away_team").replace(FRANCHISE))
    fh = f.rename({"team": "home_team", "otempo": "ho", "dtempo": "hd"})
    fa = f.rename({"team": "away_team", "otempo": "ao", "dtempo": "ad"})
    g = g.join(fh, on=["game_id", "home_team"], how="left").join(fa, on=["game_id", "away_team"], how="left").fill_null(0.0)
    home = g["ho"].to_numpy() + (g["ad"].to_numpy() if with_def else 0.0)
    away = g["ao"].to_numpy() + (g["hd"].to_numpy() if with_def else 0.0)
    return np.column_stack([home, away])


def permute_within_week(games: pl.DataFrame, arr: np.ndarray, seed: int) -> np.ndarray:
    """Placebo: shuffle the (G, 2) factors across all offense slots of the same season-week."""
    rng = np.random.default_rng(seed)
    out = arr.copy()
    key = (games["season"].to_numpy() * 100 + games["week"].to_numpy())
    for kk in np.unique(key):
        idx = np.where(key == kk)[0]
        vals = arr[idx].ravel()
        out[idx] = rng.permutation(vals).reshape(-1, 2)
    return out


def cluster_bootstrap(diff: np.ndarray, cluster: np.ndarray, n: int = 4000, seed: int = 7) -> dict:
    """Mean of per-game differences with a cluster bootstrap (clusters = season-weeks, resampled with replacement).
    Returns mean, 95% interval (2.5 and 97.5 percentiles) and a two-sided p-value 2 x min(P(boot <= 0), P(boot >= 0)),
    with add-one counts so it is never 0."""
    diff = np.asarray(diff, float)
    ids, inv = np.unique(cluster, return_inverse=True)
    sums = np.bincount(inv, weights=diff, minlength=len(ids))
    cnt = np.bincount(inv, minlength=len(ids)).astype(float)
    rng = np.random.default_rng(seed)
    pick = rng.integers(0, len(ids), size=(n, len(ids)))
    bm = sums[pick].sum(1) / cnt[pick].sum(1)
    lo, hi = np.percentile(bm, [2.5, 97.5])
    p = 2 * min((np.sum(bm <= 0) + 1) / (n + 1), (np.sum(bm >= 0) + 1) / (n + 1))
    return {"mean": float(diff.mean()), "lo": float(lo), "hi": float(hi), "p": float(min(p, 1.0)), "clusters": int(len(ids))}


def persistence(tg: pl.DataFrame, seasons) -> dict:
    """Explore diagnostic: does a team's pace repeat? On centered log ratios of team-games in `seasons`:
    half = correlation across team-seasons of the mean over weeks <= 9 with the mean over weeks > 9; lag1 = correlation of
    consecutive games of one team-season; icc = share of game-to-game variance that lies between team-seasons (one-way ANOVA)."""
    rz = realized(tg).filter(pl.col("season").is_in(seasons)).sort("season", "team", "week")
    first = rz.filter(pl.col("week") <= 9).group_by("season", "team").agg(pl.col("lrho").mean().alias("a"))
    second = rz.filter(pl.col("week") > 9).group_by("season", "team").agg(pl.col("lrho").mean().alias("b"))
    hv = first.join(second, on=["season", "team"])
    half = float(np.corrcoef(hv["a"], hv["b"])[0, 1])
    half_by = {int(s[0]): float(np.corrcoef(x["a"], x["b"])[0, 1]) for s, x in hv.group_by("season")}
    pr = rz.with_columns(pl.col("lrho").shift(1).over("season", "team").alias("prev")).drop_nulls("prev")
    lag1 = float(np.corrcoef(pr["lrho"], pr["prev"])[0, 1])
    grp = rz.group_by("season", "team").agg(pl.col("lrho").mean().alias("m"), pl.len().alias("n"), pl.col("lrho").var().alias("v"))
    n_i, m_i = grp["n"].to_numpy().astype(float), grp["m"].to_numpy()
    grand = float((n_i * m_i).sum() / n_i.sum())
    msb = float((n_i * (m_i - grand) ** 2).sum() / (len(n_i) - 1))
    msw = float(((n_i - 1) * grp["v"].to_numpy()).sum() / (n_i.sum() - len(n_i)))
    n0 = (n_i.sum() - (n_i ** 2).sum() / n_i.sum()) / (len(n_i) - 1)
    icc = (msb - msw) / (msb + (n0 - 1) * msw)
    return {"half_season_corr": half, "half_season_corr_by_season": half_by, "lag1_corr": lag1, "icc": float(icc),
            "team_seasons": int(len(n_i)), "sd_team_season_mean_log_ratio": float(np.std(m_i))}


def v1c_switch(games: pl.DataFrame, pbp: pl.DataFrame, T: dict, frozen: dict | None = None) -> tuple[np.ndarray, float]:
    """Opt-in switch (docs/gamesim_tempo_preregistration.md, Amendment 3): the close-games-only tempo arm V1c with its frozen
    explore choices. Returns the (G, 2) `tempo` array for `run.simulate_games` and the frozen clock scalar to pass as `clock_mult`.
    T is the table the measure was registered against (data/backtests/gamesim_league.json). pbp must cover every season from 2009 through
    the last season of `games` (docs/gamesim_tempo_preregistration.md, Amendments 5 and 6); OFF unless a caller asks for it."""
    import json

    from nflbet import config
    fr = frozen or json.loads((config.ROOT / "data" / "backtests" / "gamesim_tempo_frozen.json").read_text())
    tgn = team_game_seconds(pbp, T, neutral=True)
    f = tempo_factors(tgn, *fr["chosen_hkr"])
    return game_arrays(games, f), float(fr["scalars"]["V1c"])
