# Coverage groups in the simulator: freeze (2026-12-31)

Rules: docs/gamesim_shells_preregistration.md, Amendment 1. Committed before anything on 2024-2025 is scored. The runner was started on 2024
props and on 2026 weeks 9-13 at 40 and 400 simulations only to see that it finishes; only row counts and gaps were read, no score.

## Settings chosen on 2022-2023 (every one tried is in data/backtests/gamesim_shells_k.json)
| | grouping | pull | kept parts |
|---|---|---|---|
| P, who gets the ball | man, Cover 3, two-deep zone | 25 targets toward his position | target share; catches (25); yards per catch (position only) |
| T, the offense's completions, sacks, interceptions, yards | man, zone | 800 plays toward no change | all four |

Scores at predicting 2022-2023 plays, the seasons the settings were chosen on (so too kind to the layer):
- P: who was targeted 1.99085 without, 1.99060 with; caught or not 0.626725 without, 0.626724 with; squared yards error per catch 94.9943
  without, 94.9938 with.
- T: 0.895575 without, 0.895569 with, per dropback. The average move in completion chance is about 0.1 points (log-odds spread 0.0052).

## Runs
- Games: 4,000 simulations, seeds 1-4, averaged. The older simulator: seed 1 only.
- Props: 2,000 simulations, seeds 1-2, averaged. 2026 weeks 9-13: 4,000 simulations, seeds 1-2.
- "Changing the seed flips the sign" is read from each seed's own difference.

## What the test can see
- A, from 511 practice games of 2022-2023: with one seed the per-game spread of the difference is 0.381; on 2023, one seed 0.388 and 0.384,
  two averaged 0.296. The move in a game's margin agreed between two seeds at only 0.16, so most of what moves is simulation noise. Four
  seeds project to a spread of 0.24, which on 512 games is a smallest visible difference of 0.030 points of |margin error| + |total error|
  (80% of the time, two-sided 0.05), or 0.033 at 0.025.
- B, from the published man/zone interval on 17,295 props (-0.0009 to +0.0007, standard error 0.0004): 0.0013 of log loss at two-sided 0.025.
- The practice difference on 2022-2023 (one seed) was -0.004, 95% range -0.039 to +0.032. It is not evidence: the settings were chosen there.
