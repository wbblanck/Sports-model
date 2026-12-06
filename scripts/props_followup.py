"""Follow-up to the bake-off (docs/props_followup_preregistration.md): fit noise, seed-averaged TabPFN (T5) and TabICLv2 (I5), their
average (TI) and CatBoost with a wider grid and size-by-forecast spread (C2). Fit 2018-2021, scored on 2022-2023 only; no 2024+ outcome, no price.

  python scripts/props_followup.py --stage placebo   C2 only, three shuffles; writes data/backtests/props_followup_placebo.json
  python scripts/props_followup.py --stage real      refuses unless the placebo passed, if a result exists, or if the tree is dirty
Writes docs/props_followup.md and data/backtests/props_followup.json. Per-market, per-seed CDFs are cached in data/cache/followup/ (and the
bake-off's seed-0 / seed-42 CDFs are reused from data/cache/bakeoff/), so an interrupted run resumes without changing a number.
"""
import argparse
import json
import resource
import subprocess
import sys
import time
from statistics import NormalDist

import numpy as np

import engine_b_tune as T
import props_ml_explore as X
import props_bakeoff as PB
from nflbet.config import ROOT
from nflbet.engine import scoring as S
from nflbet.engine.challenger import joint as J
from nflbet.propsml import bakeoff as K, followup as F

BT = ROOT / "data" / "backtests"
CACHE, BAKE = ROOT / "data" / "cache" / "followup", ROOT / "data" / "cache" / "bakeoff"
OUT_JSON, OUT_MD, PLACEBO_JSON = BT / "props_followup.json", ROOT / "docs" / "props_followup.md", BT / "props_followup_placebo.json"
MARKETS = ["pass_att", "pass_yds", "rush_att", "rush_yds"]
SEEDS = F.SEEDS
I_SEED = {0: 42, 1: 1, 2: 2, 3: 3, 4: 4}                 # TabICLv2's own default is 42; seed 0 is the bake-off run
CONTENDERS = ("I5", "TI", "C2")
FLOOR, FAMILY = 0.01, 12


def guard(real: bool) -> None:
    dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if dirty:
        sys.exit("refusing to run with uncommitted changes:\n" + dirty)
    if real:
        if OUT_JSON.exists():
            sys.exit(f"{OUT_JSON} exists: the follow-up is run once")
        if not PLACEBO_JSON.exists() or not json.loads(PLACEBO_JSON.read_text())["passed"]:
            sys.exit("the placebo stage must have run and passed first")


def cdf_cached(name: str, fn):
    CACHE.mkdir(parents=True, exist_ok=True)
    p, js = CACHE / f"{name}.npy", CACHE / f"{name}.json"
    if p.exists():
        return np.load(p), json.loads(js.read_text()) if js.exists() else {}
    cdf, info = fn()
    np.save(p, cdf)
    js.write_text(json.dumps(info, default=float))
    return cdf, info


def stage_placebo() -> int:
    guard(False)
    fit, tune, base = PB.load_all()
    res = {}
    for market in MARKETS:
        kmax = T.KMAX[market]
        rows, Xt, y = X.prep(tune, market)
        frows, Xf, yf = X.prep(fit, market)
        week = (rows["season"] * 100 + rows["week"]).to_numpy()
        seasons = frows["season"].to_numpy()
        ce = S.crps(np.tile(np.array([(yf <= k).mean() for k in range(kmax + 1)]), (len(y), 1)), y)
        res[market] = {"empirical_marginal_crps": float(ce.mean()), "shuffles": {}}
        for seed in (5, 11, 12):
            rng = np.random.default_rng(seed)
            ys = yf.copy()
            for s in np.unique(seasons):
                ix = np.flatnonzero(seasons == s)
                ys[ix] = rng.permutation(ys[ix])
            t = time.time()
            cdf = F.CatBoostNB2().fit(Xf, ys, seasons).cdf(Xt, kmax)
            d = X.boot(S.crps(cdf, y) - ce, week)
            d["beats_marginal"] = bool(d["hi"] < 0 and d["mean"] <= -FLOOR * float(ce.mean()))
            res[market]["shuffles"][str(seed)] = d
            print(f"placebo {market} shuffle {seed}: vs feature-free marginal {d['mean']:+.3f} ({d['mean'] / ce.mean():+.2%}) [{d['lo']:+.3f}, {d['hi']:+.3f}]  {time.time() - t:.0f}s", flush=True)
    passed = not any(v["beats_marginal"] for m in res.values() for v in m["shuffles"].values())
    PLACEBO_JSON.write_text(json.dumps({"passed": passed, "markets": res}, indent=1, default=float) + "\n")
    print("placebo passed" if passed else "PLACEBO FAILED: stop")
    return 0 if passed else 1


