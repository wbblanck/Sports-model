# Follow-up: fit noise, seed averaging, TabPFN + TabICLv2 average, fairer CatBoost

Pre-registration: docs/props_followup_preregistration.md. Written by `scripts/props_followup.py --stage real`. Fitted on 2018-2021, scored on 2022-2023
only (exploration seasons, already read by the bake-off: everything here is a hypothesis). No 2024+ outcome and no price was read. CRPS in the stat's own units, lower is better.

| Market | Rows | Baseline | B-1.1 | T5 (TabPFN x5) | I5 (TabICLv2 x5) | TI (average of T5 and I5) | C2 (CatBoost, fairer) |
|---|---|---|---|---|---|---|---|
| pass_att | 1,089 | 6.189 | 5.208 | 4.858 | 4.921 | 4.869 | 5.283 |
| pass_yds | 1,089 | 53.601 | 42.039 | 40.908 | 41.473 | 41.043 | 47.526 |
| rush_att | 2,029 | 3.125 | 2.845 | 2.741 | 2.781 | 2.751 | 2.792 |
| rush_yds | 2,029 | 18.554 | 17.009 | 16.750 | 17.031 | 16.827 | 17.062 |

## Question 1: fit noise (SD of mean CRPS across the five seeds, as a share of CRPS) and what averaging does

| Market | Model | Five single-seed scores | SD across seeds | Seed average | Average vs mean of singles |
|---|---|---|---|---|---|
| pass_att | TabPFN | 4.859, 4.862, 4.867, 4.856, 4.854 | 0.10% | 4.858 | -0.03% |
| pass_att | TabICLv2 | 4.916, 4.925, 4.923, 4.930, 4.921 | 0.11% | 4.921 | -0.04% |
| pass_att | CatBoost fairer | 5.318, 5.323, 5.320, 5.342, 5.248 | 0.68% | 5.283 | -0.51% |
| pass_att | average of the two | 4.865, 4.871, 4.875, 4.871, 4.865 | 0.08% | 4.869 | -0.02% |
| pass_yds | TabPFN | 40.927, 40.927, 40.927, 40.873, 40.947 | 0.07% | 40.908 | -0.03% |
| pass_yds | TabICLv2 | 41.498, 41.554, 41.433, 41.498, 41.439 | 0.12% | 41.473 | -0.03% |
| pass_yds | CatBoost fairer | 48.068, 47.692, 47.696, 47.871, 47.649 | 0.37% | 47.526 | -0.56% |
| pass_yds | average of the two | 41.057, 41.069, 41.032, 41.040, 41.045 | 0.04% | 41.043 | -0.01% |
| rush_att | TabPFN | 2.744, 2.740, 2.742, 2.742, 2.741 | 0.05% | 2.741 | -0.03% |
| rush_att | TabICLv2 | 2.787, 2.780, 2.779, 2.776, 2.789 | 0.20% | 2.781 | -0.04% |
| rush_att | CatBoost fairer | 2.793, 2.796, 2.796, 2.799, 2.793 | 0.09% | 2.792 | -0.14% |
| rush_att | average of the two | 2.755, 2.750, 2.751, 2.749, 2.754 | 0.09% | 2.751 | -0.02% |
| rush_yds | TabPFN | 16.767, 16.750, 16.753, 16.739, 16.757 | 0.06% | 16.750 | -0.02% |
| rush_yds | TabICLv2 | 17.057, 17.036, 17.016, 17.022, 17.051 | 0.10% | 17.031 | -0.03% |
| rush_yds | CatBoost fairer | 17.172, 17.126, 17.110, 17.102, 17.145 | 0.17% | 17.062 | -0.40% |
| rush_yds | average of the two | 16.846, 16.827, 16.822, 16.819, 16.834 | 0.06% | 16.827 | -0.01% |

## Family H: contender minus T5 (Holm over 12)

