# Test N2: the other models that forecast the two combined yardage markets

Pre-registration: docs/engine_newmarkets_preregistration.md, addition 2026-12-22. Written by `scripts/engine_test_new2.py`.
Code at commit `fc475c4273`. **A second look at these seasons** (Test N came first). Outcomes only: no price was read.
CRPS, lower is better; a negative difference favours the model. Holm over these 10 tests at 0.05.

| Model | Market | Seasons | Rows (of wanted) | Model | Baseline | Model minus baseline (95% interval) | p | Holm level | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| B-1.0 | passing + rushing yards | 2024-2025 | 316 of 316 | 45.1775 | 52.9909 | -7.8134 (-11.1266 to -4.6705) | 0.0002 | 0.0050 | **PASS** |
| B-1.0 | rushing + receiving yards | 2024-2025 | 714 of 714 | 22.5574 | 23.3086 | -0.7512 (-1.2793 to -0.2265) | 0.0052 | 0.0071 | **PASS** |
| B-1.2 | passing + rushing yards | 2024-2025 | 300 of 316 | 46.9898 | 53.4390 | -6.4492 (-9.3917 to -3.5947) | 0.0002 | 0.0056 | **PASS** |
| B-1.2 | rushing + receiving yards | 2024-2025 | 663 of 714 | 22.8253 | 23.4643 | -0.6391 (-1.1278 to -0.1627) | 0.0072 | 0.0083 | **PASS** |
| prop simulator | passing + rushing yards | 2025 | 152 of 154 | 47.8616 | 50.0897 | -2.2281 (-4.3619 to +0.0618) | 0.0570 | 0.0100 | **NOT SHOWN** |
| prop simulator | rushing + receiving yards | 2025 | 332 of 336 | 24.3816 | 24.5599 | -0.1783 (-0.8894 to +0.5508) | 0.6229 | 0.0250 | **NOT SHOWN** |
| game simulator (team volume) | passing + rushing yards | 2025 | 152 of 154 | 55.6243 | 50.0897 | +5.5346 (+4.2090 to +6.8008) | 0.0002 | 0.0063 | **WORSE** |
| game simulator (team volume) | rushing + receiving yards | 2025 | 332 of 336 | 24.8351 | 24.5599 | +0.2752 (-0.1596 to +0.7037) | 0.2186 | 0.0167 | **NOT SHOWN** |
| game simulator (player by player) | passing + rushing yards | 2025 | 139 of 154 | 47.6768 | 47.7433 | -0.0665 (-7.4698 to +6.6465) | 0.9889 | 0.0500 | **NOT SHOWN** |
| game simulator (player by player) | rushing + receiving yards | 2025 | 317 of 336 | 23.8508 | 24.7654 | -0.9146 (-2.0024 to +0.2302) | 0.1176 | 0.0125 | **NOT SHOWN** |

PASS: Holm rejects and the model's score is lower. WORSE: Holm rejects and it is higher. NOT SHOWN: neither.
Verdicts that change with Holm over all 20 tests of Test N and N2: B-1.0|rush_rec_yds, N|A|pass_int, B-1.2|rush_rec_yds, N|B|rush_rec_yds, N|A|long_rush.

## Every model on the same 2025 rows (reported, not tested)

| Model | passing + rushing yards (133 rows) | rushing + receiving yards (298 rows) |
|---|---|---|
| baseline | 48.0909 | 24.6323 |
| Engine A-1.0 | 45.6851 | 23.5993 |
| Engine B-1.1 | 42.8892 | 23.3324 |
| B-1.0 | 42.9175 | 23.2336 |
| B-1.2 | 42.4770 | 23.5925 |
| prop simulator | 45.0663 | 24.3712 |
| game simulator (team volume) | 53.7200 | 24.9365 |
| game simulator (player by player) | 48.4878 | 23.7158 |
