# Game simulator: why touchdowns are low (diagnosis pre-registration, 2026-12-04)

Requested by Will (2026-12-04, "Let's test why touchdowns don't match. First."). Committed before any new table below is computed.
Background (`docs/gamesim_rules_results.md`): the engine with the full 2025-26 refit scores 21.5 points per team against 23.0-23.1 real.
On 2025 league-average games it makes 4.60 touchdowns per game against 5.13 real (field goals made: 3.62 against 3.42), possesses the ball
20.95 times per game against 22.08 real drives, and has 53% touchdowns per red-zone entry against 57% (real counts differ in definition).
Yards per play are not low (5.58 simulated against 5.43 real, definitions differ slightly). So yards are produced but not converted,
or there are fewer chances. This step is **diagnosis only**: nothing is changed, refit or tuned here. Any fix is a separate,
later pre-registration. 2025 and 2026 weeks 1-12 are in the fit sample, so everything here is descriptive.

## Hypotheses (each is a measurable gap, not a story)
- **H1 possessions:** the engine has fewer possessions than the real game (20.95 vs 22.08 per game), losing about 0.25 touchdowns at 5% fewer
  chances. Check: like-for-like possession counts and the possession-ending mix (touchdown, field goal made, field goal missed, punt, turnover,
  turnover on downs, safety, end of half or game) per game, real vs simulated.
- **H2 touchdown sources:** the shortfall sits in one touchdown source. Check: touchdowns per game from scrimmage, interception returns,
  fumble returns, kickoff returns and punt returns, real vs simulated.
- **H3 drive start field position:** drives start farther from the end zone than real ones. Check: mean start yard line (yards from the
  opponent's end zone) by start type (kickoff, punt, turnover), real vs simulated.
- **H4 goal-to-go conversion:** snaps inside the opponent's 10 turn into touchdowns less often than real ones. Check: per game and by
  yard-line bucket (1-3, 4-6, 7-10): scrimmage snaps, touchdowns per snap, run share; and fourth-down go-for-it, field-goal and
  punt shares at yard lines 1-10, real vs simulated.

## Method
- Simulated: the full-refit league file and rules (`gamesim_league_2025_26_full.json`, `gamesim_rules_2025_26_full.json`), league-average
  teams, 100,000 games, 2025 kickoff and extra-point pools, as in `scripts/gamesim_scoring_diag.py`. Counters are added to the engine only
  where `stats` is passed; with `stats=None` and with `ext=None` the engine is unchanged (the existing identity test must still pass).
- Real: nflverse play-by-play, regular season, 2025 (second sample: 2026 weeks 1-12). Penalty-nullified plays are excluded as in `league.scrimmage`.
  The `posteam` of a kickoff row is the receiving team (data trap), so kickoff and punt returns are identified by play type and the
  `touchdown` flag, not by `td_team == posteam`.
- Possessions: real = distinct (game, drive) pairs that have a scrimmage snap, plus drives that start with a kickoff-return touchdown;
  all nflverse drives are also reported. The engine counts a possession when a kickoff or change of possession sets one up.
  The two counts are reported side by side and any remaining definition gap is stated, not adjusted away.
- Flag rule (read before computing): a measure is flagged as a candidate cause when simulated and real differ by more than 5% of the real
  value (counts of 0.1 per game or more) in both samples. The number of touchdowns that a flagged gap would account for is computed as
  (gap in chances) x (real touchdown rate per chance) and is shown against the 0.53 touchdown gap. No significance test: the sample is
  all of 2025, not a draw. A cause is "supported" only if flagged gaps explain at least 70% of the 0.53 touchdown gap together.

## Known answers first
- Hand case for the counters: with a planted pool in which every snap is a touchdown, every counter equals its hand value
  (touchdowns per game = possessions per game, scrimmage source only).
- Real-side counts are checked against nflverse team totals for one game (touchdowns, field goals, punts, turnovers) by hand.
- Existing engine tests (identity with `ext=None`, same seed) pass before and after.

## Output and use
`scripts/gamesim_td_diag.py` writes `data/backtests/gamesim_td_diag.json` and a section in `docs/gamesim_rules_results.md`. Results are
reported either way. "No single gap explains it" is a valid result and would mean the shortfall is spread over several small gaps. The
engine stays unusable for totals and spreads until a fix passes its own pre-registration; the held-out check (2026 weeks 14-18,
judged once after week 18) is unchanged. No betting claim.

## Disclosure (2026-12-10, from the independent review of 2026-12-04)
The "planted pool where every snap is a touchdown" hand case listed under Known answers first was not written as such. The counters were
checked by accounting tests instead (`tests/test_gamesim_rules.py`: counters do not change results, binned counters add up, zone and progress
counters nest), plus the identity test with `ext=None`. The real-side counts were checked against nflverse team totals (the review found scrimmage
touchdowns 4.857 against 4.864 here). Later steps carry their own planted-signal tests (`tests/test_gamesim_fix.py`). No verdict depended on the missing case; it is
still not written, and a planted all-touchdown counter test would be the first addition if the counters are reused.
