"""T-props-2 exploration (docs/props_tabpfn_b12_preregistration.md): TabPFN on Engine B-1.2's list-share inputs, fit 2018-2021,
scored on 2022-2023 only against the frozen baselines (G1) and Engine B-1.2 from its saved parameters (G2). No 2024+ outcome, no
price. Writes docs/props_tabpfn_b12_explore.md and data/backtests/props_tabpfn_b12_explore.json.

  python scripts/props_tb12_explore.py [--placebo]
"""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
import gzip
import hashlib
import json
import pickle
import resource
import sys
import time
from statistics import NormalDist

import numpy as np
import polars as pl

import engine_b_tune as T
import props_ml_explore as E
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, scoring as S
from nflbet.engine.challenger import design as D, joint as J, model as M
from nflbet.propsml import arms as A, b12 as B

OUT_JSON, OUT_MD = ROOT / "data" / "backtests" / "props_tabpfn_b12_explore.json", ROOT / "docs" / "props_tabpfn_b12_explore.md"
MARKETS = list(BL.MARKETS)


def frozen_b12() -> dict:
    sha = json.loads((ROOT / "data" / "backtests" / "engine_params_sha256.json").read_text())
    name = "engine_B-1.2_params.pkl.gz"
    path = ROOT / "data" / "backtests" / name
    assert M.VERSION == "B-1.2" and hashlib.sha256(path.read_bytes()).hexdigest() == sha[name], "saved B-1.2 parameters do not match their record"
    with gzip.open(path, "rb") as f:          # our own file, hash-checked above
        return pickle.load(f)["P"]


def masks_from_week2(frame: pl.DataFrame) -> dict:
    return {m: B.sample_mask(frame, m) for m in BL.MARKETS}


def leak_check(frame: pl.DataFrame) -> dict:
    """Validation 2: the stored list share equals the share rebuilt from the list alone, and rebuilding it without the `played`
    column (and with the outcome columns dropped) changes nothing."""
    a = B.share_from_list_only(frame)
    no_played = D.list_share(frame.drop([c for c in ("played", *T.OUTCOMES) if c in frame.columns]).drop([c for c in frame.columns if c.startswith("list_share_")]))
    out = {}
    for v in D.LIST_MARKET:
        c = f"list_share_{v}"
        x = frame[c].to_numpy()
        out[v] = {"rows": int(len(x)), "max_abs_vs_list_only": float(np.nanmax(np.abs(x - a[c].to_numpy()))),
                  "max_abs_without_played_column": float(np.nanmax(np.abs(x - no_played[c].to_numpy()))),
                  "nan_mismatch": int((np.isnan(x) != np.isnan(a[c].to_numpy())).sum())}
    return out