| Arm | Market | Mean diff (share of comparator CRPS) | 95% interval | p | Holm | Detectable diff at 80% power (share) |
|---|---|---|---|---|---|---|
| I5 (TabICLv2, 5 seeds) | pass_att | +0.063 (+1.3%) | +0.012 to +0.115 | 0.0176 | no | 0.098 (2.0%) underpowered for 1% |
| I5 (TabICLv2, 5 seeds) | pass_yds | +0.566 (+1.4%) | +0.251 to +0.883 | 0.0004 | **reject** | 0.588 (1.4%) underpowered for 1% |
| I5 (TabICLv2, 5 seeds) | rush_att | +0.040 (+1.5%) | +0.017 to +0.063 | 0.0014 | **reject** | 0.044 (1.6%) underpowered for 1% |
| I5 (TabICLv2, 5 seeds) | rush_yds | +0.280 (+1.7%) | +0.139 to +0.424 | 0.0002 | **reject** | 0.269 (1.6%) underpowered for 1% |
| TI (average of the two) | pass_att | +0.011 (+0.2%) | -0.014 to +0.036 | 0.4054 | no | 0.047 (1.0%) |
| TI (average of the two) | pass_yds | +0.135 (+0.3%) | -0.021 to +0.291 | 0.0870 | no | 0.291 (0.7%) |
| TI (average of the two) | rush_att | +0.010 (+0.4%) | -0.002 to +0.022 | 0.0892 | no | 0.022 (0.8%) |
| TI (average of the two) | rush_yds | +0.077 (+0.5%) | +0.008 to +0.149 | 0.0274 | no | 0.133 (0.8%) |
| C2 (CatBoost, fairer) | pass_att | +0.425 (+8.7%) | +0.318 to +0.529 | 0.0002 | **reject** | 0.200 (4.1%) underpowered for 1% |
| C2 (CatBoost, fairer) | pass_yds | +6.618 (+16.2%) | +5.513 to +7.742 | 0.0002 | **reject** | 2.082 (5.1%) underpowered for 1% |
| C2 (CatBoost, fairer) | rush_att | +0.051 (+1.8%) | +0.029 to +0.073 | 0.0002 | **reject** | 0.041 (1.5%) underpowered for 1% |
| C2 (CatBoost, fairer) | rush_yds | +0.312 (+1.9%) | +0.197 to +0.424 | 0.0002 | **reject** | 0.212 (1.3%) underpowered for 1% |

## Family B: contender minus Engine B-1.1 (Holm over 12)

| Arm | Market | Mean diff (share of comparator CRPS) | 95% interval | p | Holm | Detectable diff at 80% power (share) |
|---|---|---|---|---|---|---|
| I5 (TabICLv2, 5 seeds) | pass_att | -0.287 (-5.5%) | -0.457 to -0.109 | 0.0014 | **reject** | 0.327 (6.3%) underpowered for 1% |
| I5 (TabICLv2, 5 seeds) | pass_yds | -0.566 (-1.3%) | -1.102 to -0.014 | 0.0436 | no | 1.030 (2.4%) underpowered for 1% |
| I5 (TabICLv2, 5 seeds) | rush_att | -0.063 (-2.2%) | -0.097 to -0.027 | 0.0016 | **reject** | 0.066 (2.3%) underpowered for 1% |
| I5 (TabICLv2, 5 seeds) | rush_yds | +0.022 (+0.1%) | -0.090 to +0.138 | 0.7195 | no | 0.216 (1.3%) underpowered for 1% |
| TI (average of the two) | pass_att | -0.339 (-6.5%) | -0.499 to -0.174 | 0.0002 | **reject** | 0.305 (5.9%) underpowered for 1% |
| TI (average of the two) | pass_yds | -0.996 (-2.4%) | -1.496 to -0.467 | 0.0002 | **reject** | 0.967 (2.3%) underpowered for 1% |
| TI (average of the two) | rush_att | -0.093 (-3.3%) | -0.123 to -0.062 | 0.0002 | **reject** | 0.057 (2.0%) underpowered for 1% |
| TI (average of the two) | rush_yds | -0.181 (-1.1%) | -0.280 to -0.083 | 0.0004 | **reject** | 0.186 (1.1%) underpowered for 1% |
| C2 (CatBoost, fairer) | pass_att | +0.075 (+1.4%) | -0.036 to +0.185 | 0.1818 | no | 0.209 (4.0%) underpowered for 1% |
| C2 (CatBoost, fairer) | pass_yds | +5.487 (+13.1%) | +4.446 to +6.537 | 0.0002 | **reject** | 1.953 (4.6%) underpowered for 1% |
| C2 (CatBoost, fairer) | rush_att | -0.053 (-1.9%) | -0.082 to -0.023 | 0.0006 | **reject** | 0.056 (2.0%) underpowered for 1% |
| C2 (CatBoost, fairer) | rush_yds | +0.053 (+0.3%) | -0.076 to +0.186 | 0.4284 | no | 0.248 (1.5%) underpowered for 1% |

## Verdict per market (the one winner rule; condition 3 = better than TabPFN in all five seed-matched pairs)

| Market | Displaces TabPFN | I5 (H+floor / B / 5 pairs) | TI (H+floor / B / 5 pairs) | C2 (H+floor / B / 5 pairs) |
|---|---|---|---|---|
| pass_att | no: TabPFN stands | no / yes / no | no / yes / no | no / no / no |
| pass_yds | no: TabPFN stands | no / no / no | no / yes / no | no / no / no |
| rush_att | no: TabPFN stands | no / yes / no | no / yes / no | no / yes / no |
| rush_yds | no: TabPFN stands | no / no / no | no / yes / no | no / no / no |

## Reported: T5 minus B-1.1

