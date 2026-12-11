# Test S: Engine B-1.2 on 2024-2025

Pre-registration: docs/engine_preregistration.md. Written by `scripts/engine_test_s_b.py`.
Code at commit `ebca4d86fa`; frozen record `data/backtests/engine_b_frozen_B-1.2.json` matches: True.
Fitted on 2018-2021, settings and tail scales chosen on 2022-2023; 4,000 joint runs per team-game. No price was read.
Box rule (a player's yards need his own catch, carry or attempt) changed 890,389 values (yards without volume).
Versions of Engine B tested so far, this one included: 3. Level per market: 0.05 / 6 / 3 = 0.00278.

| Market | Rows | Baseline | Baseline CRPS | Engine B CRPS | B minus baseline (99.72% interval) | Central 50% covers (if right) | 80% | 90% |
|---|---|---|---|---|---|---|---|---|
| pass_att | 1,081 | B5 | 6.311 | 5.702 | -0.609 (-1.219 to +0.581) | 55.6% (54.4%) | 82.3% (82.3%) | 90.3% (91.5%) |
| pass_yds | 1,081 | B3 | 54.731 | 45.036 | -9.694 (-12.407 to -6.814) | 49.9% (51.5%) | 84.2% (81.1%) | 93.1% (90.7%) |
| rush_att | 1,974 | B4 | 2.930 | 2.711 | -0.219 (-0.307 to -0.077) | 58.3% (57.6%) | 85.7% (84.2%) | 94.0% (92.8%) |
| rush_yds | 1,974 | B3 | 17.849 | 16.694 | -1.155 (-1.579 to -0.739) | 54.7% (52.4%) | 83.5% (82.8%) | 92.4% (92.0%) |
| rec | 4,444 | B4 | 1.213 | 1.177 | -0.036 (-0.052 to -0.014) | 65.5% (64.7%) | 87.8% (88.5%) | 94.9% (95.1%) |
| rec_yds | 4,444 | B4 | 17.075 | 16.016 | -1.060 (-1.278 to -0.828) | 58.8% (55.3%) | 86.7% (85.9%) | 93.7% (93.9%) |

| Market | Verdict | Weeks | Pinball loss at 0.05 / 0.25 / 0.50 / 0.75 / 0.95 |
|---|---|---|---|
| pass_att | **FAIL** | 35 | 1.053 / 3.177 / 3.961 / 3.210 / 1.242 |
| pass_yds | **PASS** | 35 | 7.981 / 25.020 / 31.941 / 25.854 / 8.693 |
| rush_att | **PASS** | 35 | 0.411 / 1.436 / 1.905 / 1.626 / 0.591 |
| rush_yds | **PASS** | 35 | 2.155 / 8.246 / 11.770 / 10.567 / 4.083 |
| rec | **PASS** | 35 | 0.163 / 0.605 / 0.836 / 0.717 / 0.265 |
| rec_yds | **PASS** | 35 | 2.004 / 7.861 / 11.316 / 10.165 / 3.876 |

PASS: the interval is entirely below 0 (the engine is better than the frozen baseline). FAIL: it is not.
WORSE: the interval is entirely above 0. Coverage in brackets is what a forecast that was exactly right would show.
Passed 5 of 6 markets.
