"""What adding the play-action input changes (docs/ftn_pa_preregistration.md). Descriptive, 2025 games, simulated with and without the shift
under identical random numbers. Usage: PYTHONPATH=src python scripts/ftn_pa_effect.py. Writes data/backtests/ftn_pa_effect.json."""
import json

import nflreadpy as nfl
import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, fix as FX, ftn_test as F, league as L, rules as RU, run as R, teams as TM

BT = config.ROOT / "data" / "backtests"
C = "/tmp/claude-0/-home-user/c497331a-1bfb-55f2-8348-ec943f86bf46/scratchpad/cache"
SIMS = 4000


def main():
    k = json.loads((BT / "gamesim_constants.json").read_text())
    pbp = pl.concat([pl.read_parquet(f"{C}/pbp_{s}.parquet") for s in range(2021, 2026)], how="diagonal_relaxed").with_columns(pl.col("play_id").cast(pl.Int64))
    T = json.loads((BT / "gamesim_league_2025_26_full.json").read_text())
    tb = E.Tables(T)
    gs = TM.game_stats(pbp, T)
    lg_fit = TM.league_rates(gs.filter(pl.col("season").is_in([2022, 2023])))
    ypc_league = lg_fit["ypc"]
    lg25 = TM.league_rates(gs.filter(pl.col("season") == 2025))
    fac = TM.factors(gs, lg25, k["h"], k["k"], k["r"])
    fcols = [c for c in fac.columns if c[0] in "od" and c not in ("opp",) and c != "dproe"]
    m25 = fac.filter(pl.col("season") == 2025)
    fac = fac.with_columns([(pl.col(c) - float(m25[c].mean())).alias(c) for c in fcols])
    ftn = nfl.load_ftn_charting(seasons=[2022, 2023, 2024, 2025]).with_columns(
        pl.col("nflverse_play_id").cast(pl.Int64).alias("play_id"), pl.col("nflverse_game_id").alias("game_id"))
    j = L.scrimmage(pbp.filter(pl.col("season") >= 2022)).join(ftn.drop("season", "week"), on=["game_id", "play_id"], how="left")
    off, _ = F.ftn_counts(j)
    order = gs.select("game_id", "season", "week").unique()
    fit_ids = order.filter(pl.col("season").is_in([2022, 2023]))["game_id"].implode()
    fg = off.filter(pl.col("game_id").is_in(fit_ids))
    league_pa = float(fg["pa"].sum() / fg["db"].sum())
    pa = F.pre_rates(off.select("game_id", "team", "pa", "db"), "pa", "db", league_pa, float(fg["db"].mean()), order)
    pa = pa.with_columns((pl.col("pre") - league_pa).alias("pa_off"))
    shift = F.pa_shift(pa.select("game_id", "team", "pa_off"), ypc_league)
    z25 = pa.filter(pl.col("season") == 2025)["pa_off"].to_numpy()
    sh25 = np.array([v["ypc"] for (g, t), v in shift.items() if g.startswith("2025")])
    kicks, xps = R.kick_pools(pbp)
    Fx = json.loads((BT / "gamesim_fix_2025_26.json").read_text())
    ext = RU.Ext(json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text()), fix=FX.Fix(Fx, far=True, pshift=False, fumble=False))
    reg = pbp.filter(pl.col("season_type") == "REG", pl.col("season") == 2025)
    last = reg.sort("game_id", "play_id").group_by("game_id", maintain_order=True).agg(
        pl.col("season").first(), pl.col("week").first(), pl.col("home_team").first(), pl.col("away_team").first(), pl.col("location").first(),
        pl.col("total_home_score").last().alias("home_pts"), pl.col("total_away_score").last().alias("away_pts"))
    games = last.with_columns((pl.col("location") == "Neutral").alias("neutral")).sort("game_id")
    g, pools, pidx, xp = R.prep(games, fac, kicks, xps)
    pick = sorted(np.random.default_rng(20261209).choice(g.height, 10, replace=False).tolist())

    def run(sh, seed=100):
        H, A = [], []
        for c0 in range(0, g.height, 40):
            rows = list(range(c0, min(g.height, c0 + 40)))
            gg = g[rows]
            offf, dfn = R.chunk_inputs(gg, SIMS, sh)
            neutral = np.repeat(gg["neutral"].to_numpy(), SIMS)
            h = np.where(neutral, 0.0, k["hfa"])
            n = gg.height * SIMS
            hh, aa = np.zeros(n), np.zeros(n)
            for v in np.unique(h):
                m = h == v
                a1, a2 = E.simulate(tb, {f: a[m] for f, a in offf.items()}, {f: a[m] for f, a in dfn.items()},
                                    (pools, np.repeat(pidx[rows], SIMS)[m]), np.repeat(xp[rows], SIMS)[m], np.full(m.sum(), 2025), float(v),
                                    seed=seed + c0, ext=ext)
                hh[m], aa[m] = a1, a2
            H.append(hh.reshape(-1, SIMS).mean(1)); A.append(aa.reshape(-1, SIMS).mean(1))
        return np.concatenate(H), np.concatenate(A)

    h0, a0 = run(None)
    h1, a1 = run(shift)
    rm = g["home_pts"].to_numpy() - g["away_pts"].to_numpy()
    rt = g["home_pts"].to_numpy() + g["away_pts"].to_numpy()
    res = {"ypc_league": ypc_league, "league_pa_2022_23": league_pa, "shift_2025_sd": float(sh25.std()), "shift_2025_mean": float(sh25.mean()),
           "shift_2025_min": float(sh25.min()), "shift_2025_max": float(sh25.max()),
           "pa_pre_2025_sd": float(z25.std()),
           "total_off": float((h0 + a0).mean()), "total_on": float((h1 + a1).mean()), "real_total": float(rt.mean()),
           "corr_margin_off": float(np.corrcoef(rm, h0 - a0)[0, 1]), "corr_margin_on": float(np.corrcoef(rm, h1 - a1)[0, 1]),
           "mae_margin_off": float(np.abs(rm - (h0 - a0)).mean()), "mae_margin_on": float(np.abs(rm - (h1 - a1)).mean()),
           "corr_total_off": float(np.corrcoef(rt, h0 + a0)[0, 1]), "corr_total_on": float(np.corrcoef(rt, h1 + a1)[0, 1]),
           "mae_total_off": float(np.abs(rt - (h0 + a0)).mean()), "mae_total_on": float(np.abs(rt - (h1 + a1)).mean()),
           "mean_abs_change_total": float(np.abs((h1 + a1) - (h0 + a0)).mean()), "mean_abs_change_margin": float(np.abs((h1 - a1) - (h0 - a0)).mean()),
           "n": int(g.height), "sims": SIMS,
           "ten": [{"game": g["game_id"][i], "off": [float(a0[i]), float(h0[i])], "on": [float(a1[i]), float(h1[i])],
                    "real": [float(g["away_pts"][i]), float(g["home_pts"][i])]} for i in pick]}
    json.dump(res, open(BT / "ftn_pa_effect.json", "w"), indent=1)
    print(json.dumps({k_: v for k_, v in res.items() if k_ != "ten"}, indent=1))
    for t in res["ten"]:
        print(t["game"], "real", t["real"], "off", [round(x, 1) for x in t["off"]], "on", [round(x, 1) for x in t["on"]])


main()
