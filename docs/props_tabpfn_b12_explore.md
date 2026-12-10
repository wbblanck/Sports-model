# T-props-2 (TabPFN on B-1.2 inputs) on the tune seasons (exploration)

Pre-registration: docs/props_tabpfn_b12_preregistration.md. Written by `scripts/props_tb12_explore.py`. Fitted on 2018-2021, scored on
2022-2023 weeks 2-18 only; no 2024+ outcome and no price was read. CRPS in the stat's own units, lower is better.

| Market | Rows | Baseline | Baseline CRPS | B-1.2 | T-props-2 |
|---|---|---|---|---|---|
| pass_att | 1,022 | B5 | 6.151 | 5.362 | 5.143 |
| pass_yds | 1,022 | B3 | 53.434 | 43.712 | 43.153 |
| rush_att | 1,872 | B4 | 3.120 | 2.868 | 2.788 |
| rush_yds | 1,872 | B3 | 18.630 | 17.175 | 17.008 |
| rec | 4,396 | B4 | 1.224 | 1.199 | 1.249 |
| rec_yds | 4,396 | B4 | 17.257 | 16.332 | 16.342 |

## G1: T-props-2 minus frozen baseline (95% week-clustered interval; Holm over 6 at 0.05)

| Market | Mean diff | Interval | SE | p | Holm | Detectable diff (80% power) | as share of B-1.2 gain |
|---|---|---|---|---|---|---|---|
| pass_att | -1.008 | -1.260 to -0.773 | 0.125 | 0.0002 | **reject** | 0.434 | 55% |
| pass_yds | -10.281 | -12.436 to -8.292 | 1.061 | 0.0002 | **reject** | 3.692 | 38% |
| rush_att | -0.332 | -0.383 to -0.281 | 0.026 | 0.0002 | **reject** | 0.091 | 36% |
| rush_yds | -1.621 | -1.814 to -1.407 | 0.103 | 0.0002 | **reject** | 0.358 | 25% |
| rec | +0.025 | +0.015 to +0.035 | 0.005 | 0.0002 | no | 0.018 | 71% |
| rec_yds | -0.915 | -1.041 to -0.776 | 0.068 | 0.0002 | **reject** | 0.235 | 25% |

## G2: T-props-2 minus Engine B-1.2 (95% week-clustered interval; Holm over 6 at 0.05)

| Market | Mean diff | Interval | SE | p | Holm | Detectable diff (80% power) | as share of B-1.2 gain |
|---|---|---|---|---|---|---|---|
| pass_att | -0.219 | -0.329 to -0.114 | 0.055 | 0.0002 | **reject** | 0.193 | 24% |
| pass_yds | -0.558 | -1.069 to -0.049 | 0.263 | 0.0326 | no | 0.914 | 9% |
| rush_att | -0.080 | -0.106 to -0.053 | 0.014 | 0.0002 | **reject** | 0.047 | 19% |
| rush_yds | -0.167 | -0.294 to -0.041 | 0.064 | 0.0066 | **reject** | 0.224 | 15% |
| rec | +0.051 | +0.041 to +0.060 | 0.005 | 0.0002 | no | 0.016 | 63% |
| rec_yds | +0.009 | -0.056 to +0.076 | 0.034 | 0.7861 | no | 0.117 | 13% |

## Coverage of the central 50 / 80 / 90% intervals (brackets: a perfect forecast)

| Market | T-props-2 |
|---|---|
| pass_att | 56.6% (53.3%) / 85.9% (82.4%) / 93.1% (90.9%) |
| pass_yds | 52.3% (50.1%) / 83.1% (80.5%) / 92.4% (90.1%) |
| rush_att | 57.0% (57.6%) / 84.7% (83.8%) / 92.6% (92.6%) |
| rush_yds | 52.8% (51.5%) / 81.9% (81.5%) / 90.7% (90.7%) |
| rec | 52.7% (66.6%) / 77.2% (88.7%) / 85.8% (95.3%) |
| rec_yds | 51.7% (52.7%) / 82.0% (83.9%) / 90.9% (93.1%) |

## Leak check (validation 2)

| Volume | Rows | Max abs diff vs list-only rebuild | Max abs diff without `played` column | NaN mismatches |
|---|---|---|---|---|
| attempts | 16,806 | 0.00e+00 | 0.00e+00 | 0 |
| carries | 16,806 | 0.00e+00 | 0.00e+00 | 0 |
| targets | 16,806 | 0.00e+00 | 0.00e+00 | 0 |

## Placebo (validation 3): TabPFN refit on shuffled outcomes minus baseline

| Market | Mean diff | Interval |
|---|---|---|
| pass_att | +0.018 | -0.191 to +0.214 |
| pass_yds | -2.317 | -4.822 to +0.024 |
| rush_att | +0.632 | +0.546 to +0.722 |
| rush_yds | +1.522 | +1.099 to +1.936 |
| rec | +0.198 | +0.177 to +0.219 |
| rec_yds | +2.122 | +1.874 to +2.362 |

## Feasibility

Wall time 27.7 min, peak memory 2421 MB, CPU only.

| Market | Context rows (of available) | Seconds |
|---|---|---|
| pass_att | 1,950 (1,950) | 40 |
| pass_yds | 1,950 (1,950) | 41 |
| rush_att | 3,475 (3,475) | 99 |
| rush_yds | 3,475 (3,475) | 99 |
| rec | 4,000 (8,818) | 272 |
| rec_yds | 4,000 (8,818) | 273 |

Carried to the confirm step (passes G1 and G2): pass_att, rush_att, rush_yds.
