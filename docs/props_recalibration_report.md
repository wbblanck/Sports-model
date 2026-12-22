# Linear recalibration of the prop projection: confirm 2024-2025

Pre-registration: docs/props_recalibration_preregistration.md. (a, b) and (alpha, beta) fitted on 2019-2023. Metric: squared error of adjusted minus current projection (negative = recalibration helps); week-clustered bootstrap, Holm over 6 markets at 0.05.

| Market | Rows | MSE current | MSE adjusted | MSE level only | Diff (95% interval) | p | Holm | Verdict | beta by group |
|---|---|---|---|---|---|---|---|---|---|
| pass_yds | 1,061 | 7191.3637 | 7145.2855 | 7151.8923 | -46.07826 (-136.30771 to +45.75206) | 0.3235 | keep | **FAIL** | QB 0.83 |
| pass_att | 1,061 | 109.4903 | 108.8109 | 108.6563 | -0.67941 (-2.01040 to +0.69549) | 0.3340 | keep | **FAIL** | QB 0.79 |
| pass_int | 1,061 | 0.7217 | 0.6730 | 0.7203 | -0.04877 (-0.07724 to -0.01991) | 0.0005 | reject | **PASS** | QB 0.09 |
| rush_yds | 1,596 | 1147.7136 | 1140.4241 | 1139.4050 | -7.28952 (-26.44836 to +11.27676) | 0.4465 | keep | **FAIL** | RB 0.83 |
| rec | 4,756 | 4.6262 | 4.5593 | 4.5758 | -0.06690 (-0.10606 to -0.02910) | 0.0003 | reject | **PASS** | RB 0.77, TE 0.86, WR 0.89 |
| rec_yds | 4,663 | 945.1235 | 926.2973 | 931.4658 | -18.82619 (-28.90954 to -8.63598) | 0.0003 | reject | **PASS** | RB 0.72, TE 0.80, WR 0.83 |
