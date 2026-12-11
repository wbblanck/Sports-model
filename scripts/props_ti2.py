"""I-props-2 (TabICLv2 on Engine B-1.2's inputs, rec_yds): docs/props_tabicl_b12_preregistration.md.

  python scripts/props_ti2.py explore [--placebo]   fit 2018-2021, scored on 2022-2023 only (no 2024+ outcome, no price)
  python scripts/props_ti2.py freeze                saves the context rows and the record (fit seasons only)
  python scripts/props_ti2.py check                 known answer: the frozen context reproduces the exploration CDFs for the first rows
  python scripts/props_ti2.py confirm --run-once    the one confirm run on 2024-2025 weeks 2-18
"""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
import glob
import hashlib
import json
import os
import subprocess
import sys
import time
from importlib.metadata import version
from statistics import NormalDist

import numpy as np
import polars as pl

import engine_b_tune as T
import props_ml_explore as E
import props_ml_freeze as F1
import props_tb12_explore as X12
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, scoring as S
from nflbet.engine.challenger import joint as J
from nflbet.engine.data import nflverse as N
from nflbet.engine.features import build as BB
from nflbet.propsml import bakeoff as K, b12 as B

MARKET, VERSION = "rec_yds", "I-props-2"
DIR = ROOT / "data" / "backtests"
NPZ, REC = DIR / f"props_tabicl_{VERSION}_context.npz", DIR / f"props_tabicl_{VERSION}_frozen.json"
EXPLORE_JSON, EXPLORE_MD = DIR / "props_tabicl_b12_explore.json", ROOT / "docs" / "props_tabicl_b12_explore.md"
CONFIRM_JSON, CONFIRM_MD = DIR / f"props_tabicl_{VERSION}_confirm.json", ROOT / "docs" / "props_tabicl_b12_confirm.md"
CACHE = ROOT / "data" / "cache" / "bakeoff" / f"{VERSION}_explore_cdf.npy"
CHECKED = DIR / f"props_tabicl_{VERSION}_check.json"
CHECK_ROWS = 300


def ckpt_path() -> str:
    hits = glob.glob(os.path.expanduser("~/.cache/huggingface/hub/models--jingang--TabICL/snapshots/*/" + K.TabICLDist.CKPT))
    if len(hits) != 1:
        raise FileNotFoundError("TabICLv2 checkpoint not cached; load the model once so it downloads")
    return hits[0]


def record_of(npz_path) -> dict:
    z = np.load(npz_path, allow_pickle=False)
    return {"version": VERSION, "market": MARKET, "fit_seasons": list(T.FIT), "random_state": 42, "checkpoint": K.TabICLDist.CKPT, "first_week": B.FIRST_WEEK,
            "context_sha256": {k: hashlib.sha256(z[k].tobytes()).hexdigest() for k in sorted(z.files)}, "context_rows": int(len(z[f"{MARKET}|y"])),
            "npz_sha256": F1.sha(npz_path), "checkpoint_sha256": F1.sha(ckpt_path()), "tabicl_version": version("tabicl"), "torch_version": version("torch"),
            "baselines_sha256": F1.sha(DIR / "engine_baselines.json"), "b12_params_sha256": F1.sha(DIR / "engine_B-1.2_params.pkl.gz")}


def head() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()


def dirty() -> str:
    return subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=ROOT).stdout.strip()


def comparators(df, rows, y):
    base = json.loads((ROOT / "data" / "backtests" / "engine_baselines.json").read_text())["markets"][MARKET]
    ch = base["chosen"]
    c_base = S.crps(S.nb_cdf(BL.means(rows, MARKET, base["constants"])[ch], base["baselines"][ch]["size"], T.KMAX[MARKET]), y)
    P = X12.frozen_b12()
    runs, _ = J.simulate(P, P["rho"], df, X12.masks_from_week2(df), T.SIMS, np.random.default_rng(7))
    return ch, c_base, S.crps_samples(runs[MARKET], y)


