"""Inputs the first run of check 1 missed, found by its reviewer (amendment 2 of docs/data_checks_preregistration.md).

    PYTHONPATH=src:scripts:<market-hawk research checkout>/src python scripts/data_checks_extra_inputs.py \\
        <nflverse dir> <G-C/D.parquet> <props.parquet> <market-hawk research checkout> <out dir>

<out dir>/prop_extra.parquet, one row per player-game of <props.parquet>:
  P-F:projection   u_* (past usage), o_* (opponent factor) and team_factor of nflbet.props.player_proj
  P-F:tft_v1       the player's last 16 games, as scripts/allmodels_tft.py reads them (lag1 = the latest)
  P-F:sim_qb       the game simulator's quarterback number (recorded starter), own and opponent
<out dir>/game_extra.parquet, one row per game: G-E:tft, each team's last 16 games as Market Hawk's research TFT
(scripts/experiments/tweaks/tft.py) reads them. That checkout's loaders leave Market Hawk's 2025 holdout out."""
from __future__ import annotations

import sys
import types
from pathlib import Path

import numpy as np
import polars as pl

from data_checks_prop_inputs import blank_games
from nflbet.engine.data import player_week as PW
from nflbet.gamesim.teams import FRANCHISE as FR
from nflbet.props import player_proj as PP
from nflbet.props.core import STAT

KEY = ["game_id", "player_id"]
SEASONS = list(range(2021, 2027))


def stub_torch() -> None:
    """Both sequence builders are plain numpy inside files that import torch at the top; torch is not installed here."""
    torch, nn = types.ModuleType("torch"), types.ModuleType("torch.nn")
    nn.Module, torch.nn, torch.Tensor = object, nn, type("Tensor", (), {})      # scipy looks for torch.Tensor
    sys.modules.update({"torch": torch, "torch.nn": nn})


def projection(base: pl.DataFrame, sched: pl.DataFrame) -> pl.DataFrame:
    seasons = list(range(2022, 2027))
    st, imp = PP.stats(seasons), PP.implied_points(seasons)
    f = PP.features(st, imp)
    cols = [c for c in f.columns if c.startswith(("u_", "o_"))] + ["team_factor"]
    keep = lambda x: x.select("player_id", "season", "week", *[pl.col(c).cast(pl.Float64).alias(f"P-F:projection:{c}") for c in cols])  # noqa: E731
    parts = [keep(f)]
    for keys, padded in blank_games(st, base, sched, "opponent_team", PP.POS_GROUP):        # a value for players who recorded nothing too
        parts.append(keep(PP.features(padded, imp).join(keys, on=["player_id", "season", "week"], how="semi")))
    x = pl.concat(parts, how="vertical_relaxed").unique(["player_id", "season", "week"], keep="first", maintain_order=True)
    return base.join(x, on=["player_id", "season", "week"], how="left", maintain_order="left")


def player_sequences(base: pl.DataFrame, d: str) -> pl.DataFrame:
    import nflreadpy as nfl

    import allmodels_tft as T

    pw, _ = PW.build(nfl.load_player_stats(seasons=SEASONS), nfl.load_snap_counts(seasons=SEASONS), pl.read_parquet(f"{d}/players.parquet"))
    pw = pw.with_columns([pl.col(c).fill_null(0) for c in (*T.USAGE, *T.TDS)])
    hist = pw.with_columns(tds=sum(pl.col(c) for c in T.TDS), home=(pl.col("game_id").str.split("_").list.last() == pl.col("team")).cast(pl.Float32))
    out = {}
    for i, (market, expr) in enumerate(STAT.items()):
        seq, mask = T.sequences(hist.with_columns(stat=expr.cast(pl.Float64)), base)
        for k, name in enumerate(T.PAST):
            if name != "stat" and i:            # only the market's own stat differs between markets
                continue
            values = np.where(mask, seq[:, :, k], np.nan)
            label = f"stat_{market}" if name == "stat" else name
            for lag in range(1, T.SEQ + 1):
                out[f"P-F:tft_v1:{label}_lag{lag}"] = values[:, T.SEQ - lag].astype(np.float64)
    return pl.DataFrame(out)


def sim_qb(base: pl.DataFrame, games: pl.DataFrame) -> pl.DataFrame:
    h, a = "C:recorded_starter:home_qb_delta", "C:recorded_starter:away_qb_delta"
    j = base.join(games.select("game_id", h, a), on="game_id", how="left", maintain_order="left")
    return j.select(pl.when(pl.col("is_home")).then(h).otherwise(a).alias("P-F:sim_qb:own_qb_delta"),
                    pl.when(pl.col("is_home")).then(a).otherwise(h).alias("P-F:sim_qb:opp_qb_delta"))


def team_sequences(d: str, research: Path) -> pl.DataFrame:
    import pandas as pd

    sys.path.insert(0, str(research / "scripts" / "experiments" / "tweaks"))
    import tft
    from nfl_market.data.games import load_games
    from nfl_market.models.folds import labelled, prediction_time

    g = load_games()
    g = g[labelled(g)].sort_values(["kickoff_utc", "game_id"]).reset_index(drop=True)
    if (g.season == 2025).any():
        raise SystemExit("2025 is Market Hawk's locked season and must not be in this table")
    g["T"] = prediction_time(g).to_numpy()
    elo = pd.read_parquet("/mnt/project-files/mh_training_2026-12-24/inputs.parquet",
                          columns=["game_id", "home_elo", "away_elo", "home_rest", "away_rest"])
    g = g.drop(columns=[c for c in elo.columns if c != "game_id" and c in g.columns]).merge(elo, on="game_id", how="left")
    g = pd.concat([g, pd.DataFrame(np.nan, index=g.index, columns=[c for c in tft.XGB_FEATS if c not in g.columns])], axis=1)
    g, _, _, seq, mask = tft.data(g, pd.DataFrame(index=pd.Index([], name="game_id")))
    out = {"game_id": g.game_id.to_numpy()}
    for i, side in enumerate(("home", "away")):
        for k, name in enumerate(tft.PAST):
            values = np.where(mask[:, i], seq[:, i, :, k], np.nan)
            for lag in range(1, tft.SEQ + 1):
                out[f"G-E:tft:{side}_{name}_lag{lag}"] = values[:, tft.SEQ - lag].astype(np.float64)
    return pl.DataFrame(out)


def main(d: str, g_cd: str, props: str, research: str, out_dir: str) -> None:
    stub_torch()
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    frame = pl.read_parquet("/mnt/project-files/edge_audit_2026-12-23/frame.parquet", columns=[*KEY, "team", "position"])
    full = pl.read_parquet(f"{d}/schedules.parquet")
    sched = full.select("game_id", pl.col("home_team").replace(FR).alias("home"))
    base = pl.read_parquet(props, columns=[*KEY, "season", "week"]).join(frame, on=KEY, how="left", maintain_order="left") \
        .join(sched, on="game_id", how="left", maintain_order="left").with_columns((pl.col("team").replace(FR) == pl.col("home")).alias("is_home"))
    projected = projection(base, full)
    prop = pl.concat([projected.drop("team", "position", "home", "is_home"), player_sequences(base, d), sim_qb(base, pl.read_parquet(g_cd))], how="horizontal")
    assert prop.height == base.height
    prop.write_parquet(out / "prop_extra.parquet")
    game = team_sequences(d, Path(research))
    game.write_parquet(out / "game_extra.parquet")
    print("props", prop.shape, "games", game.shape)


if __name__ == "__main__":
    main(*sys.argv[1:])
