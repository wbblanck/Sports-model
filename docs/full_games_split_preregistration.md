# Backup games in the simulators' quarterback averages: test plan (2026-12-31, before any forecast under the fix was made)

Will, 2026-12-31: "Go", to testing the backup-game fix on the game simulators. A test only. Nothing live changes on the result
without his word.

## The fault
A simulator's quarterback gets a share of his team's throws and carries: his total over his last 8 games divided by his team's
total in those games. A game he entered late counts like a full one. In 2024-2025, starters whose share came out under 80% were
forecast for 127 passing yards by the older team-split simulator and threw for 205 (133 games, docs/sim_qb_spread_result.md).

## The fix, unchanged
Rule K6 of [full_games_preregistration.md](full_games_preregistration.md): for the quarterback expected to start, games in which
he took under 50% of his team's snaps do not count. It was chosen on 2022-2023, and that file already said `game_sim_props` and
`player_sim` take it, but they were never run. Code: `full_games_sim.rates` and `full_games.expected_qbs`, as committed. The
expected starter comes from pregame information only (his team's last games, the depth chart, the injury list).

## What is tested
| Simulator | What the fix can change |
|---|---|
| Older game simulator, team split (`game_sim_props`, feeds Props mix v1) | share of throws and carries, own completion rate, yards per completion, yards per carry |
| Next version, team split (feeds Props mix v2) | the same |
| Older game simulator, named players | who is named the passer, and his share of the carries |
| Next version, named players | the same |
| Standalone prop simulator (`player_sim`, and `player_sim_recalibrated` at DraftKings lines) | as the team-split ones. It passed on 2024-2025 already, so only 2026 is new for it |
| Props mix v1 and Props mix v2 | the simulator's chance inside the mix, with the mix's weights as they are |

Touchdown and interception rates per throw or carry are not changed by the fix; the number of throws and carries is.
Not in this test: the 8 slow all-model versions, TabICLv2, Engine "B-1.2 + game forecasts" and the simulators' game scores,
which do not read a player's share of throws or carries.

## Data
- **Decides: 2026 weeks 1-13.** No forecast under K6 has been scored there. Weeks 14-18 are cut before any file is written
  (`full_games_split_prep.py`), because they are held out for the January simulator check.
- **Shown beside it: 2024 and 2025.** The fault was measured on these seasons, so they cannot decide.
- Rows: the expected starter of each team-game, with 3 or more earlier games and a stat line that day. Everyone else's
  forecast is the same under both rules, except in the named-player versions, where teammates' lines can move; those rows are
  reported separately.
- Counted before writing this, with no result read: the fix moves the share of throws by more than 5% for 133 of 464 starters
  in 2024, 132 of 499 in 2025 and 88 of 353 in 2026 weeks 1-13. In 2026 their mean share goes from 77% to 96%.
- The next version's tables were fitted on 2025 and 2026 weeks 1-12. Both sides of each comparison use the same tables.

## Score
Nine prop types, each on its own: passing attempts, completions, passing yards, passing touchdowns, interceptions, rushing
attempts, rushing yards, passing plus rushing yards, touchdowns scored. The error is CRPS (how far the whole forecast is from what
happened; lower is better), with the average miss beside it. Both rules use the same random draws and the same simulated games.
Props mixes and `player_sim_recalibrated`: log loss at the last DraftKings line before kickoff, for the prop types each covers
(2026 weeks 4-13, the weeks with saved lines).

Ranges and "chance it helps" come from resampling whole weeks 4,000 times.

## Pass rule
Will's bar (2026-12-24): more likely to help than hurt.
1. **A prop type passes** in a simulator if its error on 2026 weeks 1-13 is lower with the fix, with a chance above 50%.
2. **A simulator passes** if the plain average of its nine percent changes on 2026 weeks 1-13 is below zero with a chance above
   50%, and passing attempts, completions and passing yards, the three the fault is about, each pass.
3. A named prop type that fails inside a simulator that passes is reported first, by name.
4. If 2024-2025 points the other way on any of those three, the simulator is not passed: both results go to Will.
5. A props mix passes by the same bar on its passing props. If the simulator passes and its mix does not, the mix does not take it.
   Its weights on the simulator for passing are now slightly negative (-0.036 in v1, -0.019 in v2), so weights fitted again on 2024
   with the fix, scored on 2025 and 2026, are shown beside it. That row decides nothing.
Holm over the 8 rows (five simulators, `player_sim_recalibrated`, two mixes) is reported last and turns nothing down.

## What the test can see
From the noise in the standalone simulator's 2024-2025 result (`full_games_confirm_weeks.parquet`, starters the fix moved),
scaled to 2026's count. Chance that the 2026 estimate lands on the right side of zero:

| Prop type | Noise (one standard error) | If the error falls 16-19%, as it did there | If it falls half as much | If it falls 5% |
|---|---|---|---|---|
| Passing attempts | 8.0% | 99% | 88% | 73% |
| Passing yards | 7.3% | 99% | 86% | 75% |

Rushing attempts and yards changed by under 1% there; a change that small cannot be told from none (51% and 57%).

## Checks before the run
1. The rates with no rule equal the simulator's own, to the last digit.
2. A made-up quarterback with known games gets the share worked out by hand, with and without the fix.
3. The same rule on both sides gives a difference of exactly zero.
4. A planted fault (a starter's share cut to half) raises the error, and undoing it lowers it.
5. The standalone simulator's 2024-2025 result (-5.0% passing attempts) comes out again on that test's rows, within its range.

A fresh reviewer who did not write the code checks the result before it is called a pass or a fail.

## Already seen
2024-2025: the table by share of throws quoted above. 2026: overall hit rates of the five simulators without the fix
(docs/sim_hit_rate_results.md on branch `claude/project-thread-2vd4jb`), and Spencer Rattler's weeks 15-16. A live switch, if
Will wants one, needs a dated amendment to each frozen record, and in Props mix v2 the expected starter would come from ESPN.

## Details fixed while writing the code (2026-12-31, before any run)
- Runs: 10,000 per game for the team-split versions and the standalone simulator, 2,000 for the named-player versions. The player
  layer is fitted on 2024 for the four game simulators, as live, and on the season before for the standalone one, as in the
  first test.
- A named-player version can name another quarterback the passer. This starter then throws in no run, so his passing line is
  scored as zero throws. How many starters change passer is reported.
- 2026 play-by-play, snaps, injuries and charting were fetched on 2026-12-31 and cut at week 13; 2015-2025 are the saved copies.
- Line rows use every quarterback with a DraftKings line. The mix's refit covers its passing weights only.
