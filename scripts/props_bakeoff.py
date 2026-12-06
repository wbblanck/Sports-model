"""TabICLv2 and CatBoost against TabPFN and Engine B-1.1 on the tune seasons (docs/props_bakeoff_preregistration.md).
Fit 2018-2021, scored on 2022-2023 only: no 2024+ outcome, no price.

  python scripts/props_bakeoff.py --stage placebo   validation 3 (shuffled outcomes); writes data/backtests/props_bakeoff_placebo.json
  python scripts/props_bakeoff.py --stage placebo-seeds   amendment 3: five more shuffles for any cell the placebo flagged
  python scripts/props_bakeoff.py --stage real      the bake-off; refuses unless the placebo passed, if a result exists, or if the tree is dirty
Writes docs/props_bakeoff.md and data/backtests/props_bakeoff.json. Per-market scores are cached in data/cache/bakeoff/ so an
interrupted run resumes without changing any number.
"""
import argparse
import hashlib
import json
import resource
import subprocess
import sys
import time
from pathlib import Path
from statistics import NormalDist

import numpy as np

import engine_b_tune as T
import props_ml_explore as X
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, scoring as S
from nflbet.engine.challenger import joint as J
from nflbet.propsml import arms as A, bakeoff as K

BT = ROOT / "data" / "backtests"
CACHE = ROOT / "data" / "cache" / "bakeoff"
OUT_JSON, OUT_MD, PLACEBO_JSON = BT / "props_bakeoff.json", ROOT / "docs" / "props_bakeoff.md", BT / "props_bakeoff_placebo.json"
MARKETS = list(BL.MARKETS)
ARMS = ("T-props-1", "I-props-1", "C-props-1")          # E-props-1 is derived
FLOOR = 0.01
K_FLOOR = FLOOR
FAMILY = 12


def guard(real: bool) -> None:
    dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if dirty:
        sys.exit("refusing to run with uncommitted changes:\n" + dirty)
    if real:
        if OUT_JSON.exists():
            sys.exit(f"{OUT_JSON} exists: the bake-off is run once")
        if not PLACEBO_JSON.exists() or not json.loads(PLACEBO_JSON.read_text())["passed"]:
            sys.exit("the placebo stage must have run and passed first")


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cached(name: str, fn):
    """Per-market, per-arm result: (crps array, info dict). Resumes from data/cache/bakeoff/."""
    CACHE.mkdir(parents=True, exist_ok=True)
    npy, js = CACHE / f"{name}.npy", CACHE / f"{name}.json"
    if npy.exists() and js.exists():
        return np.load(npy), json.loads(js.read_text())
    arr, info = fn()
    np.save(npy, arr)
    js.write_text(json.dumps(info, default=float))
    return arr, info


def load_all():
    fit, tune = T.load(T.FIT), T.load(T.TUNE)
    assert int(tune["season"].max()) <= 2023 and int(fit["season"].max()) <= 2021, "only 2018-2023 may be read"
    base = json.loads((BT / "engine_baselines.json").read_text())
    return fit, tune, base


def baseline_cdf(rows, market, base, kmax):
    b = base["markets"][market]
    ch = b["chosen"]
    return S.nb_cdf(BL.means(rows, market, b["constants"])[ch], b["baselines"][ch]["size"], kmax), ch


def fit_arm(arm, Xf, yf, seasons, rows_X, kmax, tabpfn, tabicl):
    """Fit one arm on the fit rows and return (CDF on the grid, info)."""
    t = time.time()
    if arm == "C-props-1":
        m = K.CatBoostNB().fit(Xf, yf, seasons)
        return m.cdf(rows_X, kmax), {"choice": list(m.choice), "size": m.size, "seconds": time.time() - t}
    if arm == "I-props-1":
        tabicl.fit(Xf, yf)
        return tabicl.cdf(rows_X, kmax), {"context_rows": int(tabicl.n_context), "seconds": time.time() - t}
    tabpfn.fit(Xf, yf)
    return tabpfn.cdf(rows_X, kmax), {"context_rows": int(len(tabpfn.ctx)), "fit_rows_available": int(len(yf)), "seconds": time.time() - t}


