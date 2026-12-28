# TabFM on the 15 player-prop markets

Rules: `docs/props_tabfm_preregistration.md`. Written by `scripts/props_tabfm.py report`. No price is used, so nothing here
says a bet would make money. TabFM's weights are licensed for non-commercial use only.

**Score:** lower is better (log loss for anytime touchdown, CRPS for the rest). **PASS:** TabFM is better and the gap
survives the correction for 44 tests. **WORSE:** TabFM is worse and the gap survives. **NOT SHOWN:** neither.

## 2024-2025 (the confirm, run once)

| Compared with | Markets | PASS | NOT SHOWN | WORSE |
|---|---|---|---|---|
| The simple baseline | 15 | 10 | 5 | 0 |
| The engine used today | 14 | 0 | 9 | 5 |
| TabPFN | 15 | 4 | 5 | 6 |

| Market | TabFM version | Rows | TabFM | Baseline | Engine today | TabPFN | Rank among models |
|---|---|---|---|---|---|---|---|
| Pass attempts | F-cls | 1,051 | 5.4945 | 6.3359 (PASS) | 5.4526 (NOT SHOWN) | 5.2631 (WORSE) | 6 of 42 |
| Passing yards | F-avg | 1,051 | 46.2620 | 54.7816 (PASS) | 44.6618 (WORSE) | 44.1231 (WORSE) | 34 of 42 |
| Rush attempts | F-cls | 1,918 | 2.7667 | 2.9341 (PASS) | 2.6453 (WORSE) | 2.6850 (WORSE) | 17 of 42 |
| Rushing yards | F-avg | 1,918 | 16.9636 | 17.8888 (PASS) | 16.5392 (WORSE) | 16.6642 (NOT SHOWN) | 39 of 42 |
| Receptions | F-avg | 4,307 | 1.1845 | 1.2129 (PASS) | 1.1700 (WORSE) | 1.2194 (PASS) | 9 of 42 |
| Receiving yards | F-cls | 4,307 | 16.0146 | 17.0884 (PASS) | 15.9913 (NOT SHOWN) | 15.9944 (NOT SHOWN) | 3 of 42 |
| Completions | F-cls | 1,051 | 3.8298 | 4.3808 (PASS) | none | 3.6737 (WORSE) | 21 of 45 |
| Pass + rush yards | F-reg | 300 | 50.2820 | 53.4390 (NOT SHOWN) | 45.8764 (WORSE) | 48.9230 (NOT SHOWN) | 39 of 42 |
| Rush + receiving yards | F-avg | 663 | 23.1898 | 23.4643 (NOT SHOWN) | 22.7218 (NOT SHOWN) | 22.9757 (NOT SHOWN) | 39 of 42 |
| Anytime touchdown | F-cls | 5,562 | 0.5790 | 0.5822 (NOT SHOWN) | 0.5747 (NOT SHOWN) | 0.5929 (PASS) | 39 of 45 |
| Passing touchdowns | F-avg | 1,051 | 0.6204 | 0.6430 (NOT SHOWN) | 0.6058 (NOT SHOWN) | 0.6617 (PASS) | 39 of 45 |
| Interceptions | F-cls | 1,051 | 0.3895 | 0.3993 (PASS) | 0.3890 (NOT SHOWN) | 0.4249 (PASS) | 24 of 45 |
| Longest reception | F-cls | 4,307 | 6.7135 | 6.8761 (PASS) | 6.7407 (NOT SHOWN) | 6.7003 (NOT SHOWN) | 5 of 45 |
| Longest rush | F-avg | 1,918 | 5.7125 | 5.7526 (NOT SHOWN) | 5.6715 (NOT SHOWN) | 5.5716 (WORSE) | 44 of 45 |
| Longest completion | F-reg | 1,051 | 8.3228 | 8.7619 (PASS) | 8.1125 (NOT SHOWN) | 8.0450 (WORSE) | 39 of 45 |

In brackets: TabFM's verdict against that column. Rank counts TabFM and every model of the 2026-12-22 run that forecast all of
the same rows; it is not a test.

**What the engine column does not show.** Engine B-1.1 is the engine compared in rush attempts, rushing yards, receptions,
receiving yards and the two combined markets. Two of its inputs are built from which players went on to play, which nobody
knows before kickoff and which TabFM does not get. So those gaps overstate how far TabFM is behind an engine that could be used
live. The table "The newer engine, B-1.2" below compares with an engine that does not have those inputs. In the other markets
compared with Engine A-1.0, A-1.0 knows the game-day active list, while TabFM has a projected one.

**Rows:** 2024-2025 weeks 2-18, players listed for the game who played. That is why the baseline and engine averages here
differ from those in `docs/props_all_models_test.md`. These two seasons had already been used to test the other models.

