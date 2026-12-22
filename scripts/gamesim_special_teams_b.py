"""Part B of docs/gamesim_special_teams_preregistration.md: simulated fair margins with and without the special-teams numbers.
  sim <mode> <config> <cache dir>   mode explore (2017-2021, power only) | confirm (2022-2025, once) | desc2026 (2026 weeks 2-12)
                                     config base | bundle | fg | punt | ko | stepc_base | stepc_bundle
Writes data/backtests/gamesim_st_<mode>_<config>.parquet (season, week, game_id, home/away team, result, total, fair, sim_total).
Base = G2 + Part A frozen settings (row 2 of docs/gamesim_close_compare_preregistration.md); stepc_* = row 8 (step C engine, factors centered on 2025).
Confirm refuses to write a file that exists. Usage: PYTHONPATH=src python scripts/gamesim_special_teams_b.py sim explore bundle <cache>"""
import json
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from gamesim_special_teams import load  # noqa: E402
from nflbet import config  # noqa: E402
from nflbet.ats import rating as A  # noqa: E402
from nflbet.gamesim import engine as E, fix as FX, rules as RU, run as R, special_teams as ST, teams as TM  # noqa: E402

BT = config.ROOT / "data" / "backtests"
MODES = {"explore": ([2017, 2018, 2019, 2020, 2021], 2021), "confirm": ([2022, 2023, 2024, 2025], 2025), "desc2026": ([2026], 2026)}
SIMS = 1000
INCLUDE = {"base": [], "bundle": ST.TARGETS, "fg": ["FG"], "punt": ["PUNT"], "ko": ["KO"], "stepc_base": [], "stepc_bundle": ST.TARGETS}


def st_numbers(pbp, targets):
    """One row per team-game: the six numbers (zero for targets not included), pre-game, whole-season league centering, frozen settings."""
    _, games = load_games(pbp)
    sett = json.loads((BT / "gamesim_special_teams_settings.json").read_text())["settings"]
    evs = ST.events(pbp)
    out = games.select("game_id", "team")
    for kind in ST.TARGETS:
        own, opp = ST.NUMS[kind]
        if kind in targets:
            ev = ST.with_expectation(evs[kind], kind)
            f = ST.factors(games, ev, kind, *map(float, sett[kind]), ST.constants(ev, kind, games_2016_21(pbp)))
            out = out.join(f.select("game_id", "team", pl.col("own").alias(own), pl.col("opp_role").alias(opp)), on=["game_id", "team"], how="left")
        else:
            out = out.with_columns(pl.lit(0.0).alias(own), pl.lit(0.0).alias(opp))
    return out


def load_games(pbp):
    from nflbet.gamesim.teams import FRANCHISE
    g = pbp.filter(pl.col("season_type") == "REG").select("season", "week", "game_id", "home_team", "away_team").unique()
    games = pl.concat([g.select("season", "week", "game_id", pl.col("home_team").replace(FRANCHISE).alias("team"), pl.col("away_team").replace(FRANCHISE).alias("opp")),
                       g.select("season", "week", "game_id", pl.col("away_team").replace(FRANCHISE).alias("team"), pl.col("home_team").replace(FRANCHISE).alias("opp"))])
    return pbp, games.sort("season", "week", "game_id", "team")


def games_2016_21(pbp):
    return load_games(pbp)[1].filter(pl.col("season").is_in(list(range(2016, 2022))))


def sim(mode, cfg, d):
    seasons, last = MODES[mode]
    out_f = BT / f"gamesim_st_{mode}_{cfg}.parquet"
    if mode == "confirm" and out_f.exists():
        sys.exit("confirm output exists: the confirm run is spent (docs/gamesim_special_teams_preregistration.md)")
    kk = json.loads((BT / "gamesim_constants.json").read_text())
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, last + 1)], how="diagonal_relaxed")
    kicks, xps = R.kick_pools(pbp)
    stepc = cfg.startswith("stepc")
    T_orig = json.loads((BT / "gamesim_league.json").read_text())
    tb = E.Tables(json.loads((BT / ("gamesim_league_2025_26_full.json" if stepc else "gamesim_league.json")).read_text()))
    gs = TM.game_stats(pbp, T_orig)
    lg = TM.league_rates(gs.filter(pl.col("season") == 2025)) if stepc else kk["league"]
    fac = TM.factors_by_target(gs, lg, TM.part_a_settings())
    ext = None
    if stepc:
        rules = json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text())
        F = json.loads((BT / "gamesim_fix_2025_26.json").read_text())
        ext = RU.Ext(rules, fix=FX.Fix(F, far=True, pshift=False, fumble=False))
    games = A.games(seasons).filter(pl.col("week") >= 2)
    if mode == "desc2026":
        games = games.filter(pl.col("week") <= 12)
    stm = st_numbers(pbp, INCLUDE[cfg]) if INCLUDE[cfg] else None
    o, _ = R.simulate_games(games, fac, tb, kicks, xps, kk["hfa"], sims=SIMS, seed=101, ext=ext, stm_fac=stm)
    sched = pl.read_parquet(f"{d}/schedules.parquet").select("game_id", "total")
    x = games.join(o.select("game_id", "fair", "sim_total"), on="game_id").join(sched, on="game_id", how="left")
    x.write_parquet(out_f)
    print(mode, cfg, x.height, "games; mean sim total", float(x["sim_total"].mean()), "MAE margin", float((x["fair"] - x["result"]).abs().mean()), flush=True)


if __name__ == "__main__":
    sim(sys.argv[2], sys.argv[3], sys.argv[4])
