"""Confirm run for the frozen T-props-2 on 2024-2025 weeks 2-18 (docs/props_tabpfn_b12_preregistration.md, amendment 2026-12-10).
Outcome accuracy only, no price. Gate on the carried markets: paired CRPS difference of T-props-2 against (G1) the frozen baseline
and (G2) Engine B-1.2 re-forecast from its saved parameters; week-clustered bootstrap, Holm over the carried markets within each
comparison, level 0.05 / 2 (second confirmed version of T). Reported, not gated: all six markets against B-1.2.
Refuses to run twice, with uncommitted changes, or if the frozen record no longer matches.

  python scripts/props_tb12_confirm.py --run-once
"""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
import json
import subprocess
import sys
import time

import numpy as np

import engine_b_tune as T
import props_ml_explore as E
import props_tb12_explore as X12
import props_tb12_freeze as FZ
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, scoring as S
from nflbet.engine.challenger import joint as J
from nflbet.propsml import arms as A, b12 as B

TEST = (2024, 2025)
RESULT, REPORT = ROOT / "data" / "backtests" / "props_tabpfn_T-props-2_confirm.json", ROOT / "docs" / "props_tabpfn_b12_confirm.md"
LEVEL = 0.05 / 2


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
    df = T.load(TEST)
    base = json.loads((ROOT / "data" / "backtests" / "engine_baselines.json").read_text())
    P = X12.frozen_b12()
    runs, _ = J.simulate(P, P["rho"], df, X12.masks_from_week2(df), T.SIMS, np.random.default_rng(7))
    recorded = json.loads((ROOT / "data" / "backtests" / "engine_test_s_B-1.2.json").read_text())["markets"]
    model = A.FrozenT(FZ.NPZ)
    crps, weeks, res = {}, {}, {}
    for market in FZ.MARKETS:
        kmax = T.KMAX[market]
        rows, Xm, y = B.prep(df, market)
        week = (rows["season"] * 100 + rows["week"]).to_numpy()
        weeks[market] = week
        b = base["markets"][market]
        ch = b["chosen"]
        crps[(market, "baseline")] = S.crps(S.nb_cdf(BL.means(rows, market, b["constants"])[ch], b["baselines"][ch]["size"], kmax), y)
        crps[(market, "B-1.2")] = S.crps_samples(runs[market], y)
        cdf = model.cdf(market, Xm, kmax)
        crps[(market, "T")] = S.crps(cdf, y)
        res[market] = {"n": int(len(y)), "weeks": int(len(np.unique(week))), "baseline": ch, "recorded_test_s_b12_crps": recorded[market]["engine_crps"],
                       "crps": {k: float(crps[(market, k)].mean()) for k in ("baseline", "B-1.2", "T")}, **E.summarize(cdf, y)}
        print(market, res[market]["n"], res[market]["crps"], f"[{time.time() - t0:.0f}s]", flush=True)
    tests = {c: {m: E.boot(crps[(m, "T")] - crps[(m, c)], weeks[m]) for m in FZ.MARKETS} for c in ("baseline", "B-1.2")}
    for c in tests:
        rej = E.holm({m: tests[c][m]["p"] for m in FZ.CARRIED}, LEVEL)
        for m in FZ.MARKETS:
            tests[c][m]["gated"] = m in FZ.CARRIED
            tests[c][m]["reject"] = bool(m in FZ.CARRIED and rej[m] and tests[c][m]["mean"] < 0)
    passed = [m for m in FZ.CARRIED if tests["baseline"][m]["reject"] and tests["B-1.2"][m]["reject"]]
    out = {"commit": head, "seasons": list(TEST), "level": LEVEL, "frozen_record": frozen, "markets": res, "tests": tests, "passed": passed,
           "wall_seconds": time.time() - t0}
    RESULT.write_text(json.dumps(out, indent=1, default=float) + "\n")
    L = ["# T-props-2 confirm run on 2024-2025 weeks 2-18", "",
         f"Pre-registration: docs/props_tabpfn_b12_preregistration.md (amendment 2026-12-10). Written by `scripts/props_tb12_confirm.py` at commit `{head[:10]}`.",
         f"Frozen record `data/backtests/{FZ.REC.name}` matches: {same}. No price was read. Gate on {', '.join(FZ.CARRIED)} only: Holm over 3 within each comparison at level {LEVEL}.", "",
         "| Market | Gated | Rows | Weeks | Baseline | Baseline CRPS | B-1.2 CRPS (recorded Test S, weeks 1-18) | T-props-2 CRPS | T minus baseline (95%) | Holm | T minus B-1.2 (95%) | Holm | Verdict |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in FZ.MARKETS:
        r, a, b2 = res[m], tests["baseline"][m], tests["B-1.2"][m]
        verdict = ("**PASS**" if m in passed else "**FAIL**") if m in FZ.CARRIED else ("T better (reported)" if b2["hi"] < 0 else "B-1.2 better (reported)" if b2["lo"] > 0 else "level (reported)")
        L.append(f"| {m} | {'yes' if m in FZ.CARRIED else 'no'} | {r['n']:,} | {r['weeks']} | {r['baseline']} | {r['crps']['baseline']:.3f} | {r['crps']['B-1.2']:.3f} ({r['recorded_test_s_b12_crps']:.3f}) | {r['crps']['T']:.3f} | "
                 f"{a['mean']:+.3f} ({a['lo']:+.3f} to {a['hi']:+.3f}) | {'reject' if a['reject'] else 'no' if a['gated'] else 'n/a'} | {b2['mean']:+.3f} ({b2['lo']:+.3f} to {b2['hi']:+.3f}) | "
                 f"{'reject' if b2['reject'] else 'no' if b2['gated'] else 'n/a'} | {verdict} |")
    L += ["", "| Market | Central 50% covers (if right) | 80% | 90% |", "|---|---|---|---|"]
    for m in FZ.MARKETS:
        c, i = res[m]["coverage"], res[m]["coverage_if_right"]
        L.append(f"| {m} | {c['0.5']:.1%} ({i['0.5']:.1%}) | {c['0.8']:.1%} ({i['0.8']:.1%}) | {c['0.9']:.1%} ({i['0.9']:.1%}) |")
    L += ["", f"Passed {len(passed)} of {len(FZ.CARRIED)} gated markets: {', '.join(passed) if passed else 'none'}."]
    REPORT.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
