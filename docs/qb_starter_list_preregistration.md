# Starter-only quarterback list: pre-registration (2026-12-06, before any outcome is compared)

Requested by Will (2026-12-06, thread "Explain TabPFN opposite-side flag"). **A backtest of one input change. It does not
change any engine, forecast, tracker rule or live record, and nothing here is a pick or advice.**

## Why
The week-13 forecasts of Engine B-1.1 and TabPFN T-props-1 gave Baker Mayfield about 17.7 pass attempts (line 28.5). Both read
the same feature table (`engine/challenger/design.py`). Its `active_share` feature adds up each listed player's last-8-game
attempts and divides by the team's last-8 total; it was 2.24 for Tampa because the list held three quarterbacks and Easton
Stick's attempts from other teams and seasons counted. Rebuilt on the saved week-13 inputs, the frozen B-1.1 count model gave
Mayfield 17.70 (saved: 17.87); with Stick off the list 23.6; with Stick and Jalon Daniels off 29.6. Exploration, week 13 only;
nothing else was read. This test asks whether listing only the depth-chart starter forecasts quarterback pass attempts better.

## The change under test (only the list, never the model)
Frozen B-1.1 parameters (hash-checked, `data/backtests/engine_B-1.1_params.pkl.gz`), unchanged features, unchanged design.
Two arms differ only in which quarterbacks are on a team-game's list (the `active` table passed to `features.build`):
- **Full arm:** the list as the engines were built and tuned on it (weekly roster status ACT, as in `facts.active`).
- **Starter arm:** from the full list, quarterbacks are kept only if (a) the team-game's depth-chart rank is 1, or (b) the
  rank-1 quarterback is listed Out or Doubtful on the nflverse injury report for that game and this quarterback is the
  lowest-numbered rank among the remaining listed quarterbacks. A team-game with no ranked quarterback keeps its full list.
  Running backs, receivers and tight ends are untouched.

Clarification written before any outcome was read: if the team-game's rank-1 quarterback is not on the full list at all, he
is treated like an Out quarterback (rule b applies to the lowest-numbered remaining rank).

## Sample and outcome
- 2023 regular season, weeks 4-18 (a tune season of the engines; fit 2018-2021, tune 2022-2023; **2024 and 2025 are not read**).
- Rows: quarterback rows present in both arms and B-1.1-eligible (`baselines.eligible(rows, "pass_att")`, decided from earlier
  games) in the full arm. A player who did not play has an outcome of 0 attempts and stays in.
- Outcome: the player's actual pass attempts in that game. Features come from earlier games only (as in Test S).

## Statistics
- **Primary:** mean per-row log score, starter arm minus full arm, log P(actual attempts) from each arm's count pmf (floor
  1e-9). Paired by player-game; whole weeks resampled with replacement, 10,000 resamples, seed 7; one-sided 0.025.
- **Pass:** the primary's lower 95% bound (week-clustered) is above 0, and the paired mean absolute error of the arm's
  forecast mean against actual attempts is not worse in the starter arm. Anything else = not adopted for week 14; a result
  that fails is a valid result.
- **Reported, not tested:** the same on rows where the full arm's `active_share` exceeds 1.5 (the subgroup the change targets);
  rows where the starter arm changes any quarterback's list; rows where the rank-1 quarterback played 0 attempts (the risk the
  change adds: a starter-only list gives no hedge when the starter does not play); and the observed standard error with the
  smallest difference it could detect (2.8 x SE, 80% power one-sided).
- Rows where both arms have identical lists give identical numbers; they are counted and shown, and stay in the primary
  (they dilute it, which is stated, not corrected).

## Validation before reading any outcome
1. Same list in both arms: the paired difference is exactly 0.
2. Hand case: the 2026 week-13 Tampa row under the starter arm reproduces the 29.6 above (rebuilt features, same code path).
3. Features for 2023 use 2022 and 2023 tables only (a feature reaches back at most to the previous season). The frozen
   2018-2023 feature hash cannot be compared (no row-level Test S table is saved; nflverse revisions already broke the hash,
   amendment 2026-11-18), so the full arm's forecast mean against actual attempts is reported (bias) as a plausibility check.

## Not allowed
Changing the rule, the cutoff, the sample or the pass criterion after reading any outcome; using 2024-2025; applying a pass
to the live engines or TabPFN without a separate dated amendment to `docs/engine_preregistration.md`, which Will approves
and which applies only to games from week 14 on.

## Disclosure
The week-13 diagnosis above was read before this file. No 2023 outcome (quarterback attempts) had been compared before it.
The 2023 and 2024-2025 nflverse tables were already ingested in this sandbox for that diagnosis (features only).
