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

## Checks after the run
A fresh reviewer recomputed the means, row counts, Holm verdicts, the side-by-side table and the baseline scores with
their own code, and matched the outcomes to nflverse weekly stats: all agree. The points below were looked at after the
results were seen, so they are not tests.
- **Holm over all 20 tests of Test N and N2:** the five listed verdicts all go from PASS to NOT SHOWN: rushing +
  receiving for B-1.0, B-1.2 and B-1.1, and Engine A's interceptions and longest rush. B-1.0 misses narrowly (p 0.0052
  against a level of 0.0050).
- **The passing + rushing baseline used here is not the strongest one in Test N.** The frozen rule gave these rows the
  Engine B baseline (B3, chosen on the tune seasons; mean 52.99). Engine A's baseline for the same market (E3) scores
  48.78 on the same rows. Against E3: B-1.0 -3.60 (-6.03 to -1.17) and B-1.2 -2.19 (-3.73 to -0.66) still lead; the prop
  simulator +3.00 (+0.94 to +4.97) and the team-volume simulator +10.76 (+7.97 to +13.38) are behind it; the
  player-by-player simulator +4.98 (-0.02 to +9.52).
- **Rushing + receiving:** the Engine B lead is mostly 2025 (B-1.0: 2024 -0.20, 2025 -1.37; B-1.2: 2024 -0.30, 2025
  -1.02).
- B-1.2's missing rows are week 1 (all 16 passing + rushing, 43 of 51 rushing + receiving).
- The simulators' rows come from players with a stat line in the game (see "Known limits" in the pre-registration).
