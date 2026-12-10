# Tuned memory (half-life) vs the current 4 games: confirm 2024-2025

Pre-registration: docs/props_repeatability_preregistration.md, part B. Half-life tuned on 2019-2023. Metric: squared error, tuned minus current (negative = tuned better); week-clustered bootstrap, Holm over 6 markets at 0.05.

| Market | Tuned half-life | Rows | MSE current | MSE tuned | Diff (95% interval) | p | Holm | Verdict | MSE constant | MSE current + linear recal |
|---|---|---|---|---|---|---|---|---|---|---|
| pass_yds | 8 | 1,007 | 6972.0492 | 7035.2599 | +63.21077 (-68.71414 to +194.85294) | 0.3490 | keep | **FAIL** | 7922.3618 | 6901.9008 |
| pass_att | 8 | 1,007 | 103.5076 | 104.7583 | +1.25070 (-0.17040 to +2.69925) | 0.0845 | keep | **FAIL** | 115.6417 | 102.2789 |
| pass_int | 32 | 1,007 | 0.7330 | 0.6937 | -0.03934 (-0.05889 to -0.01889) | 0.0020 | reject | **PASS** | 0.6821 | 0.6801 |
| rush_yds | 4 | 1,419 | 1203.5415 | 1203.5415 | +0.00000 (+0.00000 to +0.00000) | 1.0000 | keep | **FAIL** | 1526.8232 | 1194.4262 |
| rec | 8 | 4,009 | 4.8495 | 4.8475 | -0.00194 (-0.05311 to +0.04788) | 0.9750 | keep | **FAIL** | 5.8991 | 4.7824 |
| rec_yds | 8 | 3,937 | 1030.4434 | 1018.7832 | -11.66028 (-19.60865 to -4.10259) | 0.0015 | reject | **PASS** | 1201.1051 | 1008.3326 |