def stage_placebo() -> int:
    guard(False)
    fit, tune, base = load_all()
    tabpfn, tabicl = A.TabPFNDist(), K.TabICLDist()
    res = {}
    for market in MARKETS:
        kmax = T.KMAX[market]
        rows, Xt, y = X.prep(tune, market)
        frows, Xf, yf = X.prep(fit, market)
        week = (rows["season"] * 100 + rows["week"]).to_numpy()
        seasons = frows["season"].to_numpy()
        rng = np.random.default_rng(5)
        ys = yf.copy()
        for s in np.unique(seasons):
            ix = np.flatnonzero(seasons == s)
            ys[ix] = rng.permutation(ys[ix])
        cdf_b, _ = baseline_cdf(rows, market, base, kmax)
        cb = S.crps(cdf_b, y)
        emp = np.tile(np.array([(yf <= k).mean() for k in range(kmax + 1)]), (len(y), 1))     # feature-free marginal of the fit outcomes
        ce = S.crps(emp, y)
        res[market] = {"baseline_crps": float(cb.mean()), "empirical_marginal_crps": float(ce.mean())}
        for arm in ARMS:
            cdf, info = fit_arm(arm, Xf, ys, seasons, Xt, kmax, tabpfn, tabicl)
            c = S.crps(cdf, y)
            vb, ve = X.boot(c - cb, week), X.boot(c - ce, week)
            ve["beats_marginal"] = bool(ve["hi"] < 0 and ve["mean"] <= -K_FLOOR * float(ce.mean()))
            res[market][arm] = {"vs_baseline": {**vb, "beats": bool(vb["hi"] < 0)}, "vs_empirical_marginal": ve, "seconds": info["seconds"]}
            print(f"placebo {market} {arm}: vs baseline {vb['mean']:+.3f} [{vb['lo']:+.3f}, {vb['hi']:+.3f}]; vs feature-free marginal {ve['mean']:+.3f} [{ve['lo']:+.3f}, {ve['hi']:+.3f}]  {info['seconds']:.0f}s", flush=True)
    arms_res = [v for m in res.values() for k, v in m.items() if k in ARMS]
    passed_original = not any(v["vs_baseline"]["beats"] for v in arms_res)        # pre-registration text; see amendment 2
    passed = not any(v["vs_empirical_marginal"]["beats_marginal"] for v in arms_res)
    PLACEBO_JSON.write_text(json.dumps({"passed": passed, "passed_original_criterion": passed_original, "markets": res}, indent=1, default=float) + "\n")
    print("placebo passed" if passed else "PLACEBO FAILED: the code is wrong, stop")
    return 0 if passed else 1


def stage_placebo_seeds() -> int:
    """Amendment 3: re-check only the (market, arm) cells that tripped the placebo, over five more shuffle seeds."""
    guard(False)
    plc = json.loads(PLACEBO_JSON.read_text())
    flagged = [(m, a) for m, v in plc["markets"].items() for a in ARMS if v[a]["vs_empirical_marginal"]["beats_marginal"]]
    fit, tune, base = load_all()
    tabpfn, tabicl = A.TabPFNDist(), K.TabICLDist()
    plc["seed_check"] = {}
    for market, arm in flagged:
        kmax = T.KMAX[market]
        rows, Xt, y = X.prep(tune, market)
        frows, Xf, yf = X.prep(fit, market)
        week = (rows["season"] * 100 + rows["week"]).to_numpy()
        seasons = frows["season"].to_numpy()
        ce = S.crps(np.tile(np.array([(yf <= k).mean() for k in range(kmax + 1)]), (len(y), 1)), y)
        pct = [plc["markets"][market][arm]["vs_empirical_marginal"]["mean"] / float(ce.mean())]     # the original shuffle (seed 5)
        for seed in (11, 12, 13, 14, 15):
            rng = np.random.default_rng(seed)
            ys = yf.copy()
            for s_ in np.unique(seasons):
                ix = np.flatnonzero(seasons == s_)
                ys[ix] = rng.permutation(ys[ix])
            cdf, _ = fit_arm(arm, Xf, ys, seasons, Xt, kmax, tabpfn, tabicl)
            d = X.boot(S.crps(cdf, y) - ce, week)
            pct.append(d["mean"] / float(ce.mean()))
            print(f"seed check {market} {arm} seed {seed}: {pct[-1]:+.2%} [{d['lo']:+.3f}, {d['hi']:+.3f}]", flush=True)
        plc["seed_check"][f"{market}|{arm}"] = {"pct_by_seed": pct, "mean_pct": float(np.mean(pct)), "sd_pct": float(np.std(pct, ddof=1))}
    ok = all(v["mean_pct"] > -K_FLOOR for v in plc["seed_check"].values())
    plc["passed_after_seed_check"] = ok
    plc["passed"] = ok
    PLACEBO_JSON.write_text(json.dumps(plc, indent=1, default=float) + "\n")
    print("placebo passed after seed check" if ok else "PLACEBO STILL FAILS: stop")
    return 0 if ok else 1


