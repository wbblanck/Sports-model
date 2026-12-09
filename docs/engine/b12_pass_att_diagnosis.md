# Why B-1.2's pass attempts failed Test S while beating the baseline (descriptive, after Test S)

Written 2026-12-09 after Test S was run once (docs/engine/test_s_engine_B-1.2.md). Not a test; the Test S verdict (FAIL at the registered
level) stands. Script: `scripts/engine_b12_pass_att_weeks.py`.

- B-1.2 pass_att CRPS 5.702 vs baseline 6.311: diff -0.609. The same difference is below 0 at the 95% level only partly (-1.07 to +0.09), and the registered level
  is 0.05 / 6 markets / 3 versions = 0.00278 (interval -1.22 to +0.58).
- 33 of 35 weeks favour B-1.2. One week is the exception: 2025 week 1 (30 rows), mean diff +9.03. Without it the mean diff is -0.884 and the interval at the
  registered level is -1.29 to -0.56 (would pass).
- Cause of the week-1 miss: team season-to-date features are 0 in week 1 (`o_team_att_std` 0.0 vs about 125 in weeks 2-8), a value the model
  never saw in fitting (week 1 has no live list, so no week-1 rows are in the fit sample). It forecasts about 15 attempts for starters who threw 34-46.
- 2024 week 1 is not in the Test S sample (no list); 2025 week 1 is, because the dated depth chart supplies a list for 2025 only.
- Not changed: nothing frozen. A fix (skip or special-case week 1) would be a new version and needs its own held-out test.