def explore() -> int:
    t0 = time.time()
    placebo = "--placebo" in sys.argv
    fit, tune = T.load(T.FIT), T.load(T.TUNE)
    leak = X12.leak_check(tune)
    assert all(v["max_abs_vs_list_only"] < 1e-9 and v["max_abs_without_played_column"] < 1e-9 and v["nan_mismatch"] == 0 for v in leak.values())
    rows, X, y = B.prep(tune, MARKET)
    frows, Xf, yf = B.prep(fit, MARKET)
    week = (rows["season"] * 100 + rows["week"]).to_numpy()
    ch, c_base, c_b12 = comparators(tune, rows, y)
    ti = K.TabICLDist()
    ti.fit(Xf, yf)
    cdf = ti.cdf(X, T.KMAX[MARKET])
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    np.save(CACHE, cdf)
    c_i = S.crps(cdf, y)
    print("crps", c_base.mean(), c_b12.mean(), c_i.mean(), f"[{time.time() - t0:.0f}s]", flush=True)
    g1, g2 = E.boot(c_i - c_base, week), E.boot(c_i - c_b12, week)
    plc = None
    if placebo:
        rng = np.random.default_rng(5)
        ys = yf.copy()
        for s in np.unique(frows["season"].to_numpy()):
            ix = np.flatnonzero(frows["season"].to_numpy() == s)
            ys[ix] = rng.permutation(ys[ix])
        ti2 = K.TabICLDist()
        ti2.fit(Xf, ys)
        plc = E.boot(S.crps(ti2.cdf(X, T.KMAX[MARKET]), y) - c_base, week)
    z = NormalDist().inv_cdf
    gain = float(c_base.mean() - c_b12.mean())
    for g in (g1, g2):
        g["reject"] = bool(g["p"] <= 0.05 and g["mean"] < 0)
        g["mde"] = (z(0.975) + z(0.8)) * g["se"]
        g["mde_share_of_b12_gain"] = g["mde"] / gain if gain > 0 else None
    carried = g1["reject"] and g2["reject"]
    out = {"leak_check": leak, "n": int(len(y)), "weeks": int(len(np.unique(week))), "baseline": ch,
           "crps": {"baseline": float(c_base.mean()), "B-1.2": float(c_b12.mean()), "I-props-2": float(c_i.mean())},
           "g1": g1, "g2": g2, "placebo": plc, "carried": carried, "coverage_pinball_etc": E.summarize(cdf, y),
           "wall_seconds": time.time() - t0, "context_rows": int(len(yf))}
    EXPLORE_JSON.write_text(json.dumps(out, indent=1, default=float) + "\n")
    f = lambda d: f"{d['mean']:+.3f} ({d['lo']:+.3f} to {d['hi']:+.3f}), p {d['p']:.4f}"
    sm = out["coverage_pinball_etc"]
    L = ["# I-props-2 (TabICLv2 on B-1.2 inputs, rec_yds) on the tune seasons (exploration)", "",
         "Pre-registration: docs/props_tabicl_b12_preregistration.md. Written by `scripts/props_ti2.py explore`. Fitted on 2018-2021, scored on 2022-2023",
         "weeks 2-18 only; no 2024+ outcome and no price was read. CRPS in yards, lower is better.", "",
         f"| Rows | Weeks | Baseline | Baseline CRPS | B-1.2 | I-props-2 |", "|---|---|---|---|---|---|",
         f"| {out['n']:,} | {out['weeks']} | {ch} | {c_base.mean():.3f} | {c_b12.mean():.3f} | {c_i.mean():.3f} |", "",
         f"- G1, I-props-2 minus baseline: {f(g1)} -> {'reject' if g1['reject'] else 'no'}; detectable {g1['mde']:.3f}",
         f"- G2, I-props-2 minus B-1.2: {f(g2)} -> {'reject' if g2['reject'] else 'no'}; detectable {g2['mde']:.3f}"
         + (f" ({g2['mde_share_of_b12_gain']:.0%} of B-1.2's gain over the baseline)" if g2["mde_share_of_b12_gain"] is not None else ""),
         "- Coverage of the central 50/80/90% (perfect forecast in brackets): " + " / ".join(f"{sm['coverage'][k]:.1%} ({sm['coverage_if_right'][k]:.1%})" for k in ("0.5", "0.8", "0.9")),
         "- Leak check (validation 2): max difference " + ", ".join(f"{v}: {d['max_abs_vs_list_only']:.1e}/{d['max_abs_without_played_column']:.1e}" for v, d in leak.items()) + f" over {out['n'] and next(iter(leak.values()))['rows']:,} rows per volume",
         (f"- Placebo (validation 3), shuffled-outcome refit minus baseline: {f(plc)}" if plc else "- Placebo not run"), "",
         f"Wall time {out['wall_seconds'] / 60:.1f} min, {out['context_rows']:,} context rows, CPU only.", "",
         f"**Carried to the confirm: {'yes' if carried else 'no'}** (passes G1 and G2 at 0.05, mean below 0)."]
    EXPLORE_MD.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


def freeze() -> int:
    if NPZ.exists() or REC.exists():
        print("REFUSED: already frozen")
        return 1
    fit = T.load(T.FIT)
    rows, X, y = B.prep(fit, MARKET)
    np.savez_compressed(NPZ, **{f"{MARKET}|X": X, f"{MARKET}|y": y})
    rec = record_of(NPZ)
    rec["features_sha256_fit"] = BB.snapshot_hash(pl.read_parquet(N.DIR / "features" / T.FEATURES).filter(pl.col("season").is_in(list(T.FIT))))
    REC.write_text(json.dumps(rec, indent=1) + "\n")
    print(json.dumps(rec, indent=1))
    return 0


def frozen_ok() -> bool:
    frozen = json.loads(REC.read_text())
    return record_of(NPZ) == {k: v for k, v in frozen.items() if k != "features_sha256_fit"}


