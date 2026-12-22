# V1c backtest on 2012-2015 (2026-12-17)

Registered as Amendment 4 of `docs/gamesim_tempo_preregistration.md`, committed before the 2009-2014 play-by-play was fetched. G2 configuration, 960 games (2012-2015 regular season weeks 2-17), 64 season-week clusters, 1,000 simulations per game, run once. Data: pbp 2009-2014 pinned in `/mnt/project-files/data_snapshots/nflverse_pre2015_2026-12-17/` (SHA256SUMS), 2015 and schedules from the 2026-12-10 cache. Code and tables on branch `claude/project-thread-88y4i3-code` (`gamesim_tempo_back*`).

## Verdict by the registered rule
- **S1 (snaps per game MAE, V1c minus B0c): -0.713 snaps, interval [-0.904, -0.512], p = 0.0005.**
- **S2 (total points MAE): -0.145 points, interval [-0.212, -0.078], p = 0.0005.**
- Holm over the two at 0.05: both reject, and both point estimates are below zero, so **both statistics pass** (`verdict_pass` = {'S1': True, 'S2': True}). (p-values are floored at 0.0005 by 4,000 resamples with add-one counts.)
- Registered power before the run: about 0.17 snaps and 0.085 points detectable. Both observed differences are larger than that.

## All arms
Clock scalars: B0c, V1c, T1c and PV1c were fitted so mean simulated snaps equal the test games' mean actual snaps (136.278); B0f and V1f use the 2017-2021 scalars (1.0198, 1.0162). Bias is simulated minus actual.

| arm | clock scalar | snap bias | snap MAE | snap corr | total bias | total MAE | total corr | margin MAE |
|---|---|---|---|---|---|---|---|---|
| B0c | 1.0162 | +0.22 | 8.104 | 0.143 | -2.66 | 10.933 | 0.198 | 11.014 |
| V1c | 1.0232 | +0.16 | 7.391 | 0.410 | -2.67 | 10.788 | 0.244 | 10.979 |
| T1c | 1.0232 | +0.16 | 7.438 | 0.399 | -2.68 | 10.817 | 0.236 | 10.995 |
| PV1c | 1.0232 | +0.14 | 8.513 | 0.064 | -2.69 | 10.921 | 0.192 | 10.998 |
| B0f | 1.0198 | -0.25 | 8.048 | 0.150 | -2.80 | 10.932 | 0.198 | 11.027 |
| V1f | 1.0162 | +1.08 | 7.552 | 0.406 | -2.38 | 10.749 | 0.250 | 10.990 |

Paired differences (negative = the first arm is closer), season-week cluster bootstrap, 4,000 resamples, seed 7:

| comparison | S1 snaps MAE change [95%] | S2 total-points MAE change [95%] |
|---|---|---|
| V1c vs B0c (primary) | -0.713 [-0.904, -0.512] p=0.0005 | -0.145 [-0.212, -0.078] p=0.0005 |
| V1c vs PV1c (placebo) | -1.122 [-1.389, -0.855] p=0.0005 | -0.133 [-0.222, -0.040] p=0.0035 |
| T1c vs B0c | -0.666 [-0.838, -0.491] p=0.0005 | -0.116 [-0.179, -0.050] p=0.0010 |
| V1f vs B0f (frozen scalars) | -0.497 [-0.696, -0.294] p=0.0005 | -0.184 [-0.249, -0.117] p=0.0005 |

By season:

| season | B0c snap MAE / total MAE | V1c snap MAE / total MAE |
|---|---|---|
| 2012 | 8.49 / 10.33 | 8.04 / 10.26 |
| 2013 | 8.30 / 11.39 | 7.36 / 11.11 |
| 2014 | 7.14 / 11.17 | 6.60 / 11.07 |
| 2015 | 8.49 / 10.84 | 7.56 / 10.72 |

Closing total MAE on the same games: 10.720.

## Notes and disclosures
- This is a backtest in time: the G2 league tables were fitted on 2016-2020, so they come from later seasons than the test seasons, and rule eras differ (kickoff and overtime rules, the 2015 extra-point move). Both arms carry that equally.
- The clock scalars of the primary arms use the test period's mean snaps (one number per arm); the frozen-scalar arms (B0f, V1f) show the comparison without that.
- V1c's frozen choices came from 2017-2021 explore, and V1c was selected after its 2022-2025 result was seen (Amendment 3); this test is on seasons neither step touched. The 2022-2025 verdict for the registered primary arm (T1c) is unchanged: neither statistic passed.
- Whether V1c enters the engine or the 2026 weeks 14-18 held-out check is Will's decision; nothing was changed. The backtest is spent and should not be rerun.
