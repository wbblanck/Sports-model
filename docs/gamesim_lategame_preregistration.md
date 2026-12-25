# Late-game clock use and field goal timing in the simulator: test plan

Written 2026-12-24. Asked by Will ("Yes" to writing a plan after the endings check). **Nothing in this plan has been run.** No
engine change has been made for it. It follows `docs/gamesim_endings_results.md` (2022-2025: the simulator used 18.2 game-clock
seconds per snap when ahead by 9 or more late, real 26.9; its last possession ran out the clock in 92.5% of games, real 81.6%,
and ended in a field goal in 2.1%, real 8.2%).

This is an accuracy test. It uses no price and picks no bet.

## What the engine does now (read from the code)
- **Seconds per snap** (`engine.py`, `sit`): in the fourth quarter with 5:00 or less, one set of values covers an offense that is
  tied, ahead by 1 or ahead by 30. The values differ by whether the clock kept running, stopped, or a timeout followed.
- **Field goal at the end** (`engine.py`, `last`): with 20 seconds or less in the half, inside the opponent's 40, at the end of the
  second quarter or when tied or behind by 1 to 3 in the fourth, it kicks at once. With more than 20 seconds left it keeps
  running ordinary plays.
- Run or pass already depends on the score (lead buckets 1-7, 8-14, 15 or more).

## The two changes
Both sit behind one switch that is off by default. With it off, scores are identical to today's for the same seed.

1. **Kick timing.** An offense in range, at the end of the second quarter or needing 3 or fewer in the fourth, lets the clock run
   and kicks near the end, when its downs, timeouts and the running clock allow it.
2. **Leading-team clock.** The late seconds-per-snap values are split into tied, ahead by 1-8, and ahead by 9 or more.

Overtime rules are not changed.

## Step 1: build and choose, on 2025 and 2026 weeks 1-12 only
These are the seasons the league tables were already fitted on. Every version tried is logged in the results document.

- First, break late seconds per snap into its parts (share of snaps with the clock running, stopped, or a timeout after, and the
  seconds in each), real against simulated, to see which part differs.
- Kick timing versions: the window in which the offense starts to drain the clock (40 seconds; 60 seconds plus 40 per timeout),
  and the kick time (3 seconds left; drawn from real kick times in these seasons).
- Clock versions: the three-way split above. If the breakdown shows the share of stopped snaps or timeouts is also off, a split
  of those chances by lead size may be tried too.
- After each version, the one clock multiplier is refitted so snaps per game match these seasons, as before.

**Choosing:** keep the version with the lowest score on S3 (below) in these seasons. A change stays in only if S3 is lower with it
than without it (the leading-team change must also lower S4). The choice, the fitted values and the code are committed before
step 2.

**Power, before step 2:** the standard error of each of S1 to S4 is measured in these seasons, turned into the smallest
detectable difference on 1,552 games, and added here as a dated amendment before any 2016-2021 simulation is run.
For scale only: the five-piece test's paired spread error had a 95% interval of -0.146 to +0.005 on 1,280 games, which on 1,552
games would put the smallest difference found 80% of the time at about 0.12 points at the first Holm step here. That was a
different change and a different score.

## Step 2: confirm once, on 2016-2021
1,552 regular-season games (256 a season in 2016-2020, 272 in 2021), from the pinned cache
`data_snapshots/nflverse_cache_2026-12-10`. Two versions: today's held-out configuration ("current") and the chosen one ("new").
2,000 simulations per game per version, the same seed for both.

| Test | Score for each game (lower is better) |
|---|---|
| S1 | Final margin: continuous ranked probability score of the actual margin against the simulated margins |
| S2 | Total points: the same score for the actual total |
| S3 | How the last possession ended (clock ran out, field goal, touchdown, gave the ball away): log loss of the actual one, with simulated shares as (count + 0.5) / (2,000 + 2) |
| S4 | Game-clock seconds per snap while ahead in the last 5:00: squared gap between the game's real average and the simulated average (games with such a snap) |

- Each test is new minus current, two-sided, Holm over the four at 0.05. Intervals and p values from 10,000 resamples of whole
  season-weeks, seed 7.
- **Adoption rule** (see the amendment below): the change is offered for adoption if S1 and S2 added together (both are in
  points) are more likely lower than higher for new than for current, meaning more than half of the resamples have the sum
  lower. Statistical significance does not decide it. Under this rule a change with no real effect would pass about half the time.
- For each of S1 to S4 and for the sum, the report gives the difference, its 95% interval and the share of resamples that favor
  the new version. The Holm p values and detectable sizes are listed too, as information. S3 and S4 show whether the change did
  what it was built to do. Adoption is Will's decision.
- Reported beside the tests, with no pass rule: the full table of the endings check for both versions, including games decided by
  3 and 7.
- A fresh reviewer checks the verdict before it is reported.
- One run. No second look on 2016-2021 for a revised version.

## Amendment 1 (2026-12-24, before anything was run)
The first version offered adoption only if S3 and S4 were lower after Holm and neither S1 nor S2 was higher after Holm. Will
wrote on 2026-12-24, about another test: "de-emphasize statistical significance and accept changes if they're more likely to
help than hurt the result". It is applied here, reading "the result" as the game's margin and total points (S1 and S2).

## Known answers before step 1 and before step 2
- Switch off: the same scores, game for game, as today.
- Hand cases: a tied team in range with 35 seconds left drains and kicks at the set time; a team behind by 4 does not; a team
  ahead by 10 late uses the ahead-by-9 values.
- Each score finds a planted difference, and finds none between two runs of the same version with different seeds.

## What 2016-2021 have been used for before
They are not untouched. The team-number settings and home field (both versions share them) were set on 2016-2021; other
simulator tests looked at 2017-2021; and the game-state test compared kneel-downs, spikes, timeouts and onside kicks with real
games in 2019 and 2021. The two changes here are designed on 2025-2026 (after a look at 2022-2025), and the four scores above
have not been computed for them on 2016-2021.

## Limits
- Both versions use 2025-26 league tables to simulate 2016-2021, when some rules differed (overtime, kickoffs).
- The registered check on 2026 weeks 14-18 (on or after 2027-01-13) keeps its own configuration. This change is not added to it.
- Not addressed: overtime margins, punts and turnovers on the last possession, the kneel-down count, and scoring being low.
