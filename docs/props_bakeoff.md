# Bake-off on the tune seasons: TabICLv2 and CatBoost vs TabPFN and Engine B-1.1

Pre-registration: docs/props_bakeoff_preregistration.md. Written by `scripts/props_bakeoff.py --stage real`. Fitted on 2018-2021, scored on 2022-2023
only (already exploration seasons: everything here is a hypothesis, not a confirmed result). No 2024+ outcome and no price was read. CRPS in the stat's own units, lower is better.

| Market | Rows | Baseline | Baseline CRPS | B-1.1 | T-props-1 (TabPFN) | I-props-1 (TabICLv2) | C-props-1 (CatBoost) | E-props-1 (average of the three) |
|---|---|---|---|---|---|---|---|---|
| pass_att | 1,089 | B5 | 6.189 | 5.208 | 4.859 | 4.916 | 5.182 | 4.894 |
| pass_yds | 1,089 | B3 | 53.601 | 42.039 | 40.927 | 41.498 | 46.846 | 41.827 |
| rush_att | 2,029 | B4 | 3.125 | 2.845 | 2.744 | 2.787 | 2.838 | 2.756 |
| rush_yds | 2,029 | B3 | 18.554 | 17.009 | 16.767 | 17.057 | 17.667 | 16.940 |
| rec | 4,738 | B4 | 1.221 | 1.194 | 1.233 | 1.196 | 1.204 | 1.199 |
| rec_yds | 4,738 | B4 | 17.150 | 16.223 | 16.219 | 16.187 | 16.881 | 16.221 |

## Family H: contender minus TabPFN (Holm over 12; a win needs reject, negative sign and a 1% lower CRPS)

| Arm | Market | Mean diff (share of comparator CRPS) | 95% interval | p | Holm | Detectable diff at 80% power (share) |
|---|---|---|---|---|---|---|
| I-props-1 | pass_att | +0.057 (+1.2%) | +0.002 to +0.111 | 0.0424 | no | 0.103 (2.1%) underpowered for 1% |
| I-props-1 | pass_yds | +0.571 (+1.4%) | +0.252 to +0.889 | 0.0004 | **reject** | 0.596 (1.5%) underpowered for 1% |
| I-props-1 | rush_att | +0.043 (+1.6%) | +0.019 to +0.067 | 0.0010 | **reject** | 0.045 (1.6%) underpowered for 1% |
| I-props-1 | rush_yds | +0.289 (+1.7%) | +0.144 to +0.439 | 0.0002 | **reject** | 0.276 (1.6%) underpowered for 1% |
| I-props-1 | rec | -0.037 (-3.0%) | -0.046 to -0.028 | 0.0002 | **reject** | 0.017 (1.4%) underpowered for 1% |
| I-props-1 | rec_yds | -0.032 (-0.2%) | -0.091 to +0.029 | 0.3000 | no | 0.114 (0.7%) |
| C-props-1 | pass_att | +0.323 (+6.7%) | +0.207 to +0.435 | 0.0002 | **reject** | 0.215 (4.4%) underpowered for 1% |
| C-props-1 | pass_yds | +5.919 (+14.5%) | +4.919 to +6.871 | 0.0002 | **reject** | 1.868 (4.6%) underpowered for 1% |
| C-props-1 | rush_att | +0.094 (+3.4%) | +0.068 to +0.120 | 0.0002 | **reject** | 0.050 (1.8%) underpowered for 1% |
| C-props-1 | rush_yds | +0.900 (+5.4%) | +0.753 to +1.045 | 0.0002 | **reject** | 0.277 (1.7%) underpowered for 1% |
| C-props-1 | rec | -0.028 (-2.3%) | -0.038 to -0.019 | 0.0002 | **reject** | 0.018 (1.4%) underpowered for 1% |
| C-props-1 | rec_yds | +0.662 (+4.1%) | +0.542 to +0.772 | 0.0002 | **reject** | 0.216 (1.3%) underpowered for 1% |

## Family B: contender minus Engine B-1.1 (Holm over 12)

