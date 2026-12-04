# Ridge and TabPFN on the tune seasons (exploration)

Pre-registration: docs/props_ridge_tabpfn_preregistration.md. Written by `scripts/props_ml_explore.py`. Fitted on 2018-2021, scored on
2022-2023 only; no 2024+ outcome and no price was read. CRPS in the stat's own units, lower is better.

| Market | Rows | Baseline | Baseline CRPS | B-1.1 | R-props-1 | T-props-1 |
|---|---|---|---|---|---|---|
| pass_att | 1,089 | B5 | 6.189 | 5.208 | 5.289 | 4.859 |
| pass_yds | 1,089 | B3 | 53.601 | 42.039 | 48.518 | 40.927 |
| rush_att | 2,029 | B4 | 3.125 | 2.845 | 2.860 | 2.744 |
| rush_yds | 2,029 | B3 | 18.554 | 17.009 | 17.906 | 16.767 |
| rec | 4,738 | B4 | 1.221 | 1.194 | 1.201 | 1.233 |
| rec_yds | 4,738 | B4 | 17.150 | 16.223 | 16.992 | 16.219 |

## G1: arm minus frozen baseline (95% week-clustered interval; Holm over 12 at 0.05)

| Arm | Market | Mean diff | Interval | SE | p | Holm | Detectable diff (80% power) | as share of B-1.1 gain |
|---|---|---|---|---|---|---|---|---|
| R-props-1 | pass_att | -0.900 | -1.063 to -0.743 | 0.082 | 0.0002 | **reject** | 0.304 | 31% |
| R-props-1 | pass_yds | -5.083 | -6.518 to -3.816 | 0.686 | 0.0002 | **reject** | 2.543 | 22% |
| R-props-1 | rush_att | -0.265 | -0.302 to -0.227 | 0.019 | 0.0002 | **reject** | 0.071 | 25% |
| R-props-1 | rush_yds | -0.648 | -0.822 to -0.486 | 0.086 | 0.0002 | **reject** | 0.317 | 21% |
| R-props-1 | rec | -0.020 | -0.027 to -0.013 | 0.004 | 0.0002 | **reject** | 0.013 | 51% |
| R-props-1 | rec_yds | -0.158 | -0.257 to -0.058 | 0.051 | 0.0032 | **reject** | 0.189 | 20% |
| T-props-1 | pass_att | -1.330 | -1.599 to -1.074 | 0.133 | 0.0002 | **reject** | 0.495 | 50% |
| T-props-1 | pass_yds | -12.674 | -14.833 to -10.572 | 1.101 | 0.0002 | **reject** | 4.081 | 35% |
| T-props-1 | rush_att | -0.381 | -0.426 to -0.336 | 0.023 | 0.0002 | **reject** | 0.086 | 31% |
| T-props-1 | rush_yds | -1.786 | -1.973 to -1.587 | 0.098 | 0.0002 | **reject** | 0.364 | 24% |
| T-props-1 | rec | +0.012 | +0.001 to +0.023 | 0.006 | 0.0316 | no | 0.021 | 77% |
| T-props-1 | rec_yds | -0.931 | -1.075 to -0.777 | 0.075 | 0.0002 | **reject** | 0.279 | 30% |

## G2: arm minus Engine B-1.1 (95% week-clustered interval; Holm over 12 at 0.05)

