"""The starter's own numbers for the games of a coming week: the version tested in docs/qb_rates_results.md, with its frozen choices.

Its completion and interception forecasts are shown on the All models page (scripts/qb_own_week.py) and its interception calls
are recorded beside today's, unjudged (docs/int_forward_rules.md, amendment of 2026-12-31). Nothing else reads it: game
scores and every other stat stay with today's simulators."""
from __future__ import annotations

import json

import polars as pl

from nflbet import config
from nflbet.gamesim import personnel as PE, qb_rates as Q, teams as TM

BT = config.ROOT / "data" / "backtests"
FTN_FIRST = 2022


def frozen() -> dict:
    """{rate: the frozen choice}."""
    d = json.loads((BT / "qb_rates_choice.json").read_text())["rates"]
    return {f: {k: float("inf") if v == "inf" else v for k, v in x["choice"].items()} for f, x in d.items()}


def charting(season: int) -> pl.DataFrame:
    """nflverse's FTN charting with the interception-worthy mark, which the simulators' own loader does not keep."""
    import nflreadpy as nfl

    cols = ["season", "nflverse_game_id", "nflverse_play_id", "is_interception_worthy"]
    return pl.concat([nfl.load_ftn_charting(seasons=[s]).select(cols) for s in range(FTN_FIRST, season + 1)], how="vertical_relaxed")


def team_games(pbp: pl.DataFrame, T: dict, sched: pl.DataFrame, season: int, week: int) -> pl.DataFrame:
    """teams.game_stats with a zero-count row for each team of the week's games that have not been played, as
    mix_live._with_upcoming_factors adds them (that file is frozen, so this is not taken from it)."""
    gs = TM.game_stats(pbp, T)
    have = set(gs["game_id"].unique().to_list())
    extra = [{"season": season, "week": week, "game_id": r["game_id"], "team": TM.FRANCHISE.get(t, t), "opp": TM.FRANCHISE.get(o, o)}
             for r in sched.filter(pl.col("game_type") == "REG", pl.col("season") == season, pl.col("week") == week).iter_rows(named=True)
             if r["game_id"] not in have for t, o in ((r["home_team"], r["away_team"]), (r["away_team"], r["home_team"]))]
    if not extra:
        return gs
    z = pl.DataFrame(extra)
    z = z.with_columns([pl.lit(0).alias(c) for c in gs.columns if c not in z.columns])
    z = z.select([pl.col(c).cast(gs[c].dtype) for c in gs.columns])
    return pl.concat([gs, z]).sort(TM.KEYS)


def shift(data: dict, season: int, week: int, sched: pl.DataFrame, report: pl.DataFrame, games: pl.DataFrame) -> dict:
    """{(game_id, team): {rate: value}} for the week's games: the simulators' own injury and new-starter shift, with the
    new-starter part taken out of the five passing rates and the listed starter's own numbers put in. `sched` and `games`
    carry the starters to use. data["ftn_iw"] replaces the charting download."""
    k = json.loads((BT / "gamesim_constants.json").read_text())
    T = json.loads((BT / "gamesim_league.json").read_text())
    pbp, lg, coefs, pick = data["pbp"], k["league"], k["personnel"]["coefs"], frozen()
    gs = team_games(pbp, T, sched, season, week)
    fac = TM.factors(gs, lg, k["h"], k["k"], k["r"])
    pg = Q.passer_games(pbp)
    comp = Q.compose(gs, pg, lg, k["h"], k["k"], k["r"])
    ftn = data.get("ftn_iw")
    ftn = charting(season) if ftn is None else ftn
    ps = Q.Passers(pg, Q.iw_games(pbp.filter(pl.col("season") >= FTN_FIRST), ftn), lg)
    ids = games["game_id"].to_list()
    for row in fac.filter(pl.col("game_id").is_in(ids)).iter_rows(named=True):    # U must be the simulator's own team number
        cell = comp[(row["game_id"], row["team"])]
        assert all(abs(Q.link(f, cell[f][0]) - Q.link(f, lg[f]) - row["o" + f]) < 1e-9 for f in Q.QB_RATES), row["game_id"]
    qg = PE.qb_games(pbp)
    qbd = PE.qb_delta(sched, qg, PE.QBRater(qg, k["personnel"]["replacement"]))
    inj = PE.injury_loss(report, data["snaps"], data["players"], sched)
    base = PE.shifts(PE.inputs(qbd, inj, sched).filter(pl.col("game_id").is_in(games["game_id"].implode())), coefs)
    qbd = {(r["game_id"], r["team"]): r["qb_delta"] for r in qbd.iter_rows(named=True)}
    adds = {}
    for g in games.iter_rows(named=True):
        for side in ("home", "away"):
            key = (g["game_id"], TM.FRANCHISE.get(g[f"{side}_team"], g[f"{side}_team"]))
            qb = g[f"{side}_qb_id"]
            if qb and key in base and key in comp:
                adds[key] = {f: Q.delta(pick[f], f, ps, season * 100 + week, qb, comp[key][f]) for f in Q.QB_RATES}
    return Q.shift_for(base, qbd, coefs, adds, set(Q.QB_RATES))
