# Play-action rate as a simulator input: pre-registration (2026-12-10)

Will said "Add play action" (2026-12-10) after `docs/ftn_sim_results.md` (T3: play-action rate to yards per completion, 0.4% lower squared error on 2024-25, interval -0.5% to +1.4%, underpowered, not a pass).
This is Will's call to add an input the test could not confirm. Recorded as such. Committed before the effect run.

## What is added (one change, default off)
- A team's pre-game play-action rate (strictly earlier games, same recency and prior rule, league rate frozen at the 2022-23 pooled value 0.20705) minus that league rate = z.
- The offense's yards-per-completion scale gets **+ 5.446 x z / league yards per completion** (log scale), where 5.446 is the T3 coefficient fitted on 2022-23 (frozen, not refit) and the league value is the 2022-23 yards per completion.
  Applied through the existing input shift (`run.chunk_inputs(..., shift)`, same route as the personnel shifts): **no engine code changes**, `shift=None` is the engine as before.
- Not changed: sacks, scrambles, completion odds, the pass-rate adjustment (the scan showed play action also changes those; only the tested yards link is added), any table.
- Reading: "play action" here means this team-level number. Play action as a play type (a separate yard pool and sack odds for play-action passes, mixed by team rate) is a larger structural change and is **not** what is added.

## Checks (descriptive, all in-sample or 2025 only; no new test, no claim of better accuracy)
1. Known answer: hand case of the shift formula (`tests/test_ftn_sim_test.py`).
2. Neutrality: across all 272 games of 2025, mean simulated total with and without the shift (league-average teams are unchanged by a mean-zero shift; a drift would mean the centering is wrong), size of the shifts (standard deviation and largest, in percent of yards per completion).
3. What it changes: simulated margin versus real margin, correlation and mean absolute error, with and without; and the ten sample games' averages. Descriptive only.
4. The held-out engine check (2026 weeks 14-18, on or after 2027-01-13) keeps its step-C configuration as primary; the play-action variant is reported alongside, not instead.

## Use
If check 2 shows a drift larger than 0.2 points per game the shift is recentered on its 2025 mean and that is disclosed. Nothing else is tuned. Reported in `docs/ftn_sim_results.md` (section "Play action added").
