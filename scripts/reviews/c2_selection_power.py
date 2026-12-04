"""Review check C2 (docs/reviews/2026-12-04_sim_and_column_review_plan.md): power of the column tests INCLUDING the training grid fit.
The registered power analysis (docs/pbp_columns_preregistration.md, addendum 1) planted a known effect and tested it, skipping the step
where the effect must first be picked from a grid on 2019-2021. Here: plant effect on real 2019-21 / 2022-23 projection rows (outcome =
proj x factor^effect + permuted residuals), fit the grid on the 2019-21 part, then run the registered confirm test (cluster bootstrap p,
single-test Holm level 0.05 / 12). Power = share of replications where the fit is nonzero, the diff is negative and p <= 0.05 / 12.
Usage: PYTHONPATH=src python scripts/reviews/c2_selection_power.py [reps]"""
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parents[1]))
import pbp_columns_eval as E  # noqa: E402

from nflbet import config  # noqa: E402
from nflbet.props import pbp_columns as B, player_proj as M, pressure as P  # noqa: E402

REPS = int(sys.argv[1]) if len(sys.argv) > 1 else 60
x, _ = E.rows([E.BURN, *E.TRAIN, *E.CONFIRM])
params = M.fit(x.filter(pl.col("season").is_in(E.TRAIN)))
x = M.project(x.filter(pl.col("season").is_in(E.TRAIN + E.CONFIRM)), params)
rng = np.random.default_rng(11)
CASES = {"T:rec_yds": (0.1, 0.25, 0.5), "T:pass_yds": (0.1, 0.25, 0.5), "P:rec_yds": (0.25, 0.5, 1.0), "E:rec_yds": (-0.1, 0.1), "E:pass_yds": (-0.1, 0.1),
         "C:rec_yds": (-0.2, 0.2)}
out = {}
for tid, effs in CASES.items():
    g, m, key = B.TESTS[tid]
    tr = x.filter(pl.col("market") == m, pl.col("season").is_in(E.TRAIN))
    cf = x.filter(pl.col("market") == m, pl.col("season").is_in(E.CONFIRM))
    res_tr = tr["actual"].to_numpy().astype(float) - tr["proj"].to_numpy().astype(float)
    res_cf = cf["actual"].to_numpy().astype(float) - cf["proj"].to_numpy().astype(float)
    cl = (cf["season"] * 100 + cf["week"]).to_numpy()
    out[tid] = {}
    for eff in effs:
        hit = nonzero = right = 0
        for _ in range(REPS):
            y_tr = tr["proj"].to_numpy() * np.exp(eff * B.log_terms(tr, key)[0]) + rng.permutation(res_tr)
            y_cf = cf["proj"].to_numpy() * np.exp(eff * B.log_terms(cf, key)[0]) + rng.permutation(res_cf)
            t2 = tr.with_columns(pl.Series("actual", y_tr))
            par = B.fit(t2, key)
            nz = par != (0.0, 0.0)
            nonzero += nz
            if not nz:
                continue
            p_ = cf["proj"].to_numpy().astype(float)
            diff = (B.adjust(cf, key, par) - y_cf) ** 2 - (p_ - y_cf) ** 2
            bs = P.cluster_boot(diff, cl, n=1000, seed=int(rng.integers(1e9)))
            right += diff.mean() < 0
            hit += bool(diff.mean() < 0 and P.boot_p(bs) <= 0.05 / 12)
        out[tid][str(eff)] = {"fit_nonzero": nonzero / REPS, "diff_negative_given_nonzero": right / max(nonzero, 1), "power": hit / REPS}
        print(tid, "planted", eff, out[tid][str(eff)], flush=True)
(config.ROOT / "data" / "backtests" / "review_c2_selection_power.json").write_text(json.dumps(out, indent=1))
