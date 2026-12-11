# T-props-2 confirm run on 2024-2025 weeks 2-18

Pre-registration: docs/props_tabpfn_b12_preregistration.md (amendment 2026-12-10). Written by `scripts/props_tb12_confirm.py` at commit `6f7c4d30d8`.
Frozen record `data/backtests/props_tabpfn_T-props-2_frozen.json` matches: True. No price was read. Gate on pass_att, rush_att, rush_yds only: Holm over 3 within each comparison at level 0.025.

| Market | Gated | Rows | Weeks | Baseline | Baseline CRPS | B-1.2 CRPS (recorded Test S, weeks 1-18) | T-props-2 CRPS | T minus baseline (95%) | Holm | T minus B-1.2 (95%) | Holm | Verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| pass_att | yes | 1,051 | 34 | B5 | 6.336 | 5.453 (5.702) | 5.264 | -1.072 (-1.332 to -0.827) | reject | -0.189 (-0.272 to -0.106) | reject | **PASS** |
| pass_yds | no | 1,051 | 34 | B3 | 54.782 | 44.662 (45.036) | 44.126 | -10.655 (-12.633 to -8.695) | n/a | -0.535 (-1.123 to +0.032) | n/a | level (reported) |
| rush_att | yes | 1,918 | 34 | B4 | 2.934 | 2.684 (2.711) | 2.685 | -0.249 (-0.300 to -0.197) | reject | +0.000 (-0.031 to +0.032) | no | **FAIL** |
| rush_yds | yes | 1,918 | 34 | B3 | 17.889 | 16.694 (16.694) | 16.662 | -1.227 (-1.509 to -0.949) | reject | -0.032 (-0.182 to +0.111) | no | **FAIL** |
| rec | no | 4,307 | 34 | B4 | 1.213 | 1.172 (1.177) | 1.219 | +0.006 (-0.005 to +0.018) | n/a | +0.047 (+0.039 to +0.056) | n/a | B-1.2 better (reported) |
| rec_yds | no | 4,307 | 34 | B4 | 17.088 | 15.999 (16.016) | 15.996 | -1.093 (-1.243 to -0.941) | n/a | -0.004 (-0.057 to +0.045) | n/a | level (reported) |

| Market | Central 50% covers (if right) | 80% | 90% |
|---|---|---|---|
| pass_att | 55.1% (53.9%) | 83.8% (82.7%) | 91.4% (91.3%) |
| pass_yds | 50.9% (49.9%) | 83.7% (80.7%) | 92.2% (90.1%) |
| rush_att | 59.3% (57.8%) | 84.7% (84.3%) | 93.1% (92.8%) |
| rush_yds | 52.3% (52.0%) | 81.4% (82.2%) | 91.0% (91.4%) |
| rec | 54.8% (65.9%) | 77.5% (88.6%) | 86.9% (95.3%) |
| rec_yds | 52.6% (52.6%) | 82.8% (84.1%) | 91.4% (92.9%) |

Passed 1 of 3 gated markets: pass_att.