| Arm | Market | Mean diff (share of comparator CRPS) | 95% interval | p | Holm | Detectable diff at 80% power (share) | 1% floor |
|---|---|---|---|---|---|---|---|
| I-props-1 | pass_att | -0.292 (-5.6%) | -0.461 to -0.114 | 0.0012 | **reject** | 0.326 (6.3%) underpowered for 1% | met |
| I-props-1 | pass_yds | -0.541 (-1.3%) | -1.061 to -0.009 | 0.0466 | no | 1.001 (2.4%) underpowered for 1% | met |
| I-props-1 | rush_att | -0.057 (-2.0%) | -0.093 to -0.020 | 0.0040 | **reject** | 0.069 (2.4%) underpowered for 1% | met |
| I-props-1 | rush_yds | +0.048 (+0.3%) | -0.073 to +0.176 | 0.4614 | no | 0.237 (1.4%) underpowered for 1% | not met |
| I-props-1 | rec | +0.001 (+0.1%) | -0.004 to +0.007 | 0.6525 | no | 0.011 (0.9%) | not met |
| I-props-1 | rec_yds | -0.035 (-0.2%) | -0.096 to +0.028 | 0.2580 | no | 0.117 (0.7%) | not met |
| C-props-1 | pass_att | -0.026 (-0.5%) | -0.137 to +0.082 | 0.6579 | no | 0.204 (3.9%) underpowered for 1% | not met |
| C-props-1 | pass_yds | +4.807 (+11.4%) | +3.916 to +5.669 | 0.0002 | **reject** | 1.663 (4.0%) underpowered for 1% | not met |
| C-props-1 | rush_att | -0.007 (-0.2%) | -0.032 to +0.019 | 0.5941 | no | 0.048 (1.7%) underpowered for 1% | not met |
| C-props-1 | rush_yds | +0.659 (+3.9%) | +0.494 to +0.819 | 0.0002 | **reject** | 0.306 (1.8%) underpowered for 1% | not met |
| C-props-1 | rec | +0.010 (+0.8%) | +0.004 to +0.015 | 0.0008 | **reject** | 0.011 (0.9%) | not met |
| C-props-1 | rec_yds | +0.658 (+4.1%) | +0.559 to +0.748 | 0.0002 | **reject** | 0.176 (1.1%) underpowered for 1% | not met |

## Verdict per market (the one winner rule)

| Market | Displaces TabPFN | Contenders that qualified | TabPFN clearly better than |
|---|---|---|---|
| pass_att | no: TabPFN stands | none | C-props-1 |
| pass_yds | no: TabPFN stands | none | I-props-1, C-props-1 |
| rush_att | no: TabPFN stands | none | I-props-1, C-props-1 |
| rush_yds | no: TabPFN stands | none | I-props-1, C-props-1 |
| rec | no contender qualified (TabPFN is not a candidate in rec; B-1.1 stands) | none | none |
| rec_yds | no contender qualified (TabPFN is not a candidate in rec_yds; level with B-1.1) | none | C-props-1 |

## Reported: each arm minus the frozen baseline (Holm over 18)

