"""Seven coverage types in the game simulator (docs/gamesim_shells_preregistration.md).

Usage: PYTHONPATH=src:scripts python scripts/gamesim_shells.py <cache dir> <ftn dir> <step> [args]
  explore                  choose k and k_rec on 2022-2023 only -> data/backtests/gamesim_shells_k.json
  games <season> <seed> <sims>    game scores of one season with and without the layer -> <cache>/shells_games_<season>_<seed>.parquet
  props <season> <seed> <sims>    DraftKings props (2024, 2025) with and without -> <cache>/shells_props_<season>_<seed>.parquet
  table <seed> <sims>             2026 weeks 9-13 with Will's weeks 1-8 table (described only). <cache dir> needs pbp_2026.parquet
                                  cut at week 13
<cache dir>: the nflverse snapshot plus participation_2022_2025.parquet and win_totals.csv; <ftn dir>: ftn_charting_<season>."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import polars as pl

_argv, sys.argv = sys.argv, sys.argv[:1]      # gamesim_confirm reads a run count from argv at import
import gamesim_close_compare as C  # noqa: E402
import gamesim_players as GPL  # noqa: E402
from gamesim_package_run import z  # noqa: E402
sys.argv = _argv

from nflbet import config  # noqa: E402
from nflbet.gamesim import next_version as NV, package as PK, players as PL, shells as SH  # noqa: E402

BT = config.ROOT / "data" / "backtests"
K = [0.001, 5, 10, 25, 50, 100, 200, 400, 800, 1600]        # values under 100 added after a grid chose its edge (logged)
K_REC = [5, 10, 20, 40, 80, 160, 320]                    # 5, 10 added the same way
PLAYERS_C = 10.0


def pbp_of(cache, seasons):
    return pl.concat([pl.read_parquet(f"{cache}/pbp_{s}.parquet") for s in seasons], how="diagonal_relaxed")


def labels(cache, seasons):
    part = pl.read_parquet(f"{cache}/participation_2022_2025.parquet")
    return SH.labeled(pbp_of(cache, seasons).filter(pl.col("season_type") == "REG"), part)


def ll(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def pre_rates(tg: pl.DataFrame, side: str) -> dict:
    """{(game_id, offense): pre-game completion rate of the offense ('posteam') or allowed by its opponent ('defteam')},
    same weights, 8-game prior at the completion rate of earlier weeks."""
    by_week = {}
    for r in tg.to_dicts():
        by_week.setdefault((r["season"], r["week"]), []).append(r)
    hist, out, past = {}, {}, []
    for sw in sorted(by_week):
        cp = sum(r[f"cp_{i}"] for r in past for i in range(SH.T))
        n = sum(r[f"natt_{i}"] for r in past for i in range(SH.T))
        lg, mean_n = (cp / n, n / len(past)) if n else (0.65, 1.0)
        for r in by_week[sw]:
            num = den = 0.0
            h = hist.get(r[side])
            if h:
                s = SH._weighted(SH._arr(h), sw[0])
                num, den = s["cp"].sum(), s["natt"].sum()
            out[(r["game_id"], r["posteam"])] = (num + SH.KG * mean_n * lg) / (den + SH.KG * mean_n), lg
        for r in by_week[sw]:
            hist.setdefault(r[side], []).append(r)
        past += by_week[sw]
    return out


def explore(cache, ftn_dir):
    lab = labels(cache, [2022, 2023])
    pbp = pbp_of(cache, [2022, 2023]).filter(pl.col("season_type") == "REG")
    res = {"dropbacks_with_one_of_the_seven": {}}
    for s in (2022, 2023):
        db = pbp.filter(pl.col("season") == s, pl.col("qb_dropback").fill_null(0) == 1).height
        res["dropbacks_with_one_of_the_seven"][s] = [lab.filter(pl.col("season") == s).height, db]
    tg = SH.team_games(lab)
    pg = SH.pregame(tg, K)
    o, d = pre_rates(tg, "posteam"), pre_rates(tg, "defteam")
    ex = lab.filter(pl.col("natt"))
    keys = list(zip(ex["game_id"].to_list(), ex["posteam"].to_list()))
    y = ex["cp"].to_numpy().astype(float)
    lo = np.array([SH._lo(o[k][0]) + SH._lo(d[k][0]) - SH._lo(o[k][1]) for k in keys])
    res["completion"] = {"attempts": len(y), "no_layer": ll(1 / (1 + np.exp(-lo)), y)}
    for k in K:
        dv = np.array([pg["shift"][k][kk]["comp"] for kk in keys])
        res["completion"][str(k)] = ll(1 / (1 + np.exp(-(lo + dv))), y)
    res["k"] = min(K, key=lambda k: res["completion"][str(k)])
    res["shift_sd"] = {f: float(np.std([v[f] for v in pg["shift"][res["k"]].values()])) for f in SH.RATES}

    rg = SH.receiver_games(lab)
    rr = SH.receiver_ratios(rg, K_REC)
    t = lab.filter(pl.col("att"), pl.col("receiver_player_id").is_not_null()) \
        .select("season", "week", "game_id", "posteam", "receiver_player_id").to_dicts()
    pools = {k: {} for k in K_REC}
    for k in K_REC:
        for sw, cell in rr[k].items():
            for pid, v in cell.items():
                pools[k].setdefault((*sw, v[0]), {})[pid] = v
    tot, n = {k: 0.0 for k in K_REC + [0]}, 0
    cache_p = {}
    for r in t:
        key = (r["season"], r["week"], r["posteam"])
        pool = pools[K_REC[0]].get(key)
        if not pool or r["receiver_player_id"] not in pool:
            continue
        gkey = (r["game_id"], r["posteam"])
        if gkey not in cache_p:
            ids = list(pool)
            base = np.array([pool[i][1] for i in ids])
            m, league = pg["mix"][gkey]
            ps = {0: base / base.sum()}
            for k in K_REC:
                p = base * np.array([SH.multiplier(m, league, pools[k][key][i][2]) for i in ids])
                ps[k] = p / p.sum()
            cache_p[gkey] = (ids, ps)
        ids, ps = cache_p[gkey]
        j = ids.index(r["receiver_player_id"])
        for k in tot:
            tot[k] -= math.log(max(ps[k][j], 1e-6))
        n += 1
    res["receiver"] = {"targets": n, "no_layer": tot[0] / n, **{str(k): tot[k] / n for k in K_REC}}
    res["k_rec"] = min(K_REC, key=lambda k: res["receiver"][str(k)])
    (BT / "gamesim_shells_k.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))


def chosen():
    r = json.loads((BT / "gamesim_shells_k.json").read_text())
    return r["k"], r["k_rec"]


def games(cache, ftn_dir, season, seed, sims):
    k, _ = chosen()
    seasons = range(2022, max(season, 2023) + 1)
    cov = SH.pregame(SH.team_games(labels(cache, seasons)), [k])["shift"][k]
    pbp = pbp_of(cache, range(2015, season + 1))
    ftn = pl.concat([pl.read_parquet(f"{ftn_dir}/ftn_charting_{s}.parquet") for s in range(2022, season + 1)], how="diagonal_relaxed")
    zv = z(f"{cache}/win_totals.csv")
    C.SEASONS = [season]
    g = C.games_frame(cache)
    qb = NV.qb_injury_shift(pbp, *(pl.read_parquet(f"{cache}/{n}.parquet") for n in ("schedules", "injuries", "snaps", "players")))
    pa = NV.play_action_shift(pbp.filter(pl.col("season") >= 2022), ftn)
    inp = PK.build(pbp, season - 1, zv)
    keys = [(gid, t) for gid, h, a in zip(g["game_id"], g["home_team"], g["away_team"]) for t in (SH.FRANCHISE.get(h, h), SH.FRANCHISE.get(a, a))]
    missing = [x for x in keys if x not in cov]
    print(f"{season}: {g.height} games, {len(keys) - len(missing)} of {len(keys)} offenses have a shift", flush=True)
    assert not missing
    out = g.select("game_id", "season", "week", "result", "total", "spread_line", "total_line")
    for name, shift in (("off", {}), ("on", cov)):
        new, _ = NV.simulate(g, inp, NV.add(pa, shift), qb, sims=sims, seed=seed)
        old, _ = NV.older_simulate(g, pbp, NV.add(qb, shift), sims=sims, seed=seed)
        for label, frame in (("new", new), ("old", old)):
            out = out.join(frame.select("game_id", pl.col("fair").alias(f"{label}_fair_{name}"),
                                        pl.col("sim_total").alias(f"{label}_total_{name}")), on="game_id")
        print(name, "done", flush=True)
    out.write_parquet(f"{cache}/shells_games_{season}_{seed}.parquet")


def props(cache, ftn_dir, season, seed, sims):
    k, k_rec = chosen()
    lab = labels(cache, range(2022, season + 1))
    pg = SH.pregame(SH.team_games(lab), [k])
    S = GPL.setup(cache, [season])
    g = S["games"].with_columns(pl.col("home_team").replace(SH.FRANCHISE), pl.col("away_team").replace(SH.FRANCHISE))
    opp_game = {}
    for s, w, gid, h, a in g.select("season", "week", "game_id", "home_team", "away_team").iter_rows():
        opp_game[(s, w, h)] = opp_game[(s, w, a)] = gid
    weeks = sorted({(s, w) for s, w, _ in S["ros"]})
    rr = SH.receiver_ratios(SH.receiver_games(lab), [k_rec], weeks=weeks)[k_rec]
    ros = SH.rosters(S["ros"], rr, pg["mix"], opp_game)
    moved = sum(ros[x] is not S["ros"][x] for x in ros)
    print(f"{season}: {moved} of {len(ros)} team rosters have a mix for their game", flush=True)
    dk, team = GPL.dk_props(S, season)
    y = (dk["result"] == "over").cast(pl.Int8)
    out = dk.select("player_id", "week", "market", "line").with_columns(pl.lit(season).alias("season"), y.alias("over"))
    on = dict(S, ros=ros, shift=NV.add(S["shift"], pg["shift"][k]))
    for name, st in (("off", S), ("on", on)):
        gg, res, pairs, _, _ = PL.simulate(st["games"].filter(pl.col("season") == season), st["fac"], st["tb"], st["kicks"], st["xps"],
                                           st["k"]["hfa"], st["ros"], sims, PLAYERS_C, seed=seed, shift=st["shift"])
        out = out.with_columns(pl.Series(f"p_{name}", GPL.player_probs(st, season, dk, team, gg, res, pairs)))
        print(name, "done", flush=True)
    out.write_parquet(f"{cache}/shells_props_{season}_{seed}.parquet")


LAST_2026 = 13                 # weeks 14-18 belong to the January simulator check and are never loaded here


def table(cache, ftn_dir, seed, sims):
    from nflbet.gamesim import engine as E, mix_live as ML, personnel as P, run as R, teams as TM
    from nflbet.props import core as PC
    from nflbet.props.sim import Simulator, inputs

    k, k_rec = chosen()
    weeks = list(range(9, LAST_2026 + 1))
    lab = labels(cache, range(2022, 2026))
    tg = SH.team_games(lab)
    t = pl.read_csv(config.ROOT / "data" / "external" / "shells_fantasypoints_2026.csv").filter(pl.col("window") == "w1-8")
    pbp = pbp_of(cache, range(2015, 2027))
    assert pbp.filter(pl.col("season") == 2026)["week"].max() == LAST_2026
    sched, inj, snaps, players = (pl.read_parquet(f"{cache}/{n}.parquet") for n in ("schedules", "injuries", "snaps", "players"))
    g = sched.filter(pl.col("game_type") == "REG", pl.col("season") == 2026, pl.col("week").is_in(weeks)).select(
        "season", "week", "game_id", "home_team", "away_team", (pl.col("location") == "Neutral").alias("neutral"), "result", "total",
        "spread_line", "total_line").with_columns(pl.col("home_team").replace(SH.FRANCHISE), pl.col("away_team").replace(SH.FRANCHISE)) \
        .sort("week", "game_id")
    trip = [x for gid, h, a in g.select("game_id", "home_team", "away_team").iter_rows() for x in ((gid, h, a), (gid, a, h))]
    pg = SH.from_table(tg, 2026, k, t, trip)
    cov = pg["shift"][k]

    # game scores: current simulator and the older one with its quarterback and injury layer
    qb = NV.qb_injury_shift(pbp, sched, inj, snaps, players)
    ftn = pl.concat([pl.read_parquet(f"{ftn_dir}/ftn_charting_{s}.parquet") for s in range(2022, 2027)], how="diagonal_relaxed") \
        .filter((pl.col("season") < 2026) | (pl.col("week") <= LAST_2026))
    pa = NV.play_action_shift(pbp.filter(pl.col("season") >= 2022), ftn)
    zv = z(f"{cache}/win_totals.csv")
    inp = PK.build(pbp, 2025, zv)
    out = g.select("game_id", "season", "week", "result", "total", "spread_line", "total_line")
    for name, shift in (("off", {}), ("on", cov)):
        new, _ = NV.simulate(g, inp, NV.add(pa, shift), qb, sims=sims, seed=seed)
        old, _ = NV.older_simulate(g, pbp, NV.add(qb, shift), sims=sims, seed=seed)
        for label, frame in (("new", new), ("old", old)):
            out = out.join(frame.select("game_id", pl.col("fair").alias(f"{label}_fair_{name}"),
                                        pl.col("sim_total").alias(f"{label}_total_{name}")), on="game_id")
    out.write_parquet(f"{cache}/shells_table_games_{seed}.parquet")
    print("games done", flush=True)

    # player numbers: the lines the Props mix tracker saved, player engine with and without
    live = config.ROOT / "data" / "live"
    props = pl.read_csv(live / "mix_props_2026.csv", infer_schema_length=0)
    runs = pl.read_csv(live / "mix_runs_2026.csv", infer_schema_length=0)
    off = ML.official_props(props, runs).with_columns(pl.col("week").cast(pl.Int64), pl.col("line").cast(pl.Float64),
                                                       pl.col("p_over_dk").cast(pl.Float64)).filter(pl.col("week").is_in(weeks))
    st = PC.load_stats(2026).filter(pl.col("week") <= LAST_2026).unpivot(index=["player_id", "week"], on=list(PC.STAT), variable_name="market",
                                                                      value_name="actual").with_columns(pl.col("week").cast(pl.Int64))
    d = off.join(st, on=["player_id", "week", "market"], how="inner").filter(pl.col("actual") != pl.col("line")) \
        .with_columns((pl.col("actual") > pl.col("line")).cast(pl.Int8).alias("over"))
    kk = json.loads((BT / "gamesim_constants.json").read_text())
    tb = E.Tables(json.loads((BT / "gamesim_league.json").read_text()))
    T = json.loads((BT / "gamesim_league.json").read_text())
    fac = TM.factors(TM.game_stats(pbp, T), kk["league"], kk["h"], kk["k"], kk["r"])
    kicks, xps = R.kick_pools(pbp)
    sim = Simulator(fit_season=2024, seasons=[2023, 2024, 2025, 2026])
    sim.pg = sim.pg.filter(pl.col("t") <= 202600 + LAST_2026)
    rows = inputs(sim.pg, sim.sched, 2026, sim.pos_mean, sim.dfac).filter(pl.col("week").is_in(weeks))
    f_scr = PL.scramble_share(pbp.filter(pl.col("season").is_between(2016, 2020)))
    ros = PL.rosters(rows, f_scr)
    opp_game = {}
    for s, w, gid, h, a in g.select("season", "week", "game_id", "home_team", "away_team").iter_rows():
        opp_game[(s, w, h)] = opp_game[(s, w, a)] = gid
    rr = SH.receiver_ratios(SH.receiver_games(lab), [k_rec], weeks=[(2026, w) for w in weeks])[k_rec]
    ros_on = SH.rosters(ros, rr, pg["mix"], opp_game)
    team = {(r["player_id"], r["week"]): SH.FRANCHISE.get(r["team"], r["team"]) for r in rows.select("player_id", "week", "team").to_dicts()}
    base = P.shifts(P.inputs(P.qb_delta(sched, P.qb_games(pbp), P.QBRater(P.qb_games(pbp), kk["personnel"]["replacement"])),
                             P.injury_loss(inj, snaps, players, sched), sched)
                    .filter(pl.col("game_id").is_in(g["game_id"].implode())), kk["personnel"]["coefs"])
    res_p = d.select("player_id", "week", "market", "line", "over", "p_over_dk")
    for name, r_, shift in (("off", ros, base), ("on", ros_on, NV.add(base, cov))):
        S = dict(rows=rows, ros=r_)
        gg, res, pairs, _, _ = PL.simulate(g, fac, tb, kicks, xps, kk["hfa"], r_, sims, PLAYERS_C, seed=seed, shift=shift)
        res_p = res_p.with_columns(pl.Series(f"p_{name}", GPL.player_probs(S, 2026, d, team, gg, res, pairs)))
    res_p.write_parquet(f"{cache}/shells_table_props_{seed}.parquet")
    print("props done", flush=True)


if __name__ == "__main__":
    cache, ftn_dir, step, *rest = sys.argv[1:]
    {"explore": explore, "games": games, "props": props, "table": table}[step](cache, ftn_dir, *map(int, rest))
