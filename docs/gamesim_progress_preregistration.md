# Game simulator: where drives stall on the way to the 10 (diagnosis pre-registration, 2026-12-09)

Requested by Will (2026-12-09, "yes check", after the inside-the-10 result). Committed with the counters, script and test **before any per-drive progress number is computed.**
Diagnosis only: nothing in the engine's behavior, tables or clock changes. Descriptive, in-sample (2025 and 2026 weeks 1-12 are the fit sample).

## Starting point (`docs/gamesim_rules_results.md`, inside-the-10 section)
The engine (step-C configuration: full-refit tables, clock 1.0722, far pools on; league-average teams, 100,000 games) has 3.96 drives per game that reach the 10 against 4.22 (2025) and 4.33 (2026 weeks 1-12) real,
mostly first crossing at yards 4-6; that fewer-entries part is 63% and 87% of the 0.88 snaps-per-game gap inside the 10 and 56% and 61% of the zone drives' touchdown gap. Step A found the engine spends more snaps 61-99
yards out and fewer 11-40 yards out. This check follows drives down the field.

## Definitions (same on both sides)
- A **state** is a down-and-distance state with the ball 1-99 yards from the goal at the start of a pass, run, field goal, punt or accepted-penalty step (kneels, spikes, two-point tries and kickoff-return
  touchdowns excluded). Real: nflverse regular season rows with `down`, `yardline_100` 1-99, `play_type` in pass, run, field_goal, punt, or no_play with `penalty == 1`, excluding `two_point_attempt == 1`;
  drive key (`game_id`, `drive`). Engine: the possession's steps (a kickoff or change of possession starts a new one).
- A drive **reaches line L** (L = 100, 90, 80, ..., 10 yards from the goal) if any of its states has the ball at most L yards out. L = 100 counts every drive with a state, so it includes where the drive started.
  R_L = drives reaching L per game. **Progress** P_L = R_{L-10} / R_L for L = 100, 90, ..., 20 (the share of drives that got to L and then reached the next 10-yard line). R_10 equals the zone entries of the previous check.
- A drive that starts inside a line counts as reaching it, so P_L mixes drive starts with moving the ball; the starts are reported separately (mean start yard line by kind is in `gamesim_td_diag.json`).

## Checks (per game, both teams combined, real vs engine, both samples)
- **P1:** R_100 (drives with a state per game) and R_L for L = 90 ... 10.
- **P2:** P_L for L = 100 ... 20.
- **P3 exact decomposition** of the entries gap (R_10 real minus engine): R_10 = R_100 x P_100 x P_90 x ... x P_20. In logs, ln(real) - ln(engine) = sum over the nine factors of ln(real factor / engine factor)
  (R_100 counts as the first factor); each factor's share of the entries gap is its log term over the total, applied to the entries gap in drives per game.

## Statistics and verdict rule (declared now)
- Real standard errors from game-level sums (delta method for ratios, plain game means for R_L); engine sampling error ignored. A measure is **flagged** if the engine differs from real by at least 2 real SE in
  **both** samples with the same sign.
- **Localizes** the entries gap if the flagged P_L / R_100 factors' log terms together hold at least 70% of the total log gap in both samples; reported also for the set {P_40, P_30, P_20} on its own
  (the 11-40 yards stretch) and for {R_100, P_100, P_90, P_80, P_70, P_60, P_50} (starts and the opening 50 yards).
- "No localization" is a valid result (the gap spread over many bands).
- **Prediction written before the run:** the shortfall sits in the 11-40 yards stretch: the log terms of P_40, P_30 and P_20 together exceed half the total log gap in both samples (consistent), else not consistent.

## Known answers first (`tests/test_gamesim_rules.py`)
Counters do not change results with the same seed; R_100 >= R_90 >= ... >= R_10; R_10 equals the previous check's zone entries (`z_entries`) exactly; R_100 does not exceed possessions + 1 (found while writing the test: the engine's opening drive of a game starts without a kickoff call, so its `poss` counter has always omitted it, and the earlier "possessions" comparison (engine 20.94 against real 20.32 / 21.27) understated the engine by one per game; reported in the results);
with every kickoff at the 6-yard line R_10 is at least 2 per game. Real side (script assertions): R_10 equals the real zone entries of the previous check (4.2243 and 4.3296 per game).

## Output and use
`scripts/gamesim_progress_diag.py` writes `data/backtests/gamesim_progress_diag.json` and a section in `docs/gamesim_rules_results.md`. No fix is proposed here; a fix needs its own pre-registration.
The held-out check (2026 weeks 14-18, once, on or after 2027-01-13) is unchanged and runs on the step-C configuration unless a later pre-registered change is made before then. No betting claim.