def check() -> int:
    if not frozen_ok() or not CACHE.exists():
        print(f"REFUSED: frozen record matches={frozen_ok()}, exploration CDFs cached={CACHE.exists()}")
        return 1
    tune = T.load(T.TUNE)
    rows, X, y = B.prep(tune, MARKET)
    cached = np.load(CACHE)
    cdf = K.FrozenI(NPZ).cdf(MARKET, X[:CHECK_ROWS], T.KMAX[MARKET])
    diff = float(np.abs(cdf - cached[:CHECK_ROWS]).max())
    ok = diff <= 1e-6
    CHECKED.write_text(json.dumps({"commit": head(), "rows": CHECK_ROWS, "max_abs_diff": diff, "passed": ok}, indent=1) + "\n")
    print(f"known-answer check: max |CDF difference| over {CHECK_ROWS} rows = {diff:.2e} -> {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


def confirm() -> int:
    if "--run-once" not in sys.argv:
        print(__doc__)
        return 2
    chk = json.loads(CHECKED.read_text()) if CHECKED.exists() else {}
    if CONFIRM_JSON.exists() or not frozen_ok() or dirty() or not chk.get("passed") or chk.get("commit") != head():
        print(f"REFUSED: result exists={CONFIRM_JSON.exists()}, frozen record matches={frozen_ok()}, dirty={bool(dirty())}, check passed on this commit={chk.get('commit') == head() and chk.get('passed')}")
        return 1
    t0 = time.time()
    df = T.load((2024, 2025))
    rows, X, y = B.prep(df, MARKET)
    week = (rows["season"] * 100 + rows["week"]).to_numpy()
    ch, c_base, c_b12 = comparators(df, rows, y)
    cdf = K.FrozenI(NPZ).cdf(MARKET, X, T.KMAX[MARKET])
    c_i = S.crps(cdf, y)
    level = 0.05 / 2
    g1, g2 = E.boot(c_i - c_base, week), E.boot(c_i - c_b12, week)
    for g in (g1, g2):
        g["reject"] = bool(g["p"] <= level and g["mean"] < 0)
    z = NormalDist().inv_cdf
    gain = float(c_base.mean() - c_b12.mean())
    g2["mde"] = (z(1 - level / 2) + z(0.8)) * g2["se"]
    g2["mde_share_of_b12_gain"] = g2["mde"] / gain
    # T-props-2 on the same rows (reported, not tested)
    from nflbet.propsml import arms as A
    import props_tb12_freeze as FZ
    c_t = S.crps(A.FrozenT(FZ.NPZ).cdf(MARKET, X, T.KMAX[MARKET]), y)
    i_t = E.boot(c_i - c_t, week)
    passed = g1["reject"] and g2["reject"]
    out = {"commit": head(), "level": level, "n": int(len(y)), "weeks": int(len(np.unique(week))), "baseline": ch,
           "crps": {"baseline": float(c_base.mean()), "B-1.2": float(c_b12.mean()), "T-props-2": float(c_t.mean()), "I-props-2": float(c_i.mean())},
           "g1": g1, "g2": g2, "i_minus_t": i_t, "passed": passed, "summary": E.summarize(cdf, y), "wall_seconds": time.time() - t0}
    CONFIRM_JSON.write_text(json.dumps(out, indent=1, default=float) + "\n")
    f = lambda d: f"{d['mean']:+.3f} ({d['lo']:+.3f} to {d['hi']:+.3f}), p {d['p']:.4f}"
    sm = out["summary"]
    L = ["# I-props-2 (TabICLv2 on B-1.2 inputs) confirm run on 2024-2025 weeks 2-18, receiving yards", "",
         f"Pre-registration: docs/props_tabicl_b12_preregistration.md. Written by `scripts/props_ti2.py confirm` at commit `{head()[:10]}`. Frozen record matches: True; known-answer check passed. No price was read. Level {level}.", "",
         "| Rows | Weeks | Baseline | Baseline CRPS | B-1.2 | T-props-2 | I-props-2 | I minus baseline | I minus B-1.2 | Verdict |", "|---|---|---|---|---|---|---|---|---|---|",
         f"| {out['n']:,} | {out['weeks']} | {ch} | {c_base.mean():.3f} | {c_b12.mean():.3f} | {c_t.mean():.3f} | {c_i.mean():.3f} | {f(g1)} | {f(g2)} | **{'PASS' if passed else 'NOT A PASS'}** |", "",
         f"Reported, not tested: I-props-2 minus T-props-2 {f(i_t)}. Detectable difference vs B-1.2 (80% power): {g2['mde']:.3f} ({g2['mde_share_of_b12_gain']:.0%} of B-1.2's gain over the baseline).", "",
         "Central 50/80/90% coverage (perfect forecast in brackets): " + " / ".join(f"{sm['coverage'][k]:.1%} ({sm['coverage_if_right'][k]:.1%})" for k in ("0.5", "0.8", "0.9"))]
    CONFIRM_MD.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    sys.exit({"explore": explore, "freeze": freeze, "check": check, "confirm": confirm}.get(cmd, lambda: print(__doc__) or 2)())