| Arm | Market | Mean diff (share of comparator CRPS) | 95% interval | p | Holm | Detectable diff at 80% power (share) |
|---|---|---|---|---|---|---|
| T-props-1 | pass_att | -1.330 (-21.5%) | -1.599 to -1.074 | 0.0002 | **reject** | 0.495 (8.0%) underpowered for 1% |
| T-props-1 | pass_yds | -12.674 (-23.6%) | -14.833 to -10.572 | 0.0002 | **reject** | 4.081 (7.6%) underpowered for 1% |
| T-props-1 | rush_att | -0.381 (-12.2%) | -0.426 to -0.336 | 0.0002 | **reject** | 0.086 (2.7%) underpowered for 1% |
| T-props-1 | rush_yds | -1.786 (-9.6%) | -1.973 to -1.587 | 0.0002 | **reject** | 0.364 (2.0%) underpowered for 1% |
| T-props-1 | rec | +0.012 (+1.0%) | +0.001 to +0.023 | 0.0316 | **reject** | 0.021 (1.7%) underpowered for 1% |
| T-props-1 | rec_yds | -0.931 (-5.4%) | -1.075 to -0.777 | 0.0002 | **reject** | 0.279 (1.6%) underpowered for 1% |
| I-props-1 | pass_att | -1.273 (-20.6%) | -1.537 to -1.018 | 0.0002 | **reject** | 0.490 (7.9%) underpowered for 1% |
| I-props-1 | pass_yds | -12.103 (-22.6%) | -14.339 to -9.911 | 0.0002 | **reject** | 4.234 (7.9%) underpowered for 1% |
| I-props-1 | rush_att | -0.338 (-10.8%) | -0.387 to -0.288 | 0.0002 | **reject** | 0.094 (3.0%) underpowered for 1% |
| I-props-1 | rush_yds | -1.497 (-8.1%) | -1.710 to -1.274 | 0.0002 | **reject** | 0.416 (2.2%) underpowered for 1% |
| I-props-1 | rec | -0.025 (-2.1%) | -0.034 to -0.016 | 0.0002 | **reject** | 0.017 (1.4%) underpowered for 1% |
| I-props-1 | rec_yds | -0.963 (-5.6%) | -1.095 to -0.823 | 0.0002 | **reject** | 0.257 (1.5%) underpowered for 1% |
| C-props-1 | pass_att | -1.007 (-16.3%) | -1.215 to -0.802 | 0.0002 | **reject** | 0.388 (6.3%) underpowered for 1% |
| C-props-1 | pass_yds | -6.755 (-12.6%) | -8.415 to -5.175 | 0.0002 | **reject** | 3.087 (5.8%) underpowered for 1% |
| C-props-1 | rush_att | -0.287 (-9.2%) | -0.324 to -0.250 | 0.0002 | **reject** | 0.071 (2.3%) underpowered for 1% |
| C-props-1 | rush_yds | -0.886 (-4.8%) | -1.073 to -0.704 | 0.0002 | **reject** | 0.348 (1.9%) underpowered for 1% |
| C-props-1 | rec | -0.017 (-1.4%) | -0.025 to -0.008 | 0.0004 | **reject** | 0.016 (1.3%) underpowered for 1% |
| C-props-1 | rec_yds | -0.269 (-1.6%) | -0.362 to -0.174 | 0.0002 | **reject** | 0.179 (1.0%) underpowered for 1% |

## Reported: TabPFN minus B-1.1

| Arm | Market | Mean diff (share of comparator CRPS) | 95% interval | p | Holm | Detectable diff at 80% power (share) |
|---|---|---|---|---|---|---|
| T-props-1 | pass_att | -0.349 (-6.7%) | -0.502 to -0.191 | 0.0002 | **reject** | 0.291 (5.6%) underpowered for 1% |
| T-props-1 | pass_yds | -1.112 (-2.6%) | -1.616 to -0.592 | 0.0002 | **reject** | 0.971 (2.3%) underpowered for 1% |
| T-props-1 | rush_att | -0.101 (-3.5%) | -0.130 to -0.071 | 0.0002 | **reject** | 0.056 (2.0%) underpowered for 1% |
| T-props-1 | rush_yds | -0.241 (-1.4%) | -0.366 to -0.119 | 0.0002 | **reject** | 0.234 (1.4%) underpowered for 1% |
| T-props-1 | rec | +0.038 (+3.2%) | +0.030 to +0.046 | 0.0002 | **reject** | 0.015 (1.3%) underpowered for 1% |
| T-props-1 | rec_yds | -0.004 (-0.0%) | -0.068 to +0.060 | 0.8863 | no | 0.122 (0.8%) |

## Reported: TabICLv2 minus CatBoost

| Arm | Market | Mean diff (share of comparator CRPS) | 95% interval | p | Holm | Detectable diff at 80% power (share) |
|---|---|---|---|---|---|---|
| I-props-1 | pass_att | -0.266 (-5.1%) | -0.386 to -0.142 | 0.0002 | **reject** | 0.231 (4.5%) underpowered for 1% |
| I-props-1 | pass_yds | -5.347 (-11.4%) | -6.406 to -4.270 | 0.0002 | **reject** | 2.038 (4.3%) underpowered for 1% |
| I-props-1 | rush_att | -0.051 (-1.8%) | -0.086 to -0.015 | 0.0040 | **reject** | 0.066 (2.3%) underpowered for 1% |
| I-props-1 | rush_yds | -0.611 (-3.5%) | -0.799 to -0.428 | 0.0002 | **reject** | 0.350 (2.0%) underpowered for 1% |
| I-props-1 | rec | -0.008 (-0.7%) | -0.013 to -0.004 | 0.0004 | **reject** | 0.009 (0.7%) |
| I-props-1 | rec_yds | -0.693 (-4.1%) | -0.797 to -0.582 | 0.0002 | **reject** | 0.200 (1.2%) underpowered for 1% |

