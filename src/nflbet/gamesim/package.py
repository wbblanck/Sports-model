"""The five-piece package (docs/gamesim_five_piece_preregistration.md): team pace, opponent adjustment, win-total starting value,
punting and the late-game timeout repair, on top of step C. OFF unless a caller asks for it; every setting is frozen in that document.

    inp = build(pbp, league_season, zv)               # inputs of every piece, each usable on its own
    out, margins = simulate(games, inp, on=PIECES)    # on=() is step C itself
"""
from __future__ import annotations

import json

import numpy as np
import polars as pl

from nflbet import config

from . import engine as E, fix as FX, opp_adjust as OA, rules as RU, run as R, special_teams as ST, teams as TM, tempo as TP, wintotal as WT

BT = config.ROOT / "data" / "backtests"
PIECES = ("pace", "opponent", "win_total", "punting", "timeouts")
HKR = (8.0, 8.0, 0.7)
PACE_HKR = (4.0, 4.0, 0.5)
PUNT_HKR = (4.0, 16.0, 0.7)


def _json(name):
    return json.loads((BT / name).read_text())


def win_total_coefs() -> dict:
    """Arm B as fitted on 2017-2021, with the constant alpha set to 0 (the league level comes from `league_season` instead)."""
    b = _json("wintotal_explore.json")["coefficients"]["B"]
    return {k: {"coef": [v["coef"][0], 0.0, v["coef"][2]]} for k, v in b.items()}


def lambdas() -> dict:
    return _json("gamesim_oppadj_explore.json")["selection"]["joint"]["base"]["lambda"]


def team_factors(gs: pl.DataFrame, lg: dict, zv: dict | None, opponent: bool, win_total: bool, coefs: dict | None = None,
                 lam: dict | float | None = None) -> pl.DataFrame:
    """The 13 team numbers with either, both or neither of pieces 2 and 3. The first season in gs is history only and keeps a zero prior.
    'Last season's number' in the win-total prior is the end-of-season number of the same pass without win totals."""
    if not opponent and not win_total:
        return TM.factors(gs, lg, *HKR)
    lam = lambdas() if lam is None else lam
    st: dict = {}
    if opponent:
        base = OA.factors_adj(gs, lg, *HKR, lam, "joint", stats=st)
        raw = st["raw"]
    else:
        base, raw = WT.factors_with_prior(gs, lg, *HKR)
    if not win_total:
        return base
    coefs = win_total_coefs() if coefs is None else coefs
    seasons = sorted(gs["season"].unique().to_list())
    prior = {s: WT.prior_from_fit(coefs, "B", zv, raw, s, gs.filter(pl.col("season") == s)["team"].unique().to_list()) for s in seasons[1:]}
    if opponent:
        return OA.factors_adj(gs, lg, *HKR, lam, "joint", prior_by_season=prior)
    return WT.factors_with_prior(gs, lg, *HKR, prior)[0]


def pace_factors(pbp: pl.DataFrame, upcoming: pl.DataFrame | None = None) -> pl.DataFrame:
    tg = TP.team_game_seconds(pbp, _json("gamesim_league.json"), neutral=True)
    return TP.tempo_factors(TM.with_upcoming(tg, upcoming), *PACE_HKR)


