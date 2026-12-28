"""Check 1's verdict step (docs/data_checks_preregistration.md): for the flagged inputs, change the results of a week and every
later one, rebuild with the repo's own builders, and see whether any value up to that week moves.

    PYTHONPATH=src:scripts python scripts/data_checks_rebuild.py <market-hawk checkout> <out.json>

Covers the engine feature table (p_*), the players' past values of newer markets (h_*), the player simulator's rates and
Market Hawk's past points for and against. Also shows what B-1.1's active_share reads."""
from __future__ import annotations

import json
import sys

import numpy as np
import polars as pl

import data_checks_extra_inputs
import engine_feature_check as FC
from nflbet.engine.challenger import design as D
from nflbet.engine.features import build as B, facts as F
from nflbet.props import sim as SIM

SEASONS = list(range(2017, 2026))          # far enough back that no 8-game window of 2023-2025 is cut short
CUTS = ["2023-11-12 13:00", "2024-10-13 13:00", "2025-11-16 13:00"]
P_COLS = [f"p_{c}_{w}" for c in ("attempts", "completions", "passing_yards", "sacks_suffered") for w in ("std", "w3", "w5", "w8")] + ["p_n_std"]
AUDIT = "/mnt/project-files/edge_audit_2026-12-23"


def moved(a: pl.DataFrame, b: pl.DataFrame, keys: list[str], cols: list[str], upto: pl.Expr) -> dict:
    """Rows up to the cut-off compared value by value, and whether later rows did change (so the scramble bit)."""
    j = a.join(b.select(*keys, *[pl.col(c).alias(f"{c}__2") for c in cols]), on=keys, how="left")
    differs = pl.any_horizontal([pl.col(c).cast(pl.Float64).ne_missing(pl.col(f"{c}__2").cast(pl.Float64)) for c in cols])
    return {"rows_up_to_cut": j.filter(upto).height, "moved": j.filter(upto & differs).height, "later_rows_moved": j.filter(~upto & differs).height}


def engine_raw() -> tuple[dict, pl.DataFrame, pl.DataFrame]:
    import nflreadpy as nfl
    sched = nfl.load_schedules(seasons=SEASONS)
    raw = {"stats": nfl.load_player_stats(seasons=SEASONS), "snaps": nfl.load_snap_counts(seasons=SEASONS),
           "pbp": nfl.load_pbp(seasons=SEASONS).select("game_id", "play_id", "posteam", "play_type", "qb_scramble", "two_point_attempt", "qb_dropback"),
           "part": nfl.load_participation(seasons=SEASONS).select("nflverse_game_id", "play_id", "offense_players"),
           "sched": sched.select("game_id", "game_type", "home_team", "away_team", "home_score", "away_score"),
           "rosters": nfl.load_rosters_weekly(seasons=SEASONS).select("gsis_id", "season", "week", "team", "position", "status", "game_type"),
           "depth_weekly": nfl.load_depth_charts(seasons=[s for s in SEASONS if s <= 2024]),
           "depth_dated": nfl.load_depth_charts(seasons=[2025])}
    return raw, nfl.load_players(), F.games(sched)


def engine_and_history() -> dict:
    raw, players, games = engine_raw()
    base, _ = FC.features(raw, players, games)
    frame = pl.read_parquet(f"{AUDIT}/frame.parquet").filter(pl.col("season").is_between(2023, 2025))
    same = moved(frame.select("player_id", "game_id", *P_COLS), base, ["player_id", "game_id"], P_COLS, pl.lit(True))
    out = {"engine": {"saved_table_rows": frame.height, "rows_differing_from_the_rebuild": same["moved"], "cuts": {}},
           "history": {"cuts": {}}, "active_share": {}}
    hist = frame.select("player_id", "game_id", "season", "kickoff", "played", "y_long_cmp")
    h0 = B._windows(hist, ["player_id"], ["y_long_cmp"], "h_")
    saved = pl.read_parquet(f"{AUDIT}/frame.parquet")             # every saved season, so no window is cut short
    full = B._windows(saved.select(hist.columns), ["player_id"], ["y_long_cmp"], "h_")
    past = moved(saved.filter(pl.col("season") >= 2023).select("player_id", "game_id", "h_y_long_cmp_w8"), full, ["player_id", "game_id"],
                 ["h_y_long_cmp_w8"], pl.lit(True))
    out["history"]["rows_differing_from_the_saved_column"] = past["moved"]
    rng = np.random.default_rng(1)
    for cut in CUTS:
        late = set(games.filter(pl.col("kickoff") >= cut)["game_id"])
        new, _ = FC.features(FC.scramble(raw, late), players, games)
        out["engine"]["cuts"][cut] = moved(base, new, ["player_id", "game_id"], P_COLS, pl.col("kickoff") <= cut)
        h = hist.with_columns(pl.when(pl.col("kickoff") >= cut).then(pl.Series(rng.integers(0, 80, hist.height).astype(float)))
                              .otherwise(pl.col("y_long_cmp")).alias("y_long_cmp"))
        out["history"]["cuts"][cut] = moved(h0, B._windows(h, ["player_id"], ["y_long_cmp"], "h_"), ["player_id", "game_id"],
                                            ["h_y_long_cmp_w8"], pl.col("kickoff") <= cut)
    # B-1.1's share input over players who played: take one listed quarterback's game away and see the others' values move
    played = frame.filter((pl.col("season") == 2025) & (pl.col("week") == 10) & pl.col("played"))
    one = played.filter(pl.col("position") == "QB").sort("p_attempts_w8", descending=True).unique("game_id", keep="first", maintain_order=True)
    without = played.join(one.select("player_id", "game_id"), on=["player_id", "game_id"], how="anti")
    a = played.select("player_id", "game_id").with_columns(pl.Series("v", D.active_share(played, "attempts")))
    b = without.select("player_id", "game_id").with_columns(pl.Series("v", D.active_share(without, "attempts")))
    j = a.join(b, on=["player_id", "game_id"], how="inner", suffix="_2")
    out["active_share"] = {"rows": j.height, "moved_when_a_player_is_recorded_as_not_having_played": j.filter(pl.col("v").ne_missing(pl.col("v_2"))).height}
    return out