## Reported: average of the three minus TabPFN

| Arm | Market | Mean diff (share of comparator CRPS) | 95% interval | p | Holm | Detectable diff at 80% power (share) |
|---|---|---|---|---|---|---|
| E-props-1 | pass_att | +0.035 (+0.7%) | -0.008 to +0.076 | 0.1112 | no | 0.080 (1.6%) underpowered for 1% |
| E-props-1 | pass_yds | +0.900 (+2.2%) | +0.555 to +1.223 | 0.0002 | **reject** | 0.633 (1.5%) underpowered for 1% |
| E-props-1 | rush_att | +0.012 (+0.5%) | +0.000 to +0.024 | 0.0446 | no | 0.023 (0.8%) |
| E-props-1 | rush_yds | +0.173 (+1.0%) | +0.098 to +0.249 | 0.0002 | **reject** | 0.144 (0.9%) |
| E-props-1 | rec | -0.034 (-2.8%) | -0.040 to -0.028 | 0.0002 | **reject** | 0.011 (0.9%) |
| E-props-1 | rec_yds | +0.002 (+0.0%) | -0.050 to +0.050 | 0.9273 | no | 0.095 (0.6%) |

## Reported: average of the three minus B-1.1

| Arm | Market | Mean diff (share of comparator CRPS) | 95% interval | p | Holm | Detectable diff at 80% power (share) |
|---|---|---|---|---|---|---|
| E-props-1 | pass_att | -0.314 (-6.0%) | -0.449 to -0.175 | 0.0002 | **reject** | 0.256 (4.9%) underpowered for 1% |
| E-props-1 | pass_yds | -0.212 (-0.5%) | -0.655 to +0.232 | 0.3546 | no | 0.845 (2.0%) underpowered for 1% |
| E-props-1 | rush_att | -0.088 (-3.1%) | -0.113 to -0.062 | 0.0002 | **reject** | 0.048 (1.7%) underpowered for 1% |
| E-props-1 | rush_yds | -0.069 (-0.4%) | -0.175 to +0.033 | 0.1892 | no | 0.196 (1.2%) underpowered for 1% |
| E-props-1 | rec | +0.004 (+0.4%) | -0.000 to +0.009 | 0.0664 | no | 0.009 (0.7%) |
| E-props-1 | rec_yds | -0.002 (-0.0%) | -0.051 to +0.048 | 0.9163 | no | 0.093 (0.6%) |

## Coverage of the central 50 / 80 / 90% intervals (brackets: a perfect forecast)

| Market | T-props-1 | I-props-1 | C-props-1 | E-props-1 |
|---|---|---|---|---|
| pass_att | 54.1% (53.9%) / 83.8% (82.6%) / 92.2% (90.9%) | 54.7% (54.2%) / 85.3% (82.6%) / 92.9% (90.9%) | 61.3% (52.9%) / 84.3% (82.0%) / 90.0% (91.1%) | 57.0% (52.9%) / 87.6% (82.5%) / 93.7% (90.8%) |
| pass_yds | 50.5% (50.1%) / 82.6% (81.0%) / 90.7% (89.9%) | 52.7% (50.3%) / 83.5% (81.1%) / 91.5% (89.9%) | 67.4% (49.7%) / 88.1% (80.5%) / 91.8% (89.6%) | 56.6% (50.0%) / 88.2% (81.1%) / 95.5% (89.8%) |
| rush_att | 57.2% (57.5%) / 84.5% (84.7%) / 92.9% (93.2%) | 56.9% (56.9%) / 84.2% (84.1%) / 93.6% (92.4%) | 56.8% (57.2%) / 83.8% (83.8%) / 91.5% (92.0%) | 58.0% (56.7%) / 85.9% (83.9%) / 94.3% (93.0%) |
| rush_yds | 52.8% (51.5%) / 82.7% (82.3%) / 90.8% (91.5%) | 53.5% (51.6%) / 82.5% (81.9%) / 91.7% (91.2%) | 56.7% (51.3%) / 84.0% (81.1%) / 90.0% (90.2%) | 55.2% (51.5%) / 83.8% (81.8%) / 93.1% (91.3%) |
| rec | 53.6% (66.1%) / 78.9% (88.4%) / 87.1% (95.0%) | 64.8% (64.3%) / 88.4% (88.6%) / 95.3% (95.4%) | 62.3% (64.1%) / 88.1% (87.9%) / 95.3% (95.1%) | 60.6% (64.5%) / 86.0% (87.8%) / 93.7% (95.1%) |
| rec_yds | 52.8% (53.9%) / 82.5% (84.2%) / 91.3% (93.1%) | 51.7% (51.5%) / 82.4% (83.0%) / 91.6% (92.4%) | 55.5% (51.3%) / 81.3% (81.7%) / 88.4% (91.4%) | 52.8% (51.6%) / 84.6% (83.1%) / 93.1% (92.6%) |

