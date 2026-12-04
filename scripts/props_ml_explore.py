"""Ridge + negative binomial (R-props-1) and TabPFN (T-props-1) on the tune seasons 2022-2023, against the frozen baselines
and the saved Engine B-1.1 (docs/props_ridge_tabpfn_preregistration.md). Fit on 2018-2021, scored on 2022-2023 only: no
2024+ outcome, no price. Writes docs/props_ridge_tabpfn_explore.md and data/backtests/props_ridge_tabpfn_explore.json.

  python scripts/props_ml_explore.py            the full run (about 15-30 minutes on 4 CPU cores)
  python scripts/props_ml_explore.py --placebo  also the shuffled-outcome placebo (validation 3)
"""
import gzip
import hashlib
import json
import pickle
import sys
import time
import resource
from statistics import NormalDist

import numpy as np
import polars as pl

import engine_b_tune as T
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, scoring as S
from nflbet.engine.challenger import design as D, joint as J, model as M
from nflbet.propsml import arms as A

OUT_JSON = ROOT / "data" / "backtests" / "props_ridge_tabpfn_explore.json"
OUT_MD = ROOT / "docs" / "props_ridge_tabpfn_explore.md"
ARMS = ("R-props-1", "T-props-1")
MARKETS = list(BL.MARKETS)
FAMILY = len(ARMS) * len(MARKETS)
BOOT, SEED = 10_000, 0


def frozen_b11() -> dict:
    sha = json.loads((ROOT / "data" / "backtests" / "engine_params_sha256.json").read_text())
    name = f"engine_{M.VERSION}_params.pkl.gz"
    path = ROOT / "data" / "backtests" / name
    assert M.VERSION == "B-1.1" and hashlib.sha256(path.read_bytes()).hexdigest() == sha[name], "saved B-1.1 parameters do not match their record"
    with gzip.open(path, "rb") as f:          # our own file, hash-checked above
        return pickle.load(f)["P"]


def boot(diff: np.ndarray, week: np.ndarray) -> dict:
    """Week-clustered bootstrap of the mean paired difference: interval, standard error and two-sided p."""
    ids, inv = np.unique(week, return_inverse=True)
    sums, counts = np.bincount(inv, weights=diff), np.bincount(inv).astype(float)
    pick = np.random.default_rng(SEED).integers(0, len(ids), size=(BOOT, len(ids)))
    m = sums[pick].sum(axis=1) / counts[pick].sum(axis=1)
    p = 2 * min((np.sum(m <= 0) + 1) / (BOOT + 1), (np.sum(m >= 0) + 1) / (BOOT + 1))
    return {"mean": float(diff.mean()), "lo": float(np.quantile(m, 0.025)), "hi": float(np.quantile(m, 0.975)), "se": float(m.std()), "p": float(min(p, 1.0))}


def holm(ps: dict, alpha: float = 0.05) -> dict:
    """Holm step-down on a dict of p-values: key -> rejected (True/False)."""
    out, order, rejecting = {}, sorted(ps, key=ps.get), True
    for i, k in enumerate(order):
        rejecting = rejecting and ps[k] <= alpha / (len(order) - i)
        out[k] = bool(rejecting)
    return out


def perfect_coverage(cdf: np.ndarray, level: float, seed: int = 1) -> float:
    """Coverage a forecast that is exactly right would show: outcomes drawn from the forecast itself."""
    u = np.random.default_rng(seed).random(len(cdf))
    y = (cdf < u[:, None]).sum(axis=1).clip(max=cdf.shape[1] - 1)
    return S.coverage(cdf, y, level)


def prep(frame: pl.DataFrame, market: str):
    ycol = BL.MARKETS[market][0]
    m = BL.eligible(frame, market).to_numpy() & frame["played"].to_numpy()
    rows = frame.filter(pl.Series(m))
    X, _ = D.matrix(rows, M.VOLUME[market], False)
    return rows, X, rows[ycol].to_numpy().astype(float)


def summarize(cdf, y):
    return {"coverage": {str(lv): S.coverage(cdf, y, lv) for lv in (0.5, 0.8, 0.9)},
            "coverage_if_right": {str(lv): perfect_coverage(cdf, lv) for lv in (0.5, 0.8, 0.9)},
            "pinball": {str(q): S.pinball(cdf, y, q) for q in (0.05, 0.25, 0.5, 0.75, 0.95)},
            "mean_bias": float((cdf.shape[1] - 1 - (cdf[:, :-1].sum(axis=1))).mean() - y.mean()),   # E[Y] from the grid minus outcome mean
            "share_zero": [float(cdf[:, 0].mean()), float((y == 0).mean())]}