def punt_numbers(pbp: pl.DataFrame, nbar: float, upcoming: pl.DataFrame | None = None) -> pl.DataFrame:
    """game_id, team and the six special-teams numbers, zero except the two for punts. The league expectation uses earlier weeks only;
    the first season in pbp has no season before it, so its own full-season means are used (history only, never scored)."""
    reg = pbp.filter(pl.col("season_type") == "REG")
    g = reg.select("season", "week", "game_id", pl.col("home_team").replace(TM.FRANCHISE), pl.col("away_team").replace(TM.FRANCHISE)).unique()
    games = pl.concat([g.select("season", "week", "game_id", pl.col(a).alias("team"), pl.col(b).alias("opp"))
                       for a, b in (("home_team", "away_team"), ("away_team", "home_team"))]).sort("season", "week", "game_id", "team")
    games = TM.with_upcoming(games, upcoming).sort("season", "week", "game_id", "team")
    ev = ST.events(pbp)["PUNT"]
    first = (ev["season"] == ev["season"].min()).to_numpy()
    e = np.where(first, ST.expectation(ev, "PUNT"), ST.expectation_walk(ev, "PUNT"))
    ev = ev.with_columns(pl.Series("e", e)).with_columns((pl.col("x") - pl.col("e")).alias("res"))
    f = ST.factors(games, ev, "PUNT", *PUNT_HKR, {"nbar": nbar})
    own, opp = ST.NUMS["PUNT"]
    zero = [pl.lit(0.0).alias(c) for c in ST.ALL_NUMS if c not in (own, opp)]
    return f.select("game_id", "team", pl.col("own").alias(own), pl.col("opp_role").alias(opp), *zero)


def build(pbp: pl.DataFrame, league_season: int, zv: dict | None, upcoming: pl.DataFrame | None = None) -> dict:
    """Pre-game inputs from play-by-play. league_season sets the league level of the team numbers and is never a scored season.
    pbp's first season is history. zv = wintotal.z_values(..., 'zp'), or None to leave the win-total piece unavailable.
    upcoming (season, week, game_id, home_team, away_team) adds pre-game numbers for games with no play-by-play yet."""
    gs = TM.game_stats(pbp, _json("gamesim_league.json"))
    lg = TM.league_rates(gs.filter(pl.col("season") == league_season))
    gs = TM.with_upcoming(gs, upcoming)
    fac = {(o, w): team_factors(gs, lg, zv, o, w) for o in (False, True) for w in ((False, True) if zv is not None else (False,))}
    kicks, xps = R.kick_pools(pbp)
    return {"factors": fac, "pace": pace_factors(pbp, upcoming),
            "punt": punt_numbers(pbp, _json("gamesim_five_piece_constants.json")["punts_per_team_game"], upcoming),
            "kicks": kicks, "xps": xps, "league": lg}


def to_late() -> float:
    """The fitted timeout multiplier; 1.0 (no repair) unless its registered check kept it."""
    p = BT / "gamesim_timeout_repair.json"
    d = json.loads(p.read_text()) if p.exists() else {}
    return float(d["fit"]["m"]) if d.get("check", {}).get("keep") else 1.0


def simulate(games: pl.DataFrame, inp: dict, on=PIECES, sims: int = 4000, seed: int = 101, late: float | None = None,
             draws: dict | None = None, shift: dict | None = None, want_counts: bool = False, plays: list | None = None,
             roster: dict | None = None, sample: dict | None = None):
    """Step C with the pieces named in `on`. `shift` = per team-game input shifts (run.simulate_games), None = none. Returns run.simulate_games' frame (fair, sim_total, sim_snaps) and the margins (G, sims); with want_counts, also each
    simulation's pass attempts and carries (G, sims, 2)."""
    bad = set(on) - set(PIECES)
    if bad:
        raise ValueError(f"unknown pieces {bad}")
    mult = (to_late() if late is None else late) if "timeouts" in on else 1.0
    ext = RU.Ext(_json("gamesim_rules_2025_26_fix.json"), fix=FX.Fix(_json("gamesim_fix_2025_26.json"), far=True, pshift=False, fumble=False),
                 to_late=mult)
    return R.simulate_games(
        games, inp["factors"][("opponent" in on, "win_total" in on)], E.Tables(_json("gamesim_league_2025_26_full.json")), inp["kicks"], inp["xps"],
        _json("gamesim_constants.json")["hfa"], sims=sims, seed=seed, ext=ext, want_snaps=True, draws=draws,
        stm_fac=inp["punt"] if "punting" in on else None, tempo=TP.game_arrays(games, inp["pace"]) if "pace" in on else None, shift=shift,
        want_counts=want_counts, plays=plays, roster=roster, sample=sample)
