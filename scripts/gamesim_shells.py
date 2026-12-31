"""Coverage groups in the game simulator (docs/gamesim_shells_preregistration.md, Amendment 1).

Usage: PYTHONPATH=src:scripts python scripts/gamesim_shells.py <cache dir> <ftn dir> <step> [args]
  explore                       settings, on 2022-2023 only -> data/backtests/gamesim_shells_k.json
  plays                         step 1 on 2024-2025 -> <cache>/shells_plays_receivers.parquet, shells_plays_team.parquet
  games <season> <seed> <sims>  piece T, game scores with and without -> <cache>/shells_games_<season>_<seed>.parquet
  props <season> <seed> <sims>  DraftKings props (2024, 2025): none, piece P, both -> <cache>/shells_props_<season>_<seed>.parquet
  table <seed> <sims>           2026 weeks 9-13 with Will's weeks 1-8 table; <cache dir> needs pbp_2026.parquet cut at week 13
<cache dir>: the nflverse snapshot plus participation_2022_2025.parquet and win_totals.csv; <ftn dir>: ftn_charting_<season>."""
from __future__ import annotations

import json
import math
import sys

import numpy as np
import polars as pl

_argv, sys.argv = sys.argv, sys.argv[:1]      # gamesim_confirm reads a run count from argv at import
import gamesim_close_compare as C  # noqa: E402
import gamesim_players as GPL  # noqa: E402
from gamesim_package_run import z  # noqa: E402
sys.argv = _argv

from nflbet import config  # noqa: E402
from nflbet.gamesim import league as L, next_version as NV, package as PK, players as PL, props as GP, shells as SH, teams as TM  # noqa: E402
from nflbet.props.sim import Simulator, inputs  # noqa: E402

BT = config.ROOT / "data" / "backtests"
INF = math.inf
K_T = [10, 25, 50, 100, 200, 400, INF]           # receivers' targets; INF = position only
K_CY = ["off", 25, 50, 100, 200, 400, INF]       # catches and yards parts; "off" = the part is left out
K_TEAM = [10, 25, 50, 100, 200, 400, 800, 1600, 3200]
PLAYERS_C = 10.0
LAST_2026 = 13                                    # weeks 14-18 belong to the January simulator check and are never used here
LO = SH.math.log(SH.P0["comp"] / (1 - SH.P0["comp"]))


def pbp_of(cache, seasons):
    return pl.concat([pl.read_parquet(f"{cache}/pbp_{s}.parquet") for s in seasons], how="diagonal_relaxed")


def ftn_of(ftn_dir, seasons):
    """FTN charting; the pull time is dropped because its type differs between seasons."""
    return pl.concat([pl.read_parquet(f"{ftn_dir}/ftn_charting_{s}.parquet").drop("date_pulled", strict=False) for s in seasons],
                     how="diagonal_relaxed")


def positions(cache) -> dict:
    p = pl.read_parquet(f"{cache}/players.parquet").select("gsis_id", "position").drop_nulls()
    return {a: ("RB" if b in ("RB", "FB", "HB") else "TE" if b == "TE" else "WR") for a, b in p.iter_rows()}


def ledger(cache, seasons):
    part = pl.read_parquet(f"{cache}/participation_2022_2025.parquet")
    return SH.ledger(SH.labeled(pbp_of(cache, seasons), part), positions(cache))


def weeks_of(seasons):
    return [(s, w) for s in seasons for w in range(1, 19)]


def actual_plays(cache, seasons) -> pl.DataFrame:
    """Every dropback the simulator would play, labeled or not."""
    s = L.scrimmage(pbp_of(cache, seasons)).filter(~pl.col("is_pen"), pl.col("is_db")).with_columns(
        pl.col("posteam").replace(SH.FRANCHISE), pl.col("defteam").replace(SH.FRANCHISE))
    return SH.outcomes(s).select("season", "week", "game_id", "posteam", "defteam", "receiver_player_id", "sk", "it", "cp", "att", "natt", "cy")


def sig(x):
    return 1 / (1 + np.exp(-x))


def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


