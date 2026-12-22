# Team tempo in the simulator: results (2026-12-17)

Pre-registration: `docs/gamesim_tempo_preregistration.md` (amendments 1 and 2 committed before any data were read; frozen explore choices committed in `data/backtests/gamesim_tempo_frozen.json` before the confirm run). Code: `src/nflbet/gamesim/tempo.py`, `scripts/gamesim_tempo.py`, `tests/test_gamesim_tempo.py`; engine hook `tempo` and `clock_mult` in `run.simulate_games`. Data: the pinned nflverse cache of 2026-12-10 (SHA256 verified). G2 configuration, 1,000 simulations per game, seed 101. The confirm ran once; the script refuses a second run.

## Verdict by the registered rule
- **S1 (snaps per game MAE, T1c minus B0c): -0.062 snaps, interval [-0.189, +0.059], p = 0.3149. The interval includes zero: inconclusive. Not a pass.**
- **S2 (total points MAE, T1c minus B0c): -0.051 points, interval [-0.101, -0.000], p = 0.0495.** Holm over the two statistics: the smaller p (S2, 0.0495) is compared with 0.025 and is above it, so **neither statistic passes Holm** (`holm_reject` = {'S2': False, 'S1': False}). Games 1023, season-week clusters 68.
- Whether tempo enters the engine is Will's decision. Nothing in the engine, the frozen held-out configuration or any tracker was changed.

## Explore (2017-2021 weeks 2-18, 1,217 games)
- Grid (registered rule, lowest loss): (h, k, r) = (4, 4, 0.5), which is the smallest value of all three grid axes (an edge of the grid, so values outside it were not examined). Loss 0.003529 against 0.004281 for factor 0. The highest-loss grid point was 0.003827.
- Persistence of pace on explore: half-season correlation across 160 team-seasons 0.583 (by season 2017 0.56, 2018 0.40, 2019 0.60, 2020 0.70, 2021 0.54); lag-1 correlation of consecutive games 0.321; share of game-to-game variance between team-seasons (ICC) 0.235; SD of team-season mean log ratio 0.0348.
- Clock scalars fitted on explore so mean simulated snaps equal the explore mean of 134.129: B0c 1.0198, T1c, T2c, V1c, O1c, P1c all 1.0162 (same bisection path at resolution 0.005).
- Explore (descriptive) T1c vs B0c: S1 -0.226 [-0.338, -0.108], S2 -0.022 [-0.069, +0.025].
- Power, computed from explore: standard deviation of per-game differences S1 2.06 snaps, S2 0.83 points. Smallest detectable mean difference at 80% power on the explore sample (0.165 snaps / 0.066 points at 0.05; 0.182 / 0.073 at 0.025); scaled to the 1,023 confirm games (factor sqrt(1217/1023) = 1.09) about 0.18 snaps and 0.072 points at 0.05. **Deviation from the registration:** the power function treats games as independent (game-level standard deviation over the square root of n), not season-week cluster means as registered; the confirm interval itself uses the registered cluster bootstrap.

## Confirm (2022-2025 weeks 2-18, 1,023 games, 68 season-weeks), all arms
| arm | snap bias | snap MAE | snap corr | total bias | total MAE | total corr | margin MAE |
|---|---|---|---|---|---|---|---|
| B0c | +1.10 | 7.360 | 0.045 | -2.40 | 10.490 | 0.203 | 10.123 |
| T1c | +2.18 | 7.298 | 0.232 | -2.02 | 10.439 | 0.207 | 10.121 |
| B0 | +3.63 | 7.952 | 0.057 | -1.55 | 10.429 | 0.201 | 10.094 |
| T1 | +4.28 | 7.994 | 0.233 | -1.32 | 10.395 | 0.207 | 10.113 |
| T2c | +2.81 | 7.469 | 0.231 | -1.82 | 10.437 | 0.212 | 10.112 |
| V1c | +1.37 | 7.103 | 0.254 | -2.28 | 10.451 | 0.225 | 10.119 |
| O1c | +2.56 | 6.372 | 0.578 | -1.90 | 10.547 | 0.211 | 10.125 |
| P1c | +2.18 | 7.712 | 0.059 | -2.05 | 10.523 | 0.186 | 10.116 |

Bias is simulated minus actual. Closing total MAE on the same games 10.162.

Paired differences (negative = the first arm is closer), cluster bootstrap on season-week, 4,000 resamples, seed 7:

