# Game simulator: why there are too few snaps inside the 10 (diagnosis pre-registration, 2026-12-09)

Requested by Will (2026-12-09, "yes keep working on inside the 10 shortfall"). Committed with the new counters, script and test **before any per-drive
number below is computed.** Before this commit I only listed the category names of nflverse's `fixed_drive_result` column (no counts). Diagnosis only:
nothing in the engine's behavior, tables or clock changes. Everything is in-sample (fit sample), descriptive.

## Starting point (step A and C, `docs/gamesim_rules_results.md`)
Engine as it ended step C (full-refit tables, rules with clock 1.0722, far pools on; league-average teams, 100,000 games): 8.16 scrimmage snaps per game from 1-10 yards out against
9.03 real (2025 and 2026 weeks 1-12), 2.48 touchdowns against 2.81 / 2.89, touchdowns per snap within 1-8% of real, run share too high at yards 1-5 (not what costs touchdowns).
That gap is **entries x snaps per entry**: how many drives reach the 10, and how long they stay. Those two have not been separated.

## Definitions (same on both sides)
- A **zone state** is a down-and-distance state with the ball 1-10 yards from the goal at the start of a pass, run, field goal, punt or accepted-penalty (no-play) step.
  Kneels, spikes, two-point tries and kickoff-return touchdowns are not zone states.
- A **zone entry** is a drive's first zone state. Real: nflverse regular season, rows with `down`, `yardline_100` 1-10 and `play_type` in pass, run, field_goal, punt, or no_play with
  `penalty == 1`, excluding `two_point_attempt == 1`; drive key (`game_id`, `drive`). Engine: the first step of a possession (kickoff or change of possession resets it) at which the ball is 1-10 out.
- Per entry: zone states, **snaps** (pass or run, no-play penalties excluded; for the engine the existing `play` snaps with the ball 1-10 out, equal to the step-A bins 1-5), field-goal tries,
  penalty steps, entry yard line (bins 1-3, 4-6, 7-10), and how the drive ended. **Outcome** real = `fixed_drive_result`: Touchdown -> TD; Field goal -> FG; Missed field goal -> FG miss; Turnover and
  Opp touchdown -> turnover; Turnover on downs -> downs; Punt, End of half, Safety -> other. Engine: the scoring or turnover event that ends the drive while it is in the zone (scrimmage touchdown,
  field goal made or missed, interception or lost fumble including returned, turnover on downs); a drive ending any other way is "other".

## Checks (per game, both teams combined, real vs engine, both samples)
- **E1 entries:** entries per game, by entry yard-line bin.
- **E2 length:** snaps per entry, states per entry, penalty steps per entry, overall and by entry bin.
- **E3 outcome mix:** share of entries ending in TD, FG, FG miss, turnover, downs, other, and per game counts.
- **E4 exact decomposition** of the gap in snaps per game inside the 10 (real minus engine): entries part = (real entries - engine entries) x real snaps per entry; length part = (real snaps per entry - engine
  snaps per entry) x engine entries. Same split for touchdowns per game: (entries gap) x real TD per entry + (TD per entry gap) x engine entries. Both sum exactly to the step-A totals up to the small
  difference between "snaps and touchdowns with the ball 1-10 out" and "snaps of drives that entered" (reported).
- **E5 states that don't become snaps:** field-goal tries per entry and penalty steps per entry, real vs engine, as a check on whether the engine converts states to snaps differently
  (step A saw 4th-down field goals inside the 10 at 0.75 vs 0.65 real in 2025).

## Flag and verdict rule (declared now)
- Real standard errors from game-level sums (delta method for per-entry ratios), engine sampling error ignored (100,000 games). A measure is **flagged** if the engine differs from real by at least 2 real
  SE in **both** samples with the same sign.
- **Localizes** a part of the gap if the flagged measure's part in E4 is at least 0.25 snaps per game (snaps) or 0.10 touchdowns per game (touchdowns) in both samples. Two readings reported (as in step A):
  *literal* (the part of E4 that the flagged measure belongs to) and *cautious* (flagged in the table that the part is built from: entries part needs E1 flagged; length part needs E2 or E3 flagged).
  A part counts as the explanation if it holds at least 70% of the snap gap or touchdown gap in both samples on the cautious reading.
- "No localization" is a valid result: it would say the shortfall is spread over small differences in how drives play out.
- **Prediction written before the run:** most of the gap is in snaps per entry (drives leave the zone sooner), through the outcome mix (more field goals, which end a drive without extra snaps) rather than through
  fewer entries. Judged "consistent" if the length part is the larger part in both samples (snaps), else "not consistent".

## Known answers first (`tests/test_gamesim_rules.py`)
Counters do not change results with the same seed; entries equal the sum over entry-yard-line bins; outcomes do not exceed entries; snaps counted per entry equal the step-A bin-1-to-5 snap counts;
with every kickoff placed at the 6-yard line the engine records at least 2 entries per game, all in the 4-6 bin at the start of each half. Real-side: the script asserts that its zone snaps equal the step-A
bin-1-to-5 real snaps (9.03 per game, 2025 and 2026 weeks 1-12).

## Output and use
`scripts/gamesim_in10_diag.py` writes `data/backtests/gamesim_in10_diag.json` and a section in `docs/gamesim_rules_results.md`. Nothing is tuned and no fix is proposed here: any fix needs its own
pre-registration. The held-out check (2026 weeks 14-18, once, on or after 2027-01-13) is unchanged and runs on the engine as step C left it unless a later pre-registered change is made before then. No betting claim.

## Amendment 1 (2026-12-09, written after the first run printed its tables, before any verdict was drawn from them)
The first run (saved as `data/backtests/gamesim_in10_diag_run1_state_level.json`) showed a measurement mismatch, not a model difference: the engine's "other" outcome was 8.7% of entries
against 0.7% real. Cause: I counted the engine's outcomes only when the ending event happened at a zone state (ball 1-10 out), but the real outcome (`fixed_drive_result`) is for the whole drive, so a drive that
entered, was pushed back past the 10 (sack, penalty) and then scored or kicked from farther out was a real touchdown or field goal and an engine "other". The pre-registered definition said the real and engine outcomes
are comparable; they were not. **Change:** the engine's outcome counters (touchdown, field goal made / missed, turnover, downs) now count the ending event of any drive that has entered the zone, at any yard line.
States, snaps, field-goal tries and penalty steps stay state-level on both sides (they matched). Nothing else changes, including the flag and verdict rules. The corrected counters are used for E3, E4's touchdown part and the verdict;
the first-run outcome shares are reported only as the mismatch. Snap-side results (E1, E2, E4 snaps, E5) are identical in both runs.
