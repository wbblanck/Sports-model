"""How games end, measured the same way on real and simulated snaps (docs/gamesim_endings_declaration.md).

Snap table, one row per snap or kick: game (int), order (int, within the game), sec (game seconds left; in overtime, seconds left
in the period), qtr (1-4, 5 = overtime), off (team with the ball), lead (its score minus the other's before the play),
kind ("snap", "kick" = punt or field goal, "ret" = kickoff returned for a touchdown), td, fg (made field goal),
gave (ball given away: punt, turnover, downs, missed field goal, safety).
"""
from __future__ import annotations

import numpy as np
import polars as pl

ENDS = ("clock ran out", "field goal", "touchdown", "gave the ball away")
LEADS = ("ahead 9+", "ahead 1-8", "behind 1-8", "behind 9+")


def real_snaps(pbp: pl.DataFrame) -> pl.DataFrame:
    """The snap table from nflverse play-by-play (regular season). Extra points, two-point tries, timeouts and kickoffs
    without a touchdown are left out."""
    one = lambda c: pl.col(c).fill_null(0) == 1  # noqa: E731
    pt = pl.col("play_type").fill_null("")
    snap = pt.is_in(["run", "pass", "qb_kneel", "qb_spike"]) | ((pt == "no_play") & one("penalty") & ~one("timeout"))
    kick = pt.is_in(["punt", "field_goal"])
    ret = (pt == "kickoff") & one("touchdown")
    x = pbp.filter(pl.col("season_type") == "REG", snap | kick | ret, ~one("two_point_attempt"), pl.col("posteam").is_not_null()) \
        .sort("game_id", "play_id")
    fgr = pl.col("field_goal_result").fill_null("")
    return x.select(
        pl.col("game_id").alias("game"), pl.int_range(pl.len()).over("game_id").alias("order"),
        pl.when(pl.col("qtr") >= 5).then(pl.col("quarter_seconds_remaining")).otherwise(pl.col("game_seconds_remaining"))
        .cast(pl.Float64).alias("sec"),
        pl.col("qtr").clip(1, 5).cast(pl.Int64), pl.col("posteam").alias("off"),
        pl.col("score_differential").fill_null(0).cast(pl.Float64).alias("lead"),
        pl.when(kick).then(pl.lit("kick")).when(ret).then(pl.lit("ret")).otherwise(pl.lit("snap")).alias("kind"),
        one("touchdown").alias("td"), (fgr == "made").alias("fg"),
        ((pt == "punt") | one("interception") | one("fumble_lost") | fgr.is_in(["missed", "blocked"])
         | one("fourth_down_failed") | one("safety")).alias("gave"))


def sim_snaps(trace: list, ids: np.ndarray) -> pl.DataFrame:
    """The snap table from engine.simulate(trace=...). ids: a game number for each element."""
    cols = [np.concatenate([t[i] for t in trace]) for i in range(9)]
    el, sec, qtr, off, lead, ch, td, fg, gave = cols
    step = np.concatenate([np.full(len(t[0]), k) for k, t in enumerate(trace)])
    kind = np.where(np.isin(ch, (1, 2)), "kick", np.where(ch == -1, "ret", "snap"))
    return pl.DataFrame({"game": ids[el], "order": step, "sec": sec.astype(float), "qtr": qtr.astype(np.int64),
                         "off": off.astype(np.int64), "lead": lead.astype(float), "kind": kind,
                         "td": td, "fg": fg, "gave": gave})


def last_possession(s: pl.DataFrame) -> pl.DataFrame:
    """game, end: how the game's last snap or kick left its possession."""
    last = s.sort("game", "order").group_by("game", maintain_order=True).last()
    return last.select("game", pl.when(pl.col("td")).then(pl.lit("touchdown")).when(pl.col("fg")).then(pl.lit("field goal"))
                       .when(pl.col("gave")).then(pl.lit("gave the ball away")).otherwise(pl.lit("clock ran out")).alias("end"))


