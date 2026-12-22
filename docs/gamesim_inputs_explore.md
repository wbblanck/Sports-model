# Simulator input tests: explore results, 2017-2021 (2026-12-10)

Pre-registration: `docs/gamesim_inputs_preregistration.md` (amendments 1 and 2). Scripts: `scripts/gamesim_inputs_a.py`, `gamesim_inputs_fair.py`, `gamesim_inputs_bc.py`. Files: `data/backtests/gamesim_inputs_a_explore.json`, `gamesim_inputs_bc_explore.json`, `gamesim_inputs_fair_explore.parquet`.
**Everything below is in-sample: the settings were selected or fitted on these same seasons.** It is descriptive. The confirm seasons (2022-2025) have not been touched; no 2026 data has been used. Intervals use the first Holm step (0.05 / 3, two-sided) with the season-week cluster bootstrap (4,000 resamples, seed 7).

## Part A: factor construction (percent change in prediction loss vs the current h = 8, k = 8, r = 0.7; negative = lower loss)
| Piece | Mean over 7 targets | Interval |
|---|---|---|
| A1 half-life per target | -0.069% | -0.159 to +0.019 |
| A2 three windows (4, 8, 16) averaged | -0.016% | -0.033 to +0.001 |
| A3 offseason carry and prior weight (at h = 8) | -0.404% | -0.637 to -0.172 |
| A4 A1 + A3 | -0.438% | -0.633 to -0.245 |

Per target, A4: sack -0.02, scr 0.00, int -0.31, comp -0.02, ypc -0.58, ypr -0.73, proe -1.40 (percent).
Selected settings (h, k, r) for A4: sack (4, 16, 0.7), scr (8, 8, 0.7), int (2, 16, 0.7), comp (4, 8, 0.5), ypc (4, 8, 0.5), ypr (8, 16, 0.7), proe (8, 4, 0.7). A1 alone: sack 4, scr 8, int 2, comp 4, ypc 4, ypr 8, proe 8.

## Part B: game-level terms (fair margin from the G2 configuration, 1,217 games; MAE change vs fair alone, points; negative = closer to the actual margin)
| Spec | In-sample MAE change |
|---|---|
| All terms (B1 venue + B2 rest + B3 bye + B4 divisional x fair + B5 early x fair) | -0.0665 |
| B1 venue only | -0.0092 |
| B2 rest only | -0.0010 |
| B3 bye only | -0.0319 |
| B4 divisional only | -0.0158 |
| B5 early only | +0.0016 |
| All but B1 / B2 / B3 / B4 / B5 | -0.0533 / -0.0622 / -0.0197 / -0.0561 / -0.0636 |

Fitted coefficients, all terms together (rest per day of difference, bye flags in points, the two scale terms per point of fair margin): rest +0.076, home bye -1.83, away bye -0.88, divisional x fair +0.156, early x fair -0.042.

## Part C: recalibration from earlier seasons (walk-forward, evaluated 2019-2021)
- C1 win-probability recalibration: mean log-loss change -0.0025 (recalibrated minus raw). Platt coefficients fit on earlier seasons: slope 1.54 (2019), 1.40 (2020), 1.44 (2021); intercept -0.07 to -0.23.
- C2 margin scale: fitted scale 1.20 (clamped, 2019), 1.155 (2020), 1.105 (2021); mean MAE change when applied +0.040.

## Power for the confirm run (explore bootstrap scaled to 68 confirm season-weeks, 80% power at the Holm 0.05/3 level)
| Part | Smallest detectable change | Explore in-sample change (all terms / A4 / C1) |
|---|---|---|
| A | 0.293% of loss | -0.438% |
| B | 0.157 points of MAE | -0.0665 |
| C1 | 0.0129 log loss | -0.0025 |

## Next step
Confirm run (once): Part A selections and Part B coefficients frozen as in the JSON files above, fair margins for 2022-2025 simulated, Part C fit walk-forward; 2026 weeks 2-12 reported alongside as descriptive. Waiting for Will's go.