## Reproduction (today's rebuilt warehouse vs the recorded numbers)

| Market | TabPFN now | recorded | B-1.1 now | recorded (explore) | recorded (tune) | baseline now | recorded |
|---|---|---|---|---|---|---|---|
| pass_att | 4.8587 | 4.8587 | 5.2077 | 5.2077 | 5.2077 | 6.1885 | 6.1885 |
| pass_yds | 40.9269 | 40.9269 | 42.0390 | 42.0390 | 42.0390 | 53.6011 | 53.6011 |
| rush_att | 2.7439 | 2.7439 | 2.8446 | 2.8446 | 2.8446 | 3.1251 | 3.1251 |
| rush_yds | 16.7674 | 16.7674 | 17.0089 | 17.0089 | 17.0089 | 18.5536 | 18.5536 |
| rec | 1.2327 | 1.2327 | 1.1944 | 1.1944 | 1.1944 | 1.2210 | 1.2210 |
| rec_yds | 16.2190 | 16.2190 | 16.2227 | 16.2227 | 16.2227 | 17.1499 | 17.1499 |

## Feasibility

Scoring took about 55 minutes in total over three passes (the first two stopped on reporting-code bugs after every score was cached; the last pass only re-read the cache, so the 0.3 minutes the script printed is not the compute time). Peak memory 2422 MB, CPU only. TabICL AMP setting: auto; TabICL checkpoint SHA-256 0db9cb538f114e79026bf08f45f41ad8dd7ad2de2aaca9a5ca8cd3bd9748ae7a; TabPFN weights match the frozen record: True; packages tabicl 2.2.1, tabpfn 10.3.0, catboost 1.2.10.

| Market | TabPFN s | TabICL s (context rows) | CatBoost s | CatBoost chosen (loss, depth, trees) | NB size |
|---|---|---|---|---|---|
| pass_att | 53 | 43 (2,099) | 14 | ('RMSE', 4, 150) | 12.12 |
| pass_yds | 54 | 44 (2,099) | 14 | ('RMSE', 4, 150) | 3.30 |
| rush_att | 216 | 142 (3,789) | 17 | ('RMSE', 4, 150) | 5.44 |
| rush_yds | 212 | 138 (3,789) | 17 | ('Poisson', 4, 150) | 1.34 |
| rec | 357 | 773 (9,598) | 25 | ('Poisson', 4, 150) | 8.12 |
| rec_yds | 383 | 808 (9,598) | 24 | ('Poisson', 4, 150) | 0.99 |

## Plain-language reading (written after the run; does not change any rule or verdict)

**Result: nobody beat TabPFN in the four markets where TabPFN is the candidate (pass_att, pass_yds, rush_att, rush_yds); in rec and rec_yds TabPFN is not a candidate and nobody beat Engine B-1.1.** TabICLv2 is a close second, CatBoost is clearly behind.

