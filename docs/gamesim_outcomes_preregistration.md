# Game simulator: refit of play-outcome rates on 2025-2026 (pre-registration, 2026-12-04)

Requested by Will (2026-12-04, "Yes"). Committed before any full-refit table exists.
Reason: after the play-calling refit, rule additions and clock calibration the engine matches plays per game (130.7) but scores
22.3 points per team against 23.0-23.1 real (`gamesim_rules_results.md`); the outcome tables are still 2016-2020.

## What changes
Every remaining table in the league file is refit with `league.fit` on the same fit sample (2025 weeks 1-18 and 2026 weeks 1-12):
dropback outcomes (sack / scramble / interception / completion), yard pools for completions, scrambles, runs and sacks, interception
return spots and TD rate, fumbles lost and fumble return TD rate, kickoff-return TD rate, penalty rate / share / yards / first-down
share, field-goal make rate by distance, punt landing pools and punt-return TD rate. (Run/pass, 4th down and two-point tables were already refit.)
Output: `data/backtests/gamesim_league_2025_26_full.json`. The existing league files stay. Yard pools by exact yard line are thin
with ~450 games; pool sizes are reported and nothing is smoothed beyond what `league.py` already does.
Then `clock_mult` is re-fitted by the same bisection rule as `gamesim_clock_preregistration.md` (target: games-weighted real
snaps per game, 130.73), written to `data/backtests/gamesim_rules_2025_26_full.json`. Nothing else is tuned.

## Checks (fit sample, in-sample, descriptive)
League-average teams, 100,000 games per season, vs real 2025 and 2026 weeks 1-12: points per team, touchdowns, field goals made and
attempted, punts, interceptions, fumbles lost, sacks, safeties, accepted-penalty snaps, snaps. Target for use in totals or spreads:
points per team within 0.5 of real in both seasons and snaps within 3%. Reported either way.
Held-out: 2026 weeks 14-18, judged once after week 18 (same checks, same targets). No betting claim is made; 2025 is in the fit.
