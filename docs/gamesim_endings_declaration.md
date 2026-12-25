# How simulated games end, compared with real games: declaration

Written 2026-12-23, before any of the measures below were computed. Asked by Will ("Yes" to running the check proposed in the
nfl_py3 review). This is a realism check, not a test: there is no pass rule, no price, and nothing is chosen or changed by it.

## Setup
- **Simulator:** the current held-out configuration (row 5 of docs/gamesim_close_compare.md, "Step C engine"): league tables
  `gamesim_league_2025_26_full.json`, rules `gamesim_rules_2025_26_fix.json`, far-yard pools only, team numbers and home field
  from `gamesim_constants.json`. 400 simulated games per real game, seed 101. The engine is not changed; a record-only switch is
  added, and a test checks that the scores are identical with it on and off.
- **Games:** regular-season games with a final score, from the pinned cache `data_snapshots/nflverse_cache_2026-12-10`.
  Two samples: **2022-2025**, and **2025 plus 2026 weeks 1-12** (the games the league tables were fitted on, newest rules).
  2026 week 13 onwards is not read.
- The same code computes every measure for real and simulated games from the same kind of snap table.

## Measures
1. **Final margin:** share of games decided by exactly 3 and 7 points (also shown: 0, 6, 10, 14).
2. **Overtime:** share of games that reach it; of those, share decided by 3, by 6, and tied.
3. **How the last possession ended**, for all games and for games decided by 3: clock ran out (no score and no giveaway,
   kneel-downs included), field goal made, touchdown (either team), or ball given away (punt, turnover, downs, missed field
   goal, safety). It is read from the last snap or kick of the game; extra points, two-point tries and kickoffs without a
   touchdown are skipped.
4. **Game-clock seconds per snap, leading late:** fourth quarter, 5:00 or less, offense ahead by 1-8 and by 9 or more. It is the
   clock at a snap minus the clock at the same team's next snap or kick in the same possession; a possession's last snap has no
   value. Also shown for the trailing team (behind by 1-8 and by 9 or more).

## Reporting
Real value with a 95% interval from resampling whole games (2,000 resamples, seed 7), simulated value, and the difference.
An interval that leaves out the simulated value is marked. With this many measures, some marks can be chance.

## Seen before writing this
The 2026-12-04 rules audit reported margin exactly 3 at 12.4% simulated against 14.8% real, and overtime margins, for the older
engine. docs/gamesim_rules_results.md reported overtime rate and overtime games ending by 7. nfl_py3 reported that its drive
simulator's last drive ran out the clock in 46.6% of games against 85.3% real.
