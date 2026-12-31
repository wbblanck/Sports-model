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
    ftn = pl.concat([pl.read_parquet(f"{ftn_dir}/ftn_charting_{s}.parquet").drop("date_pulled", strict=False) for s in range(2022, last + 1)],
                    how="diagonal_relaxed")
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
    for row in fac.iter_rows(named=True):                     # U must be the simulator's own team number, every team-game
        cell = comp[(row["game_id"], row["team"])]
        assert all(abs(Q.link(f, cell[f][0]) - Q.link(f, lg[f]) - row["o" + f]) < 1e-9 for f in Q.QB_RATES), row["game_id"]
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


# ------------------------------------------------------------------------------------------- simulator runs

QB_STATS = ("pass_att", "pass_cmp", "pass_yds", "pass_td", "pass_int", "rush_yds", "pass_rush_yds")
ACTUAL = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "passing_yards", "pass_td": "passing_tds",
          "pass_int": "passing_interceptions", "rush_yds": "rushing_yards", "rec": "receptions", "rec_yds": "receiving_yards"}


def prepare(cache: str, ftn_dir: str, csv: str, work: Path) -> None:
    """Everything the runs need, in one file. Reads box scores only to store them for `score`."""
    import nflreadpy as nfl
    import sim_hit_rate as H
    from nflbet.gamesim import next_version as NV, package as PK, players as PL, run as R, wintotal as WT
    from nflbet.props.sim import inputs

    work.mkdir(parents=True, exist_ok=True)
    C = context(cache, ftn_dir, max(SCORED))
    pbp, sched, ftn, kk = C["pbp"], C["sched"], C["ftn"], C["kk"]
    shifts = versions(C)
    theirs = NV.qb_injury_shift(pbp, sched, C["inj"], C["snaps"], C["players"])   # the simulators' own shift is "today"
    for key, v in shifts["today"].items():
        assert all(abs(v[f] - theirs[key][f]) < 1e-9 for f in v), key

    f_scr = PL.scramble_share(pbp.filter(pl.col("season").is_between(2016, 2020)))
    starter = {(g["season"], g["week"], g["team"]): g["qb"] for g in C["games"]}
    ros, lines = {}, {}
    for season, last in SCORED.items():
        lines[season] = H.graded_lines(season, sched, work)
        sim = H.build_sim(season, lines[season], sched)
        rows = list(inputs(sim.pg, sim.sched, season, sim.pos_mean, sim.dfac).iter_rows(named=True))
        for r in rows:
            if starter.get((season, r["week"], FRAN.get(r["team"], r["team"]))) == r["player_id"]:
                r["att_share"] = 10.0                      # he is the passer
        ros.update(PL.rosters(pl.DataFrame([r for r in rows if r["week"] <= last], infer_schema_length=None), f_scr))
    stats = nfl.load_player_stats(seasons=list(SCORED)).filter(pl.col("season_type") == "REG")
    stats = stats.filter((pl.col("season") < 2026) | (pl.col("week") <= SCORED[2026]))
    actual = {(r["player_id"], r["season"], r["week"]): {k: (r[c] or 0) for k, c in ACTUAL.items()} for r in stats.iter_rows(named=True)}

    games = sched.filter(pl.col("game_type") == "REG", pl.col("season").is_in(list(SCORED))).select(
        "season", "week", "game_id", "home_team", "away_team", "result", "total", (pl.col("location") == "Neutral").alias("neutral"))
    games = games.filter(pl.col("week") <= pl.col("season").replace_strict(SCORED)).sort("season", "week", "game_id")
    kicks, xps = R.kick_pools(pbp)
    zv = WT.z_values(WT.load_win_totals(csv), "zp")
    nv = {s: PK.build(pbp.filter(pl.col("season") <= s), s - 1, zv) for s in SCORED}
    pa = NV.play_action_shift(pbp.filter(pl.col("season") >= 2022), ftn)
    with open(work / "prep.pkl", "wb") as fh:
        pickle.dump({"games": games, "ros": ros, "starter": starter, "actual": actual, "shifts": shifts, "fac": C["fac"],
                     "kicks": kicks, "xps": xps, "hfa": kk["hfa"], "nv": nv, "pa": pa,
                     "lines": pl.concat(list(lines.values())),
                     "c": float(json.loads((BT / "gamesim_players_c.json").read_text())["chosen"])}, fh)
    print("prepared", games.height, "games", len(ros), "rosters", flush=True)


def units() -> list:
    return [(sim, v, s, w) for sim in ("old", "next") for v in VERSIONS for s, last in SCORED.items() for w in range(1, last + 1)]


def out_file(work: Path, u: tuple) -> Path:
    return work / "runs" / f"{u[0]}_{u[1]}_{u[2]}_w{u[3]:02d}.pkl"


