"""Unused play-by-play columns as player-prop inputs (docs/pbp_columns_preregistration.md).

Rate factors (tempo, deep-pass share, outside-run share) reuse the pressure recipe in `nflbet.props.pressure`: a team-game table with a
numerator (stored under the pressure module's column name `pressures`) and a denominator (`dropbacks`) goes through `pressure.factors`.
Indicator factors (turf, new head coach) are 0/1 per team-game and enter as exp(e x X).
"""
from __future__ import annotations

import numpy as np
import polars as pl

from nflbet.props import pressure as P

TEAM_FIX = {"OAK": "LV", "SD": "LAC", "STL": "LA"}
GRASS = ("grass", "dessograss")
NEW_COACH_GAMES = 8
E_GRID = np.round(np.arange(-0.30, 0.301, 0.05), 2)
FLOORS = {"pass_yds": ("QB", 150.0), "rush_yds": ("RB", 25.0), "rec_yds": ("WR", 25.0)}   # market -> (position group, usage floor); WR also takes TE
POS_OF = {"pass_yds": ["QB"], "rush_yds": ["RB"], "rec_yds": ["WR", "TE"]}
# test id -> (group, market, factor key)
TESTS = {f"{g}:{m}": (g, m, k) for g, m, k in (
    [("T", m, "tempo") for m in ("pass_yds", "rush_yds", "rec_yds")]
    + [("P", "pass_yds", "deep"), ("P", "rec_yds", "deep"), ("P", "rush_yds", "outside")]
    + [("E", m, "turf") for m in ("pass_yds", "rush_yds", "rec_yds")]
    + [("C", m, "newcoach") for m in ("pass_yds", "rush_yds", "rec_yds")])}


def _team_game(p: pl.DataFrame, num: pl.Expr, keep: pl.Expr) -> pl.DataFrame:
    """Per offense team-game: numerator and denominator over the rows kept, as the (`pressures`, `dropbacks`) pair that
    `pressure.factors` reads. Regular season only; a team-game with no kept row is absent."""
    g = (p.filter(pl.col("season_type") == "REG", pl.col("posteam").is_not_null(), pl.col("defteam").is_not_null(), keep)
         .with_columns(pl.col("posteam").replace(TEAM_FIX), pl.col("defteam").replace(TEAM_FIX))
         .group_by("posteam", "defteam", "season", "week")
         .agg(num.sum().cast(pl.Float64).alias("pressures"), pl.len().cast(pl.Float64).alias("dropbacks")))
    return (g.rename({"posteam": "team", "defteam": "opponent"})
            .with_columns(pl.col("season").cast(pl.Int64), pl.col("week").cast(pl.Int64))
            .with_columns((pl.col("season") * 100 + pl.col("week")).alias("t"))
            .select("team", "opponent", "season", "week", "t", "pressures", "dropbacks").sort("t"))


def tempo_tg(p: pl.DataFrame) -> pl.DataFrame:
    """No-huddle share of neutral snaps: pass or run plays, downs 1-3, quarters 1-3, score within 8 points."""
    keep = (pl.col("play_type").is_in(["pass", "run"]) & (pl.col("down") >= 1) & (pl.col("down") <= 3) & (pl.col("qtr") <= 3)
            & (pl.col("score_differential").abs() <= 8))
    return _team_game(p, pl.col("no_huddle").fill_null(0), keep)


def deep_tg(p: pl.DataFrame) -> pl.DataFrame:
    """Deep share of passes with a recorded pass length."""
    keep = (pl.col("play_type") == "pass") & pl.col("pass_length").is_not_null()
    return _team_game(p, (pl.col("pass_length") == "deep").cast(pl.Int64), keep)


def outside_tg(p: pl.DataFrame) -> pl.DataFrame:
    """Outside share (left or right) of non-scramble runs with a recorded location."""
    keep = ((pl.col("play_type") == "run") & (pl.col("qb_scramble").fill_null(0) == 0) & pl.col("run_location").is_not_null())
    return _team_game(p, pl.col("run_location").is_in(["left", "right"]).cast(pl.Int64), keep)


def rate_factors(tg: pl.DataFrame, key: str) -> pl.DataFrame:
    """Per team-game (team, season, week): `D_key`, `Q_key` from strictly earlier games (pressure recipe)."""
    f = P.factors(tg)
    return f.select("team", "season", "week", pl.col("D").alias(f"D_{key}"), pl.col("Q").alias(f"Q_{key}"))


