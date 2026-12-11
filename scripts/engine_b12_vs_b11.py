"""B-1.2 against B-1.1 as it runs live (docs/engine_b12_preregistration.md, "Reported, not tested"). Run AFTER Test S for B-1.2.

B-1.1 here is its frozen parameters (data/backtests/engine_B-1.1_params.pkl.gz) fed the live input: the list share built on the
whole list before rows are dropped, which is what a live forecast gives it. Both versions forecast the same B-1.2 sample (eligible,
played, listed; 2024-2025 weeks 2-18) with the same seeds; the paired CRPS difference B-1.2 minus B-1.1 per market, week-clustered
bootstrap, 95%. Descriptive: no pass or fail. Writes docs/engine/b12_vs_b11_live.md.
"""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
import gzip
import hashlib
import json
import pickle
import sys

import numpy as np

import engine_b_tune as T
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, scoring as S
from nflbet.engine.challenger import joint as J, model as M

DIR = ROOT / "data" / "backtests"
SEASONS, SIMS = (2024, 2025), 4000


def load_params(name: str) -> dict:
    shas = json.loads((DIR / "engine_params_sha256.json").read_text())
    path = DIR / name
    assert hashlib.sha256(path.read_bytes()).hexdigest() == shas[name], f"{name} does not hash as recorded"
    with gzip.open(path, "rb") as f:
        return pickle.load(f)["P"]


def main() -> int:
    P12, P11 = load_params("engine_B-1.2_params.pkl.gz"), load_params("engine_B-1.1_params.pkl.gz")
    P11 = {**P11, "list_share": True}                                 # the live input for the old parameters
    df = T.load(SEASONS)
    masks = T.masks(df)
    L = ["# B-1.2 against B-1.1 as it runs live (2024-2025 weeks 2-18)", "",
         "Descriptive, run after Test S (docs/engine_b12_preregistration.md). B-1.1 = its frozen parameters on the live-style list share.", "",
         "| Market | Rows | B-1.1 live CRPS | B-1.2 CRPS | B-1.2 minus B-1.1 (95% interval) |", "|---|---|---|---|---|"]
    out = {}
    runs = {}
    for name, P in (("B-1.2", P12), ("B-1.1", P11)):
        runs[name], _ = J.simulate(P, P["rho"], df, masks, SIMS, np.random.default_rng(7))
    for market, (ycol, _, _) in BL.MARKETS.items():
        m = masks[market]
        y = df[ycol].to_numpy()[m]
        week = (df["season"] * 100 + df["week"]).to_numpy()[m]
        a, b = S.crps_samples(runs["B-1.2"][market], y), S.crps_samples(runs["B-1.1"][market], y)
        d, lo, hi = S.paired_bootstrap(a - b, week, level=0.05)
        out[market] = {"n": int(m.sum()), "b11_live": float(b.mean()), "b12": float(a.mean()), "diff": [d, lo, hi]}
        L.append(f"| {market} | {int(m.sum()):,} | {b.mean():.3f} | {a.mean():.3f} | {d:+.3f} ({lo:+.3f} to {hi:+.3f}) |")
    (ROOT / "docs" / "engine" / "b12_vs_b11_live.md").write_text("\n".join(L) + "\n")
    (DIR / "engine_b12_vs_b11_live.json").write_text(json.dumps(out, indent=1) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
