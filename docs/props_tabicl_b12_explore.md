# I-props-2 (TabICLv2 on B-1.2 inputs, rec_yds) on the tune seasons (exploration)

Pre-registration: docs/props_tabicl_b12_preregistration.md. Written by `scripts/props_ti2.py explore`. Fitted on 2018-2021, scored on 2022-2023
weeks 2-18 only; no 2024+ outcome and no price was read. CRPS in yards, lower is better.

| Rows | Weeks | Baseline | Baseline CRPS | B-1.2 | I-props-2 |
|---|---|---|---|---|---|
| 4,396 | 34 | B4 | 17.257 | 16.332 | 16.303 |

- G1, I-props-2 minus baseline: -0.953 (-1.098 to -0.800), p 0.0002 -> reject; detectable 0.213
- G2, I-props-2 minus B-1.2: -0.029 (-0.098 to +0.042), p 0.4230 -> no; detectable 0.101 (11% of B-1.2's gain over the baseline)
- Coverage of the central 50/80/90% (perfect forecast in brackets): 51.1% (51.0%) / 81.9% (82.9%) / 91.2% (92.4%)
- Leak check (validation 2): max difference attempts: 0.0e+00/0.0e+00, carries: 0.0e+00/0.0e+00, targets: 0.0e+00/0.0e+00 over 16,806 rows per volume
- Placebo (validation 3), shuffled-outcome refit minus baseline: +2.016 (+1.771 to +2.250), p 0.0002

Wall time 19.7 min, 8,818 context rows, CPU only.

**Carried to the confirm: no** (passes G1 and G2 at 0.05, mean below 0).
