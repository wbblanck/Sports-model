# Confirm run for I-props-1 (TabICLv2, receiving yards) on 2024-2025: pre-registration (2026-12-05)

Will (2026-12-05) asked whether the tracked models should be tested on 2024-25 and said yes to testing the one that never was. This file is committed before any 2024-25 receiving-yards outcome is read by this model. Outcome accuracy only: no line, price or side.

## Why only this one
T-props-1 already had its 2024-25 confirm (pass_att, rush_att passed; pass_yds, rush_yds failed against B-1.1) and cannot be retried. B-1.1 has its own Test S record. I-props-1 (docs/props_tracking_rules.md, frozen in data/backtests/props_tabicl_I-props-1_*) was chosen on 2022-23, where it was a three-way tie, and has never been scored on 2024-25. The TabPFN confirm did not carry rec_yds, so no model of ours has been scored on 2024-25 receiving-yards outcomes except B-1.1 in its own Test S.

## Test (one market, one version)
- **Model:** I-props-1 exactly as frozen (the context file and its hashes; library defaults; random_state 42; CPU). Nothing is refit, tuned or re-chosen.
- **Sample:** rec_yds rows of 2024 and 2025 that pass `baselines.eligible` and played (the Test S filter), the same way the TabPFN confirm built its rows.
- **Comparators:** (G1) the frozen baseline for rec_yds (B4) and (G2) Engine B-1.1 re-forecast from its saved parameters (4,000 joint runs, seed 7), both as in `scripts/props_ml_confirm.py`.
- **Statistic:** per row CRPS of I-props-1 minus the comparator; week-clustered bootstrap (10,000 resamples, seed 0), two-sided p, same functions as every earlier test (`props_ml_explore.boot`).
- **Level:** 0.05 for each comparison, no further correction: this is a single market and the verdict needs both comparisons to reject (an intersection test), so the chance of a false pass is no more than 0.05. This is the first version of I tested on these seasons.
- **PASS** = mean difference below zero and p <= 0.05 against both G1 and G2. **Anything else is not a pass.**
- **Power:** the standard error of each difference and the smallest difference detectable at 80% power (z(0.975) + z(0.8) times the standard error) are reported. A non-pass with a detectable difference larger than the 2022-23 gap (about 0.2% of CRPS) means "cannot tell", not "no effect".

## What a result does to the tracking table (decided now, before the number)
- PASS: rec_yds stays with I-props-1 in the tracking run, labeled "passed 2024-25".
- Not a pass: I-props-1 is removed from the tracking run before any week-14 forecast is saved, and rec_yds is tracked as Engine B-1.1 (already forecast weekly). A dated amendment to docs/props_tracking_rules.md records it. This is stricter than the pass_yds and rush_yds treatment (those failed their confirm against B-1.1 and are still tracked at Will's request); Will can overrule it.
- A pass is not a betting rule and carries nothing into an engine.

## Validation before the run
- The scoring and bootstrap code is the code already validated for the TabPFN confirm (the TabPFN confirm ran it; its pieces are covered by the known-answer tests in tests/test_props_ml.py and tests/test_props_bakeoff.py, and the tracking grader's planted-signal test in tests/test_props_track_grade.py exercises the same bootstrap and Holm code).
- Known answer: before 2024-25 is read, `--check` reloads the frozen I-props-1, scores 300 rows of the 2022-23 rec_yds sample and requires the CDFs to match the cached bake-off CDFs for the same rows (max absolute difference <= 1e-6). If it does not match, the run does not go ahead.

## Guards
The run script refuses with uncommitted changes, if the result file exists, if the frozen I-props-1 record no longer matches, or if `--check` has not passed on the same commit. It runs once.

## Correction (2026-12-05, same day, before any 2024-25 read)
The validation line first named a test file that does not exist; it now names the real ones. No rule changed.
