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

## Added 2026-12-31 after a fresh reviewer read the code, while the runs were going and before any score was read
- The scoring script assumed the props come out in the same row order each time. They do not, so it would have stopped with an error. It now
  sorts them first. No simulation, setting or rule changed.
- Things to know when reading the result:
  - Moving target shares changes how many random numbers the player engine uses, so with and without the layer are not matched draw for draw.
    That adds noise to B, also in the rushing markets, which piece P does not touch.
  - Step 1 for piece T starts from the simulator's basic team numbers (`teams.factors` and last season's league rates), without the
    preseason win-total, play-action and quarterback/injury adjustments of the current simulator.
  - Test A covers weeks 2-18, as in the earlier simulator tests (512 games); week 1 is not in it.
  - The 2026 look counts only players with a stat line; players who played without one are left out instead of graded as zero.
  - The number of targets per receiver used (16 games in which he was targeted), the weight behind each position's average (50) and the defense's
    starting mix (8 games) were fixed, not chosen.
  - nflverse's coverage labels cover 88.6% of 2022 dropbacks, 91.9% of 2023, 96.0% of 2024 and 96.9% of 2025.
- The game run for 2025, seed 4, was cut off by an interruption and started again with the same command; the two 2026 runs ran out of memory
  and were started again one at a time. No score had been read.
- Will asked on 2026-12-31 for prop types to be shown one by one, not combined. Every prop type gets its own row for each comparison. The
  judged number B stays as frozen (all props), shown last.
