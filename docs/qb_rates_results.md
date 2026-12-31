# Simulators use the quarterback's own numbers: result (2026-12-31 UTC, second scoring)

Rules: docs/qb_rates_preregistration.md with its amendment and addenda. Numbers: data/backtests/qb_rates_results.json. 2024,
2025 and 2026 weeks 1-13, 692 games, 1,329 quarterback games (dropped: 52 listed starters threw no pass, 51 starters had too
little history, 42 opponents with no game to simulate). A second look at studied seasons.

The first scoring is void: a fresh reviewer found the code lost part of last season's carry-over in the team numbers. This is
the rerun by fixed code under the same rules.

**Neither simulator passes.** Passing yards missed by slightly more than today's version on both. Interceptions and completions
were lower than today's version and both controls on both. Under the plan a split is Will's decision.

## Judged, by prop type (error: lower is better)

**Interceptions** (log loss of the chance of 1+)

| Simulator | Today | Fixed | Chance fixed helps | 95% range of the difference | Clears Holm |
|---|---|---|---|---|---|
| Older | 0.6883 | 0.6862 | 74% | -0.0088 to +0.0045 | no |
| Next | 0.6838 | 0.6832 | 56% | -0.0075 to +0.0059 | no |

**Passing yards** (CRPS)

| Simulator | Today | Fixed | Chance fixed helps | 95% range of the difference | Clears Holm |
|---|---|---|---|---|---|
| Older | 43.86 | 43.89 | 41% | -0.23 to +0.29 | no |
| Next | 42.45 | 42.54 | 20% | -0.14 to +0.33 | no |

**Completions** (CRPS)

| Simulator | Today | Fixed | Chance fixed helps | 95% range of the difference | Clears Holm |
|---|---|---|---|---|---|
| Older | 3.596 | 3.572 | 99% | -0.045 to -0.005 | on the line |
| Next | 3.448 | 3.437 | 88% | -0.029 to +0.006 | no |

The older version's completions sit on the Holm line: the registered 10,000 resamples pass it (one-sided p 0.0075 against a bar
of 0.0083), 2,000,000 resamples do not (p 0.0092). Do not read it as clearing the bar.

The fixed copy was lower than both controls on all three, on both simulators (next version's passing yards against the pulled
team number by 0.004, a coin flip).

Resampled by quarterback instead of by week, chance fixed helps (older, next): interceptions 76%, 58%; yards 43%, 20%;
completions 92%, 81%.

Fixed minus today by season (negative is better):

| | 2024 | 2025 | 2026 wk 1-13 |
|---|---|---|---|
| Interceptions, older / next | +0.0045 / +0.0063 | -0.0054 / -0.0039 | -0.0064 / -0.0049 |
| Passing yards | -0.17 / -0.14 | +0.27 / +0.38 | -0.04 / +0.02 |
| Completions | -0.026 / -0.026 | -0.032 / -0.005 | -0.011 / +0.001 |

## Reported, not judged (today, fixed, chance fixed helps)

| Prop | Older | Next |
|---|---|---|
| Passing attempts | 5.222, 5.198, 95% | 5.027, 5.015, 83% |
| Passing touchdowns | 0.625, 0.626, 15% | 0.626, 0.629, under 1% |
| Quarterback rushing yards | 10.28, 10.23, 79% | 9.61, 9.51, 96% |
| Passing plus rushing yards | 46.23, 46.31, 23% | 43.80, 43.87, 25% |
| Receptions | 0.9090, 0.9086, 84% | 0.9072, 0.9073, 41% |
| Receiving yards | 11.602, 11.601, 59% | 11.578, 11.579, 45% |

**Leaning worse:** passing touchdowns and passing plus rushing yards on both; receptions and receiving yards on the next version,
by very little. For quarterback rushing yards the league-for-everyone control was lower still (9.85, 9.44).

**Game forecasts** missed by more with the fixed copy, so it would not be used for them: margin 9.95 to 10.08 and total 10.57
to 10.62 (older); 9.78 to 9.90 and 10.58 to 10.62 (next).

**60%+ interception calls against DraftKings** (right of called, units at DraftKings' price):

| Version | 2024 | 2025 |
|---|---|---|
| Older, today | 92 of 144, +16.0 | 100 of 153, +16.8 |
| Older, fixed | 66 of 105, +10.9 | 65 of 94, +20.3 |
| Next, today | 87 of 129, +23.4 | 91 of 139, +15.5 |
| Next, fixed | 61 of 95, +12.5 | 57 of 82, +15.6 |

These seasons are the ones the 60% group was found on, so they do not test it.

## What was chosen on 2022-2023
Interceptions: his interception-worthy rate. Completions and yards per completion: half his, half the team's. Sacks: three
quarters his. Scrambles: corrected for who threw.

## Limits
- "Today" here is told the listed starter and knows who played, so it differs slightly from the live simulators.
- No quarterback in his first 3 games is scored (too little history for the simulator).
- nflverse's schedule names the wrong starter in some past games. Those where he threw no pass are dropped; the starter
  adjustment in earlier studies of these simulators used the same column.