## Differences (TabFM minus the other, negative = TabFM better)

| Market | Compared with | Difference | 95% range | p |
|---|---|---|---|---|
| Pass attempts | baseline | -0.8414 | -1.0876 to -0.6082 | 0.00001 |
| Pass attempts | TabPFN | +0.2314 | +0.1292 to +0.3346 | 0.00003 |
| Pass attempts | engine | +0.0418 | -0.0782 to +0.1656 | 0.50316 |
| Passing yards | baseline | -8.5197 | -10.4674 to -6.5959 | 0.00001 |
| Passing yards | TabPFN | +2.1389 | +1.5540 to +2.7465 | 0.00001 |
| Passing yards | engine | +1.6002 | +1.0096 to +2.2174 | 0.00001 |
| Rush attempts | baseline | -0.1674 | -0.2290 to -0.1042 | 0.00002 |
| Rush attempts | TabPFN | +0.0816 | +0.0520 to +0.1117 | 0.00001 |
| Rush attempts | engine | +0.1214 | +0.0717 to +0.1720 | 0.00001 |
| Rushing yards | baseline | -0.9252 | -1.2592 to -0.5818 | 0.00001 |
| Rushing yards | TabPFN | +0.2995 | +0.0988 to +0.4978 | 0.00379 |
| Rushing yards | engine | +0.4244 | +0.2554 to +0.5891 | 0.00001 |
| Receptions | baseline | -0.0284 | -0.0372 to -0.0193 | 0.00001 |
| Receptions | TabPFN | -0.0349 | -0.0431 to -0.0268 | 0.00001 |
| Receptions | engine | +0.0144 | +0.0087 to +0.0203 | 0.00002 |
| Receiving yards | baseline | -1.0738 | -1.2369 to -0.9051 | 0.00001 |
| Receiving yards | TabPFN | +0.0202 | -0.0262 to +0.0676 | 0.39398 |
| Receiving yards | engine | +0.0233 | -0.0340 to +0.0823 | 0.44094 |
| Completions | baseline | -0.5510 | -0.7007 to -0.3981 | 0.00001 |
| Completions | TabPFN | +0.1561 | +0.0981 to +0.2181 | 0.00001 |
| Pass + rush yards | baseline | -3.1570 | -6.0867 to -0.2534 | 0.03324 |
| Pass + rush yards | TabPFN | +1.3590 | +0.4531 to +2.2496 | 0.00349 |
| Pass + rush yards | engine | +4.4055 | +2.2991 to +6.5546 | 0.00005 |
| Rush + receiving yards | baseline | -0.2745 | -0.7451 to +0.2203 | 0.26368 |
| Rush + receiving yards | TabPFN | +0.2141 | -0.1921 to +0.6230 | 0.30726 |
| Rush + receiving yards | engine | +0.4680 | -0.0336 to +0.9626 | 0.06723 |
| Anytime touchdown | baseline | -0.0033 | -0.0082 to +0.0018 | 0.20337 |
| Anytime touchdown | TabPFN | -0.0139 | -0.0174 to -0.0104 | 0.00001 |
| Anytime touchdown | engine | +0.0042 | -0.0007 to +0.0092 | 0.08981 |
| Passing touchdowns | baseline | -0.0226 | -0.0388 to -0.0066 | 0.00572 |
| Passing touchdowns | TabPFN | -0.0414 | -0.0581 to -0.0240 | 0.00002 |
| Passing touchdowns | engine | +0.0145 | -0.0018 to +0.0306 | 0.08141 |
| Interceptions | baseline | -0.0098 | -0.0147 to -0.0049 | 0.00006 |
| Interceptions | TabPFN | -0.0354 | -0.0468 to -0.0244 | 0.00001 |
| Interceptions | engine | +0.0005 | -0.0087 to +0.0096 | 0.90617 |
| Longest reception | baseline | -0.1626 | -0.2050 to -0.1218 | 0.00001 |
| Longest reception | TabPFN | +0.0132 | +0.0001 to +0.0259 | 0.04833 |
| Longest reception | engine | -0.0273 | -0.0644 to +0.0112 | 0.16206 |
| Longest rush | baseline | -0.0402 | -0.1050 to +0.0264 | 0.23662 |
| Longest rush | TabPFN | +0.1408 | +0.0815 to +0.2033 | 0.00001 |
| Longest rush | engine | +0.0409 | -0.0311 to +0.1194 | 0.28087 |
| Longest completion | baseline | -0.4391 | -0.6428 to -0.2380 | 0.00002 |
| Longest completion | TabPFN | +0.2778 | +0.1531 to +0.4153 | 0.00001 |
| Longest completion | engine | +0.2103 | +0.0128 to +0.4080 | 0.03713 |

