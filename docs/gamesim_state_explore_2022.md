# Simulator by game state: 2022 explore season (2026-12-17)

Descriptive. 2022 is the registered explore season (`docs/gamesim_state_preregistration.md`, Amendment 1 and Amendment 2). The 2023-2024 confirm seasons, and 2019 and 2021, have not been read. Nothing here is a test result; the intervals and p-values below are descriptive, and no engine table, arm or hypothesis was changed after this look. Files: `data/backtests/gamesim_state_*`. Code: `src/nflbet/gamesim/state.py`, `scripts/gamesim_state_run.py` (runs on branch `claude/project-thread-x3edr9` with `scripts/gamesim_state_start.patch` applied).

## Inputs
- 2022 regular season, weeks 2-18: 255 games, 7 states each, **1,785 states** (255 at every mark; nothing dropped by the 90-second window or for missing fields). These are all 255 regular-season games of weeks 2-18 in the pinned schedule file.
- **Independent second extraction** (adversary teammate, written from the specification only, `scripts/gamesim_state_second_extract.py`, output `gamesim_state_second_extract_2022.csv`): it matches mine on **all 1,785 states and all 13 fields** (play id, seconds, possession, opening receiver, second-half flag, yard line, down, distance, both scores, both timeouts, clock-running flag). The teammate's own comparison with nflverse's timeout columns found 4 home-team differences.
- **Timeout tie-out against nflverse's columns:** 1,738 states agree as is, 40 agree once a timeout in the very next row is accounted for, **7 agree with neither (0.39%)**, under the 1% stop rule. (2016-2018 reference-training states: 0.48%, 0.59%, 0.54% agree with neither.) The six states without a next-row timeout all sit in games with an upheld replay challenge on or before the state row (checked in the play-by-play); a failed challenge costs a timeout and the recount does not model it.
- Arms R0 (rules off), R1 (rules on), R2 (step C), 1,000 runs per state, seed 101, factors centered on the 2025 league. Reference model Ref-1 fitted on 2016-2018 (1,680 + 1,687 + 1,680 states). Sampling noise check (R1, two seeds of 500 runs): win log loss all states 0.4763 and 0.4766 for the two halves, 0.4754 for the two averaged, 0.4772 for the main 1,000-run file; late stratum 0.3656, 0.3664, 0.3652, 0.3652. Mean absolute difference in a state's probability between the two halves 0.0143.

## Win log loss (lower is better), mean per state
| set | n | R0 | R1 | R2 | Ref-1 | nflverse `vegas_home_wp` | nflverse `home_wp` |
|---|---|---|---|---|---|---|---|
| all marks | 1,785 | 0.4810 | 0.4772 | 0.4738 | 0.4445 | 0.4351 | 0.4677 |
| early (2700, 1800, 900, 600) | 1,020 | 0.5621 | 0.5612 | 0.5579 | 0.5134 | 0.5129 | 0.5556 |
| late (300, 180, 120) | 765 | 0.3729 | 0.3652 | 0.3616 | 0.3526 | 0.3314 | 0.3505 |
| late, within 8 points | 401 | 0.6656 | 0.6502 | 0.6455 | 0.6250 | 0.5845 | 0.6245 |

By mark (R0 / R1 / R2 / Ref-1 / vegas): 2700 0.6598 / 0.6571 / 0.6623 / 0.6028 / 0.6038; 1800 0.5857 / 0.5899 / 0.5795 / 0.5294 / 0.5386; 900 0.5407 / 0.5322 / 0.5290 / 0.4837 / 0.4877; 600 0.4621 / 0.4657 / 0.4609 / 0.4375 / 0.4217; 300 0.3954 / 0.3945 / 0.3871 / 0.3814 / 0.3598; 180 0.3755 / 0.3621 / 0.3600 / 0.3490 / 0.3325; 120 0.3477 / 0.3391 / 0.3376 / 0.3275 / 0.3020. (`vegas_home_wp` missing for no state; `home_wp` n = 1,785.)

Cover log loss (pushes dropped), all marks, n = 1,715: R0 0.4207, R1 0.4208, R2 0.4208, Ref-1 0.4144. Late stratum: 0.2701, 0.2676, 0.2681, 0.2730.

Reliability (deciles of the probability, all states, mean probability / share of home wins), top bins: R0 0.94/0.83 and 0.83/0.68; R1 0.93/0.83 and 0.83/0.68; Ref-1 0.93/0.87 and 0.82/0.75. Full tables in the report file.

## The five registered contrasts, 2022 only (descriptive; game-cluster bootstrap, 4,000 resamples, seed 7)
| | contrast | n states | mean difference | 95% interval | p |
|---|---|---|---|---|---|
| H1 | win LL, late and within 8 points, R1 minus R0 | 401 | -0.0155 | -0.0282 to -0.0044 | 0.0045 |
| H2 | cover LL, late and within 8, R1 minus R0 | 380 | -0.0073 | -0.0198 to +0.0051 | 0.283 |
| H3 | win LL, all marks, R1 minus Ref-1 | 1,785 | +0.0328 | +0.0155 to +0.0498 | 0.00025 |
| H4 | cover LL, all marks, R1 minus Ref-1 | 1,715 | +0.0064 | -0.0121 to +0.0254 | 0.52 |
| H5 | win LL, all marks, R1 minus `vegas_home_wp` | 1,785 | +0.0421 | +0.0237 to +0.0614 | 0.00025 |

## Power numbers (rule fixed in Amendment 1 A6)
Bootstrap standard error from 2022, projected to k seasons of the same size as 2022 as SE x sqrt(1/k); minimum detectable difference at 80% power at the first Holm step of five tests = (2.58 + 0.84) x SE.
| | SE (2022) | MDE with 2 confirm seasons | MDE with 4 confirm seasons |
|---|---|---|---|
| H1 | 0.0061 | 0.0147 | 0.0104 |
| H2 | 0.0065 | 0.0158 | 0.0111 |
| H3 | 0.0087 | 0.0211 | 0.0149 |
| H4 | 0.0096 | 0.0233 | 0.0165 |
| H5 | 0.0095 | 0.0230 | 0.0162 |
Every value is above the registered smallest difference of interest, 0.005, for both season counts.

## Rule behavior, late states (765; real events from the state row to the end of the game, overtime included; R1 engine counters; mean per state)
| event | real | simulated | simulated minus real | 95% interval | Holm-adjusted rejection | mismatch (rule: rejected and |difference| >= 0.05) |
|---|---|---|---|---|---|---|
| kneels | 1.220 | 1.242 | +0.022 | -0.103 to +0.150 | no | no |
| spikes | 0.118 | 0.091 | -0.027 | -0.074 to +0.017 | no | no |
| timeouts called | 1.987 | 1.594 | -0.393 | -0.570 to -0.214 | yes | **yes** |
| onside attempts | 0.146 | 0.123 | -0.023 | -0.063 to +0.015 | no | no |
Per-side timeout counts (trailing team, other team) are in the report file (`s_toA`, `s_toB` against `r_toA`, `r_toB`); they are not analysed here.

## What this look does not do
No engine table, arm, mark, hypothesis or pass rule is changed from it. The confirm run is not started. Which seasons the confirm run uses is fixed by the registered rule, applied in Amendment 2.