class Setting:
    """A chosen setting, kept in gamesim_shells_k.json."""

    def __init__(self, d: dict):
        self.d = d
        p, t = d["P"], d["T"]
        un = lambda v: INF if v == "inf" else v  # noqa: E731
        self.G, self.use_pos = SH.grouping(p["grouping"]), p["use_pos"]
        self.k = {"t": un(p["k_t"]), "c": INF if p["k_c"] == "off" else un(p["k_c"]), "y": INF if p["k_y"] == "off" else un(p["k_y"])}
        self.catches, self.yards = p["k_c"] != "off", p["k_y"] != "off"
        self.GT, self.kT = SH.grouping(t["grouping"]), t["k"]


def setting():
    return Setting(json.loads((BT / "gamesim_shells_k.json").read_text())["chosen"])


def move_all(ros: dict, st: dict, opp: dict, s: Setting, pos: dict, mix=None) -> tuple[dict, dict]:
    """(rosters with piece P, {(season, week, player): multipliers}). opp = {(season, week, team): defense}; mix = (mixes, league) by
    week, else from the labels."""
    out, mult = {}, {}
    for (y, w, t), r in ros.items():
        x = st[(y, w)]
        m, lg = mix if mix else SH.mixes(x, s.G)
        d = opp.get((y, w, t))
        mm = {p: SH.multipliers(m[d], lg, SH.receiver_ratios(x, p, s.G, s.k, s.use_pos, pos.get(p, "WR"))) for p in r["rec_ids"]} if d in m else {}
        out[(y, w, t)] = SH.move_roster(r, mm, s.catches, s.yards)
        mult.update({(y, w, p): v for p, v in mm.items()})
    return out, mult


def team_shifts(games: list[tuple], st: dict, s: Setting, mix=None) -> dict:
    """Piece T: {(game_id, offense): shifts}. games = (season, week, game_id, offense, defense)."""
    out = {}
    for y, w, gid, off, dfn in games:
        m, lg = mix if mix else SH.mixes(st[(y, w)], s.GT)
        out[(gid, off)] = SH.team_shift(st[(y, w)], off, m[dfn], lg, s.GT, s.kT) if dfn in m else {}
    return out


def pairs(g: pl.DataFrame) -> list[tuple]:
    f = lambda t: SH.FRANCHISE.get(t, t)  # noqa: E731
    return [x for y, w, gid, h, a in g.select("season", "week", "game_id", "home_team", "away_team").iter_rows()
            for x in ((y, w, gid, f(h), f(a)), (y, w, gid, f(a), f(h)))]


# ------------------------------------------------------------------------------------------- step 1: the plays

def receiver_rows(ros, plays) -> list:
    """Per team-game: (key, defense, roster, index of each targeted receiver, caught, yards)."""
    out = []
    t = plays.filter(pl.col("att"), pl.col("receiver_player_id").is_not_null())
    for (y, w, off, dfn), x in t.group_by(["season", "week", "posteam", "defteam"], maintain_order=True):
        r = ros.get((y, w, off))
        if r is None:
            continue
        ix = {p: i for i, p in enumerate(r["rec_ids"])}
        z_ = [(ix[p], c, v) for p, c, v in x.select("receiver_player_id", "cp", "cy").iter_rows() if p in ix]
        if z_:
            a = np.array(z_, float)
            out.append(((y, w, off), dfn, r, a[:, 0].astype(int), a[:, 1], a[:, 2]))
    return out


def receiver_score(r, j, caught, yards):
    """(who was targeted, caught or not, yards per catch squared error) summed over a team-game's targets."""
    p = sig(r["cshift"][j] + LO)
    a = -np.log(np.maximum(r["ts"][j], 1e-6)).sum()
    c = caught == 1
    return a, ll(p, caught).sum(), ((yards[c] - 11.3 * r["yscale"][j][c]) ** 2).sum()


def team_rows(cache, seasons, plays):
    """Per team-game: counts and the simulator's own log-odds for completion, sack and interception."""
    k = json.loads((BT / "gamesim_constants.json").read_text())
    tables = json.loads((BT / "gamesim_league.json").read_text())
    gs = TM.game_stats(pbp_of(cache, range(2015, max(seasons) + 1)), tables)
    fac = {(r["game_id"], r["team"]): r for r in TM.factors(gs, k["league"], k["h"], k["k"], k["r"]).to_dicts()}
    last = {y: TM.league_rates(gs.filter(pl.col("season") == y - 1)) for y in seasons}
    g = plays.group_by("season", "week", "game_id", "posteam", "defteam", maintain_order=True).agg(
        pl.len().alias("db"), *[pl.col(c).sum() for c in ("sk", "it", "cp", "att", "natt")])
    out = []
    for r in g.to_dicts():
        o, d = fac[(r["game_id"], r["posteam"])], fac[(r["game_id"], r["defteam"])]
        lo = {s: SH.math.log(last[r["season"]][s] / (1 - last[r["season"]][s])) + o["o" + s] + d["d" + s] for s in ("comp", "sack", "int")}
        out.append((r, lo))
    return out


