"""FTN inputs vs the simulator's team numbers (docs/ftn_sim_preregistration.md).

  PYTHONPATH=src python scripts/ftn_sim_test.py dry       fit 2022, evaluate 2023 (descriptive; reads no 2024-25 data)
  PYTHONPATH=src python scripts/ftn_sim_test.py confirm   fit 2022-23, evaluate 2024-25 ONCE (refuses if its output exists)
"""
import json
import sys

import nflreadpy as nfl
import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import ftn_test as F, league as L, teams as TM

BT = config.ROOT / "data" / "backtests"
C = "/tmp/claude-0/-home-user/c497331a-1bfb-55f2-8348-ec943f86bf46/scratchpad/cache"
MODE = sys.argv[1] if len(sys.argv) > 1 else "dry"
assert MODE in ("dry", "confirm", "context")   # context: prints scale numbers for the confirm verdict, writes nothing
FIT, EVAL = ([2022], [2023]) if MODE == "dry" else ([2022, 2023], [2024, 2025])
MAXS = max(EVAL)
OUT = BT / f"ftn_sim_test_{MODE}.json"
if MODE == "confirm" and OUT.exists():
    sys.exit("confirm output exists: the confirm run is once only")
TAIL = 0.05 / len(F.TESTS) / 2


def build():
    seasons = list(range(2021, MAXS + 1))
    pbp = pl.concat([pl.read_parquet(f"{C}/pbp_{s}.parquet") for s in seasons], how="diagonal_relaxed").with_columns(pl.col("play_id").cast(pl.Int64))
    ftn = nfl.load_ftn_charting(seasons=list(range(2022, MAXS + 1)))
    ftn = ftn.with_columns(pl.col("nflverse_play_id").cast(pl.Int64).alias("play_id"), pl.col("nflverse_game_id").alias("game_id"))
    assert ftn.select("game_id", "play_id").is_duplicated().sum() == 0
    T = json.loads((BT / "gamesim_league_2025_26_full.json").read_text())
    gs = TM.game_stats(pbp, T)
    lg = TM.league_rates(gs.filter(pl.col("season").is_in([2022, 2023])))
    k = json.loads((BT / "gamesim_constants.json").read_text())
    fac = TM.factors(gs, lg, k["h"], k["k"], k["r"])
    sc = L.scrimmage(pbp.filter(pl.col("season") >= 2022))
    j = sc.join(ftn.drop("season", "week"), on=["game_id", "play_id"], how="left")
    cov = j.group_by("season").agg(pl.col("ftn_game_id").is_not_null().mean().alias("share"))
    assert cov["share"].min() > 0.99, cov
    off, dfn = F.ftn_counts(j)
    order = gs.select("game_id", "season", "week").unique()
    fit_ids = order.filter(pl.col("season").is_in([2022, 2023]))["game_id"]
    pre = {}
    for name, (num, den, side) in F.RATES.items():
        tab = (off if side == "off" else dfn).select("game_id", "team", num, den)
        fg = tab.filter(pl.col("game_id").is_in(fit_ids))
        league = float(fg[num].sum() / fg[den].sum())
        pre[name] = F.pre_rates(tab, num, den, league, float(fg[den].mean()), order).with_columns((pl.col("pre") - league).alias(name)).select(
            "game_id", "team", name), league
    return gs, fac, pre


def frame(gs, fac, pre):
    d = gs.filter(pl.col("season") >= 2022).join(fac, on=["season", "week", "game_id", "team"], how="left")
    dcols = [c for c in fac.columns if c.startswith("d")]
    oppf = fac.select("game_id", pl.col("team").alias("opp"), *[pl.col(c).alias("opp_" + c) for c in dcols])
    d = d.join(oppf, on=["game_id", "opp"], how="left")
    own = {"pa_off", "catch_off"}
    for name, (p, _) in pre.items():
        if name in own:
            d = d.join(p, on=["game_id", "team"], how="left")
        else:
            d = d.join(p.rename({"team": "opp"}), on=["game_id", "opp"], how="left")
    d = d.with_columns(pl.col("comp_y").cast(pl.Float64), (pl.col("season") * 100 + pl.col("week")).alias("cl"))
    return d.drop_nulls(["osack", "opp_dsack", "pa_off", "blitz_def", "catch_off"])