def stage_real() -> int:
    guard(True)
    t0 = time.time()
    fit, tune, base = load_all()
    P = X.frozen_b11()
    runs, _ = J.simulate(P, P["rho"], tune, T.masks(tune), T.SIMS, np.random.default_rng(7))
    tabpfn, tabicl = A.TabPFNDist(), K.TabICLDist()
    crps, weeks, info, summ, sizes = {}, {}, {}, {}, {}
    for market in MARKETS:
        kmax = T.KMAX[market]
        rows, Xt, y = X.prep(tune, market)
        frows, Xf, yf = X.prep(fit, market)
        week = (rows["season"] * 100 + rows["week"]).to_numpy()
        seasons = frows["season"].to_numpy()
        weeks[market], sizes[market] = week, (len(y), int(len(np.unique(week))))
        cdf_b, ch = baseline_cdf(rows, market, base, kmax)
        crps[(market, "baseline")] = S.crps(cdf_b, y)
        crps[(market, "B-1.1")] = S.crps_samples(runs[market], y)
        for arm in ARMS:
            def compute(arm=arm):
                cdf, inf = fit_arm(arm, Xf, yf, seasons, Xt, kmax, tabpfn, tabicl)
                np.save(CACHE / f"real_{market}_{arm}_cdf.npy", cdf)
                return S.crps(cdf, y), {**inf, **X.summarize(cdf, y)}
            c, inf = cached(f"real_{market}_{arm}", compute)
            crps[(market, arm)], info[(market, arm)] = c, inf
            print(f"{market} {arm}: CRPS {c.mean():.4f} (B-1.1 {crps[(market, 'B-1.1')].mean():.4f})  [{time.time() - t0:.0f}s]", flush=True)

        def pool_scores():
            e = K.pool([np.load(CACHE / f"real_{market}_{a}_cdf.npy") for a in ARMS])
            return S.crps(e, y), X.summarize(e, y)
        c, inf = cached(f"real_{market}_E-props-1", pool_scores)
        crps[(market, "E-props-1")], info[(market, "E-props-1")] = c, inf
        crps[(market, "baseline_name")] = ch
    del runs

    ALL = ("T-props-1", "I-props-1", "C-props-1", "E-props-1")
    mean = lambda m, a: float(crps[(m, a)].mean())
    tests = {}

    def add(key, a, b, m):
        tests[key] = X.boot(crps[(m, a)] - crps[(m, b)], weeks[m])

    for m in MARKETS:
        for a in ("I-props-1", "C-props-1"):
            add(("H", a, m), a, "T-props-1", m)
            add(("B", a, m), a, "B-1.1", m)
        for a in ALL[:3]:
            add(("G1", a, m), a, "baseline", m)
        add(("TB", "T-props-1", m), "T-props-1", "B-1.1", m)
        add(("IC", "I-props-1", m), "I-props-1", "C-props-1", m)
        add(("ET", "E-props-1", m), "E-props-1", "T-props-1", m)
        add(("EB", "E-props-1", m), "E-props-1", "B-1.1", m)
    families = {"H": ("I-props-1", "C-props-1"), "B": ("I-props-1", "C-props-1"), "G1": ALL[:3], "TB": ("T-props-1",), "IC": ("I-props-1",),
                "ET": ("E-props-1",), "EB": ("E-props-1",)}
    z = NormalDist().inv_cdf
    first = 0.05 / FAMILY
    for fam, arms in families.items():
        rej = X.holm({(a, m): tests[(fam, a, m)]["p"] for a in arms for m in MARKETS})
        for a in arms:
            for m in MARKETS:
                tr = tests[(fam, a, m)]
                comp = {"H": "T-props-1", "B": "B-1.1", "G1": "baseline", "TB": "B-1.1", "IC": "C-props-1", "ET": "T-props-1", "EB": "B-1.1"}[fam]
                tr.update({"holm_reject": bool(rej[(a, m)]), "better": bool(rej[(a, m)] and tr["mean"] < 0), "worse": bool(rej[(a, m)] and tr["mean"] > 0),
                           "pct_of_comparator": tr["mean"] / mean(m, comp), "floor_met": bool(tr["mean"] <= -FLOOR * mean(m, comp)),
                           "mde": (z(1 - first / 2) + z(0.8)) * tr["se"]})
                tr["mde_pct"] = tr["mde"] / mean(m, comp)
                tr["mde_below_floor"] = bool(tr["mde_pct"] <= FLOOR)

    winners = {}
    for m in MARKETS:
        q = []
        for a in ("I-props-1", "C-props-1"):
            h, b = tests[("H", a, m)], tests[("B", a, m)]
            if h["better"] and h["floor_met"] and b["better"]:
                q.append(a)
        t_better = [a for a in ("I-props-1", "C-props-1") if tests[("H", a, m)]["worse"] and tests[("H", a, m)]["mean"] >= FLOOR * mean(m, "T-props-1")]
        winners[m] = {"displaces_tabpfn": min(q, key=lambda a: mean(m, a)) if q else None, "qualifying": q,
                      "tabpfn_clearly_better_than": [a for a in ("I-props-1", "C-props-1") if tests[("H", a, m)]["worse"]]}

    rec = json.loads((BT / "props_ridge_tabpfn_explore.json").read_text())["markets"]
    tune_rec = json.loads((BT / "engine_b_tune_B-1.1.json").read_text())
    repro = {m: {"T_now": mean(m, "T-props-1"), "T_recorded": rec[m]["crps"]["T-props-1"], "B_now": mean(m, "B-1.1"), "B_recorded": rec[m]["crps"]["B-1.1"],
                 "B_tune_recorded": tune_rec["markets"][m]["engine_crps"], "baseline_now": mean(m, "baseline"), "baseline_recorded": rec[m]["crps"]["baseline"]} for m in MARKETS}
    import glob
    from importlib.metadata import version
    ck = glob.glob(str(Path.home() / ".cache/huggingface/hub/models--jingang--TabICL/snapshots/*" / K.TabICLDist.CKPT))
    pw = Path.home() / ".cache/tabpfn/tabpfn-v2-regressor.ckpt"
    frozen = json.loads((BT / "props_tabpfn_T-props-1_frozen.json").read_text())
    feas = {"tabicl_version": version("tabicl"), "tabpfn_version": version("tabpfn"), "catboost_version": version("catboost"),
            "wall_seconds": time.time() - t0, "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
            "tabicl_use_amp": str(tabicl.model.use_amp), "tabicl_ckpt_sha256": sha256(ck[0]) if ck else None,
            "tabpfn_weights_sha256": sha256(pw), "tabpfn_weights_match_frozen": sha256(pw) == frozen["weights_sha256"]}
    out = {"tests": {"|".join(k): v for k, v in tests.items()}, "winners": winners, "markets": {m: {"n": sizes[m][0], "weeks": sizes[m][1], "baseline": crps[(m, "baseline_name")],
           "crps": {a: mean(m, a) for a in ("baseline", "B-1.1", *ALL)}, "info": {a: info[(m, a)] for a in ALL}} for m in MARKETS},
           "reproduction": repro, "feasibility": feas, "family": FAMILY, "floor": FLOOR}
    OUT_JSON.write_text(json.dumps(out, indent=1, default=float) + "\n")
    write_report(out, tests)
    return 0