def team_score(r, lo, sh):
    v = 0.0
    for s, a, b in (("comp", "cp", "natt"), ("sack", "sk", "db"), ("int", "it", "att")):
        p = sig(lo[s] + sh.get(s, 0.0))
        v -= r[a] * math.log(p) + (r[b] - r[a]) * math.log(1 - p)
    return v


def explore(cache, ftn_dir):
    seasons = [2022, 2023]
    pos = positions(cache)
    st = SH.states(ledger(cache, seasons), weeks_of(seasons))
    plays = actual_plays(cache, seasons)
    sim = Simulator(fit_season=2023, seasons=[2021, 2022, 2023])
    rows = pl.concat([inputs(sim.pg, sim.sched, s, sim.pos_mean, sim.dfac) for s in seasons], how="diagonal_relaxed")
    ros = PL.rosters(rows, PL.scramble_share(pbp_of(cache, range(2016, 2021))))
    rec = receiver_rows(ros, plays)
    n = sum(len(x[3]) for x in rec)
    nc = sum(x[4].sum() for x in rec)
    base = np.array([receiver_score(r, j, c, y) for _, _, r, j, c, y in rec]).sum(0)
    log = {"P": {"targets": n, "team_games": len(rec), "no_layer": {"who": base[0] / n, "caught": base[1] / n, "yards_sq": base[2] / nc}, "tried": []}}

    def score(g, kt, kc, ky, use_pos):
        G, tot = SH.grouping(g), np.zeros(3)
        ks = {"t": kt, "c": INF if kc == "off" else kc, "y": INF if ky == "off" else ky}
        cm = {sw: SH.mixes(x, G) for sw, x in st.items()}
        for (y, w, _), dfn, r, j, c, yd in rec:
            m, lg = cm[(y, w)]
            if dfn in m:
                mm = {p: SH.multipliers(m[dfn], lg, SH.receiver_ratios(st[(y, w)], p, G, ks, use_pos, pos.get(p, "WR"))) for p in r["rec_ids"]}
                r = SH.move_roster(r, mm, kc != "off", ky != "off")
            tot += receiver_score(r, j, c, yd)
        res = {"grouping": g, "use_pos": use_pos, "k_t": "inf" if kt == INF else kt, "k_c": "inf" if kc == INF else kc,
               "k_y": "inf" if ky == INF else ky, "who": tot[0] / n, "caught": tot[1] / n, "yards_sq": tot[2] / nc}
        log["P"]["tried"].append(res)
        return res

    best = min((score(g, k, "off", "off", u) for g in SH.GROUPS for u in (True, False) for k in K_T if u or k != INF), key=lambda r: r["who"])
    un = lambda v: INF if v == "inf" else v  # noqa: E731
    best = min((score(best["grouping"], un(best["k_t"]), kc, "off", best["use_pos"]) for kc in K_CY), key=lambda r: r["caught"])
    best = min((score(best["grouping"], un(best["k_t"]), un(best["k_c"]), ky, best["use_pos"]) for ky in K_CY), key=lambda r: r["yards_sq"])

    team = team_rows(cache, seasons, plays)
    ndb = sum(r["db"] for r, _ in team)
    log["T"] = {"dropbacks": ndb, "no_layer": sum(team_score(r, lo, {}) for r, lo in team) / ndb, "tried": []}
    for g in SH.GROUPS:
        G = SH.grouping(g)
        cm = {sw: SH.mixes(x, G) for sw, x in st.items()}
        for k in K_TEAM:
            v, sd = 0.0, []
            for r, lo in team:
                m, lg = cm[(r["season"], r["week"])]
                sh = SH.team_shift(st[(r["season"], r["week"])], r["posteam"], m[r["defteam"]], lg, G, k) if r["defteam"] in m else {}
                sd.append(sh.get("comp", 0.0))
                v += team_score(r, lo, sh)
            log["T"]["tried"].append({"grouping": g, "k": k, "plays": v / ndb, "comp_shift_sd": float(np.std(sd))})
    bt = min(log["T"]["tried"], key=lambda r: r["plays"])
    log["chosen"] = {"P": {k: best[k] for k in ("grouping", "use_pos", "k_t", "k_c", "k_y")}, "T": {k: bt[k] for k in ("grouping", "k")}}
    (BT / "gamesim_shells_k.json").write_text(json.dumps(log, indent=1))
    print("P no layer", log["P"]["no_layer"], "best", best)
    print("T no layer", log["T"]["no_layer"], "best", bt)