def run_test(name, spec, fit, ev):
    kind, ycol, ncol, offc, defc, extra, _ = spec
    f = fit.filter(pl.col(ncol) > 0)
    e = ev.filter(pl.col(ncol) > 0)
    Xb, Xf = F.design(f, offc, defc, extra)
    Eb, Ef = F.design(e, offc, defc, extra)
    if kind == "logit":
        yf, nf = f[ycol].to_numpy().astype(float), f[ncol].to_numpy().astype(float)
        ye, ne = e[ycol].to_numpy().astype(float), e[ncol].to_numpy().astype(float)
        bb, bf = F.fit_logit(Xb, yf, nf), F.fit_logit(Xf, yf, nf)
        bf_ev = F.fit_logit(Ef, ye, ne)
    else:
        nf, ne = f[ncol].to_numpy().astype(float), e[ncol].to_numpy().astype(float)
        yf, ye = f[ycol].to_numpy() / nf, e[ycol].to_numpy() / ne
        bb, bf = F.fit_wls(Xb, yf, nf), F.fit_wls(Xf, yf, nf)
        bf_ev = F.fit_wls(Ef, ye, ne)
    sc = F.row_scores(kind, Eb, Ef, bb, bf, ye, ne)
    est, lo, hi = F.cluster_interval(sc, e["cl"].to_numpy(), ne, TAIL)
    c_fit, c_ev = float(bf[-1]), float(bf_ev[-1])
    return {"kind": kind, "n_fit_rows": f.height, "n_eval_rows": e.height, "eval_trials": float(ne.sum()),
            "coef_ftn_fit": c_fit, "coef_ftn_refit_eval": c_ev, "same_sign": bool(np.sign(c_fit) == np.sign(c_ev)),
            "improvement_per_trial": est, "interval": [lo, hi], "bonferroni_lower_above_zero": bool(lo > 0),
            "pass": bool(lo > 0 and np.sign(c_fit) == np.sign(c_ev)), "ftn_term_sd": float(e[extra].std())}


def context(d):
    fit, ev = d.filter(pl.col("season").is_in(FIT)), d.filter(pl.col("season").is_in(EVAL))
    for name, spec in F.TESTS.items():
        kind, ycol, ncol, offc, defc, extra, _ = spec
        f, e = fit.filter(pl.col(ncol) > 0), ev.filter(pl.col(ncol) > 0)
        Xb, _ = F.design(f, offc, defc, extra)
        Eb, _ = F.design(e, offc, defc, extra)
        ne = e[ncol].to_numpy().astype(float)
        if kind == "wls":
            bb = F.fit_wls(Xb, f[ycol].to_numpy() / f[ncol].to_numpy(), f[ncol].to_numpy().astype(float))
            ye = e[ycol].to_numpy() / ne
            mse = float((ne * (ye - Eb @ bb) ** 2).sum() / ne.sum())
            print(f"{name}: baseline weighted MSE per completion {mse:.2f} (RMSE {mse ** 0.5:.2f} yards); eval completions {ne.sum():.0f}")
        else:
            yf, nf = f[ycol].to_numpy().astype(float), f[ncol].to_numpy().astype(float)
            bb = F.fit_logit(Xb, yf, nf)
            ye = e[ycol].to_numpy().astype(float)
            ll = float(F.loglik(Eb, bb, ye, ne).sum() / ne.sum())
            print(f"{name}: baseline eval log-likelihood per trial (no constant) {ll:.5f}; trials {ne.sum():.0f}; observed rate {ye.sum() / ne.sum():.4f}")


def main():
    gs, fac, pre = build()
    d = frame(gs, fac, pre)
    if MODE == "context":
        return context(d)
    fit, ev = d.filter(pl.col("season").is_in(FIT)), d.filter(pl.col("season").is_in(EVAL))
    out = {"mode": MODE, "fit": FIT, "eval": EVAL, "league": {k: v[1] for k, v in pre.items()}, "tests": {}}
    for name, spec in F.TESTS.items():
        out["tests"][name] = run_test(name, spec, fit, ev)
        r = out["tests"][name]
        print(f"{name}: fit rows {r['n_fit_rows']}, eval rows {r['n_eval_rows']}; FTN coef fit {r['coef_ftn_fit']:+.3f} refit {r['coef_ftn_refit_eval']:+.3f}; "
              f"improvement per trial {r['improvement_per_trial']:+.6f} ({r['interval'][0]:+.6f}, {r['interval'][1]:+.6f}); pass {r['pass']}")
    json.dump(out, open(OUT, "w"), indent=1)


main()