| comparison | S1 snaps MAE change [95%] | S2 total-points MAE change [95%] |
|---|---|---|
| T1c vs B0c (primary) | -0.062 [-0.189, +0.059] p=0.3149 | -0.051 [-0.101, -0.000] p=0.0495 |
| T1c vs P1c (placebo) | -0.414 [-0.572, -0.267] p=0.0005 | -0.084 [-0.148, -0.020] p=0.0110 |
| T2c vs B0c | +0.109 [-0.058, +0.280] p=0.1955 | -0.053 [-0.113, +0.009] p=0.0925 |
| V1c vs B0c | -0.256 [-0.376, -0.142] p=0.0005 | -0.039 [-0.098, +0.019] p=0.1695 |
| O1c vs B0c (oracle) | -0.987 [-1.255, -0.710] p=0.0005 | +0.057 [-0.065, +0.172] p=0.3449 |

By season, B0c vs T1c:

| season | B0c snap MAE / total MAE | T1c snap MAE / total MAE | B0c snap bias / total bias | T1c snap bias / total bias |
|---|---|---|---|---|
| 2022 | 7.44 / 10.50 | 7.22 / 10.42 | +1.11 / -1.29 | +2.12 / -0.92 |
| 2023 | 7.06 / 10.60 | 7.11 / 10.58 | -0.04 / -2.74 | +1.90 / -2.12 |
| 2024 | 6.94 / 10.08 | 6.95 / 10.10 | +0.16 / -2.80 | +1.21 / -2.39 |
| 2025 | 7.99 / 10.77 | 7.92 / 10.65 | +3.16 / -2.78 | +3.51 / -2.64 |

## 2026 weeks 2-12 (descriptive, 163 games)
| arm | snap bias | snap MAE | snap corr | total bias | total MAE | total corr | margin MAE |
|---|---|---|---|---|---|---|---|
| B0c | +0.55 | 7.683 | 0.198 | -2.54 | 11.058 | 0.243 | 9.810 |
| T1c | +1.02 | 7.616 | 0.210 | -2.38 | 11.046 | 0.262 | 9.721 |
| B0 | +3.07 | 8.135 | 0.184 | -1.71 | 11.069 | 0.231 | 9.716 |
| T1 | +3.11 | 8.089 | 0.224 | -1.69 | 11.009 | 0.270 | 9.777 |
| T2c | +1.07 | 7.595 | 0.160 | -2.34 | 11.055 | 0.258 | 9.762 |
| V1c | +0.58 | 7.582 | 0.210 | -2.53 | 11.053 | 0.259 | 9.738 |
| O1c | +2.04 | 6.746 | 0.513 | -2.02 | 10.881 | 0.307 | 9.787 |
| P1c | +1.03 | 7.892 | 0.027 | -2.35 | 11.139 | 0.184 | 9.717 |

| comparison | S1 [95%] | S2 [95%] |
|---|---|---|
| T1c vs B0c | -0.067 [-0.317, +0.216] | -0.012 [-0.154, +0.136] |
| T1c vs P1c | -0.276 [-0.689, +0.103] | -0.093 [-0.247, +0.082] |
| O1c vs B0c | -0.937 [-1.561, -0.424] | -0.177 [-0.387, +0.066] |

## Notes
- Arms B0 and T1 use no clock scalar (c = 1); B0c and the other "c" arms use the explore-fitted scalars. The mean snap level of every arm is therefore a result of the explore fit applied to a later period (snap bias column), not tuned on confirm.
- O1c uses each game's own realized tempo (outcome information) and is a ceiling reference, not a model. P1c permutes T1c's factors within the season-week.
- The registered known-answer tests (amended before data, Amendment 2) all pass: `tests/test_gamesim_tempo.py` (9 tests) and the existing 46 simulator tests.
- Disclosed: the grid result sits at the grid edge; power was computed at game level (above); the confirm seasons were a second look at games used by other simulator tests; results apply to the G2 configuration, not step C or the bundle.

## Where the code and data are
`src/nflbet/gamesim/tempo.py`, `scripts/gamesim_tempo.py`, `tests/test_gamesim_tempo.py`, the engine hook, `data/backtests/gamesim_tempo_*` (frozen choices, confirm and 2026 results, per-arm game tables, explore log). On main since 2026-12-22; the runs above were made on branch `claude/project-thread-88y4i3-code`, before the simulator and special-teams merges. Tempo is off unless a caller passes it.
