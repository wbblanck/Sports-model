# nfelo as an outside benchmark: H2 (frozen simulator G3 vs nfelo), added under Amendment 3 (2026-12-17)

Pre-registration: docs/nfelo_benchmark_preregistration.md, Amendments 2 and 3 (Amendment 3 committed before this run). Data: `data/backtests/nfelo_benchmark_h2.json` (main) and `nfelo_benchmark_h2_sens.json` (sensitivity).

## Why the G3 gate was amended (diagnosis, saved files and reruns only)
The rerun of G3 on 2022-2025 gave margin MAE 9.980 against the committed 9.983. Seed 101 repeats exactly today (9.9799), seeds 102-104 give 10.0036, 9.9961 and 9.9819 (standard deviation across the four 0.0114). Per-game fair margins differ from the committed ones by 0.46 points on average (0.45 between two different seeds today), the size of independent simulation draws; the mean shift is +0.013 (standard error 0.018). The MAE gap of 0.003 is 0.3 of the seed-to-seed standard deviation. Not established: why seed 101 draws differently than in the committed run (library versions or revised inputs untested). Gate in Amendment 3: MAE within 0.023 of 9.983 and mean shift within 2 standard errors; both hold.

## H2: MAE, G3 vs nfelo (positive mean d = nfelo closer)
| sample | games | G3 MAE | nfelo MAE | mean d | nfelo closer / G3 closer | game-level interval | p (permutation) | Diebold-Mariano p (Python; R) | Holm level, family of 5 | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| A: 2026 weeks 2-14 | 192 | 9.879 | 9.466 | +0.413 | 105 / 87 | -0.005 to +0.854 | 0.0694 | 0.0685; 0.0685 | 0.0125 | no difference shown |
| B: 2024-2025 (second look) | 512 | 10.275 | 10.288 | -0.013 | 247 / 265 | -0.282 to +0.269 | 0.9264 | 0.9256; 0.9256 | 0.05 | no difference shown |

Sensitivity, sample B with today's seed-101 G3 values instead of the committed ones: p 0.9463, mean d -0.009. Sample A is identical in both files.

## Effect on the sample A family (5 tests, Holm 0.05)
Smallest p is still H3 (nfelo adds information beyond Elo, 0.0079), now compared with 0.01 (5 tests): still rejected. H2 0.0694, H4 0.6188, H5 0.7197, H1 0.7955: not rejected. Sample B: none rejected.

Notes: G3's 2026 values come from one run of 1,000 simulations per game, so each game's G3 margin carries simulation noise of about 0.43 points. nfelo's line includes QB, home-field and market-based terms that G3 does not (G3 has its own QB and injury layer). All 192 games were read in the earlier interim run; H2 is the only new statistic.
