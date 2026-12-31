"""The starter's own numbers in the named-player simulators (docs/qb_rates_preregistration.md).

    PYTHONPATH=src:scripts python scripts/qb_rates_test.py choose  <cache> <ftn>            # 2022-2023 only
    PYTHONPATH=src:scripts python scripts/qb_rates_test.py prepare <cache> <ftn> <win_totals.csv> <work>
    PYTHONPATH=src:scripts python scripts/qb_rates_test.py run     <work> --shard i --of n --budget seconds
    PYTHONPATH=src:scripts python scripts/qb_rates_test.py power   <work>                   # forecasts only
    PYTHONPATH=src:scripts python scripts/qb_rates_test.py score   <work>

<cache> and <ftn> as in scripts/sim_hit_rate.py."""
from __future__ import annotations

import argparse
import json
import math
import pickle
import time
from pathlib import Path

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import personnel as P, qb_rates as Q, teams as TM

BT = config.ROOT / "data" / "backtests"
CHOICE = BT / "qb_rates_choice.json"
FIT = (2022, 2023)
SCORED = {2024: 18, 2025: 18, 2026: 13}                       # last week scored
SIMS = 10000
VERSIONS = ("today", "fixed", "pulled", "league")
FRAN = TM.FRANCHISE


def load(cache: str, ftn_dir: str, last: int):
    read = lambda n: pl.read_parquet(f"{cache}/{n}.parquet")  # noqa: E731
    pbp = pl.concat([read(f"pbp_{s}") for s in range(2015, last + 1)], how="diagonal_relaxed")
    ftn = pl.concat([pl.read_parquet(f"{ftn_dir}/ftn_charting_{s}.parquet") for s in range(2022, last + 1)], how="diagonal_relaxed")
    ftn = ftn.filter((pl.col("season") < 2026) | (pl.col("week") <= SCORED[2026]))
    assert pbp.filter(pl.col("season") == 2026, pl.col("week") > SCORED[2026]).height == 0, "held-out weeks in the cache"
    return pbp, ftn, read("schedules"), read("injuries"), read("snaps"), read("players")


def context(cache: str, ftn_dir: str, last: int) -> dict:
    """Team numbers, who is inside them, each passer's record and the existing shift."""
    pbp, ftn, sched, inj, snaps, players = load(cache, ftn_dir, last)
    kk = json.loads((BT / "gamesim_constants.json").read_text())
    T = json.loads((BT / "gamesim_league.json").read_text())
    lg = kk["league"]
    gs = TM.game_stats(pbp, T)
    fac = TM.factors(gs, lg, kk["h"], kk["k"], kk["r"])
    pg = Q.passer_games(pbp)
    comp = Q.compose(gs, pg, lg, kk["h"], kk["k"], kk["r"])
    ps = Q.Passers(pg, Q.iw_games(pbp.filter(pl.col("season") >= 2022), ftn), lg)
    qg = P.qb_games(pbp)
    qbd = P.qb_delta(sched, qg, P.QBRater(qg, kk["personnel"]["replacement"]))
    loss = P.injury_loss(inj, snaps, players, sched)
    reg = sched.filter(pl.col("game_type") == "REG", pl.col("season").is_between(2022, last))
    inp = P.inputs(qbd, loss, sched).filter(pl.col("game_id").is_in(reg["game_id"].implode()))
    games = []                                                  # one per team-game: id, week, team, opponent, listed starter
    for g in reg.iter_rows(named=True):
        for side, other in (("home", "away"), ("away", "home")):
            games.append({"season": g["season"], "week": g["week"], "game_id": g["game_id"], "team": FRAN.get(g[f"{side}_team"], g[f"{side}_team"]),
                          "opp": FRAN.get(g[f"{other}_team"], g[f"{other}_team"]), "qb": g[f"{side}_qb_id"]})
    return {"pbp": pbp, "ftn": ftn, "sched": sched, "inj": inj, "snaps": snaps, "players": players, "kk": kk, "lg": lg, "fac": fac,
            "pg": pg, "comp": comp, "ps": ps, "base": P.shifts(inp, kk["personnel"]["coefs"]),
            "qbd": {(r["game_id"], r["team"]): r["qb_delta"] for r in qbd.iter_rows(named=True)}, "games": games}


# ------------------------------------------------------------------------------------------- choosing

