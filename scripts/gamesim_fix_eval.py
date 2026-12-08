"""Evaluate the touchdown-shortfall fix (docs/gamesim_fix_preregistration.md): cumulative increments, own-check keep rule, clock re-fit, final targets.
Usage: PYTHONPATH=src python scripts/gamesim_fix_eval.py <cache dir> [n games]. Writes data/backtests/gamesim_fix_eval.json and gamesim_rules_2025_26_fix.json."""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, fix as FX, rules as RU, run as R

sys.path.insert(0, str(config.ROOT / "scripts"))
from gamesim_clock_fit import real_snaps  # noqa: E402
from gamesim_refit import load  # noqa: E402

BT = config.ROOT / "data" / "backtests"
SAMPLES = {"2025": 2025, "2026wk1-12": 2026}
NAMES = ["1", "2", "3", "4-5", "6-10", "11-20", "21-30", "31-40", "41-50", "51-60", "61-70", "71-80", "81-90", "91-99"]


def sim(tb, rules, fix, p, season, N, seed=21):
    kicks, xps = R.kick_pools(p)
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    st = {}
    h, a = E.simulate(tb, z, z, ([kicks["y"].to_numpy().astype(float)], np.zeros(N, int)), np.full(N, float(xps["good"].mean())),
                      np.full(N, season), 0.0, seed=seed, stats=st, ext=RU.Ext(rules, fix=fix))
    b = st["dgb"]
    return {"pts": float((h + a).mean() / 2), "snaps": float(st["snap"]), "td_all": float(st["td"]), "td_scr": float(b["td"].sum() + st["dg"].get("td_out", 0.0)),
            "td_61_99": float(b["td"][10:].sum()), "td_1_10": float(b["td"][:5].sum()), "snaps_1_10": float(b["n"][:5].sum()),
            "run_1_3": float(b["run"][:3].sum() / b["n"][:3].sum()), "run_4_5": float(b["run"][3] / b["n"][3]), "cancel": float(st["dg"]["td_fum_cancel"])}


def real_refs(loc, diag, evalj):
    out = {}
    for nm in SAMPLES:
        bins = [loc[nm]["bins"][n] for n in NAMES]
        n13 = sum(b["n_real"] for b in bins[:3])
        out[nm] = {"td_61_99": sum(b["td_real"] for b in bins[10:]), "td_1_10": sum(b["td_real"] for b in bins[:5]),
                   "snaps_1_10": sum(b["n_real"] for b in bins[:5]),
                   "run_1_3": sum(b["run_real"] * b["n_real"] for b in bins[:3]) / n13, "run_4_5": bins[3]["run_real"],
                   "td_all": diag[nm]["td_all"], "td_scr": diag[nm]["td_scr"] if "td_scr" in diag[nm] else None,
                   "pts": evalj[f"{nm[:4]}|pts/team"]["real"], "snaps": evalj[f"{nm[:4]}|snaps"]["real"]}
    return out


def main(d, N=100000):
    tb = E.Tables(json.loads((BT / "gamesim_league_2025_26_full.json").read_text()))
    rules = json.loads((BT / "gamesim_rules_2025_26_full.json").read_text())
    F = json.loads((BT / "gamesim_fix_2025_26.json").read_text())
    loc = json.loads((BT / "gamesim_td_localize.json").read_text())
    diag = json.loads((BT / "gamesim_td_diag.json").read_text())
    evalj = json.loads((BT / "gamesim_rules_eval.json").read_text())
    ref = real_refs(loc, diag, evalj)
    pbp = {nm: load(d, [s]) for nm, s in SAMPLES.items()}
    cfg = [("baseline", None), ("+far", FX.Fix(F, far=True, pshift=False, fumble=False)),
           ("+far+pshift", FX.Fix(F, far=True, pshift=True, fumble=False)), ("+far+pshift+fumble", FX.Fix(F, far=True, pshift=True, fumble=True))]
    res = {}
    for name, fx in cfg:
        res[name] = {nm: sim(tb, rules, fx, pbp[nm], s, N) for nm, s in SAMPLES.items()}
        print(name, {nm: {k: round(v, 3) for k, v in r.items()} for nm, r in res[name].items()}, flush=True)
    # own-check keep rule (declared in the pre-registration)
    keep = {}
    keep["far"] = all(res["+far"][nm]["td_61_99"] - res["baseline"][nm]["td_61_99"] >= 0.5 * (ref[nm]["td_61_99"] - res["baseline"][nm]["td_61_99"]) for nm in SAMPLES)
    keep["pshift"] = all(abs(res["+far+pshift"][nm][k] - ref[nm][k]) <= 0.05 for nm in SAMPLES for k in ("run_1_3", "run_4_5"))
    keep["fumble"] = all(res["+far+pshift+fumble"][nm]["cancel"] == 0.0 for nm in SAMPLES)
    print("own checks (kept):", keep)
    fx = FX.Fix(F, far=keep["far"], pshift=keep["pshift"], fumble=keep["fumble"])
    # clock re-fit on the kept configuration: same bisection rule as docs/gamesim_clock_preregistration.md
    target = real_snaps(d)
    Nc = 40000
    kicks, xps = R.kick_pools(pbp["2025"])

    def snaps(m):
        T = dict(rules)
        T["clock_mult"] = m
        z = {f: np.zeros((Nc, 2)) for f in E.FACTORS}
        st = {}
        E.simulate(tb, z, z, ([kicks["y"].to_numpy().astype(float)], np.zeros(Nc, int)), np.full(Nc, float(xps["good"].mean())),
                   np.full(Nc, 2025), 0.0, seed=33, stats=st, ext=RU.Ext(T, fix=fx))
        return st["snap"]

    lo, hi, log = 1.0, 1.25, []
    while hi - lo > 0.005:
        mid = round((lo + hi) / 2, 4)
        s = snaps(mid)
        log.append((mid, round(float(s), 2)))
        print("clock", mid, round(float(s), 2), "target", round(target, 2), flush=True)
        lo, hi = (mid, hi) if s > target else (lo, mid)
    T = dict(rules)
    T["clock_mult"] = round((lo + hi) / 2, 4)
    T["clock_fit"] = {"target_snaps": target, "steps": log, "fix": keep}
    (BT / "gamesim_rules_2025_26_fix.json").write_text(json.dumps(T))
    final = {nm: sim(tb, T, fx, pbp[nm], s, N) for nm, s in SAMPLES.items()}
    print("final", {nm: {k: round(v, 3) for k, v in r.items()} for nm, r in final.items()})
    tgt = {}
    for nm in SAMPLES:
        r, f = ref[nm], final[nm]
        tgt[nm] = {"pts_gap": f["pts"] - r["pts"], "pts_ok": abs(f["pts"] - r["pts"]) <= 0.5, "snaps_gap_pct": (f["snaps"] / r["snaps"] - 1) * 100,
                   "snaps_ok": abs(f["snaps"] / r["snaps"] - 1) <= 0.03, "td_gap": f["td_all"] - r["td_all"], "td_ok": abs(f["td_all"] - r["td_all"]) <= 0.15}
    ok = all(v[k] for v in tgt.values() for k in ("pts_ok", "snaps_ok", "td_ok"))
    print("targets:", json.dumps(tgt), "ALL MET" if ok else "NOT MET")
    json.dump({"ref": ref, "increments": res, "keep": keep, "clock_mult": T["clock_mult"], "final": final, "targets": tgt, "all_met": ok, "n_games": N},
              open(BT / "gamesim_fix_eval.json", "w"), indent=1)


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100000)
