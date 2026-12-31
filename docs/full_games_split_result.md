# Backup games in the simulators' quarterback averages: result (2026-12-31)

Plan, saved before any run: [full_games_split_preregistration.md](full_games_split_preregistration.md). Numbers:
`data/backtests/full_games_split.json`. Code: `scripts/full_games_split.py`. The fix (rule K6) leaves games under half the snaps
out of the expected starter's averages. **Nothing live changed.**

## Verdicts
| Tested | By the rule | Note |
|---|---|---|
| Older simulator, team split | Pass | rushing yards and touchdowns scored failed on 2026 |
| Next version, team split | Pass | rushing yards and touchdowns scored failed on 2026 |
| Standalone simulator | Pass | rushing attempts, rushing yards and touchdowns scored failed on 2026 |
| Standalone, recalibrated (at DraftKings lines) | Pass on the three passing props | rushing attempts failed |
| Older simulator, named players | Pass, not worth taking as it is | rushing attempts, rushing yards, interceptions and touchdowns scored failed |
| Next version, named players | Pass, not worth taking as it is | the same four failed |
| Props mix v1, Props mix v2 | Fail | completions and passing yards slightly worse; almost no change |

The average of the nine changes on 2026, which the rule also reads (chance the fix helps): older, team split -0.94% (96%); next version, team split -1.46% (100%); standalone -3.12% (100%); older, named players -0.55% (63%); next version, named players -0.78% (70%). For the named-player versions
nearly all of that is the 6 starters whose passer changed.

## Change in error by prop type, 2026 weeks 1-13 (decides)
Below zero is better. In brackets: the chance the fix helps. 351-353 starters, 86-96 of them moved by the fix (named players:
342 and 92).

| Prop type | Older, team split | Next version, team split | Standalone | Older, named players | Next version, named players |
|---|---|---|---|---|---|
| Passing attempts | -2.3% (100%) | -3.4% (100%) | -8.3% (100%) | -4.2% (92%) | -4.3% (93%) |
| Completions | -1.3% (99%) | -2.3% (100%) | -6.6% (100%) | -3.4% (90%) | -3.6% (91%) |
| Passing yards | -2.0% (99%) | -2.9% (100%) | -6.1% (100%) | -2.7% (86%) | -3.0% (91%) |
| Passing touchdowns | -0.6% (69%) | -0.8% (79%) | -1.9% (94%) | -0.8% (74%) | -0.7% (71%) |
| Interceptions | -1.4% (92%) | -1.5% (95%) | -1.5% (94%) | +0.7% (18%) | +0.9% (11%) |
| Rushing attempts | -0.1% (52%) | -0.4% (70%) | +1.1% (17%) | +3.6% (0%) | +2.8% (1%) |
| Rushing yards | +0.6% (22%) | +0.4% (29%) | +1.0% (18%) | +3.1% (1%) | +2.9% (1%) |
| Passing + rushing yards | -2.0% (99%) | -2.9% (100%) | -6.2% (100%) | -1.7% (74%) | -2.3% (83%) |
| Touchdowns scored | +0.6% (4%) | +0.5% (6%) | +0.4% (24%) | +0.5% (7%) | +0.3% (20%) |

## The same on 2024-2025 (seen before, does not decide)
960 starters, 262 moved (standalone 959 and 260, named players 931 and 253).

| Prop type | Older, team split | Next version, team split | Standalone | Older, named players | Next version, named players |
|---|---|---|---|---|---|
| Passing attempts | -3.8% (100%) | -4.8% (100%) | -6.0% (100%) | -1.2% (74%) | -1.7% (80%) |
| Completions | -3.3% (100%) | -4.2% (100%) | -4.7% (99%) | -0.2% (56%) | -0.8% (68%) |
| Passing yards | -3.2% (100%) | -4.0% (100%) | -4.2% (100%) | -0.0% (51%) | -0.3% (58%) |
| Passing touchdowns | -0.8% (95%) | -1.1% (99%) | -0.6% (84%) | +0.7% (12%) | +0.3% (27%) |
| Interceptions | -1.0% (98%) | -1.1% (99%) | -0.9% (95%) | -0.2% (60%) | -0.3% (68%) |
| Rushing attempts | -1.9% (100%) | -2.0% (100%) | -1.6% (97%) | +2.7% (0%) | +1.4% (2%) |
| Rushing yards | -1.0% (99%) | -1.1% (99%) | -0.9% (96%) | +1.6% (0%) | +1.2% (0%) |
| Passing + rushing yards | -3.7% (100%) | -4.4% (100%) | -4.9% (100%) | +0.7% (34%) | +0.2% (46%) |
| Touchdowns scored | -0.2% (76%) | -0.2% (70%) | -0.2% (75%) | -0.3% (87%) | -0.2% (83%) |

Rushing yards and touchdowns scored, worse in 2026 for the two team-split versions and the standalone one, were better there.

## Passing yards of the starters the fix moved, 2026
| Simulator | Forecast now | With the fix | Real | Error on these starters |
|---|---|---|---|---|
| Older, team split | 176 | 211 | 199 | -7% |
| Next version, team split | 167 | 201 | 199 | -10% |
| Standalone | 169 | 213 | 198 | -21% |
| Older, named players | 226 | 241 | 198 | -8% |
| Next version, named players | 214 | 229 | 198 | -9% |

