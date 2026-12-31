"""Coverage information for the prop models (docs/props_coverage_preregistration.md). Research only; no price is read.

One row per player-game of the models' feature frame, from games of EARLIER weeks only (nflbet.gamesim.shells.states).
`patch()` appends the ten columns to Engine B's `design.matrix`, which every refitted model calls."""
from __future__ import annotations

import numpy as np
import polars as pl

from nflbet.engine.challenger import design as D
from nflbet.gamesim import shells as SH

LABELED = tuple(range(2018, 2026))
G3, G2 = SH.grouping("three"), SH.grouping("man_zone")                  # man / Cover 3 / two-deep; man / zone
K_REC = {"t": 25, "c": 25, "y": float("inf")}
K_OFF = 800
NAMES = ["cv_share", "cv_catch", "cv_ypc", "cv_comp", "cv_sack", "cv_int", "cv_off_ypc", "cv_man", "cv_two", "cv_missing"]
MATCHUP = {"rec": ("cv_share", "cv_catch"), "rec_yds": ("cv_share", "cv_catch", "cv_ypc")}


def rows(frame: pl.DataFrame, st: dict) -> np.ndarray:
    """frame: player_id, season, week, team, opponent, position. NAMES as columns; no information = zeros and the flag."""
    out = np.zeros((frame.height, len(NAMES)))
    out[:, -1] = 1.0
    fr = lambda t: SH.FRANCHISE.get(t, t)  # noqa: E731
    mix, off = {}, {}
    for i, (pid, y, w, team, opp, pos) in enumerate(frame.select("player_id", "season", "week", "team", "opponent", "position").iter_rows()):
        s = st.get((y, w))
        if s is None or fr(opp) not in s["def"]:
            continue
        team, opp = fr(team), fr(opp)
        if (y, w) not in mix:
            mix[(y, w)] = (SH.mixes(s, G3), SH.mixes(s, G2))
        (m3, l3), (m2, l2) = mix[(y, w)]
        r = SH.receiver_ratios(s, pid, G3, K_REC, True, pos if pos in ("RB", "TE") else "WR")
        if (y, w, team) not in off:
            off[(y, w, team)] = SH.team_shift(s, team, m2[opp], l2, G2, K_OFF)
        o = off[(y, w, team)]
        out[i] = [*np.log(SH.multipliers(m3[opp], l3, r)), o["comp"], o["sack"], o["int"], o["ypc"], m3[opp][0] - l3[0], m3[opp][2] - l3[2], 0.0]
    return np.round(out, 10)                                             # rounding dust (1e-16) in a column that is really all zero breaks a ridge fit


def matchup(x: pl.DataFrame, market: str) -> np.ndarray:
    if market == "pass_yds":                                             # change in log yards per dropback
        return (0.345 * x["cv_comp"] + x["cv_off_ypc"] - 0.061 * x["cv_sack"] - 0.023 * x["cv_int"]).to_numpy()
    return sum(x[c].to_numpy() for c in MATCHUP[market])


def build(frame: pl.DataFrame, pbp: pl.DataFrame, part: pl.DataFrame, pos: dict) -> pl.DataFrame:
    f = frame.filter(pl.col("season").is_in(LABELED))
    led = SH.ledger(SH.labeled(pbp, part), pos)
    st = SH.states(led, [tuple(r) for r in f.select("season", "week").unique().sort("season", "week").iter_rows()])
    v = rows(f, st)
    have = f.select("player_id", "game_id", "season").with_columns([pl.Series(n, v[:, j]) for j, n in enumerate(NAMES)])
    rest = frame.filter(~pl.col("season").is_in(LABELED)).select("player_id", "game_id", "season").with_columns(
        [pl.lit(1.0 if n == "cv_missing" else 0.0).alias(n) for n in NAMES])
    return pl.concat([rest, have]).unique(["player_id", "game_id"], keep="first", maintain_order=True)


def shuffled(x: pl.DataFrame, seed: int) -> pl.DataFrame:
    """Whole rows moved between player-games of the same season."""
    season, v, rng = x["season"].to_numpy(), x.select(NAMES).to_numpy().copy(), np.random.default_rng(seed)
    for s in np.unique(season):
        at = np.flatnonzero(season == s)
        v[at] = v[rng.permutation(at)]
    return x.with_columns([pl.Series(n, v[:, j]) for j, n in enumerate(NAMES)])


_original = D.matrix


def patch(extra: pl.DataFrame) -> None:
    index = {k: i for i, k in enumerate(zip(extra["player_id"].to_list(), extra["game_id"].to_list()))}
    values = extra.select(NAMES).to_numpy().astype(float)

    def matrix(df, vol, route_share=True, use_list_share=False):
        X, names = _original(df, vol, route_share, use_list_share)
        at = [index[k] for k in zip(df["player_id"].to_list(), df["game_id"].to_list())]      # a missing row is an error
        return np.column_stack([X, values[at]]), [*names, *NAMES]

    D.matrix = matrix


def unpatch() -> None:
    D.matrix = _original
