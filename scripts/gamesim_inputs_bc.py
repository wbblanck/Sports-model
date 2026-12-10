"""Parts B and C of docs/gamesim_inputs_preregistration.md. Modes:
  explore   fits the B terms on the explore fair margins (2017-2021), walk-forward Platt in 2019-2021 (descriptive), power; writes data/backtests/gamesim_inputs_bc_explore.json
  confirm   2022-2025, run once with the frozen explore coefficients; refuses to run if its output exists; writes ..._confirm.json
Needs data/backtests/gamesim_inputs_fair_<explore|confirm>.parquet (scripts/gamesim_inputs_fair.py) and <cache dir>/schedules.parquet.
Usage: PYTHONPATH=src python scripts/gamesim_inputs_bc.py explore|confirm <cache dir>"""
import json
import sys
from statistics import NormalDist

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import inputs_game as IG
from nflbet.gamesim.ftn_test import cluster_interval

BT = config.ROOT / "data" / "backtests"
HOLM_TAIL = 0.05 / 3 / 2
PIECES = {"B2_rest": ["rest"], "B3_bye": ["hbye", "abye"], "B4_div": ["div_fair"], "B5_early": ["early_fair"]}
SPECS = {"all": (IG.TERMS, True), "B1_venue": ([], True)}
SPECS.update({p_: (t_, False) for p_, t_ in PIECES.items()})                                      # one piece at a time
SPECS["drop_B1_venue"] = (IG.TERMS, False)                                                          # all but one
SPECS.update({"drop_" + p_: ([t for t in IG.TERMS if t not in t_], True) for p_, t_ in PIECES.items()})


def frame(mode_list, d):
    sched = pl.read_parquet(f"{d}/schedules.parquet")
    fr = pl.concat([pl.read_parquet(BT / f"gamesim_inputs_fair_{m}.parquet") for m in mode_list])
    return IG.prep(fr, sched)


def mae_diff(x, pred):
    e0 = np.abs(x["result"].to_numpy() - x["fair"].to_numpy())
    e1 = np.abs(x["result"].to_numpy() - pred)
    return e1 - e0


def interval(diff, x, tail):
    cl = x["season"].to_numpy() * 100 + x["week"].to_numpy()
    return cluster_interval(diff, cl, np.ones(len(diff)), tail)


def part_c(x, seasons_eval):
    """Walk-forward: recalibrate on all earlier seasons in x, apply to each evaluation season. Returns per-game log-loss differences (recal - raw) and MAE of scaled fair."""
    y = np.where(x["result"].to_numpy() > 0, 1.0, np.where(x["result"].to_numpy() == 0, 0.5, 0.0))
    p = x["p_home"].to_numpy()
    season = x["season"].to_numpy()
    ll_diff = np.full(len(x), np.nan)
    mae_diff_s = np.full(len(x), np.nan)
    coefs = {}
    for s in seasons_eval:
        tr, te = season < s, season == s
        a, b = IG.platt_fit(p[tr], y[tr])
        ll_diff[te] = IG.logloss(IG.platt_apply(p[te], a, b), y[te]) - IG.logloss(np.clip(p[te], 0.02, 0.98), y[te])
        sc = IG.margin_scale(x["fair"].to_numpy()[tr], x["result"].to_numpy()[tr])
        mae_diff_s[te] = np.abs(x["result"].to_numpy()[te] - sc * x["fair"].to_numpy()[te]) - np.abs(x["result"].to_numpy()[te] - x["fair"].to_numpy()[te])
        coefs[int(s)] = {"platt_a": a, "platt_b": b, "scale": sc, "n_train": int(tr.sum())}
    return ll_diff, mae_diff_s, coefs


def explore(d):
    x = frame(["explore"], d)
    venue = IG.venue_term(x)
    out = {"n_games": x.height, "betas": {}, "in_sample_mae_change": {}}
    for name, (terms, uv) in SPECS.items():
        beta = IG.fit_terms(x, venue, terms, uv)
        out["betas"][name] = {"terms": terms, "use_venue": uv, "beta": beta.tolist()}
        out["in_sample_mae_change"][name] = float(mae_diff(x, IG.adjust(x, venue, beta, terms, uv)).mean())
    ev = [2019, 2020, 2021]
    lld, mds, coefs = part_c(x, ev)
    m = ~np.isnan(lld)
    out["part_c_explore_descriptive"] = {"logloss_change_mean": float(lld[m].mean()), "mae_change_scaled_mean": float(mds[m].mean()), "coefs": coefs}
    d_all = mae_diff(x, IG.adjust(x, venue, np.array(out["betas"]["all"]["beta"]), IG.TERMS, True))
    lo_hi = interval(d_all, x, HOLM_TAIL)
    z = NormalDist().inv_cdf(1 - HOLM_TAIL)
    se_ex = (lo_hi[2] - lo_hi[1]) / (2 * z)
    se_cf = se_ex * (85 / 68) ** 0.5
    lo_c, hi_c = interval(lld[m], x.filter(pl.Series(m)), HOLM_TAIL)[1:]
    se_c = (hi_c - lo_c) / (2 * z) * (51 / 68) ** 0.5
    out["power"] = {"B_se_confirm_est": se_cf, "B_min_detectable_mae_change": (z + NormalDist().inv_cdf(0.8)) * se_cf,
                    "C_se_confirm_est": se_c, "C_min_detectable_logloss_change": (z + NormalDist().inv_cdf(0.8)) * se_c}
    (BT / "gamesim_inputs_bc_explore.json").write_text(json.dumps(out, indent=1))
    print("B all-terms in-sample MAE change:", out["in_sample_mae_change"]["all"], "| C explore log loss change:", out["part_c_explore_descriptive"]["logloss_change_mean"])
    print("power:", out["power"])
    print("betas all:", dict(zip(IG.TERMS, out["betas"]["all"]["beta"])))


def confirm(d):
    f = BT / "gamesim_inputs_bc_confirm.json"
    if f.exists():
        sys.exit("confirm output exists: the confirm run is spent (docs/gamesim_inputs_preregistration.md)")
    fr = json.loads((BT / "gamesim_inputs_bc_explore.json").read_text())
    x = frame(["explore", "confirm"], d)
    venue = IG.venue_term(x)
    cf = (x["season"].to_numpy() >= 2022)
    xc = x.filter(pl.Series(cf))
    res = {"B": {}, "C": {}}
    for name, spec in fr["betas"].items():
        beta = np.array(spec["beta"])
        pred = IG.adjust(x, venue, beta, spec["terms"], spec["use_venue"])
        diff = mae_diff(x, pred)[cf]
        res["B"][name] = dict(zip(("mean_mae_change", "lo", "hi"), interval(diff, xc, HOLM_TAIL)))
        res["B"][name]["lo_95"], res["B"][name]["hi_95"] = interval(diff, xc, 0.025)[1:]
    lld, mds, coefs = part_c(x, [2022, 2023, 2024, 2025])
    res["C"]["C1_logloss_change"] = dict(zip(("mean", "lo", "hi"), interval(lld[cf], xc, HOLM_TAIL)))
    res["C"]["C2_mae_change"] = dict(zip(("mean", "lo", "hi"), interval(mds[cf], xc, HOLM_TAIL)))
    res["C"]["coefs"] = coefs
    res["n_confirm_games"] = int(cf.sum())
    f.write_text(json.dumps(res, indent=1))
    print("B all:", res["B"]["all"], "\nC1:", res["C"]["C1_logloss_change"])


if __name__ == "__main__":
    {"explore": explore, "confirm": confirm}[sys.argv[1]](sys.argv[2])