def row(label, tr, extra=True):
    s = f"| {label} | {tr['mean']:+.3f} ({tr['pct_of_comparator']:+.1%}) | {tr['lo']:+.3f} to {tr['hi']:+.3f} | {tr['p']:.4f} | {'**reject**' if tr['holm_reject'] else 'no'} |"
    return s + (f" {tr['mde']:.3f} ({tr['mde_pct']:.1%}){'' if tr['mde_below_floor'] else ' underpowered for 1%'} |" if extra else "")


def write_report(out, tests):
    ALL = ("T-props-1", "I-props-1", "C-props-1", "E-props-1")
    L = ["# Bake-off on the tune seasons: TabICLv2 and CatBoost vs TabPFN and Engine B-1.1", "",
         "Pre-registration: docs/props_bakeoff_preregistration.md. Written by `scripts/props_bakeoff.py --stage real`. Fitted on 2018-2021, scored on 2022-2023",
         "only (already exploration seasons: everything here is a hypothesis, not a confirmed result). No 2024+ outcome and no price was read. CRPS in the stat's own units, lower is better.", "",
         "| Market | Rows | Baseline | Baseline CRPS | B-1.1 | T-props-1 (TabPFN) | I-props-1 (TabICLv2) | C-props-1 (CatBoost) | E-props-1 (average of the three) |", "|---|---|---|---|---|---|---|---|---|"]
    for m, d in out["markets"].items():
        c = d["crps"]
        L.append(f"| {m} | {d['n']:,} | {d['baseline']} | {c['baseline']:.3f} | {c['B-1.1']:.3f} | {c['T-props-1']:.3f} | {c['I-props-1']:.3f} | {c['C-props-1']:.3f} | {c['E-props-1']:.3f} |")
    hdr = ["| Arm | Market | Mean diff (share of comparator CRPS) | 95% interval | p | Holm | Detectable diff at 80% power (share) |", "|---|---|---|---|---|---|---|"]
    for fam, title, arms in (("H", "Family H: contender minus TabPFN (Holm over 12; a win needs reject, negative sign and a 1% lower CRPS)", ("I-props-1", "C-props-1")),
                             ("B", "Family B: contender minus Engine B-1.1 (Holm over 12)", ("I-props-1", "C-props-1"))):
        L += ["", f"## {title}", ""] + (hdr if fam != "B" else [hdr[0] + " 1% floor |", hdr[1] + "---|"])
        for a in arms:
            for m in MARKETS:
                tr = tests[(fam, a, m)]
                L.append(row(f"{a} | {m}", tr) + (f" {'met' if tr['floor_met'] else 'not met'} |" if fam == "B" else ""))
    L += ["", "## Verdict per market (the one winner rule)", "", "| Market | Displaces TabPFN | Contenders that qualified | TabPFN clearly better than |", "|---|---|---|---|"]
    for m, w in out["winners"].items():
        L.append(f"| {m} | {w['displaces_tabpfn'] or 'no: TabPFN stands'} | {', '.join(w['qualifying']) or 'none'} | {', '.join(w['tabpfn_clearly_better_than']) or 'none'} |")
    for fam, title, arms in (("G1", "Reported: each arm minus the frozen baseline (Holm over 18)", ALL[:3]), ("TB", "Reported: TabPFN minus B-1.1", ("T-props-1",)),
                             ("IC", "Reported: TabICLv2 minus CatBoost", ("I-props-1",)), ("ET", "Reported: average of the three minus TabPFN", ("E-props-1",)),
                             ("EB", "Reported: average of the three minus B-1.1", ("E-props-1",))):
        L += ["", f"## {title}", ""] + hdr
        for a in arms:
            for m in MARKETS:
                L.append(row(f"{a} | {m}", tests[(fam, a, m)]))
    L += ["", "## Coverage of the central 50 / 80 / 90% intervals (brackets: a perfect forecast)", "", "| Market | T-props-1 | I-props-1 | C-props-1 | E-props-1 |", "|---|---|---|---|---|"]
    for m, d in out["markets"].items():
        f = lambda a: " / ".join(f"{d['info'][a]['coverage'][k]:.1%} ({d['info'][a]['coverage_if_right'][k]:.1%})" for k in ("0.5", "0.8", "0.9"))
        L.append(f"| {m} | {f('T-props-1')} | {f('I-props-1')} | {f('C-props-1')} | {f('E-props-1')} |")
    L += ["", "## Reproduction (today's rebuilt warehouse vs the recorded numbers)", "", "| Market | TabPFN now | recorded | B-1.1 now | recorded (explore) | recorded (tune) | baseline now | recorded |", "|---|---|---|---|---|---|---|---|"]
    for m, r in out["reproduction"].items():
        L.append(f"| {m} | {r['T_now']:.4f} | {r['T_recorded']:.4f} | {r['B_now']:.4f} | {r['B_recorded']:.4f} | {r['B_tune_recorded']:.4f} | {r['baseline_now']:.4f} | {r['baseline_recorded']:.4f} |")
    L += ["", "## Feasibility", "", f"Wall time {out['feasibility']['wall_seconds'] / 60:.1f} min, peak memory {out['feasibility']['peak_rss_mb']:.0f} MB, CPU only. TabICL AMP setting: {out['feasibility']['tabicl_use_amp']}; "
          f"TabICL checkpoint SHA-256 {out['feasibility']['tabicl_ckpt_sha256']}; TabPFN weights match the frozen record: {out['feasibility']['tabpfn_weights_match_frozen']}; "
          f"packages tabicl {out['feasibility']['tabicl_version']}, tabpfn {out['feasibility']['tabpfn_version']}, catboost {out['feasibility']['catboost_version']}.", "",
          "| Market | TabPFN s | TabICL s (context rows) | CatBoost s | CatBoost chosen (loss, depth, trees) | NB size |", "|---|---|---|---|---|---|"]
    for m, d in out["markets"].items():
        i = d["info"]
        L.append(f"| {m} | {i['T-props-1']['seconds']:.0f} | {i['I-props-1']['seconds']:.0f} ({i['I-props-1']['context_rows']:,}) | {i['C-props-1']['seconds']:.0f} | {tuple(i['C-props-1']['choice'])} | {i['C-props-1']['size']:.2f} |")
    OUT_MD.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("placebo", "placebo-seeds", "real"), required=True)
    sys.exit({"placebo": stage_placebo, "placebo-seeds": stage_placebo_seeds, "real": stage_real}[ap.parse_args().stage]())
