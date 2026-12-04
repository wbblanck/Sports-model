# T-props-1 confirm run on 2024-2025

Pre-registration: docs/props_ridge_tabpfn_preregistration.md (amendment 2026-12-04 (2)). Written by `scripts/props_ml_confirm.py` at commit `e3ee41dc6a`.
Frozen record `data/backtests/props_tabpfn_T-props-1_frozen.json` matches: True. No price was read. Level 0.05 / 1 version, Holm over the 4 markets in each comparison.

| Market | Rows | Weeks | Baseline | Baseline CRPS | B-1.1 CRPS | T-props-1 CRPS | T minus baseline (95%) | Holm | T minus B-1.1 (95%) | Holm | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| pass_att | 1,115 | 36 | B5 | 6.285 | 5.201 | 4.844 | -1.442 (-1.704 to -1.190) | reject | -0.357 (-0.467 to -0.248) | reject | **PASS** |
| pass_yds | 1,115 | 36 | B3 | 54.448 | 41.849 | 41.526 | -12.922 (-15.020 to -10.859) | reject | -0.323 (-0.795 to +0.145) | no | **FAIL** |
| rush_att | 2,059 | 36 | B4 | 2.929 | 2.649 | 2.601 | -0.327 (-0.382 to -0.271) | reject | -0.047 (-0.073 to -0.021) | reject | **PASS** |
| rush_yds | 2,059 | 36 | B3 | 17.800 | 16.452 | 16.335 | -1.464 (-1.741 to -1.196) | reject | -0.116 (-0.253 to +0.019) | no | **FAIL** |

| Market | Central 50% covers (if right) | 80% | 90% |
|---|---|---|---|
| pass_att | 54.4% (54.0%) | 83.9% (82.8%) | 92.2% (91.4%) |
| pass_yds | 50.6% (50.0%) | 82.3% (81.6%) | 92.1% (90.0%) |
| rush_att | 59.5% (58.2%) | 85.1% (84.1%) | 93.5% (93.2%) |
| rush_yds | 52.5% (51.7%) | 82.2% (82.4%) | 91.5% (91.5%) |

Passed 2 of 4 markets: pass_att, rush_att. A market passes when T-props-1 beats both the frozen baseline and Engine B-1.1 (Holm, level 0.05).
