# I-props-1 (TabICLv2) confirm run on 2024-2025, receiving yards

Pre-registration: docs/props_ticl_confirm_preregistration.md. Written by `scripts/props_ticl_confirm.py` at commit `680e3ced20`. Frozen record matches: True. Known-answer check passed (max CDF difference 0.0e+00). No price was read.

| Rows | Weeks | Baseline | Baseline CRPS | B-1.1 CRPS | I-props-1 CRPS | I minus baseline (95%) | p | I minus B-1.1 (95%) | p | Detectable (80%) vs baseline / B-1.1 | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 4,637 | 36 | B4 | 16.990 | 15.912 | 15.895 | -1.095 (-1.254 to -0.939) | 0.0002 | -0.017 (-0.091 to +0.052) | 0.6383 | 0.224 / 0.102 | **NOT A PASS** |

| Central 50% covers (if right) | 80% | 90% |
|---|---|---|
| 53.1% (51.4%) | 83.7% (83.1%) | 91.6% (92.5%) |

PASS needs I-props-1 below both the frozen baseline and Engine B-1.1 with p <= 0.05 each. Anything else is not a pass and, per the pre-registration, rec_yds is then tracked as Engine B-1.1.