## The newer engine, B-1.2, on the same rows (added after the results, not a test)

| Market | TabFM | B-1.2 | B-1.1 | TabFM minus B-1.2 | 95% range |
|---|---|---|---|---|---|
| Rush attempts | 2.7667 | 2.6850 | 2.6453 | +0.0817 | +0.0352 to +0.1284 |
| Rushing yards | 16.9636 | 16.6954 | 16.5392 | +0.2682 | +0.1066 to +0.4263 |
| Receptions | 1.1845 | 1.1720 | 1.1700 | +0.0124 | +0.0074 to +0.0175 |
| Receiving yards | 16.0146 | 15.9994 | 15.9913 | +0.0152 | -0.0436 to +0.0729 |
| Pass + rush yards | 50.2820 | 46.9898 | 45.8764 | +3.2922 | +2.0045 to +4.5960 |
| Rush + receiving yards | 23.1898 | 22.8253 | 22.7218 | +0.3646 | -0.0686 to +0.7923 |

## 2022-2023 (exploration: how each version was chosen, not a result)

| Market | Rows | F-reg | F-cls | F-avg | Frozen | TabPFN | Baseline |
|---|---|---|---|---|---|---|---|
| Pass attempts | 1,022 | 5.7601 | 5.3029 | 5.4172 | F-cls | 5.1426 | 6.1511 |
| Passing yards | 1,022 | 44.7075 | 44.9269 | 44.3670 | F-avg | 43.1658 | 53.4338 |
| Rush attempts | 1,872 | 3.0640 | 2.9156 | 2.9414 | F-cls | 2.7878 | 3.1198 |
| Rushing yards | 1,872 | 17.7914 | 17.6622 | 17.5479 | F-avg | 17.0062 | 18.6298 |
| Receptions | 4,396 | 1.2162 | 1.2137 | 1.2130 | F-avg | 1.2493 | 1.2244 |
| Receiving yards | 4,396 | 16.5488 | 16.3796 | 16.4168 | F-cls | 16.3396 | 17.2566 |
| Completions | 1,022 | 3.9552 | 3.7177 | 3.7739 | F-cls | 3.6249 | 4.2106 |
| Pass + rush yards | 247 | 46.6632 | 47.7759 | 46.9265 | F-reg | 45.9765 | 50.1524 |
| Rush + receiving yards | 726 | 22.6748 | 22.6989 | 22.5297 | F-avg | 22.4595 | 22.8505 |
| Anytime touchdown | 5,542 | 0.5532 | 0.5464 | 0.5469 | F-cls | 0.5571 | 0.5594 |
| Passing touchdowns | 1,022 | 0.5729 | 0.5702 | 0.5672 | F-avg | 0.5881 | 0.5689 |
| Interceptions | 1,022 | 0.4318 | 0.4217 | 0.4240 | F-cls | 0.4720 | 0.4233 |
| Longest reception | 4,396 | 6.9486 | 6.8702 | 6.8706 | F-cls | 6.8492 | 7.0194 |
| Longest rush | 1,872 | 5.9084 | 5.8310 | 5.8028 | F-avg | 5.6598 | 5.8555 |
| Longest completion | 1,022 | 8.4717 | 8.6558 | 8.4833 | F-reg | 8.4142 | 8.7484 |

F-reg: TabFM's one number plus its own past misses. F-cls: TabFM's chances of up to 10 outcome classes. F-avg: the average of the two.

## Checks

- Shuffled-outcome check on 2022-2023 (catches leaking through the examples TabFM learns from, not through a row's own inputs): 45 of 45 market and version cells passed.
- Outcomes revised by nflverse since the 2026-12-22 run (scored on that run's numbers): 0 rows.

## Smallest difference the test could detect (80% power, first Holm step), from 2022-2023

| Market | vs baseline | vs TabPFN |
|---|---|---|
| Pass attempts | 0.5006 | 0.1801 |
| Passing yards | 4.4228 | 1.3879 |
| Rush attempts | 0.1221 | 0.0756 |
| Rushing yards | 0.5242 | 0.3498 |
| Receptions | 0.0157 | 0.0192 |
| Receiving yards | 0.3202 | 0.1073 |
| Completions | 0.3649 | 0.1121 |
| Pass + rush yards | 5.6113 | 1.7805 |
| Rush + receiving yards | 1.2904 | 0.8284 |
| Anytime touchdown | 0.0093 | 0.0075 |
| Passing touchdowns | 0.0252 | 0.0266 |
| Interceptions | 0.0128 | 0.0275 |
| Longest reception | 0.1275 | 0.0342 |
| Longest rush | 0.1468 | 0.1033 |
| Longest completion | 0.3611 | 0.2847 |
