# Simulator input tests: confirm results, 2022-2025 (run once, 2026-12-10)

Pre-registration: `docs/gamesim_inputs_preregistration.md` (amendments 1 and 2). Explore stage: `docs/gamesim_inputs_explore.md`. Settings and coefficients were frozen from the explore stage and nothing was refit. Files: `data/backtests/gamesim_inputs_a_confirm.json`, `gamesim_inputs_bc_confirm.json`, `gamesim_inputs_desc2026.json`, `gamesim_inputs_fair_confirm.parquet`, `gamesim_inputs_fair_desc2026.parquet`.
These 2022-2025 games were already used once for the simulator's margin and closing-line tests, so this is a second look with different statistics. The simulator's margin error on them reproduces the earlier registered G2 figure (10.094 here, 10.098 in `docs/gamesim_confirm.md`). Intervals for the primary verdicts are at the first Holm step (0.05 / 3, two-sided); 95% intervals are shown for the per-piece rows.

## Primary verdicts (family of 3, Holm 0.05)

| Part | Statistic | Result | Interval | Verdict by the pre-registered rule |
|---|---|---|---|---|
| A bundle (A4) | mean percent change in factor prediction loss, 7 targets (negative = lower loss) | -0.372% | -0.630 to -0.093 | interval entirely on the improvement side: **pass** |
| B bundle (all terms) | change in margin MAE vs fair, points (negative = closer) | +0.085 | -0.045 to +0.218 | interval includes zero: **inconclusive** |
| C1 recalibrated win probability | change in log loss vs raw (negative = better) | -0.0002 | -0.0075 to +0.0073 | interval includes zero: **inconclusive** |

Smallest detectable change at 80% power, from the explore stage: A 0.293%, B 0.157 points, C1 0.0129 log loss.

## Part A per piece (percent change in loss vs h = 8, k = 8, r = 0.7; 7-target mean, Holm-level interval)

| Piece | Mean | Interval |
|---|---|---|
| A1 half-life per target | -0.004% | -0.099 to +0.092 |
| A2 three windows averaged | -0.017% | -0.037 to +0.003 |
| A3 offseason carry and prior weight | -0.318% | -0.629 to +0.036 |
| A4 = A1 + A3 | -0.372% | -0.630 to -0.093 |

A4 per target (percent change, Holm-level interval):

| Target | Change | Interval |
|---|---|---|
| sack | -0.00 | -0.12 to +0.10 |
| scr | +0.00 | +0.00 to +0.00 |
| int | -0.30 | -0.51 to -0.11 |
| comp | -0.00 | -0.03 to +0.03 |
| ypc | +0.37 | -0.66 to +1.49 |
| ypr | -1.27 | -2.24 to -0.26 |
| proe | -1.39 | -2.52 to -0.20 |

## Part B per piece (change in margin MAE, points; negative = closer to the actual margin)

| Spec | Mean | Holm-level interval | 95% interval |
|---|---|---|---|
| All terms | +0.0848 | -0.045 to +0.218 | -0.023 to +0.193 |
| B1 venue only | +0.0664 | -0.048 to +0.182 | -0.026 to +0.160 |
| B2 rest only | -0.0013 | -0.005 to +0.002 | -0.004 to +0.002 |
| B3 bye only | -0.0063 | -0.060 to +0.046 | -0.052 to +0.036 |
| B4 divisional only | +0.0338 | -0.007 to +0.074 | +0.002 to +0.066 |
| B5 early season only | +0.0005 | -0.003 to +0.004 | -0.002 to +0.003 |
| All but B1 | +0.0211 | -0.055 to +0.092 | -0.041 to +0.081 |
| All but B2 | +0.0848 | -0.046 to +0.217 | -0.023 to +0.193 |
| All but B3 | +0.0925 | -0.028 to +0.215 | -0.001 to +0.192 |
| All but B4 | +0.0575 | -0.066 to +0.183 | -0.045 to +0.160 |
| All but B5 | +0.0847 | -0.045 to +0.218 | -0.023 to +0.194 |

## Part C

- C1 log-loss change -0.0002 (Holm-level -0.0075 to +0.0073). Platt coefficients fit on earlier seasons: slope 1.38 (2022), 1.31 (2023), 1.23 (2024), 1.25 (2025); intercept -0.24 to -0.17.
- C2 margin scale (descriptive): MAE change +0.0122 (-0.031 to +0.054); fitted scale 1.154 to 1.132.

## 2026 weeks 2-12 (descriptive only; same frozen settings; 163 games; 95% intervals)

| Part | Result | 95% interval |
|---|---|---|
| A4 mean % change in loss | +0.053% | -0.362 to +0.495 |
| B all terms, MAE change | -0.097 | -0.343 to +0.112 |
| C1 log-loss change | -0.0111 | -0.0271 to +0.0043 |

## What changes in the engine
Nothing. No setting here has been put into the simulator; that is a separate decision for Will. The frozen held-out configuration (2026 weeks 14-18) is unchanged. 2026 weeks 14-18 were not touched.
