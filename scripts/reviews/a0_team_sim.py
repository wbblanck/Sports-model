"""Review check A0 (docs/reviews/2026-12-04_sim_and_column_review_plan.md): actual 2025 non-neutral games with walk-forward team
factors and home-field, full-refit tables and rules, vs the same games in real play-by-play.
Usage: PYTHONPATH=src python scripts/reviews/a0_team_sim.py <cache dir with pbp_2023/2024/2025.parquet> [sims per game]"""
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parents[1]))
import gamesim_td_diag as D  # noqa: E402

from nflbet import config  # noqa: E402
from nflbet.ats import rating as A  # noqa: E402
from nflbet.gamesim import engine as E, rules as RU, run as R, teams as TM  # noqa: E402

BT = config.ROOT / "data" / "backtests"
d = sys.argv[1]
SIMS = int(sys.argv[2]) if len(sys.argv) > 2 else 400
k = json.loads((BT / "gamesim_constants.json").read_text())
T = json.loads((BT / "gamesim_league.json").read_text())
pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in (2023, 2024, 2025)], how="diagonal_relaxed")
gs = TM.game_stats(pbp, T)
LG = sys.argv[3] if len(sys.argv) > 3 else "frozen"
lg = k["league"] if LG == "frozen" else TM.league_rates(gs.filter(pl.col("season") == 2025))
print("league rates used:", LG, {f: round(lg[f], 4) for f in ("sack", "scr", "int", "comp", "ypc", "ypr")}, "| frozen:", {f: round(k["league"][f], 4) for f in ("sack", "scr", "int", "comp", "ypc", "ypr")})
fac = TM.factors(gs, lg, k["h"], k["k"], k["r"])
games = A.games([2025]).filter(~pl.col("neutral"))
kicks, xps = R.kick_pools(pbp.filter(pl.col("season").is_in([2024, 2025])))
tb = E.Tables(json.loads((BT / "gamesim_league_2025_26_full.json").read_text()))
ext = RU.Ext(json.loads((BT / "gamesim_rules_2025_26_full.json").read_text()))
g, pools, pidx, xp = R.prep(games, fac, kicks, xps)
print("mean team factor, 2025 games (home side):", {c: round(float(g["h_" + c].mean()), 3) for c in ("osack", "oscr", "oint", "ocomp", "oypc", "oypr", "oproe", "dsack", "dcomp", "dypc", "dypr")})
print("games", g.height, "teams with factors", int((g["h_osack"] != 0).sum()))
# first-week rows have zero (prior-only) factors for 2025 wk1: keep, as the game is real.
off, dfn = R.chunk_inputs(g, SIMS, None)
N = g.height * SIMS
st = {}
h, a = E.simulate(tb, off, dfn, (pools, np.repeat(pidx, SIMS)), np.repeat(xp, SIMS), np.full(N, 2025), float(k["hfa"]), seed=5, stats=st, ext=ext)
dg = st["dg"]
sim = {kk: v for kk, v in dg.items() if not kk.startswith("start_") and not kk.endswith("_y")}
sim["td_all"] = st["td"]
sim["poss"] = st["poss"]
sim["pts_team"] = float((h + a).mean() / 2)
sim["snaps"] = st["snap"]
p = pbp.filter(pl.col("season") == 2025, pl.col("season_type") == "REG", pl.col("game_id").is_in(g["game_id"].implode()))
r, ng, first, snaps = D.real_stats(p)
r["snaps"] = snaps.height / ng
tot = p.group_by("game_id").agg(pl.col("total_home_score").max().alias("h"), pl.col("total_away_score").max().alias("a"))
r["pts_team"] = float((tot["h"].sum() + tot["a"].sum()) / ng / 2)
print("games real", ng, " sims per game", SIMS)
print("%-10s %8s %8s %8s" % ("measure", "sim", "real", "gap"))
res = {}
for kk in ("pts_team", "td_all", "td_scr", "snaps", "poss", "fg_good", "g13_n", "g13_td", "g13_run", "g46_n", "g46_td", "g46_run", "x2150_td", "x5199_td"):
    print("%-10s %8.3f %8.3f %8.3f" % (kk, sim[kk], r[kk], r[kk] - sim[kk]))
    res[kk] = {"sim": sim[kk], "real": r[kk]}
json.dump({"games": ng, "sims_per_game": SIMS, "res": res}, open(BT / f"review_a0_team_sim_{LG}.json", "w"), indent=1)
