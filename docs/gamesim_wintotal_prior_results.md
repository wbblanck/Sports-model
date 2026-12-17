# Preseason win-total prior: confirm results (run once, 2026-12-17)

Pre-registration: `docs/gamesim_wintotal_prior_preregistration.md` (with its dated amendments). Script `scripts/wintotal_confirm.py`, output `data/backtests/wintotal_confirm.json` (the script refuses to overwrite it), per-game fair margins `data/backtests/wintotal_confirm_fair.parquet`. Win totals: nfelosrs `win_totals.csv` at commit 8f0503703c6d199368352407acab974cf2d66d3b, read at run time and not committed. Variant frozen by the explore rule: price-adjusted (zp). Coefficients frozen from 2017-2021. Confirm sample: 2022-2025 (a repeat look at games used in earlier tests). Part A weeks 2-18; margin weeks 1-6 (372 games: 64 in week 1, 308 in weeks 2-6).

## Primary tests (Holm at 0.05 over four, two-sided intervals at the step's tail)
Part A: mean over 7 targets of the percent change in loss vs the current factors (negative = better). Margin: mean points closer to the result than the current fair margin (positive = better). p is one-sided, (resamples on the wrong side + 1) / 4,001.

| Test | Arm | Estimate | 95% interval | p (one-sided) | Holm step, tail | Interval at that tail | Verdict |
|---|---|---|---|---|---|---|---|
| PA-B | B (last season's factor + win total) | -0.240% | [-0.409, -0.076] | 0.0020 | 1, 0.00625 | [-0.452, -0.033] | **pass** |
| EM-B | B | +0.197 pts | [+0.035, +0.351] | 0.0100 | 2, 0.00833 | [-0.003, +0.379] | inconclusive |
| EM-A | A (win total replaces the carry) | +0.275 pts | [+0.033, +0.500] | 0.0147 | 3, 0.0125 | [-0.004, +0.533] | inconclusive |
| PA-A | A | +0.251% | [-0.088, +0.594] | 0.9305 | 4, 0.025 | [-0.088, +0.594] | inconclusive |

Margin error (MAE, 372 games): current 10.074; arm A 9.799; arm B 9.877.
Registered p-values for the joint Holm table: PA-A 0.9305, PA-B 0.0020, EM-A 0.0147, EM-B 0.0100.

## Descriptive (95% intervals, not tests)
- Part A, weeks 1 / 2-6 / all (percent change): A +2.62 / +0.49 / +0.25; B -0.62 / -0.48 / -0.24; B0 (0.7 carry kept, win-total term only) -0.04 / -0.17 / -0.03.
- Part A by season, B: 2022 -0.24, 2023 -0.46, 2024 +0.15, 2025 -0.36. A: +0.40, +0.06, +0.96, -0.35.
- Part A, per target, PA-B: sack -0.04, scr -0.11, int -0.08, comp +0.01, ypc -0.32, ypr -0.91, proe -0.23. PA-A: sack -0.01, scr +0.21, int -0.12, comp +0.02, ypc +0.38, ypr -0.91, proe +2.19.
- D1 (Part A frozen per-target settings, baseline at those settings): A +0.187 [-0.096, +0.485]; B -0.231 [-0.400, -0.064].
- D2 (the line-only variant z, coefficients refit on 2017-2021 by the same code): A +0.266 [-0.075, +0.603]; B -0.226 [-0.395, -0.062].
- Margin, points closer to the result: A week 1 +0.351 (n 64), weeks 2-6 +0.259 (n 308); B week 1 +0.210, weeks 2-6 +0.195.
- 2026 (pinned snapshot holds weeks 1-12 only; descriptive): Part A weeks 1-12, A +0.75, B -0.11, B0 -0.06; weeks 2-12, A +0.43, B -0.17, B0 -0.06. 2025 only (DraftKings, timestamped lines), B -0.36.
- Power at the Holm step 1 (from explore): Part A detectable change 0.66% (A), 0.28% (B); margin 0.34 pts (A), 0.25 pts (B).

## Disclosures
- Confirm games were used in earlier tests (repeat look). 2003-2024 win-total provenance is unknown. The second-source spot check of the 2025 lines was not done. 2026 weeks 13-18 were not read.
- Results are stated against the pre-registered criteria only; no outcome was predicted before the run.