def plays(cache, ftn_dir):
    """Step 1, 2024-2025: per team-game log loss with and without each piece."""
    s, pos, seasons = setting(), positions(cache), [2024, 2025]
    st = SH.states(ledger(cache, range(2022, 2026)), weeks_of(seasons))
    act = actual_plays(cache, seasons)
    S_ = GPL.setup(cache, seasons)
    opp = {(y, w, off): d for y, w, _, off, d in pairs(S_["games"])}
    on, _ = move_all(S_["ros"], st, opp, s, pos)
    rows = []
    for key, dfn, r, j, c, yd in receiver_rows(S_["ros"], act):
        a, b = receiver_score(r, j, c, yd), receiver_score(on[key], j, c, yd)
        rows.append({"season": key[0], "week": key[1], "team": key[2], "targets": len(j), "who_off": a[0], "who_on": b[0], "caught_off": a[1],
                     "caught_on": b[1], "yards_off": a[2], "yards_on": b[2], "catches": float(c.sum())})
    pl.DataFrame(rows).write_parquet(f"{cache}/shells_plays_receivers.parquet")
    sh = team_shifts(pairs(S_["games"]), st, s)
    t = [{"season": r["season"], "week": r["week"], "team": r["posteam"], "db": r["db"], "off": team_score(r, lo, {}),
          "on": team_score(r, lo, sh[(r["game_id"], r["posteam"])])} for r, lo in team_rows(cache, seasons, act)]
    pl.DataFrame(t).write_parquet(f"{cache}/shells_plays_team.parquet")
    print(len(rows), "team-games of targets,", len(t), "team-games of dropbacks", flush=True)


# ------------------------------------------------------------------------------------------- step 2: the simulator

def run_games(cache, g, pbp, ftn, cov, league_season, seed, sims):
    """Both arms of the current simulator, and, for seed 1 only (reported, not judged), of the older one."""
    qb = NV.qb_injury_shift(pbp, *(pl.read_parquet(f"{cache}/{n}.parquet") for n in ("schedules", "injuries", "snaps", "players")))
    pa = NV.play_action_shift(pbp.filter(pl.col("season") >= 2022), ftn)
    inp = PK.build(pbp, league_season, z(f"{cache}/win_totals.csv"))
    out = g.select("game_id", "season", "week", "result", "total", "spread_line", "total_line")
    for name, shift in (("off", {}), ("on", cov)):
        new, _ = NV.simulate(g, inp, NV.add(pa, shift), qb, sims=sims, seed=seed)
        frames = {"new": new}
        if seed == 1:
            frames["old"], _ = NV.older_simulate(g, pbp, NV.add(qb, shift), sims=sims, seed=seed)
        for label, frame in frames.items():
            out = out.join(frame.select("game_id", pl.col("fair").alias(f"{label}_fair_{name}"),
                                        pl.col("sim_total").alias(f"{label}_total_{name}")), on="game_id")
        print(name, "done", flush=True)
    assert out.height == g.height
    return out


def games(cache, ftn_dir, season, seed, sims):
    C.SEASONS = [season]
    g = C.games_frame(cache)
    st = SH.states(ledger(cache, range(2022, season + 1)), weeks_of([season]))
    cov = team_shifts(pairs(g), st, setting())
    print(f"{season}: {g.height} games, {sum(any(v.values()) for v in cov.values())} of {len(cov)} offenses have a shift", flush=True)
    ftn = ftn_of(ftn_dir, range(2022, season + 1))
    run_games(cache, g, pbp_of(cache, range(2015, season + 1)), ftn, cov, season - 1, seed, sims).write_parquet(
        f"{cache}/shells_games_{season}_{seed}.parquet")