| Arm | Market | Mean diff (share of comparator CRPS) | 95% interval | p | Holm | Detectable diff at 80% power (share) |
|---|---|---|---|---|---|---|
| T5 | pass_att | -0.350 (-6.7%) | -0.502 to -0.193 | 0.0002 | **reject** | 0.291 (5.6%) underpowered for 1% |
| T5 | pass_yds | -1.131 (-2.7%) | -1.633 to -0.610 | 0.0002 | **reject** | 0.969 (2.3%) underpowered for 1% |
| T5 | rush_att | -0.104 (-3.6%) | -0.133 to -0.074 | 0.0002 | **reject** | 0.056 (2.0%) underpowered for 1% |
| T5 | rush_yds | -0.259 (-1.5%) | -0.388 to -0.135 | 0.0002 | **reject** | 0.239 (1.4%) underpowered for 1% |

## Reported: I5 minus T5

| Arm | Market | Mean diff (share of comparator CRPS) | 95% interval | p | Holm | Detectable diff at 80% power (share) |
|---|---|---|---|---|---|---|
| I5 | pass_att | +0.063 (+1.3%) | +0.012 to +0.115 | 0.0176 | **reject** | 0.098 (2.0%) underpowered for 1% |
| I5 | pass_yds | +0.566 (+1.4%) | +0.251 to +0.883 | 0.0004 | **reject** | 0.588 (1.4%) underpowered for 1% |
| I5 | rush_att | +0.040 (+1.5%) | +0.017 to +0.063 | 0.0014 | **reject** | 0.044 (1.6%) underpowered for 1% |
| I5 | rush_yds | +0.280 (+1.7%) | +0.139 to +0.424 | 0.0002 | **reject** | 0.269 (1.6%) underpowered for 1% |

## C2 settings

| Market | Chosen (loss, depth, trees, L2) | NB sizes by third of predicted mean (seed 0 fit) |
|---|---|---|
| pass_att | ('RMSE', 4, 150, 3.0) | see JSON |
| pass_yds | ('RMSE', 4, 150, 3.0) | see JSON |
| rush_att | ('RMSE', 4, 300, 10.0) | see JSON |
| rush_yds | ('Poisson', 6, 150, 10.0) | see JSON |

## Reproduction (this run's seed-0 scores against the bake-off)

| Market | T seed 0 | bake-off | I seed 42 | bake-off | B-1.1 now | bake-off | baseline now | bake-off |
|---|---|---|---|---|---|---|---|---|
| pass_att | 4.8587 | 4.8587 | 4.9156 | 4.9156 | 5.2077 | 5.2077 | 6.1885 | 6.1885 |
| pass_yds | 40.9269 | 40.9269 | 41.4983 | 41.4983 | 42.0390 | 42.0390 | 53.6011 | 53.6011 |
| rush_att | 2.7439 | 2.7439 | 2.7873 | 2.7873 | 2.8446 | 2.8446 | 3.1251 | 3.1251 |
| rush_yds | 16.7674 | 16.7674 | 17.0566 | 17.0566 | 17.0089 | 17.0089 | 18.5536 | 18.5536 |

Peak memory 5401 MB, CPU only.

## Plain-language reading (written after the run; changes no rule or verdict)

**Result: nobody displaces TabPFN in any of the four markets.** Averaging seeds, averaging TabPFN with TabICLv2, and a fairer CatBoost all fail the registered winner rule.

- **Fit noise is small on real data, much smaller than I said.** Across five seeds the SD of each model's score is 0.04% to 0.2% of CRPS for TabPFN and TabICLv2 (CatBoost 0.1% to 0.7%). Averaging seeds changes a score by about 0.03%. The 0.9% swing in the earlier placebo came from fitting TabICLv2 to *scrambled* answers, where there is nothing real to learn and the fit wanders; it does not carry over to real data. So the devil's-advocate point that TabPFN's lead over TabICLv2 sits inside fit noise was **wrong**: that lead is 1.3% to 1.7% in all four markets, roughly ten times the seed noise, and in each market TabPFN beat TabICLv2 in every one of the five matched seeds.
- **The TabPFN + TabICLv2 average did not help.** It sits between the two (0.2% to 0.5% worse than TabPFN alone, none clearly), and it beats Engine B-1.1 in all four markets, but so does TabPFN alone, by more. The extra model dilutes the better one.
- **The fairer CatBoost is still behind.** Better in the two rushing markets than the first CatBoost (rush_att 2.792 vs 2.838; rush_yds 17.062 vs 17.667), worse in the two passing markets (pass_att 5.283 vs 5.182; pass_yds 47.526 vs 46.846), so the wider grid and the spread-by-forecast did not uniformly help. It is 1.8% to 16% worse than TabPFN. Its chosen settings were mostly interior this time (the corner worry was largely met), apart from depth 6 in rush_yds.
- **What stays standing from the devil's-advocate review:** the 2022-23 seasons were TabPFN's selection seasons (its held-out record on 2024-25 is the pass_att and rush_att pass and the pass_yds and rush_yds fail already recorded), CRPS is not a price result, and most comparisons are underpowered for a 1% difference. What did not stand: the fit-noise concern, above.
- **What this does to the plan:** nothing. TabPFN stays the candidate, its week-14 forecasts and the price test go ahead unchanged, and no new model goes to a 2024-25 confirm.
