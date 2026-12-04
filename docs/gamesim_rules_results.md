# Game simulator: refit and rule additions, in-sample results (2026-12-04)

Pre-registrations: `gamesim_refit_preregistration.md`, `gamesim_rules_preregistration.md`. Fit sample: 2025 weeks 1-18 and 2026 weeks 1-12.
League-average teams, no home field, 100,000 simulated games per season (`scripts/gamesim_rules_eval.py`, output
`data/backtests/gamesim_rules_eval.json`). In-sample, so descriptive only. Held-out 2026 weeks 14-18 are not looked at yet.

Known answers: `tests/test_gamesim_rules.py` (6 hand cases pass). With `ext=None` the engine reproduces the committed engine's
output exactly (same seed, 20,000 games, both scores identical). Refit on 2016-2020 reproduces the committed tables to within 0.0035
(run/pass), 0.0008 (field-position shift), 0.029 (4th down), 0.017 (two-point go), 0 (two-point success); the small differences
are consistent with nflverse data revisions since the original fit (not checked further).

| Per game (2025 / 2026 wk 1-12) | old tables | refit | refit + rules | real |
|---|---|---|---|---|
| Points per team | 23.11 / 23.05 | 23.53 / 23.46 | 24.14 / 24.03 | 23.01 / 23.11 |
| Snaps | 137.3 / 137.3 | 137.2 / 137.2 | 140.6 / 140.5 | 129.6 / 132.5 |
| Punts | 8.98 / 9.02 | 8.10 / 8.12 | 8.12 / 8.15 | 7.11 / 7.64 |
| Field goal attempts | 4.38 / 4.36 | 4.47 / 4.46 | 4.56 / 4.55 | 4.00 / 4.20 |
| Timeouts used | 0 | 0 | 6.62 / 6.64 | 7.44 / 7.43 |
| Spikes | 0 | 0 | 0.21 / 0.21 | 0.29 / 0.36 |
| Kneel-downs | 1.8 | 1.8 | 1.24 / 1.25 | 1.59 / 1.54 |
| Onside tries | 0 | 0 | 0.23 / 0.23 | 0.19 / 0.18 |
| Onside recovered | 0 | 0 | 0.02 / 0.02 | 0.02 / 0.01 |
| Overtime games % | 4.8 / 4.8 | 4.6 / 4.6 | 4.7 / 4.6 | 5.2 / 7.3 |
| Ties % | 0.32 / 0.32 | 0.33 / 0.31 | 0.26 / 0.29 | 0.37 / 0.56 |
| Decided overtime games ending by 7 % | 49 / 49 | 50 / 49 | 15 / 14 | 7.7 / 25 (n = 13 / 12) |

## Read this before using the new engine for totals or spreads
- The refit moved 4th-down behaviour toward 2025-26 (punts -0.9 per game), but the snap count did not move: **the simulator plays
  about 5-8% more snaps than real games** (137 vs 130-132 before the rule additions).
- **The rule additions raise scoring by 0.6 points per team (24.1 vs 23.0 real).** Diagnostic (60,000 games, 2025): timeouts called
  account for +4.5 snaps and +0.9 points of the change; spikes and onside kicks change nothing visible. The timeout stop saves time
  that the original average-seconds table had already averaged in, and the clock has other gaps that are not modeled (a
  kickoff costs 0 seconds in the engine versus 4.6 s measured; a field goal is charged ~7.9 s versus 2.3 s measured; punts 8.97 s
  measured). Not yet recalibrated. **Do not use `ext` for totals or spread backtests until the clock is recalibrated.**
- Overtime touchdown fix works as intended (ending by 7 fell from ~49% to ~15%); the real sample is only 25 decided games.
- Held-out check (2026 weeks 14-18) is still to be run once after week 18 with `scripts/gamesim_rules_eval.py`.

## After clock calibration (docs/gamesim_clock_preregistration.md)
`clock_mult` = 1.08 (bisection on 2025 pools, 40,000 games per step, target 130.73 snaps = games-weighted real mean of 2025 and
2026 weeks 1-12; stored in `data/backtests/gamesim_rules_2025_26.json`, steps in `clock_fit`). Re-run on both seasons, 100,000 games each:

| Per game (2025 / 2026 wk 1-12) | refit + rules, clock calibrated | real |
|---|---|---|
| Snaps | 130.7 / 130.6 | 129.6 / 132.5 |
| Points per team | 22.33 / 22.25 | 23.01 / 23.11 |
| Punts | 7.56 / 7.58 | 7.11 / 7.64 |
| Field goal attempts | 4.23 / 4.23 | 4.00 / 4.20 |
| Timeouts used | 6.29 / 6.29 | 7.44 / 7.43 |
| Spikes | 0.18 / 0.18 | 0.29 / 0.36 |
| Kneel-downs | 1.13 / 1.14 | 1.59 / 1.54 |
| Onside tries | 0.21 / 0.21 | 0.19 / 0.18 |
| Overtime games % | 5.1 / 5.0 | 5.2 / 7.3 |
| Ties % | 0.36 / 0.43 | 0.37 / 0.56 |
| Decided overtime games ending by 7 % | 13.7 / 13.6 | 7.7 / 25.0 (n = 13 / 12) |

- Snaps now match by construction (the one thing tuned). **Points per team are now 0.7-0.9 below real** (22.3 vs 23.0-23.1), so the
  pre-registered "within 0.5 of real" check would fail on this sample. A scalar on the clock cannot fix that: the engine now scores
  about 0.342 points per snap against 0.355 real (2025). Per the pre-registration, the engine is NOT to be used for totals or
  spreads until that gap is closed, and nothing else was tuned to close it.
- Likely source (not tested): the per-play outcome tables (yards, completion, sacks, interceptions, fumbles) are still the
  2016-2020 fits; only the play-calling tables were refit. Refitting those is the obvious next step and needs its own pre-registration.
- Timeouts, spikes and kneels are still about 15-30% under real counts; counts under 1 per game are within the pre-registered
  0.1-0.5 absolute tolerance only for onside tries.

## After the full outcome refit (docs/gamesim_outcomes_preregistration.md)
All tables refit on 2025 + 2026 weeks 1-12 (`data/backtests/gamesim_league_2025_26_full.json`; yard pools per yard line: completions
66 minimum / 121 median plays, runs 127 / 187, scrambles 4 / 14, sacks 2,158, interceptions 645). Clock re-fitted: `clock_mult` 1.0722
(`gamesim_rules_2025_26_full.json`). **Result: scoring got worse, not better.**

| Per game (2025 / 2026 wk 1-12) | refit + rules (clock 1.08) | full refit + rules (clock 1.0722) | real |
|---|---|---|---|
| Points per team | 22.33 / 22.25 | 21.53 / 21.45 | 23.01 / 23.11 |
| Snaps | 130.7 / 130.6 | 130.8 / 130.7 | 129.6 / 132.5 |
| Punts | 7.56 / 7.58 | 7.69 / 7.70 | 7.11 / 7.64 |
| Field goal attempts | 4.23 / 4.23 | 4.27 / 4.25 | 4.00 / 4.20 |
| Overtime games % | 5.1 / 5.0 | 5.3 / 5.0 | 5.2 / 7.3 |

Scoring diagnostic, 2025 league-average games (`scripts/gamesim_scoring_diag.py`, `scripts/gamesim_redzone_diag.py`, 60,000 games):

| Per game | partial refit + rules | full refit + rules | real |
|---|---|---|---|
| Touchdowns | 4.92 | 4.60 | 5.13 |
| Field goals made | 3.42 | 3.62 | 3.42 |
| Interceptions | 1.55 | 1.45 | 1.40 |
| Sacks | 4.50 | 4.84 | 4.73 |
| Fumbles lost | 0.94 | 0.84 | 0.91 |
| Completion % of throws (completions / (completions + incompletions + interceptions)) | 64.1 | 64.6 | 64.6 |
| Third-down conversion % | 40.6 | 40.6 | 40.3 |
| Red-zone entries | 6.70 | 6.55 | 6.40 |
| Touchdown share of red-zone entries | 54.6% | 53.3% | 57.3% |

Reading: completions, sacks, turnovers and third-down conversion are right; **the gap is touchdowns** (4.6 vs 5.1 per game) and the
red-zone touchdown share (53-55% vs 57%), with field goals making up part of the difference. The full refit is not an improvement. Note
the real red-zone numbers use nflverse's drive flags, the simulated ones count first entries per possession, so the red-zone comparison is
approximate. Possible causes, none tested: thin goal-to-go yard pools (scrambles 4 plays at the thinnest yard line), how touchdown
plays are coded in the pools, or how drives are counted. The engine still must not be used for totals or spreads. No betting claim.
