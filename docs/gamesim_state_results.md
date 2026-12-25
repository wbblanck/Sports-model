# Simulator by game state: confirm results, 2019, 2021, 2023, 2024 (2026-12-17)

Run once, as registered (`docs/gamesim_state_preregistration.md`, Amendments 1-3). 2022 was the explore season (`docs/gamesim_state_explore_2022.md`). Reference model Ref-1 was fitted on 2016-2018 and frozen before this run. Arms: R0 rules off, R1 rules on, R2 step C; 1,000 runs per state, seed 101. Files: `data/backtests/gamesim_state_report_2019_2021_2023_2024.json` (main), `..._dropneither.json` (sensitivity), per-season state and simulation files. No result here is a betting claim.

## Inputs
- 4 seasons, weeks 2-18: 1,008 games, **7,055 states** (1,008 at six marks, 1,007 at the 300-second mark: one 2021 game has no state inside that window). Nothing dropped for missing fields.
- Timeout recount against nflverse's columns (Amendment 2 convention): agrees with neither convention in 1.07% of 2019 states (18 of 1,680), 0.34% of 2021, 0.61% of 2023, 0.50% of 2024. 14 of the 18 in 2019 have an upheld replay challenge on or before the state row in the same game (an upheld challenge costs the challenging team a timeout and the recount does not model it; for comparison 670 of all 1,680 states in 2019, 40%, have one). The other 4 were not explained. This is a pointer, not a tested cause. The 2019 value is above the 1% stop rule, and Will chose to include 2019 and add a sensitivity row (decision card, 2026-12-17).
- **Sensitivity row:** all states that agree with neither convention are dropped, in all four seasons, not only the 18 in 2019 (44 states in total, leaving 7,011). Every number below has a twin in the sensitivity file; verdicts are the same (table).
- Three of the 12 confirm simulations (R2 2021, R0 2019 and R1 2019) died without output on their first launch and were rerun with the same configuration and seed; the same happened for R0 2022 in the explore run. No result was read before the reruns finished. Each simulation file in the table below is from a single completed run.

## The five registered hypotheses (Holm family, alpha 0.05; game-cluster bootstrap, 4,000 resamples, seed 7)
Difference is in mean per-state log loss; negative means the first arm has the lower log loss. Raw p is the percentile-bootstrap p (floor 0.00025). "MDE" is the minimum detectable difference at 80% power at the first Holm step of five tests, from this pooled sample's bootstrap standard error.
| | contrast | n states | difference | 95% interval | raw p | Holm-adjusted p | Holm reject | MDE | verdict (registered labels) |
|---|---|---|---|---|---|---|---|---|---|
| H1 | win LL, late and within 8 points, R1 minus R0 | 1,462 | -0.0073 | -0.0145 to -0.0013 | 0.0135 | 0.0405 | yes | 0.0115 | **R1 lower log loss (pass)** |
| H2 | cover LL, late and within 8 points, R1 minus R0 | 1,393 | -0.0051 | -0.0148 to +0.0038 | 0.3025 | 0.3025 | no | 0.0165 | underpowered: cannot tell |
| H3 | win LL, all marks, R1 minus Ref-1 | 7,055 | +0.0069 | -0.0004 to +0.0143 | 0.063 | 0.126 | no | 0.0128 | underpowered: cannot tell |
| H4 | cover LL, all marks, R1 minus Ref-1 | 6,838 | -0.0143 | -0.0220 to -0.0067 | 0.00025 | 0.00125 | yes | 0.0136 | **R1 lower log loss (pass)** |
| H5 | win LL, all marks, R1 minus nflverse `vegas_home_wp` | 7,055 | +0.0149 | +0.0069 to +0.0229 | 0.001 | 0.004 | yes | 0.0141 | **R1 higher log loss (worse)** |

Each hypothesis is judged on its own; there is no overall pass. Every MDE is above the registered smallest difference of interest, 0.005, so a non-significant row is "cannot tell", as labeled. Sensitivity row (44 disagreeing-timeout states dropped): H1 -0.0074 (p 0.015), H2 -0.0051 (0.3095), H3 +0.0071 (0.057), H4 -0.0141 (0.0005), H5 +0.0151 (0.001); same Holm decisions and verdicts.
`vegas_home_wp` is not independent of these seasons (disclosed in Amendment 1), and the pinned cache predates nflverse's 2026-12-11 rebuild.

**Note on H4, added 2026-12-23 (no result above is changed).** Ref-1 (cover) subtracts the full spread at every point of the game. Refitted on the same 2016-2018 states with the spread scaled to the share of the game played, H4's difference over all marks is -0.0045 (p 0.32) instead of -0.0143. Split after the fact, the last five minutes keep the advantage (-0.0174, p 0.002) and the earlier marks do not (+0.0051, p 0.36). That refit was made after the results were known (`docs/nfelo_joint_holm_preregistration.md`, section 13), so it is descriptive. H4's pass should be read as "better than this reference".

