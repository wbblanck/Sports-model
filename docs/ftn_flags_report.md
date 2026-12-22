# FTN charting flags vs prop projections: confirm 2024-2025

Pre-registration: docs/ftn_flags_preregistration.md. (a, b) and (c, d) fitted on 2022-2023. Metric: squared error of adjusted minus current projection (negative = flags help); week-clustered bootstrap, Holm over 4 tests at 0.05.

| Test | Market | c (F1) | d (F2) | Rows | MSE current | MSE adjusted | Diff (95% interval) | p | Holm | Verdict | MAE current / adjusted | Current mean (actual - proj) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T1 | pass_int | -0.25 | +0.00 | 1,062 | 0.7272 | 0.7186 | -0.00858 (-0.01416 to -0.00299) | 0.0030 | reject | **PASS** | 0.6880 / 0.6870 | -0.0152 |
| T2 | pass_cmp | +0.25 | +0.00 | 1,062 | 50.0989 | 50.4288 | +0.32989 (+0.08325 to +0.59005) | 0.0080 | reject | **FAIL** | 5.5128 / 5.5324 | -0.5925 |
| T3 | rec | +0.00 | +0.00 | 4,754 | 4.6238 | 4.6238 | +0.00000 (+0.00000 to +0.00000) | 1.0000 | keep | **FAIL** | 1.6971 / 1.6971 | -0.1672 |
| T4 | rec_yds | +0.25 | +0.00 | 4,661 | 942.1940 | 942.4139 | +0.21991 (-1.22897 to +1.46044) | 0.7420 | keep | **FAIL** | 23.8761 / 23.8832 | -2.5777 |
