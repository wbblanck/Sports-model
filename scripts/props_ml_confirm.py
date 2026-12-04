"""Confirm run for the frozen T-props-1 on 2024-2025 (docs/props_ridge_tabpfn_preregistration.md, amendment 2026-12-04 (2)).
Outcome accuracy only, no price. Per carried market, the paired CRPS difference (T-props-1 minus comparator) against (G1) the
frozen baseline and (G2) Engine B-1.1 re-forecast from its saved parameters, week-clustered bootstrap, Holm over the four
markets within each comparison, level 0.05 divided by the number of versions of T tested (this is the first). A market passes
when it rejects in both. The script refuses to run twice, with uncommitted changes, or if the frozen record no longer matches.

  python scripts/props_ml_confirm.py --run-once
"""
import json
import subprocess
import sys
import time

import numpy as np

import engine_b_tune as T
import props_ml_explore as E
import props_ml_freeze as FZ
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, scoring as S
from nflbet.engine.challenger import joint as J
from nflbet.propsml import arms as A

TEST = (2024, 2025)
RESULT, REPORT = ROOT / "data" / "backtests" / "props_tabpfn_T-props-1_confirm.json", ROOT / "docs" / "props_tabpfn_confirm.md"
VERSIONS_RUN = 1


def main() -> int:
    if "--run-once" not in sys.argv:
        print(__doc__)
        return 2
    frozen = json.loads(FZ.REC.read_text())
    same = FZ.record_of(FZ.NPZ) == {k: v for k, v in frozen.items() if k != "features_sha256_fit"}
    dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    if RESULT.exists() or not same or dirty:
        print(f"REFUSED: result exists={RESULT.exists()}, frozen record matches={same}, uncommitted changes={bool(dirty)}")
        return 1
    t0 = time.time()
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    level = 0.05 / VERSIONS_RUN
    df = T.load(TEST)
    base = json.loads((ROOT / "data" / "backtests" / "engine_baselines.json").read_text())
    P = E.frozen_b11()
    runs, _ = J.simulate(P, P["rho"], df, T.masks(df), T.SIMS, np.random.default_rng(7))
    model = A.FrozenT(FZ.NPZ)
    crps, weeks, res = {}, {}, {}
    for market in FZ.CARRIED:
        kmax = T.KMAX[market]
        rows, X, y = E.prep(df, market)
        week = (rows["season"] * 100 + rows["week"]).to_numpy()
        weeks[market] = week
        b = base["markets"][market]
        ch = b["chosen"]
        crps[(market, "baseline")] = S.crps(S.nb_cdf(BL.means(rows, market, b["constants"])[ch], b["baselines"][ch]["size"], kmax), y)
        crps[(market, "B-1.1")] = S.crps_samples(runs[market], y)
        cdf = model.cdf(market, X, kmax)
        crps[(market, "T")] = S.crps(cdf, y)
        res[market] = {"n": int(len(y)), "weeks": int(len(np.unique(week))), "baseline": ch,
                       "crps": {k: float(crps[(market, k)].mean()) for k in ("baseline", "B-1.1", "T")}, **E.summarize(cdf, y)}
        print(market, res[market]["n"], res[market]["crps"], f"[{time.time() - t0:.0f}s]", flush=True)
    tests = {c: {m: E.boot(crps[(m, "T")] - crps[(m, c)], weeks[m]) for m in FZ.CARRIED} for c in ("baseline", "B-1.1")}
    for c in tests:
        rej = E.holm({m: tests[c][m]["p"] for m in FZ.CARRIED}, level)
        for m in FZ.CARRIED:
            tests[c][m]["reject"] = bool(rej[m] and tests[c][m]["mean"] < 0)
    passed = [m for m in FZ.CARRIED if tests["baseline"][m]["reject"] and tests["B-1.1"][m]["reject"]]
    out = {"commit": head, "seasons": list(TEST), "level": level, "versions_run": VERSIONS_RUN, "frozen_record": frozen,
           "markets": res, "tests": tests, "passed": passed, "wall_seconds": time.time() - t0}
    RESULT.write_text(json.dumps(out, indent=1, default=float) + "\n")
    L = ["# T-props-1 confirm run on 2024-2025", "",
         f"Pre-registration: docs/props_ridge_tabpfn_preregistration.md (amendment 2026-12-04 (2)). Written by `scripts/props_ml_confirm.py` at commit `{head[:10]}`.",
         f"Frozen record `data/backtests/{FZ.REC.name}` matches: {same}. No price was read. Level 0.05 / {VERSIONS_RUN} version, Holm over the 4 markets in each comparison.", "",
         "| Market | Rows | Weeks | Baseline | Baseline CRPS | B-1.1 CRPS | T-props-1 CRPS | T minus baseline (95%) | Holm | T minus B-1.1 (95%) | Holm | Verdict |", "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in FZ.CARRIED:
        r, a, b2 = res[m], tests["baseline"][m], tests["B-1.1"][m]
        L.append(f"| {m} | {r['n']:,} | {r['weeks']} | {r['baseline']} | {r['crps']['baseline']:.3f} | {r['crps']['B-1.1']:.3f} | {r['crps']['T']:.3f} | "
                 f"{a['mean']:+.3f} ({a['lo']:+.3f} to {a['hi']:+.3f}) | {'reject' if a['reject'] else 'no'} | {b2['mean']:+.3f} ({b2['lo']:+.3f} to {b2['hi']:+.3f}) | "
                 f"{'reject' if b2['reject'] else 'no'} | **{'PASS' if m in passed else 'FAIL'}** |")
    L += ["", "| Market | Central 50% covers (if right) | 80% | 90% |", "|---|---|---|---|"]
    for m in FZ.CARRIED:
        c, i = res[m]["coverage"], res[m]["coverage_if_right"]
        L.append(f"| {m} | {c['0.5']:.1%} ({i['0.5']:.1%}) | {c['0.8']:.1%} ({i['0.8']:.1%}) | {c['0.9']:.1%} ({i['0.9']:.1%}) |")
    L += ["", f"Passed {len(passed)} of {len(FZ.CARRIED)} markets: {', '.join(passed) if passed else 'none'}. A market passes when T-props-1 beats both the frozen baseline and Engine B-1.1 (Holm, level {level})."]
    REPORT.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