def choose(cache: str, ftn_dir: str) -> None:
    C = context(cache, ftn_dir, max(FIT))
    lg, coefs = C["lg"], C["kk"]["personnel"]["coefs"]
    fac = {(r["game_id"], r["team"]): r for r in C["fac"].iter_rows(named=True)}
    who = {(r["game_id"], r["team"], r["qb"]): r for r in C["pg"].iter_rows(named=True)}
    rows = []
    for g in C["games"]:
        key, w = (g["game_id"], g["team"]), who.get((g["game_id"], g["team"], g["qb"]))
        if g["season"] in FIT and w is not None and key in fac and key in C["comp"]:
            rows.append((g, key, w, fac[key], fac[(g["game_id"], g["opp"])]))
    out = {"team_games": len(rows), "low_history_rate": C["ps"].low, "league": {f: lg[f] for f in Q.QB_RATES}, "rates": {}}
    for f, (_, b) in Q.QB_RATES.items():
        tries = sum(w[b] for _, _, w, _, _ in rows)
        coef = coefs.get(f, {}).get("qb_delta", 0.0)

        def error(add, drop):
            tot = 0.0
            for g, key, w, o, d in rows:
                shift = C["base"].get(key, {}).get(f, 0.0) - (coef * C["qbd"][key] if drop else 0.0)
                eta = Q.link(f, lg[f]) + o["o" + f] + d["d" + f] + shift + add(g, key)
                tot += Q.play_loss(f, eta, w)
            return tot / tries

        tried = []
        for c in Q.choices(f):
            add = lambda g, key, c=c: Q.delta(c, f, C["ps"], g["season"] * 100 + g["week"], g["qb"], C["comp"][key][f])  # noqa: E731
            tried.append({**c, "error": error(add, c["form"] != "leave")})
        pulled = [{"m": m, "error": error(lambda g, key, m=m: Q.pulled_delta(m, f, lg, C["comp"][key][f]), False)} for m in (0,) + Q.GRID]
        best = min(tried, key=lambda x: x["error"])            # min keeps the first of equals: leave, then the stronger pull
        out["rates"][f] = {"tries": tries, "choice": {k: v for k, v in best.items() if k != "error"}, "error": best["error"],
                           "leave_error": tried[0]["error"], "pulled_m": min(pulled, key=lambda x: x["error"])["m"],
                           "pulled": pulled, "tried": tried}
        print(f, "tries", int(tries), "choice", out["rates"][f]["choice"], "error", round(best["error"], 6), "leave", round(tried[0]["error"], 6),
              "pulled m", out["rates"][f]["pulled_m"], flush=True)
    text = json.dumps(out, indent=1).replace("Infinity", '"inf"')
    CHOICE.write_text(text + "\n")
    print("team-games", len(rows), "low-history", {k: round(v, 4) for k, v in C["ps"].low.items()})


def frozen() -> dict:
    d = json.loads(CHOICE.read_text())["rates"]
    num = lambda m: math.inf if m == "inf" else m  # noqa: E731
    return {f: {"choice": {k: num(v) for k, v in x["choice"].items()}, "pulled_m": num(x["pulled_m"])} for f, x in d.items()}


def versions(C: dict) -> dict:
    """{version: offense shift} for every team-game from 2024 on."""
    lg, coefs, pick = C["lg"], C["kk"]["personnel"]["coefs"], frozen()
    changed = {f for f, x in pick.items() if x["choice"]["form"] != "leave"}
    adds = {"fixed": {}, "pulled": {}, "league": {}}
    for g in C["games"]:
        key = (g["game_id"], g["team"])
        if g["season"] < min(SCORED) or key not in C["comp"] or not g["qb"] or g["week"] > SCORED[g["season"]]:
            continue
        sw, cell = g["season"] * 100 + g["week"], C["comp"][key]
        adds["fixed"][key] = {f: Q.delta(pick[f]["choice"], f, C["ps"], sw, g["qb"], cell[f]) for f in changed}
        adds["pulled"][key] = {f: Q.pulled_delta(pick[f]["pulled_m"], f, lg, cell[f]) for f in Q.QB_RATES}
        adds["league"][key] = {f: Q.pulled_delta(math.inf, f, lg, cell[f]) for f in Q.QB_RATES}
    base = {key: C["base"].get(key, {}) for key in adds["fixed"]}
    return {"today": base,
            "fixed": Q.shift_for(base, C["qbd"], coefs, adds["fixed"], changed),
            "pulled": Q.shift_for(base, C["qbd"], coefs, adds["pulled"], set()),
            "league": Q.shift_for(base, C["qbd"], coefs, adds["league"], set(Q.QB_RATES))}