def player_sim() -> dict:
    pg = SIM.player_games(SEASONS)
    pos_mean = SIM.position_means(pg.filter(pl.col("season") == 2022))
    cols = ["att_share", "p_attempts", "p_completions", "p_passing_yards"]
    base = SIM.rates(pg, pos_mean)
    stats = ["targets", "receptions", "receiving_yards", "carries", "rushing_yards", "attempts", "completions", "passing_yards",
             "team_att", "team_car", "team_tgt"]
    rng, out = np.random.default_rng(2), {}
    for t in (202311, 202406, 202511):
        x = pg.with_columns([pl.when(pl.col("t") >= t).then(pl.Series(rng.integers(0, 80, pg.height).astype(float))).otherwise(pl.col(c)).alias(c)
                             for c in stats])
        out[str(t)] = moved(base, SIM.rates(x, pos_mean), ["player_id", "t"], cols, pl.col("t") <= t)
    return {"cuts": out}


def extra() -> dict:
    """Amendment 2's inputs: the projection's u_, o_ and team_factor, and the player sequences of tft_v1."""
    import nflreadpy as nfl

    from nflbet.props import player_proj as PP
    from nflbet.props.core import STAT

    data_checks_extra_inputs.stub_torch()
    import allmodels_tft as T

    seasons = list(range(2022, 2027))
    st, imp = PP.stats(seasons), PP.implied_points(seasons)
    base = PP.features(st, imp)
    groups = {"u": [f"u_{m}" for m in STAT], "o": [f"o_{m}" for m in STAT], "team_factor": ["team_factor"]}
    pw = st.select("player_id", "season", "week", "t", "rec_yds")
    rows = pw.select("player_id", "season", "week", "t")

    def sequences(history: pl.DataFrame) -> np.ndarray:
        h = history.with_columns([pl.lit(0.0).alias(c) for c in (*T.USAGE, "tds", "home")], stat=pl.col("rec_yds").cast(pl.Float64))
        h = h.with_columns([pl.col("stat").alias(c) for c in T.USAGE])         # every past column carries the scrambled number
        return T.sequences(h, rows)[0]

    seq0 = sequences(pw)
    rng = np.random.default_rng(4)
    out = {k: {"cuts": {}} for k in (*groups, "tft_v1")}
    for cut in (202311, 202406, 202511, 202608):
        late = pl.col("t") >= cut
        noisy = st.with_columns([pl.when(late).then(pl.Series(rng.integers(0, 80, st.height))).otherwise(pl.col(m)).alias(m) for m in STAT])
        lines = imp.with_columns(pl.when(pl.col("season") * 100 + pl.col("week") >= cut)
                                 .then(pl.Series(rng.uniform(10, 35, imp.height))).otherwise(pl.col("imp")).alias("imp"))
        lines = lines.with_columns((pl.col("imp") / pl.col("imp").mean().over("season")).alias("team_factor"))
        new = PP.features(noisy, lines)
        for k, cols in groups.items():
            out[k]["cuts"][str(cut)] = moved(base, new, ["player_id", "t"], cols, pl.col("t") <= cut)
        seq = sequences(noisy.select("player_id", "season", "week", "t", "rec_yds"))
        differs = (seq != seq0).any(axis=(1, 2))
        upto = rows["t"].to_numpy() <= cut
        out["tft_v1"]["cuts"][str(cut)] = {"rows_up_to_cut": int(upto.sum()), "moved": int((differs & upto).sum()),
                                           "later_rows_moved": int((differs & ~upto).sum())}
    return out


def market_hawk(repo: str) -> dict:
    sys.path.insert(0, f"{repo}/src")
    import pandas as pd
    from nfl_market.data.games import load_games
    from nfl_market.models.features import team_features
    g = load_games()                                      # the locked 2025 season is left out by the loader
    cols = ["home_pa_std", "away_pa_std"]

    def build(history):
        f = team_features(history, g)
        return pl.from_pandas(pd.DataFrame(f)[cols].assign(game_id=g["game_id"].to_numpy(), k=g["kickoff_utc"].to_numpy()))

    done = g[g.home_score.notna()]
    base, out = build(done), {}
    rng = np.random.default_rng(3)
    for cut in ("2015-11-15", "2023-11-12", "2026-10-11"):
        late = (done.kickoff_utc >= pd.Timestamp(cut, tz="UTC")).to_numpy()
        x = done.copy()
        for c in ("home_score", "away_score"):
            x[c] = x[c].where(~late, rng.integers(0, 60, len(x)))
        out[cut] = moved(base, build(x), ["game_id"], cols, pl.col("k").dt.replace_time_zone(None) < pl.lit(pd.Timestamp(cut).to_pydatetime()))
    return {"cuts": out}


def main(repo: str, out_path: str) -> None:
    res = {**engine_and_history(), "player_sim": player_sim(), "market_hawk_points_against": market_hawk(repo), "amendment_2": extra()}
    with open(out_path, "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:])
