"""Confirm run for I-props-1 (TabICLv2, rec_yds) on 2024-2025 (docs/props_ticl_confirm_preregistration.md). Outcome accuracy only, no price.

  python scripts/props_ticl_confirm.py --check     known answer on 2022-23 rows (no 2024-25 outcome read); must pass before --run-once
  python scripts/props_ticl_confirm.py --run-once  the one confirm run

PASS = I-props-1 beats the frozen baseline and Engine B-1.1 on rec_yds (CRPS, week-clustered bootstrap, two-sided p <= 0.05, mean < 0, both).
Refuses with uncommitted changes, if the result exists, if the frozen record does not match, or if --check has not passed on this commit.
"""
import json
import subprocess
import sys
import time
from statistics import NormalDist

import numpy as np

import engine_b_tune as T
import props_ml_explore as E
import props_ml_freeze_i as FZI
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, scoring as S
from nflbet.engine.challenger import joint as J
from nflbet.propsml import bakeoff as K

MARKET, TEST, CHECK_SEASONS, CHECK_ROWS = "rec_yds", (2024, 2025), (2022, 2023), 300
RESULT, REPORT = ROOT / "data" / "backtests" / "props_tabicl_I-props-1_confirm.json", ROOT / "docs" / "props_ticl_confirm.md"
CHECKED = ROOT / "data" / "backtests" / "props_tabicl_I-props-1_check.json"
CACHE = ROOT / "data" / "cache" / "bakeoff" / "real_rec_yds_I-props-1_cdf.npy"


def head() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()


def frozen_ok() -> bool:
    frozen = json.loads(FZI.REC.read_text())
    return FZI.record_of(FZI.NPZ) == {k: v for k, v in frozen.items() if k != "features_sha256_fit"}


def check() -> int:
    """Frozen I-props-1 on the first rows of the 2022-23 sample must reproduce the cached bake-off CDFs for the same rows."""
    if not frozen_ok() or not CACHE.exists():
        print(f"REFUSED: frozen record matches={frozen_ok()}, cached bake-off CDFs present={CACHE.exists()}")
        return 1
    df = T.load(CHECK_SEASONS)
    rows, X, y = E.prep(df, MARKET)
    cached = np.load(CACHE)
    assert len(cached) == len(y), (len(cached), len(y))
    cdf = K.FrozenI(FZI.NPZ).cdf(MARKET, X[:CHECK_ROWS], T.KMAX[MARKET])
    diff = float(np.abs(cdf - cached[:CHECK_ROWS]).max())
    ok = diff <= 1e-6
    CHECKED.write_text(json.dumps({"commit": head(), "rows": CHECK_ROWS, "max_abs_diff": diff, "passed": ok}, indent=1) + "\n")
    print(f"known-answer check: max |CDF difference| over {CHECK_ROWS} rows = {diff:.2e} -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def main() -> int:
    if "--check" in sys.argv:
        return check()
    if "--run-once" not in sys.argv:
        print(__doc__)
        return 2
    dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    chk = json.loads(CHECKED.read_text()) if CHECKED.exists() else {}
    if RESULT.exists() or not frozen_ok() or dirty or not chk.get("passed"):
        print(f"REFUSED: result exists={RESULT.exists()}, frozen record matches={frozen_ok()}, uncommitted changes={bool(dirty)}, check passed={bool(chk.get('passed'))}")
        return 1
    t0 = time.time()
    commit = head()
    df = T.load(TEST)
    base = json.loads((ROOT / "data" / "backtests" / "engine_baselines.json").read_text())["markets"][MARKET]
    P = E.frozen_b11()
    runs, _ = J.simulate(P, P["rho"], df, T.masks(df), T.SIMS, np.random.default_rng(7))
    rows, X, y = E.prep(df, MARKET)
    week = (rows["season"] * 100 + rows["week"]).to_numpy()
    kmax, ch = T.KMAX[MARKET], base["chosen"]
    crps = {"baseline": S.crps(S.nb_cdf(BL.means(rows, MARKET, base["constants"])[ch], base["baselines"][ch]["size"], kmax), y),
            "B-1.1": S.crps_samples(runs[MARKET], y)}
    cdf = K.FrozenI(FZI.NPZ).cdf(MARKET, X, kmax)
    crps["I"] = S.crps(cdf, y)
    z = NormalDist().inv_cdf
    tests = {}
    for c in ("baseline", "B-1.1"):
        t = E.boot(crps["I"] - crps[c], week)
        t["reject"] = bool(t["p"] <= 0.05 and t["mean"] < 0)
        t["mde_80"] = float((z(0.975) + z(0.8)) * t["se"])
        tests[c] = t
    passed = tests["baseline"]["reject"] and tests["B-1.1"]["reject"]
    res = {"n": int(len(y)), "weeks": int(len(np.unique(week))), "baseline": ch, "crps": {k: float(v.mean()) for k, v in crps.items()}, **E.summarize(cdf, y)}
    out = {"commit": commit, "seasons": list(TEST), "market": MARKET, "frozen_record": json.loads(FZI.REC.read_text()), "check": chk,
           "result": res, "tests": tests, "passed": bool(passed), "wall_seconds": time.time() - t0}
    RESULT.write_text(json.dumps(out, indent=1, default=float) + "\n")
    L = ["# I-props-1 (TabICLv2) confirm run on 2024-2025, receiving yards", "",
         f"Pre-registration: docs/props_ticl_confirm_preregistration.md. Written by `scripts/props_ticl_confirm.py` at commit `{commit[:10]}`. "
         f"Frozen record matches: {frozen_ok()}. Known-answer check passed (max CDF difference {chk['max_abs_diff']:.1e}). No price was read.", "",
         "| Rows | Weeks | Baseline | Baseline CRPS | B-1.1 CRPS | I-props-1 CRPS | I minus baseline (95%) | p | I minus B-1.1 (95%) | p | Detectable (80%) vs baseline / B-1.1 | Verdict |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    a, b = tests["baseline"], tests["B-1.1"]
    L.append(f"| {res['n']:,} | {res['weeks']} | {ch} | {res['crps']['baseline']:.3f} | {res['crps']['B-1.1']:.3f} | {res['crps']['I']:.3f} | "
             f"{a['mean']:+.3f} ({a['lo']:+.3f} to {a['hi']:+.3f}) | {a['p']:.4f} | {b['mean']:+.3f} ({b['lo']:+.3f} to {b['hi']:+.3f}) | {b['p']:.4f} | "
             f"{a['mde_80']:.3f} / {b['mde_80']:.3f} | **{'PASS' if passed else 'NOT A PASS'}** |")
    c, i = res["coverage"], res["coverage_if_right"]
    L += ["", "| Central 50% covers (if right) | 80% | 90% |", "|---|---|---|",
          f"| {c['0.5']:.1%} ({i['0.5']:.1%}) | {c['0.8']:.1%} ({i['0.8']:.1%}) | {c['0.9']:.1%} ({i['0.9']:.1%}) |", "",
          "PASS needs I-props-1 below both the frozen baseline and Engine B-1.1 with p <= 0.05 each. Anything else is not a pass and, per the pre-registration, rec_yds is then tracked as Engine B-1.1."]
    REPORT.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
