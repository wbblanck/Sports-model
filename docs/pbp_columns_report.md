# Unused play-by-play columns vs prop projections: confirm 2022-2023

Pre-registration: docs/pbp_columns_preregistration.md. (a, b) and each test's factor parameters fitted on 2019-2021. Metric: squared error of adjusted minus current projection (negative = the column helps); week-clustered bootstrap, Holm over 12 tests at 0.05.

| Test | Parameters (c, d) or (e) | Rows | MSE current | MSE adjusted | Diff (95% interval) | p | Holm | Verdict | MAE current / adjusted |
|---|---|---|---|---|---|---|---|---|---|
| T:pass_yds | (+0.00, +0.00) | 993 | 6772.146 | 6772.146 | +0.0000 (+0.0000 to +0.0000) | 1.0000 | keep | **FAIL** | 64.415 / 64.415 |
| T:rush_yds | (+0.00, +0.00) | 1,609 | 1172.499 | 1172.499 | +0.0000 (+0.0000 to +0.0000) | 1.0000 | keep | **FAIL** | 26.594 / 26.594 |
| T:rec_yds | (+0.00, +0.00) | 3,591 | 1137.985 | 1137.985 | +0.0000 (+0.0000 to +0.0000) | 1.0000 | keep | **FAIL** | 26.499 / 26.499 |
| P:pass_yds | (+0.00, +0.25) | 993 | 6772.146 | 6906.459 | +134.3130 (+36.1079 to +234.6868) | 0.0070 | keep | **FAIL** | 64.415 / 65.040 |
| P:rec_yds | (+0.25, +0.00) | 3,591 | 1137.985 | 1133.043 | -4.9416 (-10.1355 to -0.1251) | 0.0445 | keep | **FAIL** | 26.499 / 26.438 |
| P:rush_yds | (+0.00, +0.00) | 1,609 | 1172.499 | 1172.499 | +0.0000 (+0.0000 to +0.0000) | 1.0000 | keep | **FAIL** | 26.594 / 26.594 |
| E:pass_yds | (-0.05, +0.00) | 993 | 6772.146 | 6797.151 | +25.0046 (-74.6465 to +124.7530) | 0.6435 | keep | **FAIL** | 64.415 / 64.639 |
| E:rush_yds | (-0.05, +0.00) | 1,609 | 1172.499 | 1164.121 | -8.3786 (-16.6103 to -0.7576) | 0.0320 | keep | **FAIL** | 26.594 / 26.328 |
| E:rec_yds | (-0.05, +0.00) | 3,591 | 1137.985 | 1132.651 | -5.3337 (-10.7843 to +0.2411) | 0.0590 | keep | **FAIL** | 26.499 / 26.306 |
| C:pass_yds | (-0.05, +0.00) | 993 | 6772.146 | 6769.409 | -2.7372 (-39.5824 to +35.0230) | 0.8790 | keep | **FAIL** | 64.415 / 64.388 |
| C:rush_yds | (-0.15, +0.00) | 1,609 | 1172.499 | 1181.622 | +9.1227 (+1.6714 to +16.9330) | 0.0160 | keep | **FAIL** | 26.594 / 26.627 |
| C:rec_yds | (-0.05, +0.00) | 3,591 | 1137.985 | 1136.220 | -1.7643 (-3.7661 to -0.0137) | 0.0470 | keep | **FAIL** | 26.499 / 26.448 |
