"""One game as a player-level box score on the CURRENT engine (step-C configuration + the optional player layer).
Illustration, not a test (asked by Will 2026-12-09). Simulates the game 10,000 times with the player layer on (concentration c from
data/backtests/gamesim_players_c.json), prints run 1 as if it were the game, 10,000-run averages, and the real box score.
Usage: PYTHONPATH=src python scripts/gamesim_boxscore_current.py [game_id] [run_no] [cache_dir]. Writes docs/gamesim_boxscore_current_<game_id>.md."""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, fix as FX, players as PL, rules as RU, run as R, teams as TM
from nflbet.props.sim import Simulator, inputs

BT = config.ROOT / "data" / "backtests"
GID = sys.argv[1] if len(sys.argv) > 1 else "2025_01_DAL_PHI"
RUN = int(sys.argv[2]) if len(sys.argv) > 2 else 1
C = sys.argv[3] if len(sys.argv) > 3 else "/tmp/claude-0/-home-user/c497331a-1bfb-55f2-8348-ec943f86bf46/scratchpad/cache"
SIMS = 10000


def main():
    season = int(GID[:4])
    k = json.loads((BT / "gamesim_constants.json").read_text())
    c = json.loads((BT / "gamesim_players_c.json").read_text())["chosen"]
    pbp = pl.concat([pl.read_parquet(f"{C}/pbp_{s}.parquet") for s in range(2016, season + 1)], how="diagonal_relaxed")
    reg = pbp.filter(pl.col("season_type") == "REG")
    T = json.loads((BT / "gamesim_league_2025_26_full.json").read_text())
    tb = E.Tables(T)
    gs = TM.game_stats(pbp.filter(pl.col("season") >= season - 1), T)
    lg = TM.league_rates(gs.filter(pl.col("season") == season))
    fac = TM.factors(gs, lg, k["h"], k["k"], k["r"])
    fcols = [x for x in fac.columns if x[0] in "od" and x not in ("opp",) and x != "dproe"]
    m25 = fac.filter(pl.col("season") == season)
    fac = fac.with_columns([(pl.col(x) - float(m25[x].mean())).alias(x) for x in fcols])
    kicks, xps = R.kick_pools(pbp.filter(pl.col("season") >= season - 1))
    F = json.loads((BT / "gamesim_fix_2025_26.json").read_text())
    ext = RU.Ext(json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text()), fix=FX.Fix(F, far=True, pshift=False, fumble=False))
    gm = reg.filter(pl.col("game_id") == GID).sort("play_id")
    h_t, a_t = gm["home_team"][0], gm["away_team"][0]
    week = int(gm["week"][0])
    real = (int(gm["total_away_score"][-1]), int(gm["total_home_score"][-1]))
    games = pl.DataFrame({"season": [season], "week": [week], "game_id": [GID], "home_team": [h_t], "away_team": [a_t],
                          "neutral": [gm["location"][0] == "Neutral"]})
    g, pools, pidx, xp = R.prep(games, fac, kicks, xps)
    f_scr = PL.scramble_share(pbp.filter(pl.col("season").is_between(2016, 2020)))
    sim = Simulator(fit_season=2024, seasons=[season - 2, season - 1, season])
    rows = inputs(sim.pg, sim.sched, season, sim.pos_mean, sim.dfac).with_columns(pl.lit(season).alias("season"))
    ros = PL.rosters(rows, f_scr)
    hk, ak = TM.FRANCHISE.get(h_t, h_t), TM.FRANCHISE.get(a_t, a_t)
    pair = (ros[(season, week, hk)], ros[(season, week, ak)])
    roster = PL.draw([pair], SIMS, c, np.random.default_rng(5))
    off, dfn = R.chunk_inputs(g, SIMS, None)
    hfa = 0.0 if games["neutral"][0] else k["hfa"]
    cnt = {}
    hh, aa = E.simulate(tb, off, dfn, (pools, np.repeat(pidx, SIMS)), np.repeat(xp, SIMS), np.full(SIMS, season), hfa, seed=2025,
                        roster=roster, counts=cnt, ext=ext)
    rg = roster["out"]
    import nflreadpy as nfl
    names = dict(nfl.load_players().select("gsis_id", "display_name").iter_rows())
    j = RUN - 1
    q = cnt["qscore"][j].astype(int)
    qs = [q[0], q[1] - q[0], q[2] - q[1], q[3] - q[2]]
    ot = (int(hh[j]), int(aa[j])) != (int(q[3][0]), int(q[3][1]))
    L = [f"# Player-level box score, current engine: {a_t} at {h_t}, {season} week {week} (simulated run {RUN} of {SIMS:,})", "",
         "**Setup, not the same as the ten-game table:** current engine (refit tables, rules, far pools) with the optional player layer ON "
         f"(concentration c = {c}, chosen earlier on 2024 data). Every throw goes to one receiver and every designed run to one rusher, so the QB line is the sum of his "
         "receivers' lines. Roster and shares come from each player's earlier games (3+ games); it does not know who was inactive. "
         "One run is one random draw, not a prediction. Descriptive, 2025 is in the engine's fit sample.", "",
         "| Team | Q1 | Q2 | Q3 | Q4 |" + (" OT |" if ot else "") + " Final |", "|---|---|---|---|---|" + ("---|" if ot else "") + "---|"]
    for side, t in ((1, a_t), (0, h_t)):
        fin = int(aa[j] if side == 1 else hh[j])
        L.append(f"| {t} | " + " | ".join(str(x[side]) for x in qs) + (f" | {fin - int(q[3][side])}" if ot else "") + f" | **{fin}** |")
    L.append("")
    for side, t in ((1, a_t), (0, h_t)):
        r = pair[side]
        tg, rc, ry, ca, uy = rg["tgt"][:, side], rg["rec"][:, side], rg["ryd"][:, side], rg["car"][:, side], rg["uyd"][:, side]
        L += [f"## {t}", "", "| Passing | Comp/Att | Yards | 10k-run avg yards |", "|---|---|---|---|",
              f"| {names.get(r['qb'], r['qb'])} | {rg['cmp'][j, side]}/{tg[j].sum()} | {rg['pyd'][j, side]} | {rg['pyd'][:, side].mean():.1f} |", "",
              "| Rushing | Carries | Yards | 10k-run avg carries | 10k-run avg yards |", "|---|---|---|---|---|"]
        for kk in sorted(range(len(r["rus_ids"])), key=lambda i: -ca[j, i]):
            if ca[j, kk] > 0 or ca[:, kk].mean() >= 1:
                L.append(f"| {names.get(r['rus_ids'][kk], r['rus_ids'][kk])} | {ca[j, kk]} | {uy[j, kk]} | {ca[:, kk].mean():.1f} | {uy[:, kk].mean():.1f} |")
        L += ["", "| Receiving | Targets | Catches | Yards | 10k-run avg targets | 10k-run avg yards |", "|---|---|---|---|---|---|"]
        for kk in sorted(range(len(r["rec_ids"])), key=lambda i: -ry[j, i]):
            if tg[j, kk] > 0 or tg[:, kk].mean() >= 1:
                L.append(f"| {names.get(r['rec_ids'][kk], r['rec_ids'][kk])} | {tg[j, kk]} | {rc[j, kk]} | {ry[j, kk]} | {tg[:, kk].mean():.1f} | {ry[:, kk].mean():.1f} |")
        L += ["", f"Check: receivers' yards {ry[j].sum()} = passing yards {rg['pyd'][j, side]}; catches {rc[j].sum()} = completions {rg['cmp'][j, side]}.", ""]
    m = hh - aa
    L += ["## All 10,000 runs", "", f"- Average score {a_t} {aa.mean():.1f}, {h_t} {hh.mean():.1f}; {h_t} won {np.mean(m > 0):.1%} of runs; average total {(hh + aa).mean():.1f}.",
          f"- **Real result:** {a_t} {real[0]}, {h_t} {real[1]}.", "", "## The real box score (from play-by-play; pass attempts here exclude sacks)", ""]
    pl_ = gm.filter(pl.col("play_type").is_in(["pass", "run"]), pl.col("two_point_attempt").fill_null(0) == 0)
    for t in (a_t, h_t):
        x = pl_.filter(pl.col("posteam") == t)
        ps = x.filter(pl.col("pass_attempt") == 1, pl.col("sack").fill_null(0) == 0).group_by("passer_player_name").agg(
            pl.len().alias("att"), pl.col("complete_pass").sum().alias("cmp"), pl.col("passing_yards").sum().alias("yds")).sort("att", descending=True)
        ru = x.filter(pl.col("rush_attempt") == 1).group_by("rusher_player_name").agg(pl.len().alias("car"), pl.col("rushing_yards").sum().alias("yds")).sort("car", descending=True).head(4)
        rcv = x.filter(pl.col("pass_attempt") == 1, pl.col("sack").fill_null(0) == 0, pl.col("receiver_player_name").is_not_null()).group_by("receiver_player_name").agg(
            pl.len().alias("tgt"), pl.col("complete_pass").sum().alias("rec"), pl.col("receiving_yards").sum().alias("yds")).sort("yds", descending=True).head(6)
        L += [f"**{t}** passing: " + "; ".join(f"{a} {int(b)}/{n} {int(y)} yds" for a, n, b, y in ps.iter_rows()),
              f"rushing: " + "; ".join(f"{a} {n} car {int(y)} yds" for a, n, y in ru.iter_rows()),
              f"receiving: " + "; ".join(f"{a} {n} tgt {int(b)} rec {int(y)} yds" for a, n, b, y in rcv.iter_rows()), ""]
    txt = "\n".join(L) + "\n"
    open(config.ROOT / "docs" / f"gamesim_boxscore_current_{GID}.md", "w").write(txt)
    print(txt)


main()