def main() -> int:
    placebo = "--placebo" in sys.argv
    t0 = time.time()
    fit, tune = T.load(T.FIT), T.load(T.TUNE)
    base = json.loads((ROOT / "data" / "backtests" / "engine_baselines.json").read_text())
    P = frozen_b11()
    runs, _ = J.simulate(P, P["rho"], tune, T.masks(tune), T.SIMS, np.random.default_rng(7))
    res, crps, weeks = {}, {}, {}
    tabpfn = A.TabPFNDist()
    for i, market in enumerate(MARKETS):
        kmax = T.KMAX[market]
        rows, X, y = prep(tune, market)
        frows, Xf, yf = prep(fit, market)
        week = (rows["season"] * 100 + rows["week"]).to_numpy()
        weeks[market] = week
        b = base["markets"][market]
        ch = b["chosen"]
        cdf_base = S.nb_cdf(BL.means(rows, market, b["constants"])[ch], b["baselines"][ch]["size"], kmax)
        crps[(market, "baseline")] = S.crps(cdf_base, y)
        crps[(market, "B-1.1")] = S.crps_samples(runs[market], y)
        t = time.time()
        ridge = A.RidgeNB().fit(Xf, yf, frows["season"].to_numpy())
        cdf_r = ridge.cdf(X, kmax)
        crps[(market, "R-props-1")] = S.crps(cdf_r, y)
        r_info = {"alpha": ridge.alpha, "size": ridge.size, "seconds": time.time() - t, "cv_mse": {str(k): v for k, v in ridge.cv_mse.items()}}
        t = time.time()
        tabpfn.fit(Xf, yf)
        cdf_t = tabpfn.cdf(X, kmax)
        crps[(market, "T-props-1")] = S.crps(cdf_t, y)
        t_info = {"context_rows": int(len(tabpfn.ctx)), "fit_rows_available": int(len(yf)), "seconds": time.time() - t}
        res[market] = {"n": int(len(y)), "weeks": int(len(np.unique(week))), "baseline": ch,
                       "crps": {k: float(crps[(market, k)].mean()) for k in ("baseline", "B-1.1", *ARMS)},
                       "R-props-1": {**r_info, **summarize(cdf_r, y)}, "T-props-1": {**t_info, **summarize(cdf_t, y)},
                       "B-1.1": {"coverage": None}, "mean_bias": {"outcome_mean": float(y.mean())}}
        if placebo:
            rng = np.random.default_rng(5)
            ys = yf.copy()
            for s in np.unique(frows["season"].to_numpy()):
                ix = np.flatnonzero(frows["season"].to_numpy() == s)
                ys[ix] = rng.permutation(ys[ix])
            crps[(market, "placebo")] = S.crps(A.RidgeNB().fit(Xf, ys, frows["season"].to_numpy()).cdf(X, kmax), y)
        print(f"{market}: n={len(y)} crps " + " ".join(f"{k}={v:.3f}" for k, v in res[market]["crps"].items()) + f"  [{time.time() - t0:.0f}s]", flush=True)
    del runs
    # Gates G1 (vs frozen baseline) and G2 (vs B-1.1), each Holm over 12.
    tests = {}
    for comp in ("baseline", "B-1.1"):
        for arm in ARMS:
            for market in MARKETS:
                tests[(comp, arm, market)] = boot(crps[(market, arm)] - crps[(market, comp)], weeks[market])
    g = {comp: holm({(a, m): tests[(comp, a, m)]["p"] for a in ARMS for m in MARKETS}) for comp in ("baseline", "B-1.1")}
    z = NormalDist().inv_cdf
    first = 0.05 / FAMILY
    rows_out, carried = [], []
    for comp in ("baseline", "B-1.1"):
        for arm in ARMS:
            for market in MARKETS:
                tr = tests[(comp, arm, market)]
                mde = (z(1 - first / 2) + z(0.8)) * tr["se"]
                gain = res[market]["crps"]["baseline"] - res[market]["crps"]["B-1.1"]
                tr.update({"holm_reject": g[comp][(arm, market)] and tr["mean"] < 0, "mde": mde, "mde_share_of_b11_gain": mde / gain if gain > 0 else None})
                rows_out.append((comp, arm, market, tr))
    for arm in ARMS:
        for market in MARKETS:
            if tests[("baseline", arm, market)]["holm_reject"] and tests[("B-1.1", arm, market)]["holm_reject"]:
                carried.append(f"{arm}|{market}")
    direct = {}
    for market in MARKETS:
        direct[market] = boot(crps[(market, "T-props-1")] - crps[(market, "R-props-1")], weeks[market])
    out = {"tests": {f"{c}|{a}|{m}": v for (c, a, m), v in tests.items()}, "carried_to_confirm": carried, "markets": res,
           "t_minus_r": direct, "family": FAMILY, "boot": BOOT, "seed": SEED,
           "wall_seconds": time.time() - t0, "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
           "placebo": ({m: boot(crps[(m, "placebo")] - crps[(m, "baseline")], weeks[m]) for m in MARKETS} if placebo else None)}
    OUT_JSON.write_text(json.dumps(out, indent=1, default=float) + "\n")
    L = ["# Ridge and TabPFN on the tune seasons (exploration)", "",
         "Pre-registration: docs/props_ridge_tabpfn_preregistration.md. Written by `scripts/props_ml_explore.py`. Fitted on 2018-2021, scored on",
         "2022-2023 only; no 2024+ outcome and no price was read. CRPS in the stat's own units, lower is better.", "",
         "| Market | Rows | Baseline | Baseline CRPS | B-1.1 | R-props-1 | T-props-1 |", "|---|---|---|---|---|---|---|"]
    for m in MARKETS:
        c = res[m]["crps"]
        L.append(f"| {m} | {res[m]['n']:,} | {res[m]['baseline']} | {c['baseline']:.3f} | {c['B-1.1']:.3f} | {c['R-props-1']:.3f} | {c['T-props-1']:.3f} |")
    for comp, title in (("baseline", "G1: arm minus frozen baseline"), ("B-1.1", "G2: arm minus Engine B-1.1")):
        L += ["", f"## {title} (95% week-clustered interval; Holm over {FAMILY} at 0.05)", "",
              "| Arm | Market | Mean diff | Interval | SE | p | Holm | Detectable diff (80% power) | as share of B-1.1 gain |", "|---|---|---|---|---|---|---|---|---|"]
        for c, a, m, tr in rows_out:
            if c == comp:
                sh = "n/a" if tr["mde_share_of_b11_gain"] is None else f"{tr['mde_share_of_b11_gain']:.0%}"
                L.append(f"| {a} | {m} | {tr['mean']:+.3f} | {tr['lo']:+.3f} to {tr['hi']:+.3f} | {tr['se']:.3f} | {tr['p']:.4f} | {'**reject**' if tr['holm_reject'] else 'no'} | {tr['mde']:.3f} | {sh} |")
    L += ["", "## T-props-1 minus R-props-1 (reported, not gated)", "", "| Market | Mean diff | Interval |", "|---|---|---|"]
    L += [f"| {m} | {d['mean']:+.3f} | {d['lo']:+.3f} to {d['hi']:+.3f} |" for m, d in direct.items()]
    L += ["", "## Coverage of the central 50 / 80 / 90% intervals (brackets: a perfect forecast)", "", "| Market | R-props-1 | T-props-1 |", "|---|---|---|"]
    for m in MARKETS:
        f = lambda a: " / ".join(f"{res[m][a]['coverage'][k]:.1%} ({res[m][a]['coverage_if_right'][k]:.1%})" for k in ("0.5", "0.8", "0.9"))
        L.append(f"| {m} | {f('R-props-1')} | {f('T-props-1')} |")
    L += ["", "## Feasibility", "", f"Wall time {out['wall_seconds'] / 60:.1f} min, peak memory {out['peak_rss_mb']:.0f} MB, CPU only.", "",
          "| Market | Ridge alpha | NB size | TabPFN context rows (of available) | TabPFN seconds |", "|---|---|---|---|---|"]
    L += [f"| {m} | {res[m]['R-props-1']['alpha']:g} | {res[m]['R-props-1']['size']:.2f} | {res[m]['T-props-1']['context_rows']:,} ({res[m]['T-props-1']['fit_rows_available']:,}) | {res[m]['T-props-1']['seconds']:.0f} |" for m in MARKETS]
    if placebo:
        L += ["", "## Placebo (validation 3): ridge refit on shuffled outcomes minus baseline", "", "| Market | Mean diff | Interval |", "|---|---|---|"]
        L += [f"| {m} | {d['mean']:+.3f} | {d['lo']:+.3f} to {d['hi']:+.3f} |" for m, d in out["placebo"].items()]
    L += ["", f"Carried to the confirm step (passes G1 and G2): {', '.join(carried) if carried else 'none'}."]
    OUT_MD.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