def run_props(S_, season, dk, team, ros_on, mult, cov, seed, sims):
    """p(over) for each prop: the player engine without the layer, with piece P, with both; the Props mix layer without and with P."""
    out = {}
    for name, ros, shift in (("off", S_["ros"], S_["shift"]), ("P", ros_on, S_["shift"]), ("PT", ros_on, NV.add(S_["shift"], cov))):
        gg, res, prs, _, _ = PL.simulate(S_["games"].filter(pl.col("season") == season), S_["fac"], S_["tb"], S_["kicks"], S_["xps"], S_["k"]["hfa"],
                                         ros, sims, PLAYERS_C, seed=seed, shift=shift)
        out[name] = GPL.player_probs(dict(S_, ros=ros), season, dk, team, gg, res, prs)
        if name == "off":
            att = {(w, t): res[i]["tgt"][:, side].sum(1) for i, (w, h, a) in enumerate(gg.select("week", "home_team", "away_team").iter_rows())
                   for side, t in ((0, h), (1, a))}
        print(name, "done", flush=True)
    size = json.loads((BT / "gamesim_props_dist.json").read_text())["chosen"]
    rows = {(r["player_id"], r["week"]): r for r in S_["rows"].filter(pl.col("season") == season).to_dicts()}
    for name in ("off", "P"):
        cache_, p = {}, []
        for d in dk.select("player_id", "week", "market", "line").to_dicts():
            key = (d["player_id"], d["week"])
            r, t = rows.get(key), team.get(key)
            if r is None or (d["week"], t) not in att or d["market"] not in ("rec", "rec_yds"):
                p.append(np.nan)                                       # piece P changes nothing else in this layer
                continue
            if key not in cache_:
                q, ro = dict(r), (season, d["week"], t)
                if name == "P" and key[0] in S_["ros"].get(ro, {"rec_ids": []})["rec_ids"]:
                    a, b = S_["ros"][ro], ros_on[ro]
                    i = a["rec_ids"].index(key[0])
                    q["tgt_share"] = r["tgt_share"] * b["ts"][i] / a["ts"][i]
                    c0 = min(max(r["catch"], 0.05), 0.99)
                    q["catch"] = float(sig(math.log(c0 / (1 - c0)) + b["cshift"][i] - a["cshift"][i]))
                    q["ypr"] = r["ypr"] * b["yscale"][i] / a["yscale"][i]
                rng = np.random.default_rng([seed, d["week"], int(key[0].split("-")[1])])
                cache_[key] = GP.simulate_row_vol(q, att[(d["week"], t)], np.zeros(sims), S_["sim"].pools, rng, "nb", size)
            p.append(GP.p_over(cache_[key][d["market"]], d["line"]))
        out["mix_" + name] = np.array(p, float)
    return out


def props(cache, ftn_dir, season, seed, sims):
    s, pos = setting(), positions(cache)
    S_ = GPL.setup(cache, [season])
    st = SH.states(ledger(cache, range(2022, season + 1)), weeks_of([season]))
    prs = pairs(S_["games"])
    ros_on, mult = move_all(S_["ros"], st, {(y, w, off): d for y, w, _, off, d in prs}, s, pos)
    dk, team = GPL.dk_props(S_, season)
    res = run_props(S_, season, dk, team, ros_on, mult, team_shifts(prs, st, s), seed, sims)
    dk.select("player_id", "week", "market", "line").with_columns(pl.lit(season).alias("season"), (dk["result"] == "over").cast(pl.Int8).alias("over"),
        *[pl.Series("p_" + k, v) for k, v in res.items()]).write_parquet(f"{cache}/shells_props_{season}_{seed}.parquet")