def late_seconds(s: pl.DataFrame) -> pl.DataFrame:
    """game, lead bucket, seconds: clock used by each fourth-quarter snap in the last 5:00 that is followed by the same team's
    next snap or kick in the same possession."""
    s = s.sort("game", "order")
    nxt = [pl.col(c).shift(-1).over("game").alias("n_" + c) for c in ("sec", "qtr", "off", "kind")]
    x = s.with_columns(nxt).filter(
        pl.col("qtr") == 4, pl.col("sec") <= 300, pl.col("kind") == "snap", ~(pl.col("td") | pl.col("fg") | pl.col("gave")),
        pl.col("n_qtr") == 4, pl.col("n_off") == pl.col("off"), pl.col("n_kind") != "ret", pl.col("lead") != 0)
    b = pl.when(pl.col("lead") >= 9).then(pl.lit(LEADS[0])).when(pl.col("lead") > 0).then(pl.lit(LEADS[1])) \
        .when(pl.col("lead") >= -8).then(pl.lit(LEADS[2])).otherwise(pl.lit(LEADS[3]))
    return x.select("game", b.alias("bucket"), (pl.col("sec") - pl.col("n_sec")).alias("seconds"))


def per_game(s: pl.DataFrame, margin: pl.DataFrame) -> pl.DataFrame:
    """One row per game. margin: game, margin (final, either sign). Columns are the numerators and denominators of every
    measure, so a measure is sum(num) / sum(den) over games."""
    m = margin.select("game", pl.col("margin").abs().round(0).cast(pl.Int64).alias("am"))
    g = m.join(last_possession(s), on="game", how="left")
    g = g.join(s.group_by("game").agg((pl.col("qtr") == 5).any().alias("ot")), on="game", how="left")
    ls = late_seconds(s).group_by("game", "bucket").agg(pl.col("seconds").sum().alias("t"), pl.len().alias("n"))
    cols = [pl.lit(1.0).alias("games")]
    cols += [(pl.col("am") == k).cast(pl.Float64).alias(f"margin {k}") for k in (0, 3, 6, 7, 10, 14)]
    cols += [pl.col("ot").cast(pl.Float64).alias("ot")]
    cols += [(pl.col("ot") & (pl.col("am") == k)).cast(pl.Float64).alias(f"ot margin {k}") for k in (0, 3, 6)]
    cols += [(pl.col("end") == e).cast(pl.Float64).alias(f"end {e}") for e in ENDS]
    cols += [(pl.col("am") == 3).cast(pl.Float64).alias("by3")]
    cols += [((pl.col("am") == 3) & (pl.col("end") == e)).cast(pl.Float64).alias(f"by3 end {e}") for e in ENDS]
    out = g.select("game", *cols)
    for i, b in enumerate(LEADS):
        out = out.join(ls.filter(pl.col("bucket") == b).select("game", pl.col("t").alias(f"sec {b}"),
                                                               pl.col("n").cast(pl.Float64).alias(f"n {b}")), on="game", how="left")
    return out.with_columns(pl.exclude("game").fill_null(0.0)).sort("game")


# label -> (numerator column, denominator column)
MEASURES = {
    **{f"Decided by {k}": (f"margin {k}", "games") for k in (3, 7, 6, 10, 14)}, "Tied": ("margin 0", "games"),
    "Went to overtime": ("ot", "games"), "Overtime games decided by 3": ("ot margin 3", "ot"),
    "Overtime games decided by 6": ("ot margin 6", "ot"), "Overtime games tied": ("ot margin 0", "ot"),
    **{f"Last possession: {e}": (f"end {e}", "games") for e in ENDS},
    **{f"3-point games, last possession: {e}": (f"by3 end {e}", "by3") for e in ENDS},
    **{f"Seconds per snap, {b}": (f"sec {b}", f"n {b}") for b in LEADS},
}


def measure(g: pl.DataFrame) -> dict:
    return {k: (float(g[a].sum() / g[b].sum()) if g[b].sum() else float("nan")) for k, (a, b) in MEASURES.items()}


def interval(g: pl.DataFrame, reps: int = 2000, seed: int = 7) -> dict:
    """95% interval of each measure from resampling whole games."""
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, g.height, (reps, g.height))
    out = {}
    for k, (a, b) in MEASURES.items():
        num, den = g[a].to_numpy()[idx].sum(1), g[b].to_numpy()[idx].sum(1)
        v = num[den > 0] / den[den > 0]
        out[k] = (float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5)))
    return out
