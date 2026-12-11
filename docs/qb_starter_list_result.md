# Starter-only quarterback list: result (2026-12-06; pre-registration docs/qb_starter_list_preregistration.md)

Run once with `scripts/qb_starter_backtest.py` (rows in `data/backtests/qb_starter_list_2023_rows.parquet`). Frozen B-1.1, 2023
weeks 4-18, 428 B-1.1-eligible starting-quarterback rows (449 in both arms). Validation first: same list in both arms gave a
difference of exactly 0; the 2026 week-13 Tampa hand case gave 29.61 attempts for Mayfield under the starter arm (full arm
17.70). Week-clustered bootstrap, 10,000 resamples, seed 7. "Start" = starter-only list, "full" = the live-style full list.

**Primary: not a pass.** Mean log score, start minus full: +0.026, lower 95% bound -0.058 (one-sided p 0.25; standard error
0.042, smallest detectable about 0.12). Mean absolute error of the forecast mean: full 9.46, start 9.26 (better by 0.20, lower
bound -0.38). The pass needed the log-score lower bound above 0; it is not. By the pre-registered rule the change is **not
adopted for week 14**.

Reported, not tested:
| Group | Rows | Log score, start - full | MAE full / start |
|---|---|---|---|
| list had an active-share above 1.5 | 108 | +0.28 (lower -0.07) | 12.0 / 10.1 |
| starter threw 0 passes | 41 (9.6%) | -1.53 | 25.5 / 32.2 |
| (descriptive, picked on the outcome) starter threw 1+ passes | 387 | +0.19 (lower +0.11) | 7.8 / 6.8 |
| (same, active share above 1.5) | 95 | +0.67 (lower +0.39) | 11.0 / 7.2 |

The starter arm fixes the low forecasts when the starter plays and removes the hedge for the 1 starter in 10 who did not play
(an injury or a benching not on the Out/Doubtful list), so it over-forecasts by 4.4 attempts on average (full arm: under by
1.0). Those two effects roughly cancel in the primary. No 2024-2025 table was read. Nothing in the live engines, forecasts,
trackers or rules was changed.