- **TabICLv2** came within about 1-2% of TabPFN's forecast error in the passing and rushing markets, but was a little worse in pass yards, rush attempts and rush yards (1.4%, 1.6%, 1.7% higher error; each passes the registered multiple-test correction, but see the fit-noise caveat below: these gaps are only about 1.5 to 2 times TabICLv2's own refit noise, so read them as 'worse in this run', not as proven). In receptions it was better than TabPFN (3.0% lower), but TabPFN is the weak model in that market (it is worse than Engine B-1.1 there, as found before), and TabICLv2 is only level with B-1.1 (0.1% worse), so that is not a win over what we already run. In receiving yards TabPFN, TabICLv2 and B-1.1 are all level.
- **CatBoost** was worse than TabPFN in five of six markets, by 3% to 15%, and level with or worse than B-1.1 everywhere. In receptions it beat TabPFN (2.3%) but again not B-1.1. Remember what this CatBoost was: it predicts the average, and the spread comes from one fixed number per market, the same recipe as the ridge model. A CatBoost that predicts its own spread was not tested; this result says "CatBoost with one spread number loses", not that no CatBoost could win.
- **The three-way average** (the combination in the model list you pasted) was no better than TabPFN alone in the four markets TabPFN is being carried in, and clearly worse in pass yards and rush yards. It only helped in receptions, which is the market where TabPFN is weak. It is reported only; it could never have been the winner under the registered rules.
- **What this does to the live plan: nothing.** TabPFN's week-14 forecasts and the price test on pass attempts and rush attempts go ahead unchanged. No new model is proposed for a 2024-25 confirm, so 2024-25 stays untouched.

**How sure are we.** Both TabPFN and Engine B-1.1 reproduced their recorded scores exactly on today's rebuilt data, so the comparison is on the same footing. These are 2022-2023 scores, seasons already used for exploration, so this is a ranking of candidates and not a confirmed result. Most comparisons here could not reliably detect a 1% difference (the "underpowered" flags), so "level" means "no clear difference", not "equal". The error bars ignore the randomness of fitting the model itself: in the placebo check TabICLv2 on pass yards swung by about 0.9% of its error from one random shuffle to another (SD over six shuffles), which is about the size of the 1% margin we required, so small gaps involving it should not be over-read.

**Housekeeping to be upfront about.** The placebo check (models fitted on scrambled answers should not beat a no-information forecast) needed two amendments before any real score was read, both written down with their evidence in the pre-registration: the first reference (the frozen baseline) was itself worse than a no-information forecast in pass yards, so it was replaced; then one cell (TabICLv2, pass yards) tripped by chance on a single shuffle and was re-checked over five more shuffles, which swung both ways around zero. Neither change touches the winner rule.

**Claims in the pasted model list that were checked.** TabICLv2 (Inria, 2026, regression, open BSD-3 weights) and CatBoost (Apache-2.0) are real and were licence-checked. Mitra, TabDPT, TabFM, LimiX, MotherNet and TabR were not verified or tested. "Your existing XGBoost model" is only partly right: Engine B-1.1 uses XGBoost for the three yardage markets and other models for counts.

## Reading notes added 2026-12-05 after a devil's-advocate review (the registered verdicts and numbers above are unchanged)
- **Verdict table, rec and rec_yds:** the script's label "TabPFN stands" is wrong for these two markets, because TabPFN was never carried there (rec: worse than B-1.1; rec_yds: level with it). The rows now read as above. In rec, TabICLv2's interval coverage (64.8 / 88.4 / 95.3%) matches a perfect forecast (64.3 / 88.6 / 95.4%) and TabPFN's does not (53.6 / 78.9 / 87.1%).
- **Correction after the follow-up (docs/props_followup.md): the fit-noise concern below did not hold.** On real data the seed-to-seed noise is only 0.04-0.2% of CRPS for TabPFN and TabICLv2; the 0.9% swing came from the scrambled-answer placebo. TabPFN beat TabICLv2 by 1.3-1.7% in all four of its markets, in all five matched seeds. The selection and held-out points below still apply.
- **"Worse" is not "proven worse" (original note, partly superseded by the correction above).** TabPFN was chosen as the exploration winner on these same seasons and TabICLv2 got no such selection; TabPFN's pass_yds and rush_yds edge over B-1.1 did not hold on 2024-25 (docs/props_tabpfn_confirm.md); and one shuffle moved TabICLv2's pass_yds score by 1.55% in the wrong direction (SD about 0.9% over six shuffles). Single-fit gaps of 1.4-1.7% are therefore within about two standard deviations of fit noise, which the week bootstrap does not include.
- **CatBoost caveat:** all six markets chose the smallest setting offered (depth 4, 150 trees), so the grid was cut off at its low end, and the arm had one spread number per market. Its losses are not a verdict on tree models.
- **The three-way average included CatBoost,** a clearly weaker member; a TabPFN plus TabICLv2 average was not tested.
- **CRPS is not a price result.** A 1-2% CRPS difference says little about betting value; only the prospective price test does.