def turf(sched: pl.DataFrame) -> pl.DataFrame:
    """Per team-game turf indicator X (1 = recorded and not grass; a null surface is 0). `missing` flags null surfaces."""
    g = sched.filter(pl.col("game_type") == "REG").with_columns(
        pl.when(pl.col("surface").is_null()).then(0).when(pl.col("surface").str.to_lowercase().is_in(list(GRASS))).then(0)
        .otherwise(1).alias("X"), pl.col("surface").is_null().alias("missing"))
    rows = [g.select("season", "week", pl.col(t).replace(TEAM_FIX).alias("team"), "X", "missing") for t in ("home_team", "away_team")]
    return pl.concat(rows).with_columns(pl.col("season").cast(pl.Int64), pl.col("week").cast(pl.Int64)).rename({"X": "X_turf"})


def new_coach(sched: pl.DataFrame) -> pl.DataFrame:
    """Per team-game X_newcoach = 1 if the head coach had fewer than NEW_COACH_GAMES earlier regular-season games with the team."""
    g = sched.filter(pl.col("game_type") == "REG")
    rows = pl.concat([g.select("season", "week", "gameday", pl.col("home_team").alias("team"), pl.col("home_coach").alias("coach")),
                      g.select("season", "week", "gameday", pl.col("away_team").alias("team"), pl.col("away_coach").alias("coach"))])
    rows = (rows.with_columns(pl.col("team").replace(TEAM_FIX), pl.col("season").cast(pl.Int64), pl.col("week").cast(pl.Int64))
            .sort("season", "week", "gameday"))
    rows = rows.with_columns(pl.col("week").cum_count().over(["team", "coach"]).alias("n_prior") - 1)
    return rows.with_columns((pl.col("n_prior") < NEW_COACH_GAMES).cast(pl.Int64).alias("X_newcoach")).select(
        "season", "week", "team", "X_newcoach")


def attach(rows: pl.DataFrame, tables: list[pl.DataFrame]) -> pl.DataFrame:
    """Join factor tables on (team, season, week); missing factors become 1 (rates) or 0 (indicators)."""
    out = rows
    for t in tables:
        out = out.join(t.select([c for c in t.columns if c not in ("missing",)]), on=["team", "season", "week"], how="left")
    fills = [pl.col(c).fill_null(1.0) for c in out.columns if c.startswith(("D_", "Q_"))]
    fills += [pl.col(c).fill_null(0) for c in out.columns if c.startswith("X_")]
    return out.with_columns(*fills)


def floor_rows(long: pl.DataFrame) -> pl.DataFrame:
    """Projection rows restricted to the registered markets, positions and usage floors."""
    parts = []
    for m, pos in POS_OF.items():
        parts.append(long.filter(pl.col("market") == m, pl.col("pos").is_in(pos), pl.col("usage") >= FLOORS[m][1]))
    return pl.concat(parts)


def log_terms(z: pl.DataFrame, key: str) -> tuple[np.ndarray, np.ndarray | None]:
    """(log D, log Q) for a rate factor, or (X, None) for an indicator."""
    if key in ("turf", "newcoach"):
        return z[f"X_{key}"].to_numpy().astype(float), None
    return np.log(z[f"D_{key}"].to_numpy().astype(float)), np.log(z[f"Q_{key}"].to_numpy().astype(float))


def fit(z: pl.DataFrame, key: str) -> tuple[float, float]:
    """Training fit for one test: (c, d) for a rate factor, (e, 0) for an indicator. Ties: smaller |c| + |d|, then smaller c, d."""
    p, y = z["proj"].to_numpy().astype(float), z["actual"].to_numpy().astype(float)
    a, b = log_terms(z, key)
    if b is None:
        best = min((float(np.mean((p * np.exp(e * a) - y) ** 2)), abs(e), e) for e in E_GRID)
        return float(best[2]), 0.0
    best = min((float(np.mean((p * np.exp(c * a + d * b) - y) ** 2)), abs(c) + abs(d), c, d) for c in P.GRID for d in P.GRID)
    return float(best[2]), float(best[3])


def adjust(z: pl.DataFrame, key: str, par: tuple[float, float]) -> np.ndarray:
    p = z["proj"].to_numpy().astype(float)
    a, b = log_terms(z, key)
    return p * np.exp(par[0] * a) if b is None else p * np.exp(par[0] * a + par[1] * b)