def hist(x: np.ndarray) -> tuple:
    v, n = np.unique(x.astype(np.int16), return_counts=True)
    return v, n.astype(np.int32)


def collect(D: dict, season: int, week: int, team: str, res: dict, pair: tuple, side: int, gid: str, out: dict) -> None:
    """One team-game's forecasts: the listed starter's joint samples, and each receiver's two distributions."""
    import sim_events as SE
    from nflbet.gamesim import players as PL

    r, qb = pair[side], D["starter"][(season, week, team)]
    if r["qb"] == qb:
        s = PL.player_samples(res, pair, side, qb)
        s.update(SE.play_events(res, pair, side, qb))
        s["pass_rush_yds"] = s["pass_yds"] + s["rush_yds"]
        out["qb"][(season, week, team)] = {"game_id": gid, "player_id": qb,
                                            "samples": np.stack([s[k] for k in QB_STATS]).astype(np.int16)}
    for pid in r["rec_ids"]:
        s = PL.player_samples(res, pair, side, pid)
        out["rec"][(season, week, pid)] = {"rec": hist(s["rec"]), "rec_yds": hist(s["rec_yds"])}


def run_unit(D: dict, u: tuple) -> dict:
    from nflbet.gamesim import engine as E, next_version as NV, players as PL

    sim, version, season, week = u
    shift = D["shifts"][version]
    year = D["games"].filter(pl.col("season") == season).with_row_index("place")
    games = year.filter(pl.col("week") == week)
    out = {"qb": {}, "rec": {}, "games": {}}
    if sim == "old":
        tb = E.Tables(json.loads((BT / "gamesim_league.json").read_text()))
        g, res, pairs, hp, ap = PL.simulate(games.drop("place", "result", "total"), D["fac"], tb, D["kicks"], D["xps"], D["hfa"], D["ros"],
                                            SIMS, D["c"], seed=505 + week, shift=shift)
        for i, row in enumerate(g.iter_rows(named=True)):
            out["games"][row["game_id"]] = (float((hp[i] - ap[i]).mean()), float((hp[i] + ap[i]).mean()))
            for side, t in ((0, row["home_team"]), (1, row["away_team"])):
                collect(D, season, week, FRAN.get(t, t), res[i], pairs[i], side, row["game_id"], out)
        return out
    for j in range(games.height):
        one = games[j]
        r0 = one.row(0, named=True)
        keys = [(season, week, FRAN.get(r0[k], r0[k])) for k in ("home_team", "away_team")]
        if any(k not in D["ros"] for k in keys):
            continue
        pair = tuple(D["ros"][k] for k in keys)
        roster = PL.draw([pair], SIMS, D["c"], np.random.default_rng(303 + r0["place"]))
        frame, _ = NV.simulate(one.drop("place", "result", "total"), D["nv"][season], D["pa"], shift, sims=SIMS, seed=303 + r0["place"], roster=roster)
        out["games"][r0["game_id"]] = (float(frame["fair"][0]), float(frame["sim_total"][0]))
        for side in (0, 1):
            collect(D, season, week, keys[side][2], roster["out"], pair, side, r0["game_id"], out)
    return out


def run(work: Path, shard: int, of: int, budget: float) -> None:
    start = time.time()
    (work / "runs").mkdir(parents=True, exist_ok=True)
    todo = [u for i, u in enumerate(units()) if i % of == shard and not out_file(work, u).exists()]
    if not todo:
        print("shard", shard, "nothing left", flush=True)
        return
    with open(work / "prep.pkl", "rb") as fh:
        D = pickle.load(fh)
    longest = done = 0
    for u in todo:
        if time.time() - start + longest * 1.3 > budget:
            break
        t = time.time()
        out = run_unit(D, u)
        tmp = out_file(work, u).with_suffix(".tmp")
        with open(tmp, "wb") as fh:
            pickle.dump(out, fh)
        tmp.replace(out_file(work, u))
        longest, done = max(longest, time.time() - t), done + 1
    print("shard", shard, "did", done, "left", len(todo) - done, "slowest unit", round(longest), "s", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["choose", "prepare", "run", "power", "score"])
    ap.add_argument("args", nargs="*")
    ap.add_argument("--shard", type=int, default=0)
    ap.add_argument("--of", type=int, default=1)
    ap.add_argument("--budget", type=float, default=540)
    a = ap.parse_args()
    if a.cmd == "choose":
        choose(*a.args)
    elif a.cmd == "prepare":
        prepare(a.args[0], a.args[1], a.args[2], Path(a.args[3]))
    elif a.cmd == "run":
        run(Path(a.args[0]), a.shard, a.of, a.budget)
    else:
        import qb_rates_score as S
        getattr(S, a.cmd)(Path(a.args[0]))


if __name__ == "__main__":
    main()
