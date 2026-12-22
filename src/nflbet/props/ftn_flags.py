"""FTN charting flags as prop-projection inputs (docs/ftn_flags_preregistration.md).

Pre-game factors from a unit's strictly earlier games (any season from 2022): an exponentially weighted rate
(half-life HALF_LIFE games) over the league rate of the PREVIOUS season, shrunk toward 1 by SHRINK games and clipped to
[0.5, 2], the same recipe as the projection's opponent factor and `nflbet.props.pressure`.

  IW  QB:       interception-worthy throws per pass attempt
  CB  team/QB:  catchable balls per pass attempt (team level for receiver rows)
  DR  receiver: drops per target
  CR  receiver: created receptions per reception (descriptive only, not a test)

Adjusted projection = proj x F1^c x F2^d with (c, d) fitted per test on training seasons (see the script).
Pass attempts are pbp plays with pass == 1, pass_attempt == 1 and no spike or kneel; flags come from nflverse
`load_ftn_charting` joined on (game_id, play_id). A play with no FTN row is skipped on both sides of every rate
(neither numerator nor denominator).
"""
from __future__ import annotations

import polars as pl

from nflbet.props import pressure as P
from nflbet.props.player_proj import HALF_LIFE, SHRINK

FLAGS = {"iw": "is_interception_worthy", "cb": "is_catchable_ball", "dr": "is_drop", "cr": "is_created_reception"}


def plays(ftn: pl.DataFrame, pbp: pl.DataFrame) -> pl.DataFrame:
    """One row per regular-season pass attempt with a FTN row: season, week, team, passer_id, receiver_id, complete
    (1.0 / 0.0), iw, cb, dr, cr (1.0 / 0.0). Plays without an FTN row (or with a null flag) are dropped."""
    # pbp play_id is a float in the nflverse file, FTN's an integer: join on Int64
    p = pbp.filter(pl.col("season_type") == "REG", pl.col("pass") == 1, pl.col("pass_attempt") == 1,
                   pl.col("qb_spike").fill_null(0) == 0, pl.col("qb_kneel").fill_null(0) == 0) \
        .with_columns(pl.col("play_id").cast(pl.Int64))
    f = ftn.select(pl.col("nflverse_game_id").alias("game_id"), pl.col("nflverse_play_id").cast(pl.Int64).alias("play_id"),
                   *[pl.col(c).cast(pl.Float64).alias(k) for k, c in FLAGS.items()])
    return (p.join(f, on=["game_id", "play_id"], how="inner")
            .filter(pl.col("iw").is_not_null() & pl.col("cb").is_not_null() & pl.col("dr").is_not_null()
                    & pl.col("cr").is_not_null())
            .select("season", "week", pl.col("posteam").alias("team"), "passer_id", "receiver_id",
                    pl.col("complete_pass").cast(pl.Float64).alias("complete"), "iw", "cb", "dr", "cr")
            .with_columns(pl.col("season").cast(pl.Int64), pl.col("week").cast(pl.Int64)))


def _units(p: pl.DataFrame, unit: str, num: str) -> pl.DataFrame:
    """One row per (unit, season, week): numerator sum, denominator = plays, t = season x 100 + week."""
    g = (p.filter(pl.col(unit).is_not_null())
         .group_by(unit, "season", "week").agg(pl.col(num).sum().alias("num"), pl.len().cast(pl.Float64).alias("den"))
         .rename({unit: "unit"})
         .with_columns((pl.col("season") * 100 + pl.col("week")).alias("t")))
    return g.sort("t")


def qb_games(p: pl.DataFrame) -> pl.DataFrame:
    """IW per QB-game: interception-worthy throws over attempts."""
    return _units(p, "passer_id", "iw")


def team_games(p: pl.DataFrame) -> pl.DataFrame:
    """CB per team-game: catchable balls over attempts, all of the team's passers."""
    return _units(p, "team", "cb")


def receiver_games(p: pl.DataFrame, what: str) -> pl.DataFrame:
    """DR (`what` = 'dr'): drops over targets. CR (`what` = 'cr'): created receptions over receptions."""
    r = p.filter(pl.col("receiver_id").is_not_null())
    if what == "cr":
        r = r.filter(pl.col("complete") == 1.0)
    return _units(r, "receiver_id", what)


def league_rates(g: pl.DataFrame) -> dict[int, float]:
    """Pooled num / den per season. A season's factors use the PREVIOUS season's rate; the first season in the
    frame (burn-in only) uses its own."""
    r = g.group_by("season").agg((pl.col("num").sum() / pl.col("den").sum()).alias("r")).sort("season")
    rates = dict(zip(r["season"].to_list(), r["r"].to_list()))
    first = min(rates)
    return {s: rates[first] if s == first else rates.get(s - 1, rates[first]) for s in rates}


def factors(g: pl.DataFrame) -> pl.DataFrame:
    """Per (unit, season, week) game the unit played: factor F and n (earlier games with data), from strictly earlier
    games only. A unit with no earlier game has F = 1, n = 0."""
    lg = league_rates(g)

    def w(c: str) -> pl.Expr:
        return pl.col(c).shift(1).ewm_mean(half_life=HALF_LIFE, ignore_nulls=True).over("unit")

    out = g.sort("t").with_columns(
        (w("num") / w("den")).alias("rate"),
        pl.col("den").is_not_null().cast(pl.Int64).cum_sum().shift(1).fill_null(0).over("unit").alias("n"),
        pl.col("season").replace_strict(lg, default=None, return_dtype=pl.Float64).alias("lg"))
    raw = (pl.col("rate") / pl.col("lg")).fill_null(1.0).fill_nan(1.0)
    return out.with_columns(((pl.col("n") * raw + SHRINK) / (pl.col("n") + SHRINK)).clip(0.5, 2.0).alias("F")) \
        .select("unit", "season", "week", "F", "n")


def attach(rows: pl.DataFrame, fac: pl.DataFrame, key: str, name: str) -> pl.DataFrame:
    """Add column `name` (the factor) to projection rows that carry `key` (player_id or team) plus season and week.
    A row with no game record for that unit gets 1 (no adjustment)."""
    f = fac.select(pl.col("unit").alias(key), pl.col("season").cast(rows.schema["season"]),
                   pl.col("week").cast(rows.schema["week"]), pl.col("F").alias(name))
    return rows.join(f, on=[key, "season", "week"], how="left").with_columns(pl.col(name).fill_null(1.0))


def to_pressure_cols(x: pl.DataFrame) -> pl.DataFrame:
    """Rename F1, F2 to D, Q so the grid fit and `adjusted` of `nflbet.props.pressure` apply unchanged."""
    return x.rename({"F1": "D", "F2": "Q"})


def fit_cd(train: pl.DataFrame) -> dict:
    """(c, d) per market on frames with F1, F2: the pressure grid fit (same grid, same tie-break)."""
    return P.fit_cd(to_pressure_cols(train))


adjusted = P.adjusted            # applies to frames after `to_pressure_cols`
cluster_boot, boot_p, holm = P.cluster_boot, P.boot_p, P.holm