def main() -> int:
    placebo = "--placebo" in sys.argv
    t0 = time.time()
    fit, tune = T.load(T.FIT), T.load(T.TUNE)
    leak = leak_check(tune)
    print("leak check", leak, flush=True)
    assert all(v["max_abs_vs_list_only"] < 1e-9 and v["max_abs_without_played_column"] < 1e-9 and v["nan_mismatch"] == 0 for v in leak.values())
    base = json.loads((ROOT / "data" / "backtests" / "engine_baselines.json").read_text())
    P = frozen_b12()
    runs, _ = J.simulate(P, P["rho"], tune, masks_from_week2(tune), T.SIMS, np.random.default_rng(7))
    tabpfn = A.TabPFNDist()
    res, crps, weeks = {}, {}, {}
    for market in MARKETS:
        kmax = T.KMAX[market]
        rows, X, y = B.prep(tune, market)
        frows, Xf, yf = B.prep(fit, market)
        week = (rows["season"] * 100 + rows["week"]).to_numpy()
        weeks[market] = week
        b = base["markets"][market]
        ch = b["chosen"]
        crps[(market, "baseline")] = S.crps(S.nb_cdf(BL.means(rows, market, b["constants"])[ch], b["baselines"][ch]["size"], kmax), y)
        crps[(market, "B-1.2")] = S.crps_samples(runs[market], y)
        t = time.time()
        tabpfn.fit(Xf, yf)
        cdf = tabpfn.cdf(X, kmax)
        crps[(market, "T-props-2")] = S.crps(cdf, y)
        info = {"context_rows": int(len(tabpfn.ctx)), "fit_rows_available": int(len(yf)), "seconds": time.time() - t}
        res[market] = {"n": int(len(y)), "weeks": int(len(np.unique(week))), "baseline": ch,
                       "crps": {k: float(crps[(market, k)].mean()) for k in ("baseline", "B-1.2", "T-props-2")}, **info, **E.summarize(cdf, y)}
        if placebo:
            rng = np.random.default_rng(5)
            ys = yf.copy()
            for s in np.unique(frows["season"].to_numpy()):
                ix = np.flatnonzero(frows["season"].to_numpy() == s)
                ys[ix] = rng.permutation(ys[ix])
            tabpfn.fit(Xf, ys)
            crps[(market, "placebo")] = S.crps(tabpfn.cdf(X, kmax), y)
        print(f"{market}: n={len(y)} crps " + " ".join(f"{k}={v:.3f}" for k, v in res[market]["crps"].items()) + f"  [{time.time() - t0:.0f}s]", flush=True)
    tests = {c: {m: E.boot(crps[(m, "T-props-2")] - crps[(m, c)], weeks[m]) for m in MARKETS} for c in ("baseline", "B-1.2")}
    z = NormalDist().inv_cdf
    for c in tests:
        rej = E.holm({m: tests[c][m]["p"] for m in MARKETS})
        for m in MARKETS:
            tr = tests[c][m]
            gain = res[m]["crps"]["baseline"] - res[m]["crps"]["B-1.2"]
            mde = (z(1 - 0.05 / len(MARKETS) / 2) + z(0.8)) * tr["se"]
            tr.update({"holm_reject": bool(rej[m] and tr["mean"] < 0), "mde": mde, "mde_share_of_b12_gain": (mde / gain if gain > 0 else None)})
    carried = [m for m in MARKETS if tests["baseline"][m]["holm_reject"] and tests["B-1.2"][m]["holm_reject"]]
    plc = {m: E.boot(crps[(m, "placebo")] - crps[(m, "baseline")], weeks[m]) for m in MARKETS} if placebo else None
    out = {"leak_check": leak, "tests": tests, "carried": carried, "markets": res, "placebo": plc, "boot": E.BOOT, "seed": E.SEED,
           "wall_seconds": time.time() - t0, "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024}
    OUT_JSON.write_text(json.dumps(out, indent=1, default=float) + "\n")
    L = ["# T-props-2 (TabPFN on B-1.2 inputs) on the tune seasons (exploration)", "",
         "Pre-registration: docs/props_tabpfn_b12_preregistration.md. Written by `scripts/props_tb12_explore.py`. Fitted on 2018-2021, scored on",
         "2022-2023 weeks 2-18 only; no 2024+ outcome and no price was read. CRPS in the stat's own units, lower is better.", "",
         "| Market | Rows | Baseline | Baseline CRPS | B-1.2 | T-props-2 |", "|---|---|---|---|---|---|"]
    for m in MARKETS:
        c = res[m]["crps"]
        L.append(f"| {m} | {res[m]['n']:,} | {res[m]['baseline']} | {c['baseline']:.3f} | {c['B-1.2']:.3f} | {c['T-props-2']:.3f} |")
    for comp, title in (("baseline", "G1: T-props-2 minus frozen baseline"), ("B-1.2", "G2: T-props-2 minus Engine B-1.2")):
        L += ["", f"## {title} (95% week-clustered interval; Holm over {len(MARKETS)} at 0.05)", "",
              "| Market | Mean diff | Interval | SE | p | Holm | Detectable diff (80% power) | as share of B-1.2 gain |", "|---|---|---|---|---|---|---|---|"]
        for m in MARKETS:
            tr = tests[comp][m]
            sh = "n/a" if tr["mde_share_of_b12_gain"] is None else f"{tr['mde_share_of_b12_gain']:.0%}"
            L.append(f"| {m} | {tr['mean']:+.3f} | {tr['lo']:+.3f} to {tr['hi']:+.3f} | {tr['se']:.3f} | {tr['p']:.4f} | {'**reject**' if tr['holm_reject'] else 'no'} | {tr['mde']:.3f} | {sh} |")
    L += ["", "## Coverage of the central 50 / 80 / 90% intervals (brackets: a perfect forecast)", "", "| Market | T-props-2 |", "|---|---|"]
    for m in MARKETS:
        L.append(f"| {m} | " + " / ".join(f"{res[m]['coverage'][k]:.1%} ({res[m]['coverage_if_right'][k]:.1%})" for k in ("0.5", "0.8", "0.9")) + " |")
    L += ["", "## Leak check (validation 2)", "", "| Volume | Rows | Max abs diff vs list-only rebuild | Max abs diff without `played` column | NaN mismatches |", "|---|---|---|---|---|"]
    L += [f"| {v} | {d['rows']:,} | {d['max_abs_vs_list_only']:.2e} | {d['max_abs_without_played_column']:.2e} | {d['nan_mismatch']} |" for v, d in leak.items()]
    if placebo:
        L += ["", "## Placebo (validation 3): TabPFN refit on shuffled outcomes minus baseline", "", "| Market | Mean diff | Interval |", "|---|---|---|"]
        L += [f"| {m} | {d['mean']:+.3f} | {d['lo']:+.3f} to {d['hi']:+.3f} |" for m, d in plc.items()]
    L += ["", "## Feasibility", "", f"Wall time {out['wall_seconds'] / 60:.1f} min, peak memory {out['peak_rss_mb']:.0f} MB, CPU only.", "",
          "| Market | Context rows (of available) | Seconds |", "|---|---|---|"]
    L += [f"| {m} | {res[m]['context_rows']:,} ({res[m]['fit_rows_available']:,}) | {res[m]['seconds']:.0f} |" for m in MARKETS]
    L += ["", f"Carried to the confirm step (passes G1 and G2): {', '.join(carried) if carried else 'none'}."]
    OUT_MD.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
