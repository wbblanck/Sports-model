"""Cell calibration of the simulator (docs/gamesim_bundle_preregistration.md, amendment 1): fit 48 yard-scale multipliers, refit the clock, evaluate.

Usage: PYTHONPATH=src python scripts/gamesim_cell_fit.py <cache dir> split [n games]   # fit on 2025 only, evaluate on 2026 wk 1-12 (descriptive; decides whether the cell part stays)
       PYTHONPATH=src python scripts/gamesim_cell_fit.py <cache dir> final [n games]   # fit on 2025 + 2026 wk 1-12, write the frozen tables (in-sample numbers are descriptive)
The held-out verdict (2026 weeks 14-18, once, on or after 2027-01-13) is NOT run here."""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import cell as CE, engine as E, fix as FX, league as L, rules as RU, run as R

sys.path.insert(0, str(config.ROOT / "scripts"))
from gamesim_refit import load  # noqa: E402

BT = config.ROOT / "data" / "backtests"
ITERS = 3


def simulate(tb, rules, fix, p, season, N, seed=21):
    kicks, xps = R.kick_pools(p)
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    st = {}
    h, a = E.simulate(tb, z, z, ([kicks["y"].to_numpy().astype(float)], np.zeros(N, int)), np.full(N, float(xps["good"].mean())),
                      np.full(N, season), 0.0, seed=seed, stats=st, ext=RU.Ext(rules, fix=fix))
    return h, a, st


def metrics(tb, rules, fix, p, season, N):
    h, a, st = simulate(tb, rules, fix, p, season, N)
    return {"pts": float((h + a).mean() / 2), "snaps": float(st["snap"]), "td_all": float(st["td"]), "entries": float(st["dg"]["z_entries"])}


def real_snaps_of(pbp):
    r = pbp.filter(pl.col("season_type") == "REG")
    return L.scrimmage(r).height / r["game_id"].n_unique()


def fit_cells(tb, rules, F, p_sim, season, real, N):
    """Shrunk-target damped fit (amendment 1): target = engine mean moved toward the real mean by w; 3 damped log steps with fresh simulations."""
    base = FX.Fix(F, far=True, pshift=True, fumble=True, cell=np.ones(FX.NCELL))
    _, _, st = simulate(tb, rules, base, p_sim, season, N)
    e0, n0 = CE.engine_means(st)
    tgt, ok = CE.targets(real, e0)
    mult = np.ones(FX.NCELL)
    for it in range(ITERS):
        _, _, st = simulate(tb, rules, FX.Fix(F, far=True, pshift=True, fumble=True, cell=mult), p_sim, season, N)
        em, _ = CE.engine_means(st)
        mult = CE.update(mult, em, tgt, ok)
        print("iter", it + 1, "multiplier range", round(float(mult.min()), 3), round(float(mult.max()), 3), "calibrated cells", int(ok.sum()), flush=True)
    return mult, ok, e0, tgt


def fit_clock(tb, rules, fix, p_sim, target, Nc):
    lo, hi, log = 0.9, 1.25, []
    while hi - lo > 0.005:
        mid = round((lo + hi) / 2, 4)
        T = dict(rules)
        T["clock_mult"] = mid
        s = metrics(tb, T, fix, p_sim, 2025, Nc)["snaps"]
        log.append((mid, round(s, 2)))
        print("clock", mid, round(s, 2), "target", round(target, 2), flush=True)
        lo, hi = (mid, hi) if s > target else (lo, mid)
    T = dict(rules)
    T["clock_mult"] = round((lo + hi) / 2, 4)
    T["clock_fit"] = {"target_snaps": target, "steps": log}
    return T


def main(d, mode, N=100000):
    tb = E.Tables(json.loads((BT / "gamesim_league_2025_26_full.json").read_text()))
    rules_c = json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text())          # step C: far only, clock 1.0722
    F = json.loads((BT / "gamesim_fix_2025_26.json").read_text())
    ev = json.loads((BT / "gamesim_fix_eval.json").read_text())
    in10 = json.loads((BT / "gamesim_in10_diag.json").read_text())
    real_entries = {"2025": in10["2025"]["rows"]["entries per game"]["real"], "2026": in10["2026wk1-12"]["rows"]["entries per game"]["real"]}
    p25, p26 = load(d, [2025]), load(d, [2026])
    fit_p = p25 if mode == "split" else pl.concat([p25, p26], how="diagonal_relaxed")
    real = CE.real_cells(fit_p)
    # clock rule base: the same rules table as step C but the clock is refit after the cell part
    mult, ok, e0, tgt = fit_cells(tb, rules_c, F, p25, 2025, real, N)
    fx = FX.Fix(F, far=True, pshift=True, fumble=True, cell=mult)
    rules_b = fit_clock(tb, rules_c, fx, p25, real_snaps_of(fit_p), 40000)
    out = {"mode": mode, "n_games": N, "multipliers": mult.tolist(), "calibrated": ok.tolist(), "engine_mean_before": e0.tolist(), "target_mean": tgt.tolist(),
           "real_n": real["n"], "clock_mult": rules_b["clock_mult"]}
    # per-configuration clock multipliers are saved with the results
    cfgs = {"step_C": (rules_c, FX.Fix(F, far=True, pshift=False, fumble=False)), "bundle": (rules_b, fx)}
    if mode == "split":     # fairness row: step C with its clock refit to the same 2025-only target (its frozen clock was fit on 2025 + 2026)
        fxc = FX.Fix(F, far=True, pshift=False, fumble=False)
        cfgs["step_C_clock25"] = (fit_clock(tb, rules_c, fxc, p25, real_snaps_of(fit_p), 40000), fxc)
    samples = {"2025": (p25, 2025), "2026wk1-12": (p26, 2026)}
    refs = {"2025": ev["ref"]["2025"], "2026wk1-12": ev["ref"]["2026wk1-12"]}
    res = {}
    for nm, (pp, s) in samples.items():
        res[nm] = {k: metrics(tb, r_, f_, pp, s, N) for k, (r_, f_) in cfgs.items()}
        res[nm]["real"] = {"pts": refs[nm]["pts"], "snaps": refs[nm]["snaps"], "td_all": refs[nm]["td_all"], "entries": real_entries[nm[:4]]}
        for k in cfgs:
            print(nm, k, {a: round(b, 3) for a, b in res[nm][k].items()}, "real", {a: round(b, 3) for a, b in res[nm]["real"].items()}, flush=True)
    out["clock_mults"] = {k: r_["clock_mult"] for k, (r_, _) in cfgs.items()}
    out["results"] = res
    (BT / f"gamesim_cell_{mode}.json").write_text(json.dumps(out, indent=1))
    if mode == "final":
        (BT / "gamesim_rules_2025_26_bundle.json").write_text(json.dumps(rules_b))
        (BT / "gamesim_cell_2025_26.json").write_text(json.dumps({"multipliers": mult.tolist(), "calibrated": ok.tolist()}))
    print("wrote", BT / f"gamesim_cell_{mode}.json")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 100000)
