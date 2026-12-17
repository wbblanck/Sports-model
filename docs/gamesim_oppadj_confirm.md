# Opponent-adjusted team factors: confirm results, 2022-2025 (run once, 2026-12-17)

Pre-registration `docs/gamesim_opp_adjust_preregistration.md` (Amendments 1 and 2); explore `docs/gamesim_oppadj_explore.md`. Construction joint, lambda per target frozen from explore, nothing refit. Output `data/backtests/gamesim_oppadj_confirm.json` (the script refuses to run again). These 2022-2025 games were already scored for the Part A loss with other settings and for the margin and closing-line tests, so this is a repeat look at the same games with a different construction. 2026 play-by-play beyond week 12 came from a fresh nflverse file (Amendment 2); 2022-2025 results do not depend on it. Percent change is the 6-target mean loss change, adjusted vs unadjusted at the same settings (negative = adjusted predicts better); intervals are season-week cluster bootstrap, 4,000 resamples, seed 7.

## Primary verdicts (family of 2, Holm 0.05, by the pre-registered interval rule)
| Arm | Result | Interval | Two-sided bootstrap p | Verdict |
|---|---|---|---|---|
| P1: baseline settings (h 8, k 8, r 0.7) | -0.279% | -0.493 to -0.069 (first Holm step, tail 0.0125) | 0.0030 (Holm-adjusted 0.0060) | interval entirely below zero: **pass** |
| P2: Part A frozen settings | -0.084% | -0.199 to +0.029 (second Holm step, tail 0.025) | 0.159 (Holm-adjusted 0.159) | interval includes zero: **inconclusive** |

Smallest change detectable at 80% power (from explore): 0.194% for P1, 0.125% for P2.

## Per target (percent change; confirm; interval in the JSON)
| Target | P1 | P2 |
|---|---|---|
| sack | -0.024 | +0.009 |
| scr | -0.230 | -0.230 |
| int | -0.043 | -0.012 |
| comp | -0.019 | -0.007 |
| ypc | +0.374 | +0.778 |
| ypr | -1.732 | -1.040 |
proe has no defense factor and is unchanged by construction (excluded from the mean).

## Per season (95% intervals; count of seasons below zero: P1 4 of 4, P2 4 of 4)
| Season | P1 | P2 |
|---|---|---|
| 2022 | -0.360 (-0.711 to -0.052) | -0.083 (-0.305 to +0.112) |
| 2023 | -0.175 (-0.621 to +0.216) | -0.091 (-0.407 to +0.169) |
| 2024 | -0.243 (-0.567 to +0.056) | -0.065 (-0.256 to +0.118) |
| 2025 | -0.306 (-0.632 to +0.030) | -0.081 (-0.277 to +0.115) |

## Descriptive arms (95% intervals)
| Arm | Baseline settings | Part A settings |
|---|---|---|
| D1 lambda = 1 for every target | -0.279 (-0.467 to -0.097) | -0.084 (-0.200 to +0.029) |
| D4 placebo (another same-week team's factor) | +0.060 (-0.113 to +0.225) | +0.107 (-0.001 to +0.210) |
| Unchosen construction (seq, its own explore lambda) | -0.187 (-0.362 to -0.010) | -0.042 (-0.155 to +0.068) |

D5 schedule spread (SD across team-seasons of the average opponent factor faced, unadjusted baseline factors, 2022-2025): sack 0.042 (offense side) / 0.044 (defense side), scr 0.072 / 0.099, int 0.053 / 0.052, comp 0.020 / 0.023, ypc 0.009 / 0.012, ypr 0.017 / 0.018.

## 2026 weeks 2-14 (descriptive, same frozen settings, 95% interval)
P1 -0.493 (-0.805 to -0.175); P2 -0.328 (-0.513 to -0.139). Largest 2026 week in the data: 14. 2026 weeks 15-18 untouched.

## What changes in the engine
Nothing. No setting here has been put into the simulator; that is a separate decision for Will. A game-level check (does the simulator's fair margin move closer to actual margins with adjusted factors) is not part of this test and would need its own pre-registration (Amendment 1, item 5).