## Win log loss (lower is better), mean per state, all four seasons
| set | n | R0 | R1 | R2 | Ref-1 | `vegas_home_wp` | `home_wp` |
|---|---|---|---|---|---|---|---|
| all marks | 7,055 | 0.3423 | 0.3407 | 0.3400 | 0.3338 | 0.3258 | 0.3418 |
| early (2700, 1800, 900, 600) | 4,032 | 0.4163 | 0.4164 | 0.4154 | 0.4055 | 0.4010 | 0.4276 |
| late (300, 180, 120) | 3,023 | 0.2436 | 0.2399 | 0.2395 | 0.2382 | 0.2256 | 0.2273 |
| late, within 8 points | 1,462 | 0.4885 | 0.4812 | 0.4804 | 0.4759 | 0.4465 | 0.4509 |

By mark (R0 / R1 / R2 / Ref-1 / `vegas_home_wp`): 2700 0.5831 / 0.5858 / 0.5835 / 0.5618 / 0.5522; 1800 0.4487 / 0.4480 / 0.4473 / 0.4373 / 0.4327; 900 0.3391 / 0.3394 / 0.3385 / 0.3327 / 0.3290; 600 0.2944 / 0.2923 / 0.2923 / 0.2900 / 0.2900; 300 0.2656 / 0.2661 / 0.2649 / 0.2607 / 0.2516; 180 0.2486 / 0.2432 / 0.2437 / 0.2471 / 0.2261; 120 0.2166 / 0.2102 / 0.2098 / 0.2068 / 0.1990.
Cover log loss (pushes dropped; R0 / R1 / R2 / Ref-1): all marks 0.3399 / 0.3379 / 0.3370 / 0.3522 (n 6,838); late within 8 points 0.3194 / 0.3143 / 0.3127 / 0.3368; early 0.4549 / 0.4530 / 0.4516 / 0.4649.
R2 against R1 is descriptive only (not a registered test).

## Rule behavior against real games, late states (3,023; from the state row to the end of the game, overtime included)
Family B, Holm over four tests (simulated minus real, mean per state; mismatch rule: Holm-rejected and |difference| >= 0.05).
| event | real | R1 simulated | difference | 95% interval | raw p | Holm-adjusted p | mismatch |
|---|---|---|---|---|---|---|---|
| kneels | 1.193 | 1.279 | +0.086 | +0.022 to +0.149 | 0.009 | 0.018 | **yes** |
| spikes | 0.143 | 0.096 | -0.046 | -0.072 to -0.022 | 0.00025 | 0.001 | no (rejected, but |difference| < 0.05) |
| timeouts called | 1.847 | 1.534 | -0.312 | -0.400 to -0.227 | 0.00025 | 0.001 | **yes** |
| onside attempts | 0.137 | 0.125 | -0.012 | -0.031 to +0.007 | 0.22 | 0.22 | no |
**Correction, 2026-12-23: the timeouts row is a counting gap, not a mismatch.** The engine also uses timeouts after kneel-downs, and its counter left those out, while the real count includes them. The same simulation, same seed, with them counted: **1.844 simulated against 1.847 real, difference -0.003 (-0.091 to +0.085, p 0.95).** The registered row above is left as printed; it should not be cited as a defect of the simulator. Win and cover results are unaffected, because the timeouts were always used in the simulation. Numbers in `data/backtests/gamesim_timeout_repair.json`.

Sensitivity file: same decisions (kneels +0.086, spikes -0.047, timeouts -0.310, onside -0.011). The 2022 explore look had the timeout difference at -0.393 and none of the other three rejected.

## Notes and limits (no interpretation of cause is offered)
- The 2022 explore season differs from the other seasons in these data: in 20.1% of 2022 states the team ahead at the state row went on to lose, against 11.7%-15.2% in 2016-2018, 2019, 2021, 2023 and 2024 (an outcome share computed from the schedule file's results; for 2021, 2022 and 2023 I also checked those results against the final play-by-play score and found 4, 2 and 1 games that differ; not checked for the other seasons). 2022 log losses are therefore higher in every column than in this table.
- Log losses of the simulator arms carry sampling noise from 1,000 runs per state; the 2022 split-half check is in the explore document.
- Confirm seasons were chosen by the registered rule in Amendment 1 A6 after the 2022 power numbers; nothing in the arms, marks or hypotheses was changed after any outcome was read.
- The engine tables (fitted on 2025 and 2026 weeks 1-12) are outside all four confirm seasons; the team-factor inputs use only play-by-play before each game.