## At DraftKings lines, 2026 weeks 4-13: log loss now and with the fix (lower is better, a coin flip is 0.693)
| Prop type (props) | Older, team split | Next version, team split | Standalone | DraftKings |
|---|---|---|---|---|
| Passing attempts (194) | 0.754 to 0.734 | 0.769 to 0.746 | 0.831 to 0.754 | 0.695 |
| Completions (203) | 0.750 to 0.727 | 0.762 to 0.737 | 0.835 to 0.746 | 0.690 |
| Passing yards (262) | 0.773 to 0.753 | 0.786 to 0.764 | 0.827 to 0.764 | 0.693 |
| Rushing attempts (75) | 0.663 to 0.681 | 0.664 to 0.680 | 0.692 to 0.722 | 0.695 |
| Rushing yards (256) | 0.686 to 0.682 | 0.688 to 0.683 | 0.713 to 0.713 | 0.690 |

On the three passing props the fix brings each closer, and each is still worse than a coin flip against the line. Rushing attempts
get worse in all three (75 props, 14 of them moved).
Standalone, recalibrated: passing attempts 0.715 to 0.702 (85%); completions 0.720 to 0.700 (95%); passing yards 0.741 to 0.717 (98%); rushing attempts 0.661 to 0.675 (6%); rushing yards 0.685 to 0.685 (56%).

## Props mixes, 2026 weeks 4-13: change in log loss (chance the fix helps)
| Prop type (props) | Props mix v1 | Props mix v2 |
|---|---|---|
| Passing attempts (194) | -0.0002 (78%) | -0.0001 (76%) |
| Completions (203) | +0.0001 (40%) | +0.0000 (42%) |
| Passing yards (262) | +0.0002 (30%) | +0.0001 (31%) |
| Rushing attempts (75) | +0.0041 (1%) | +0.0041 (1%) |
| Rushing yards (256) | +0.0001 (44%) | +0.0000 (47%) |

The mixes give the simulator almost no weight on passing, so the fix hardly reaches them. Weights fitted again on 2024 with the
fix moved 2025 and 2026 passing props by 0.0004 at most.

## Why the named-player versions gain little
They never read the passer's own numbers, so the fix changes his passing line only where it changes who is named the passer: 23
starters (17 in 2024-2025, 6 in 2026). It also raises the starter's carries, which those versions already set too high (5.2 and 4.4
a game against 3.5 real for the moved starters in 2026). So passing gets better in a few games and rushing gets worse in both periods.

## Checks
- The five known-answer checks in the plan held. The fifth was run by hand: the standalone simulator's passing attempts on every
  quarterback row here (1,054) came to -5.15%, against -5.00% on the first test's 1,072. Refitting the older mix's passing weights without the fix gave -0.035 on the simulator, against the saved -0.036.
- A fresh reviewer recomputed every number from the row files, applied the rule and agreed with all 8 verdicts, rebuilt the share of
  throws and carries of 30 starters from the raw tables without a mismatch, and found nothing read from after kickoff. The
  simulator runs were not repeated. Its points on this file (the averages, rushing at the lines, check 5) are now in it.
- Holm over the 8 rows (reported only): next, split 0.02; standalone 0.02; player_sim_recalibrated 0.24; older, split 0.40; next, named 1.00; older, named 1.00; Props mix v1 1.00; Props mix v2 1.00.
- 2026 weeks 14-18 were cut on loading and are not in any file.

## Limits
- One 13-week period decides, with 86-96 moved starters. The next version's tables were fitted on 2025 and 2026 weeks 1-12 (the same
  tables on both sides).
- Rows are expected starters with a stat line that day, 3 or more earlier games. Rookies in their first starts are not here.
- A live switch needs a dated amendment to each frozen record, and an expected starter known before kickoff.

## On the All models page (Will, 2026-12-31)
Will's "Go" covers weeks 17 and 18 of 2026 and only where the test passed. `scripts/backup_fix_week.py` (run after `depth_fix_week.py save`) switches the rule
on for passing attempts, completions, passing yards, and passing and rushing yards in `player_sim`, `player_sim_recalibrated` and `game_sim_props`, and
rebuilds "average of every quick model" with them. It writes `backupfix.parquet` beside the saved files, which do not change. No paper record reads it.

- Not switched on: rushing, receiving and touchdown numbers, the named-player simulators, props mix v1 and v2.
- Not tested on its own: passing and rushing yards of `player_sim_recalibrated` (no DraftKings lines for it). It is `player_sim`'s number, which passed, with a fixed correction.
- Before it changes anything the script plays the week again without the rule and stops unless every saved chance and the page's average come back. Week 17: all 1,103,970 chances equal.
- Week 17: ten expected starters have a game among their last eight that is left out. Eight are on the page. Jameis Winston (NYG) and Tanner McKee (PHI) are not on the page for passing props at all, because
  the page lists only quarterbacks with enough passes in their last three games.
- After weeks 17 and 18: `backupfix_by_line.parquet` holds each chance with and without the rule. The two are compared by prop type on the error of the forecast.
  That is a description of a few quarterbacks, not a second test.
- Added 2026-12-31: an expected starter the page leaves out for too few recent passes gets a row from the three models above and no average (week 17: Winston, McKee).
  The other models keep the rule that he needs 2 games on record and 15 passes a game over his last three. Pittsburgh's quarterbacks have one game each, and no model forecasts them.
