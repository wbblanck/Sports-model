"""Ten real 2025 games against the simulator (descriptive, in-sample; asked by Will 2026-12-09).

Games are drawn at random (seed 20261209) from the 272 regular-season games of 2025. Each is simulated with its actual
two teams (pre-game team factors from 2024-25 play-by-play, league rates centered on 2025), home field, step-C engine
configuration (full tables, rules extensions, far pools, clock 1.0722). All 272 games are also simulated, for context.
Usage: PYTHONPATH=src python scripts/gamesim_examples.py [cache_dir]. Writes data/backtests/gamesim_examples.json."""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, fix as FX, rules as RU, run as R, teams as TM

BT = config.ROOT / "data" / "backtests"
C = sys.argv[1] if len(sys.argv) > 1 else "/tmp/claude-0/-home-user/c497331a-1bfb-55f2-8348-ec943f86bf46/scratchpad/cache"
import os
SIMS = int(os.environ.get('SIMS','4000'))
ZERO = os.environ.get('ZERO') == '1'
BIG = 20000


def main():
    k = json.loads((BT / "gamesim_constants.json").read_text())
    pbp = pl.concat([pl.read_parquet(f"{C}/pbp_{s}.parquet") for s in (2024, 2025)], how="diagonal_relaxed")
    reg = pbp.filter(pl.col("season_type") == "REG")
    T = json.loads((BT / "gamesim_league_2025_26_full.json").read_text())
    tb = E.Tables(T)
    gs = TM.game_stats(pbp, T)
    lg = TM.league_rates(gs.filter(pl.col("season") == 2025))
    fac = TM.factors(gs, lg, k["h"], k["k"], k["r"])
    # the factors are shrunk, ratio-of-sums estimates and do not average to zero (e.g. completion +0.02 on both sides); a mean-zero
    # shift is subtracted from each column (2025 team-games) so that the average team plays like the league-average engine
    fcols = [c for c in fac.columns if c[0] in "od" and c not in ("opp",) and c != "dproe"]
    m25 = fac.filter(pl.col("season") == 2025)
    fac = fac.with_columns([(pl.col(c) - float(m25[c].mean())).alias(c) for c in fcols])
    kicks, xps = R.kick_pools(pbp)
    F = json.loads((BT / "gamesim_fix_2025_26.json").read_text())
    ext = RU.Ext(json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text()), fix=FX.Fix(F, far=True, pshift=False, fumble=False))
    last = reg.filter(pl.col("season") == 2025).sort("game_id", "play_id").group_by("game_id", maintain_order=True).agg(
        pl.col("season").first(), pl.col("week").first(), pl.col("home_team").first(), pl.col("away_team").first(),
        pl.col("location").first(), pl.col("total_home_score").last().alias("home_pts"), pl.col("total_away_score").last().alias("away_pts"),
        pl.col("qtr").max().alias("maxq"), pl.col("game_date").first())
    games = last.with_columns((pl.col("location") == "Neutral").alias("neutral")).sort("game_id")
    if ZERO:
        fac = fac.with_columns([pl.lit(0.0).alias(c) for c in fcols])
    g, pools, pidx, xp = R.prep(games, fac, kicks, xps)
    rng = np.random.default_rng(20261209)
    pick = sorted(rng.choice(g.height, 10, replace=False).tolist())

    def run(rows, sims, seed):
        gg = g[rows]
        off, dfn = R.chunk_inputs(gg, sims, None)
        neutral = np.repeat(gg["neutral"].to_numpy(), sims)
        h = np.where(neutral, 0.0, k["hfa"])
        N = gg.height * sims
        hh, aa = np.zeros(N), np.zeros(N)
        for v in np.unique(h):
            m = h == v
            o = {f: a[m] for f, a in off.items()}
            d = {f: a[m] for f, a in dfn.items()}
            a1, a2 = E.simulate(tb, o, d, (pools, np.repeat(pidx[rows], sims)[m]), np.repeat(xp[rows], sims)[m],
                                np.full(m.sum(), 2025), float(v), seed=seed, ext=ext, cover=None)
            hh[m], aa[m] = a1, a2
        return hh.reshape(-1, sims), aa.reshape(-1, sims)

    # all games, for context
    allh, alla = [], []
    for c0 in range(0, g.height, 40):
        rows = list(range(c0, min(g.height, c0 + 40)))
        hh, aa = run(rows, SIMS, 100 + c0)
        allh.append(hh.mean(1)); alla.append(aa.mean(1))
    allh, alla = np.concatenate(allh), np.concatenate(alla)
    rh, ra = g["home_pts"].to_numpy().astype(float), g["away_pts"].to_numpy().astype(float)
    ctx = {"n": g.height, "real_total": float((rh + ra).mean()), "sim_total": float((allh + alla).mean()),
           "real_margin_abs": float(np.abs(rh - ra).mean()), "corr_margin": float(np.corrcoef(rh - ra, allh - alla)[0, 1]),
           "corr_total": float(np.corrcoef(rh + ra, allh + alla)[0, 1]),
           "winner_agree": float(((rh > ra) == (allh > alla))[rh != ra].mean())}
    hh, aa = run(pick, BIG, 7)
    ex = []
    for j, i in enumerate(pick):
        r = g[i]
        H, A = hh[j], aa[j]
        tot, mar = H + A, H - A
        real_t, real_m = float(rh[i] + ra[i]), float(rh[i] - ra[i])
        ex.append({"game_id": r["game_id"][0], "week": int(r["week"][0]), "home": r["home_team"][0], "away": r["away_team"][0],
                   "real_home": float(rh[i]), "real_away": float(ra[i]), "ot": bool(r["maxq"][0] >= 5),
                   "sim_home_mean": float(H.mean()), "sim_away_mean": float(A.mean()),
                   "sim_home_p10_p90": [float(np.percentile(H, 10)), float(np.percentile(H, 90))],
                   "sim_away_p10_p90": [float(np.percentile(A, 10)), float(np.percentile(A, 90))],
                   "p_home_win": float((H > A).mean() + 0.5 * (H == A).mean()),
                   "sim_total_mean": float(tot.mean()), "sim_total_p10_p90": [float(np.percentile(tot, 10)), float(np.percentile(tot, 90))],
                   "real_total": real_t, "real_margin": real_m,
                   "pct_total": float((tot < real_t).mean() + 0.5 * (tot == real_t).mean()),
                   "pct_margin": float((mar < real_m).mean() + 0.5 * (mar == real_m).mean()),
                   "example_draws": [[float(H[q]), float(A[q])] for q in range(3)]})
    json.dump({"context": ctx, "examples": ex, "sims_each": BIG, "pick_seed": 20261209}, open(BT / "gamesim_examples.json", "w"), indent=1)
    print(json.dumps(ctx, indent=1))
    for e in ex:
        print(f"wk{e['week']:>2} {e['away']}@{e['home']}: real {e['real_away']:.0f}-{e['real_home']:.0f}{' OT' if e['ot'] else ''} | sim mean {e['sim_away_mean']:.1f}-{e['sim_home_mean']:.1f} "
              f"total {e['sim_total_mean']:.1f} [{e['sim_total_p10_p90'][0]:.0f}-{e['sim_total_p10_p90'][1]:.0f}] real {e['real_total']:.0f} pct {e['pct_total']:.2f}; home win {e['p_home_win']:.2f}; draws {e['example_draws']}")


main()
