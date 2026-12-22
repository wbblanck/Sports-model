# Game simulator: refit of play-calling rates on 2025-2026 (pre-registration, 2026-12-04)

Requested by Will (2026-12-04) after the rules audit (`gamesim_rules_audit_2026-12-04.md` in the project files): the run/pass,
4th-down and two-point rates came from 2016-2020 and should reflect current play-calling. Will chose
"2025 plus 2026 to date". Committed before any refit table exists.

## What changes
Only these tables in the league file are refit: `pass_prob`, `pass_yl_shift` (run/pass), `fourth` (4th-down go / punt / field goal),
`two_go`, `two_success` (two-point tries). Every other table (yards, sacks, interceptions, fumbles, penalties, field goals,
punts, clock, kickoff) stays as fitted on 2016-2020. The engine code is not changed. Output goes to a new file,
`data/backtests/gamesim_league_2025_26.json`; the existing `gamesim_league.json` is untouched.

## Fit sample
nflverse regular-season play-by-play, 2025 (weeks 1-18) and 2026 weeks 1-12 (the weeks complete when this was written).
Same smoothing and bucket definitions as `league.py`.

## Checks
1. **Known answers first:** the refit runs through the same functions as the original fit; refitting on 2016-2020 must
   reproduce the committed `gamesim_league.json` values for these five tables exactly.
2. **Descriptive, in-sample (fit sample):** league-average teams, 200,000 games, compared with real 2025 and 2026 wk 1-12 per
   game: scrimmage snaps, punts, field goal attempts, 4th-down go share, two-point tries. Reported as is; in-sample, so it
   cannot confirm anything.
3. **Held-out:** 2026 weeks 14-18, judged once after week 18 (week 13 is excluded because it was in progress). Same five
   rates; pass = each within 10% of real. Nothing is tuned on these weeks.

## What this does not claim
No betting result. The earlier ATS and props results (confirm 2022-2025, sim ~49.7% vs the close) were produced with the
2016-2020 tables. 2025 is now inside the fit, so any rerun on 2025 is not a confirmation. A new betting test would need
its own pre-registration on held-out games (2026 weeks 14-18 at the earliest).