| Arm | Market | Mean diff | Interval | SE | p | Holm | Detectable diff (80% power) | as share of B-1.1 gain |
|---|---|---|---|---|---|---|---|---|
| R-props-1 | pass_att | +0.081 | +0.011 to +0.156 | 0.037 | 0.0236 | no | 0.139 | 14% |
| R-props-1 | pass_yds | +6.479 | +5.313 to +7.575 | 0.580 | 0.0002 | no | 2.148 | 19% |
| R-props-1 | rush_att | +0.016 | -0.004 to +0.036 | 0.010 | 0.1180 | no | 0.038 | 13% |
| R-props-1 | rush_yds | +0.897 | +0.701 to +1.087 | 0.099 | 0.0002 | no | 0.368 | 24% |
| R-props-1 | rec | +0.006 | +0.002 to +0.010 | 0.002 | 0.0018 | no | 0.008 | 28% |
| R-props-1 | rec_yds | +0.769 | +0.660 to +0.874 | 0.055 | 0.0002 | no | 0.203 | 22% |
| T-props-1 | pass_att | -0.349 | -0.502 to -0.191 | 0.079 | 0.0002 | **reject** | 0.291 | 30% |
| T-props-1 | pass_yds | -1.112 | -1.616 to -0.592 | 0.262 | 0.0002 | **reject** | 0.971 | 8% |
| T-props-1 | rush_att | -0.101 | -0.130 to -0.071 | 0.015 | 0.0002 | **reject** | 0.056 | 20% |
| T-props-1 | rush_yds | -0.241 | -0.366 to -0.119 | 0.063 | 0.0002 | **reject** | 0.234 | 15% |
| T-props-1 | rec | +0.038 | +0.030 to +0.046 | 0.004 | 0.0002 | no | 0.015 | 56% |
| T-props-1 | rec_yds | -0.004 | -0.068 to +0.060 | 0.033 | 0.8863 | no | 0.122 | 13% |

## T-props-1 minus R-props-1 (reported, not gated)

| Market | Mean diff | Interval |
|---|---|---|
| pass_att | -0.430 | -0.589 to -0.270 |
| pass_yds | -7.591 | -8.772 to -6.376 |
| rush_att | -0.116 | -0.148 to -0.084 |
| rush_yds | -1.139 | -1.326 to -0.955 |
| rec | +0.032 | +0.024 to +0.040 |
| rec_yds | -0.773 | -0.893 to -0.647 |

## Coverage of the central 50 / 80 / 90% intervals (brackets: a perfect forecast)

| Market | R-props-1 | T-props-1 |
|---|---|---|
| pass_att | 63.7% (52.9%) / 85.7% (81.6%) / 91.2% (90.6%) | 54.1% (53.9%) / 83.8% (82.6%) / 92.2% (90.9%) |
| pass_yds | 70.6% (49.7%) / 89.5% (80.5%) / 93.6% (89.5%) | 50.5% (50.1%) / 82.6% (81.0%) / 90.7% (89.9%) |
| rush_att | 59.5% (57.6%) / 85.1% (83.8%) / 92.3% (92.5%) | 57.2% (57.5%) / 84.5% (84.7%) / 92.9% (93.2%) |
| rush_yds | 60.6% (51.7%) / 87.3% (81.5%) / 93.0% (91.0%) | 52.8% (51.5%) / 82.7% (82.3%) / 90.8% (91.5%) |
| rec | 63.6% (64.8%) / 87.8% (87.6%) / 95.4% (95.2%) | 53.6% (66.1%) / 78.9% (88.4%) / 87.1% (95.0%) |
| rec_yds | 56.7% (51.7%) / 82.8% (81.8%) / 91.2% (92.0%) | 52.8% (53.9%) / 82.5% (84.2%) / 91.3% (93.1%) |

## Feasibility

Wall time 19.3 min, peak memory 2613 MB, CPU only.

| Market | Ridge alpha | NB size | TabPFN context rows (of available) | TabPFN seconds |
|---|---|---|---|---|
| pass_att | 100 | 9.92 | 2,099 (2,099) | 49 |
| pass_yds | 10 | 2.70 | 2,099 (2,099) | 48 |
| rush_att | 10 | 4.92 | 3,789 (3,789) | 183 |
| rush_yds | 10 | 1.10 | 3,789 (3,789) | 192 |
| rec | 10 | 8.12 | 4,000 (9,598) | 324 |
| rec_yds | 10 | 0.90 | 4,000 (9,598) | 342 |

## Placebo (validation 3): ridge refit on shuffled outcomes minus baseline

| Market | Mean diff | Interval |
|---|---|---|
| pass_att | +0.267 | +0.109 to +0.414 |
| pass_yds | +1.495 | -0.160 to +3.036 |
| rush_att | +0.644 | +0.564 to +0.722 |
| rush_yds | +1.772 | +1.381 to +2.149 |
| rec | +0.182 | +0.163 to +0.201 |
| rec_yds | +2.403 | +2.186 to +2.612 |

Carried to the confirm step (passes G1 and G2): T-props-1|pass_att, T-props-1|pass_yds, T-props-1|rush_att, T-props-1|rush_yds.