def stage_real() -> int:
    guard(True)
    t0 = time.time()
    fit, tune, base = PB.load_all()
    P = X.frozen_b11()
    runs, _ = J.simulate(P, P["rho"], tune, T.masks(tune), T.SIMS, np.random.default_rng(7))
    cdfs, crps, weeks, info, sizes = {}, {}, {}, {}, {}
    for market in MARKETS:
        kmax = T.KMAX[market]
        rows, Xt, y = X.prep(tune, market)
        frows, Xf, yf = X.prep(fit, market)
        week = (rows["season"] * 100 + rows["week"]).to_numpy()
        seasons = frows["season"].to_numpy()
        weeks[market], sizes[market] = week, (len(y), int(len(np.unique(week))))
        cdf_b, ch = PB.baseline_cdf(rows, market, base, kmax)
        crps[(market, "baseline")], crps[(market, "B-1.1")] = S.crps(cdf_b, y), S.crps_samples(runs[market], y)
        # C2: choose once (seed 0), then fit five seeds
        CACHE.mkdir(parents=True, exist_ok=True)
        cj = CACHE / f"C2_{market}_choice.json"
        if cj.exists():
            choice = tuple(json.loads(cj.read_text()))
            choice = (choice[0], int(choice[1]), int(choice[2]), float(choice[3]))
        else:
            choice = F.CatBoostNB2().select(Xf, yf, seasons)
            cj.write_text(json.dumps(list(choice)))
        info[(market, "C2")] = {"choice": list(choice)}
        for s in SEEDS:
            def c2():
                t = time.time()
                m = F.CatBoostNB2().fit(Xf, yf, seasons, seed=s, choice=choice)
                return m.cdf(Xt, kmax), {"sizes": list(m.sizes), "cuts": list(m.cuts), "seconds": time.time() - t}
            cdfs[(market, "C", s)], _ = cdf_cached(f"C2_{market}_{s}", c2)

            def tp():
                t = time.time()
                m = F.tabpfn(s)
                m.fit(Xf, yf)
                return m.cdf(Xt, kmax), {"seconds": time.time() - t}
            if s == 0:
                cdfs[(market, "T", 0)] = np.load(BAKE / f"real_{market}_T-props-1_cdf.npy")
            else:
                cdfs[(market, "T", s)], _ = cdf_cached(f"T_{market}_{s}", tp)

            def ic():
                t = time.time()
                m = K.TabICLDist(random_state=I_SEED[s])
                m.fit(Xf, yf)
                return m.cdf(Xt, kmax), {"seconds": time.time() - t}
            if s == 0:
                cdfs[(market, "I", 0)] = np.load(BAKE / f"real_{market}_I-props-1_cdf.npy")
            else:
                cdfs[(market, "I", s)], _ = cdf_cached(f"I_{market}_{s}", ic)
            print(f"{market} seed {s} done  [{time.time() - t0:.0f}s]", flush=True)
        for m_ in ("T", "I", "C"):
            for s in SEEDS:
                crps[(market, f"{m_}_{s}")] = S.crps(cdfs[(market, m_, s)], y)
        for s in SEEDS:
            crps[(market, f"TI_{s}")] = S.crps(F.seed_average([cdfs[(market, "T", s)], cdfs[(market, "I", s)]]), y)
        T5 = F.seed_average([cdfs[(market, "T", s)] for s in SEEDS])
        I5 = F.seed_average([cdfs[(market, "I", s)] for s in SEEDS])
        crps[(market, "T5")], crps[(market, "I5")] = S.crps(T5, y), S.crps(I5, y)
        crps[(market, "TI")] = S.crps(F.seed_average([T5, I5]), y)
        crps[(market, "C2")] = S.crps(F.seed_average([cdfs[(market, "C", s)] for s in SEEDS]), y)
        del T5, I5
    del runs, cdfs
    mean = lambda m, a: float(crps[(m, a)].mean())

    # fit noise
    noise = {}
    for m in MARKETS:
        noise[m] = {}
        for tag, avg in (("T", "T5"), ("I", "I5"), ("C", "C2")):
            single = [mean(m, f"{tag}_{s}") for s in SEEDS]
            noise[m][tag] = {"single": single, "sd_pct": float(np.std(single, ddof=1) / np.mean(single)), "average": mean(m, avg),
                             "average_vs_mean_single_pct": float(mean(m, avg) / np.mean(single) - 1)}
        single = [mean(m, f"TI_{s}") for s in SEEDS]
        noise[m]["TI"] = {"single": single, "sd_pct": float(np.std(single, ddof=1) / np.mean(single)), "average": mean(m, "TI"),
                          "average_vs_mean_single_pct": float(mean(m, "TI") / np.mean(single) - 1)}

    tests = {}
    for m in MARKETS:
        for a in CONTENDERS:
            tests[("H", a, m)] = X.boot(crps[(m, a)] - crps[(m, "T5")], weeks[m])
            tests[("B", a, m)] = X.boot(crps[(m, a)] - crps[(m, "B-1.1")], weeks[m])
        tests[("TB", "T5", m)] = X.boot(crps[(m, "T5")] - crps[(m, "B-1.1")], weeks[m])
        tests[("IT", "I5", m)] = X.boot(crps[(m, "I5")] - crps[(m, "T5")], weeks[m])
    z = NormalDist().inv_cdf
    first = 0.05 / FAMILY
    for fam, arms in (("H", CONTENDERS), ("B", CONTENDERS), ("TB", ("T5",)), ("IT", ("I5",))):
        comp = {"H": "T5", "B": "B-1.1", "TB": "B-1.1", "IT": "T5"}[fam]
        rej = X.holm({(a, m): tests[(fam, a, m)]["p"] for a in arms for m in MARKETS})
        for a in arms:
            for m in MARKETS:
                tr = tests[(fam, a, m)]
                tr.update({"holm_reject": bool(rej[(a, m)]), "better": bool(rej[(a, m)] and tr["mean"] < 0), "worse": bool(rej[(a, m)] and tr["mean"] > 0),
                           "pct_of_comparator": tr["mean"] / mean(m, comp), "floor_met": bool(tr["mean"] <= -FLOOR * mean(m, comp)),
                           "mde": (z(1 - first / 2) + z(0.8)) * tr["se"]})
                tr["mde_pct"] = tr["mde"] / mean(m, comp)

    seedtag = {"I5": "I", "TI": "TI", "C2": "C"}
    winners = {}
    for m in MARKETS:
        q, detail = [], {}
        for a in CONTENDERS:
            h, b = tests[("H", a, m)], tests[("B", a, m)]
            pairs = [mean(m, f"{seedtag[a]}_{s}") - mean(m, f"T_{s}") for s in SEEDS]
            c3 = all(d < 0 for d in pairs)
            detail[a] = {"H_better_and_floor": bool(h["better"] and h["floor_met"]), "B_better": bool(b["better"]), "all_five_seed_pairs_better": bool(c3), "pair_diffs": pairs}
            if h["better"] and h["floor_met"] and b["better"] and c3:
                q.append(a)
        winners[m] = {"displaces_tabpfn": min(q, key=lambda a: mean(m, a)) if q else None, "qualifying": q, "detail": detail}

    rec = json.loads((BT / "props_bakeoff.json").read_text())["markets"]
    repro = {m: {"T0_now": mean(m, "T_0"), "T_bakeoff": rec[m]["crps"]["T-props-1"], "I0_now": mean(m, "I_0"), "I_bakeoff": rec[m]["crps"]["I-props-1"],
                 "B_now": mean(m, "B-1.1"), "B_bakeoff": rec[m]["crps"]["B-1.1"], "baseline_now": mean(m, "baseline"), "baseline_bakeoff": rec[m]["crps"]["baseline"]} for m in MARKETS}
    out = {"tests": {"|".join(k): v for k, v in tests.items()}, "winners": winners, "noise": noise, "reproduction": repro,
           "markets": {m: {"n": sizes[m][0], "weeks": sizes[m][1], "crps": {a: mean(m, a) for a in ("baseline", "B-1.1", "T5", "I5", "TI", "C2")},
                           "C2": info[(m, "C2")]} for m in MARKETS},
           "wall_seconds": time.time() - t0, "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, "family": FAMILY, "floor": FLOOR}
    OUT_JSON.write_text(json.dumps(out, indent=1, default=float) + "\n")
    write_report(out, tests)
    return 0


def row(label, tr):
    return (f"| {label} | {tr['mean']:+.3f} ({tr['pct_of_comparator']:+.1%}) | {tr['lo']:+.3f} to {tr['hi']:+.3f} | {tr['p']:.4f} | "
            f"{'**reject**' if tr['holm_reject'] else 'no'} | {tr['mde']:.3f} ({tr['mde_pct']:.1%}){'' if tr['mde_pct'] <= FLOOR else ' underpowered for 1%'} |")


def write_report(out, tests):
    names = {"T5": "TabPFN, 5 seeds", "I5": "TabICLv2, 5 seeds", "TI": "average of the two", "C2": "CatBoost, fairer"}
    L = ["# Follow-up: fit noise, seed averaging, TabPFN + TabICLv2 average, fairer CatBoost", "",
         "Pre-registration: docs/props_followup_preregistration.md. Written by `scripts/props_followup.py --stage real`. Fitted on 2018-2021, scored on 2022-2023",
         "only (exploration seasons, already read by the bake-off: everything here is a hypothesis). No 2024+ outcome and no price was read. CRPS in the stat's own units, lower is better.", "",
         "| Market | Rows | Baseline | B-1.1 | T5 (TabPFN x5) | I5 (TabICLv2 x5) | TI (average of T5 and I5) | C2 (CatBoost, fairer) |", "|---|---|---|---|---|---|---|---|"]
    for m, d in out["markets"].items():
        c = d["crps"]
        L.append(f"| {m} | {d['n']:,} | {c['baseline']:.3f} | {c['B-1.1']:.3f} | {c['T5']:.3f} | {c['I5']:.3f} | {c['TI']:.3f} | {c['C2']:.3f} |")
    L += ["", "## Question 1: fit noise (SD of mean CRPS across the five seeds, as a share of CRPS) and what averaging does", "",
          "| Market | Model | Five single-seed scores | SD across seeds | Seed average | Average vs mean of singles |", "|---|---|---|---|---|---|"]
    for m, d in out["noise"].items():
        for tag, nm in (("T", "TabPFN"), ("I", "TabICLv2"), ("C", "CatBoost fairer"), ("TI", "average of the two")):
            v = d[tag]
            L.append(f"| {m} | {nm} | {', '.join(f'{x:.3f}' for x in v['single'])} | {v['sd_pct']:.2%} | {v['average']:.3f} | {v['average_vs_mean_single_pct']:+.2%} |")
    hdr = ["| Arm | Market | Mean diff (share of comparator CRPS) | 95% interval | p | Holm | Detectable diff at 80% power (share) |", "|---|---|---|---|---|---|---|"]
    for fam, title in (("H", "Family H: contender minus T5 (Holm over 12)"), ("B", "Family B: contender minus Engine B-1.1 (Holm over 12)")):
        L += ["", f"## {title}", ""] + hdr
        for a in CONTENDERS:
            for m in out["markets"]:
                L.append(row(f"{a} ({names[a]}) | {m}", tests[(fam, a, m)]))
    L += ["", "## Verdict per market (the one winner rule; condition 3 = better than TabPFN in all five seed-matched pairs)", "",
          "| Market | Displaces TabPFN | I5 (H+floor / B / 5 pairs) | TI (H+floor / B / 5 pairs) | C2 (H+floor / B / 5 pairs) |", "|---|---|---|---|---|"]
    for m, w in out["winners"].items():
        f = lambda a: " / ".join("yes" if w["detail"][a][k] else "no" for k in ("H_better_and_floor", "B_better", "all_five_seed_pairs_better"))
        L.append(f"| {m} | {w['displaces_tabpfn'] or 'no: TabPFN stands'} | {f('I5')} | {f('TI')} | {f('C2')} |")
    for fam, title, a in (("TB", "Reported: T5 minus B-1.1", "T5"), ("IT", "Reported: I5 minus T5", "I5")):
        L += ["", f"## {title}", ""] + hdr
        for m in out["markets"]:
            L.append(row(f"{a} | {m}", tests[(fam, a, m)]))
    L += ["", "## C2 settings", "", "| Market | Chosen (loss, depth, trees, L2) | NB sizes by third of predicted mean (seed 0 fit) |", "|---|---|---|"]
    for m, d in out["markets"].items():
        L.append(f"| {m} | {tuple(d['C2']['choice'])} | see JSON |")
    L += ["", "## Reproduction (this run's seed-0 scores against the bake-off)", "", "| Market | T seed 0 | bake-off | I seed 42 | bake-off | B-1.1 now | bake-off | baseline now | bake-off |", "|---|---|---|---|---|---|---|---|---|"]
    for m, r in out["reproduction"].items():
        L.append(f"| {m} | {r['T0_now']:.4f} | {r['T_bakeoff']:.4f} | {r['I0_now']:.4f} | {r['I_bakeoff']:.4f} | {r['B_now']:.4f} | {r['B_bakeoff']:.4f} | {r['baseline_now']:.4f} | {r['baseline_bakeoff']:.4f} |")
    L += ["", f"Peak memory {out['peak_rss_mb']:.0f} MB, CPU only."]
    OUT_MD.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=("placebo", "real"), required=True)
    sys.exit({"placebo": stage_placebo, "real": stage_real}[ap.parse_args().stage]())
