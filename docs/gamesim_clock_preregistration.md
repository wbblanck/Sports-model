# Game simulator: clock calibration (pre-registration, 2026-12-04)

Requested by Will (2026-12-04, "Yes" to recalibrating the clock). Committed before any calibrated run exists.
Reason: with the rule additions the engine plays ~140 snaps per game (real: 129.6 in 2025, 132.5 in 2026 weeks 1-12) and scores
24.1 points per team (real 23.0-23.1) (`gamesim_rules_results.md`). Per-class check on 2025 league-average games (40,000 sims): the
simulator has 93.6 clock-running snaps per game against 87.4 real, with the same mean seconds per running snap
(about 34.7 vs 35.5 measured on real plays that stay inside a quarter); the extra snaps come from clock time the engine does
not charge (kickoffs 4.6 s measured vs 0 in the engine, quarter and two-minute-warning boundaries).

## Rule
One scalar `clock_mult` on every seconds-per-snap draw (the engine already has the hook), stored in
`data/backtests/gamesim_rules_2025_26.json` under `clock_mult` and applied only with `ext`. Chosen by bisection on the fit sample so
that simulated snaps per game (league-average teams, `ext` on, 2025 kickoff pools, 40,000 games) equal the games-weighted real mean
of 2025 weeks 1-18 and 2026 weeks 1-12 (scrimmage snaps including accepted-penalty snaps, `league.scrimmage`). Nothing else is tuned
on this sample. Resolution 0.005.

## Reported, not tuned
Points per team, punts, field goal attempts, timeouts, spikes, kneels, overtime rate on both seasons (100,000 games each), against real.
Success for the held-out weeks (2026 weeks 14-18, judged once after week 18): snaps within 5% of real, points per team within 0.5 of real.
A scalar cannot fix a structural gap: if points per team stay more than 0.5 above real on the fit sample after calibration, the
engine is not used for totals or spreads and the per-class gaps (kickoffs, boundaries) are modeled explicitly instead.
