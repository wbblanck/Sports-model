# Opponent-adjusted team factors: explore stage (2026-12-17; seasons 2017-2021, scored weeks 2-18; 2015-2016 history)

Pre-registration `docs/gamesim_opp_adjust_preregistration.md` with Amendment 1. Code `src/nflbet/gamesim/opp_adjust.py`, run `scripts/gamesim_opp_adjust.py explore`, output `data/backtests/gamesim_oppadj_explore.json`. Data: the frozen nflverse snapshot (all 16 checksums verified before the run). Known-answer tests (8) passed before the run: lambda 0 equals the existing factors, hand case, planted unbalanced schedule recovered (seq and joint), placebo does not recover it, no-effect world, no-leak and row-order checks, joint convergence.
Run note: the first launch of the run used forked workers, hung without producing output, and was killed; the second launch hit the memory limit while loading data in each worker and was killed; the third (workers spawned, data loaded once) completed. No result from the first two launches was seen. Nothing in the design changed between launches.
Everything below is in-sample on the explore seasons (lambda and construction were chosen on them), so it is descriptive. **Nothing here is a confirm result.** Percent change is in the 6-target mean loss, negative = adjusted predicts better; intervals are season-week cluster bootstrap (4,000 resamples, seed 7) at the first Holm step (tail 0.0125) unless stated.

## Construction chosen by the pre-registered rule
At baseline settings (h 8, k 8, r 0.7) with per-target lambda: seq mean change -0.158, joint -0.184. Rule: lower wins, so **joint** is carried to confirm. The joint solve reached its tolerance (1e-6) in at most 34 passes (limit 60).

## Selected lambda per target (explore loss; grid 0, 0.25, 0.5, 0.75, 1)
| Construction, settings | sack | scr | int | comp | ypc | ypr |
|---|---|---|---|---|---|---|
| joint, baseline (P1 on confirm) | 1 | 1 | 0.75 | 0.75 | 1 | 1 |
| joint, Part A settings (P2 on confirm) | 1 | 1 | 1 | 0.5 | 1 | 1 |
| seq, baseline (descriptive) | 0.75 | 1 | 0.25 | 0.75 | 1 | 1 |
| seq, Part A settings (descriptive) | 0.75 | 1 | 0 | 0.5 | 1 | 1 |

## Explore results (6-target mean percent change in loss vs unadjusted at the same settings)
| Arm | Selected lambda | Interval | lambda = 1 for every target (95%) |
|---|---|---|---|
| joint, baseline (P1) | -0.184 | -0.309 to -0.057 | -0.184 (-0.295 to -0.071) |
| joint, Part A settings (P2) | -0.067 | -0.147 to +0.017 | -0.067 (-0.137 to +0.005) |
| seq, baseline | -0.158 | -0.285 to -0.029 | -0.154 (-0.267 to -0.042) |
| seq, Part A settings | -0.086 | -0.170 to -0.004 | -0.085 (-0.158 to -0.013) |

Per target, joint baseline (selected lambda): sack -0.04, scr -0.16, int -0.04, comp -0.01, ypc -0.35, ypr -0.50. Joint Part A: sack 0.00, scr -0.16, int -0.01, comp 0.00, ypc -0.10, ypr -0.13.

## D4 placebo (chosen construction, selected lambda, opponent factor replaced by another same-week team's; explore, 95%)
Baseline settings +0.155 (+0.035 to +0.273); Part A settings +0.131 (+0.054 to +0.209).

## D5 schedule spread (SD across team-seasons of the average opponent factor faced; unadjusted baseline factors; explore)
| | sack | scr | int | comp | ypc | ypr |
|---|---|---|---|---|---|---|
| offense faces opponent defenses | 0.045 | 0.067 | 0.057 | 0.033 | 0.011 | 0.018 |
| defense faces opponent offenses | 0.051 | 0.114 | 0.062 | 0.037 | 0.012 | 0.019 |

## Power for the confirm run (explore SE scaled to 4 seasons x 17 weeks; first Holm step tail 0.0125; 80% power)
Smallest detectable 6-target mean percent change: **0.194% for P1** (baseline), **0.125% for P2** (Part A settings). The explore estimates above are smaller in size than the P1 figure for both arms at their explore values (-0.184 and -0.067); if confirm gives estimates of that size, the confirm sample is below the pre-registered power for detecting them, and an interval including zero would be reported as inconclusive.

## What is frozen for the confirm run
Construction joint; lambda per target as in the first two rows of the table; settings baseline (P1) and Part A frozen (P2); statistic, family (Holm over P1 and P2) and intervals as pre-registered. The confirm run (2022-2025 weeks 2-18) has not been run and waits for Will's go. Nothing was changed in the engine.