def table(cache, ftn_dir, seed, sims):
    from nflbet.gamesim import engine as E, mix_live as ML, personnel as P, run as R
    from nflbet.props import core as PC

    s, pos, weeks = setting(), positions(cache), list(range(9, LAST_2026 + 1))
    st = SH.states(ledger(cache, range(2022, 2026)), [(2026, w) for w in weeks])
    t = pl.read_csv(config.ROOT / "data" / "external" / "shells_fantasypoints_2026.csv").filter(pl.col("window") == "w1-8")
    pbp = pbp_of(cache, range(2015, 2027))
    assert pbp.filter(pl.col("season") == 2026)["week"].max() == LAST_2026
    sched, inj, snaps, players = (pl.read_parquet(f"{cache}/{n}.parquet") for n in ("schedules", "injuries", "snaps", "players"))
    g = sched.filter(pl.col("game_type") == "REG", pl.col("season") == 2026, pl.col("week").is_in(weeks)).select(
        "season", "week", "game_id", "home_team", "away_team", (pl.col("location") == "Neutral").alias("neutral"), "result", "total",
        "spread_line", "total_line").sort("week", "game_id")
    prs = pairs(g)
    cov = team_shifts(prs, st, s, SH.table_mix(t, s.GT))
    ftn = ftn_of(ftn_dir, range(2022, 2027)).filter((pl.col("season") < 2026) | (pl.col("week") <= LAST_2026))
    run_games(cache, g, pbp, ftn, cov, 2025, seed, sims).write_parquet(f"{cache}/shells_table_games_{seed}.parquet")

    live = config.ROOT / "data" / "live"
    off = ML.official_props(*(pl.read_csv(live / f"mix_{n}_2026.csv", infer_schema_length=0) for n in ("props", "runs"))).with_columns(
        pl.col("week").cast(pl.Int64), pl.col("line").cast(pl.Float64)).filter(pl.col("week").is_in(weeks))
    stats = PC.load_stats(2026).filter(pl.col("week") <= LAST_2026).with_columns([pl.col(m).cast(pl.Float64) for m in ML.MARKETS]).unpivot(
        index=["player_id", "week"], on=ML.MARKETS, variable_name="market", value_name="actual").with_columns(pl.col("week").cast(pl.Int64))
    dk = off.join(stats, on=["player_id", "week", "market"], how="inner").filter(pl.col("actual") != pl.col("line"))
    print(off.height, "saved props,", dk.height, "graded (players with a stat line, no pushes)", flush=True)
    kk = json.loads((BT / "gamesim_constants.json").read_text())
    tables = json.loads((BT / "gamesim_league.json").read_text())
    kicks, xps = R.kick_pools(pbp)
    sim = Simulator(fit_season=2024, seasons=[2023, 2024, 2025, 2026])
    sim.pg = sim.pg.filter(pl.col("t") <= 202600 + LAST_2026)
    rows = inputs(sim.pg, sim.sched, 2026, sim.pos_mean, sim.dfac).filter(pl.col("week").is_in(weeks))
    qg = P.qb_games(pbp)
    inp = P.inputs(P.qb_delta(sched, qg, P.QBRater(qg, kk["personnel"]["replacement"])), P.injury_loss(inj, snaps, players, sched), sched)
    S_ = dict(k=kk, tb=E.Tables(tables), kicks=kicks, xps=xps, fac=TM.factors(TM.game_stats(pbp, tables), kk["league"], kk["h"], kk["k"], kk["r"]),
              games=g.select("season", "week", "game_id", "home_team", "away_team", "neutral"), sim=sim, rows=rows,
              shift=P.shifts(inp.filter(pl.col("game_id").is_in(g["game_id"].implode())), kk["personnel"]["coefs"]),
              ros=PL.rosters(rows, PL.scramble_share(pbp.filter(pl.col("season").is_between(2016, 2020)))))
    team = {(r["player_id"], r["week"]): SH.FRANCHISE.get(r["team"], r["team"]) for r in rows.select("player_id", "week", "team").to_dicts()}
    ros_on, mult = move_all(S_["ros"], st, {(y, w, o): d for y, w, _, o, d in prs}, s, pos, SH.table_mix(t, s.G))
    res = run_props(S_, 2026, dk, team, ros_on, mult, cov, seed, sims)
    dk.select("player_id", "week", "market", "line").with_columns(pl.lit(2026).alias("season"), (dk["actual"] > dk["line"]).cast(pl.Int8).alias("over"),
        *[pl.Series("p_" + k, v) for k, v in res.items()]).write_parquet(f"{cache}/shells_table_props_{seed}.parquet")


if __name__ == "__main__":
    cache_dir, ftn, step, *rest = sys.argv[1:]
    {"explore": explore, "plays": plays, "games": games, "props": props, "table": table}[step](cache_dir, ftn, *map(int, rest))
