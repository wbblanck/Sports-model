# Simulator vs closing spread and total, 2022-2025 (repeat look, run 2026-12-10)

Pre-registration: `docs/gamesim_close_compare_preregistration.md` (amendment 1 added rows 7-8). Files: `data/backtests/gamesim_close_compare.json`, `gamesim_close_row1..8.parquet`. 1,000 simulations per game, seed 101, weeks 2-18, 1,023 games with closing lines. 95% intervals, season-week cluster bootstrap (4,000, seed 7). These games and their closing spreads were already used in the registered confirm and the earlier totals test, so **this is a repeat look and no new pass or fail is claimed.** Pushes are excluded from win rates and return 0 in ROI; bets are at the closing quoted price.

## Summary table (all 1,023 games)

| Row | Spread MAE (close 9.537) | Spread T1 coef (95%) | Spread t=1.5: bets, cover, ROI | Total MAE (close 10.162) | Mean sim total (close 44.00, actual 44.93) | Total T1 coef (95%) | Total t=1.5: bets, win, ROI |
|---|---|---|---|---|---|---|---|
| G2 | 10.094 | -0.145 (-0.455 to +0.171) | 710, 49.8%, -4.3% | 10.429 | 43.38 | -0.209 (-0.596 to +0.187) | 636, 48.1%, -7.5% |
| G2 + Part A | 10.204 | -0.205 (-0.616 to +0.217) | 750, 49.6%, -4.7% | 10.431 | 43.81 | -0.227 (-0.636 to +0.200) | 643, 48.8%, -6.2% |
| G3 | 9.980 | +0.018 (-0.326 to +0.359) | 666, 49.3%, -5.3% | 10.402 | 43.60 | -0.231 (-0.623 to +0.140) | 611, 48.9%, -6.0% |
| G3 + Part A | 10.134 | -0.027 (-0.416 to +0.355) | 733, 48.7%, -6.4% | 10.390 | 44.02 | -0.256 (-0.724 to +0.201) | 621, 48.3%, -7.2% |
| Step C engine | 10.093 | -0.093 (-0.435 to +0.257) | 707, 48.9%, -5.9% | 10.740 | 41.11 | -0.225 (-0.706 to +0.266) | 803, 48.7%, -6.4% |
| Step C engine + Part A | 10.236 | -0.260 (-0.716 to +0.203) | 759, 49.3%, -5.1% | 10.712 | 41.43 | -0.277 (-0.795 to +0.234) | 772, 49.5%, -4.8% |
| Step C engine, factors centered on 2025 | 10.115 | -0.144 (-0.490 to +0.197) | 705, 49.3%, -5.3% | 10.495 | 42.66 | -0.236 (-0.678 to +0.207) | 667, 48.5%, -6.8% |
| Step C engine + Part A, factors centered on 2025 | 10.218 | -0.141 (-0.611 to +0.309) | 749, 49.0%, -5.7% | 10.523 | 42.55 | -0.178 (-0.650 to +0.304) | 688, 48.6%, -6.6% |

Reproduction of the registered confirm (rows 1 and 3): spread MAE 10.094 and 9.980 here vs 10.098 and 9.983 registered; at t = 1.5 the bets, cover rate and ROI here are 710, 49.8%, -4.3% (G2) and 666, 49.3%, -5.3% (G3) vs 710, 49.2%, -5.4% and 680, 49.6%, -4.7% registered. They are close but **not identical**. A likely source is nflverse data revisions since the registered run; I did not trace it further.

Rows 5-8 use league tables fitted on 2025 and 2026 weeks 1-12, so 2025 games are in their fit sample; the 2022-2024 split for those rows is below. Rows 5 and 6 build team factors relative to the frozen 2016-2020 league rates as registered; rows 7 and 8 (amendment 1) center them on the 2025 league.

## G2

### Spread

- 1023 games: MAE simulator 10.094, closing spread 9.537; T1 coefficient on (fair - close) -0.145 (95% interval -0.455 to +0.171).

| |fair - close| >= | Bets | Pushes | Cover rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 0.5 | 905 | 28 | 49.8% | -4.2% | -9.4% to 1.3% |
| 1.0 | 804 | 21 | 49.7% | -4.5% | -10.0% to 1.1% |
| 1.5 | 710 | 19 | 49.8% | -4.3% | -10.7% to 1.9% |
| 2.0 | 594 | 15 | 49.9% | -4.1% | -11.0% to 2.6% |
| 3.0 | 403 | 8 | 48.4% | -7.1% | -17.1% to 3.1% |

### Total

- 1023 games: mean simulated total 43.38, mean closing total 44.00, mean actual total 44.93; MAE simulator 10.429, closing total 10.162; T1 coefficient on (sim total - close total) -0.209 (95% interval -0.596 to +0.187).

| |sim - close| >= | Bets | Pushes | Win rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 1.0 | 752 | 6 | 48.3% | -7.2% | -13.4% to -1.3% |
| 1.5 | 636 | 6 | 48.1% | -7.5% | -14.9% to -0.1% |
| 2.0 | 523 | 6 | 48.7% | -6.3% | -14.3% to 1.8% |
| 3.0 | 323 | 2 | 48.6% | -6.7% | -17.4% to 3.9% |

Mean total by season (simulated / closing / actual): 2022 43.44 / 43.97 / 43.87; 2023 41.79 / 42.87 / 43.70; 2024 43.90 / 44.33 / 45.82; 2025 44.41 / 44.84 / 46.32

## G2 + Part A

### Spread

- 1023 games: MAE simulator 10.204, closing spread 9.537; T1 coefficient on (fair - close) -0.205 (95% interval -0.616 to +0.217).

| |fair - close| >= | Bets | Pushes | Cover rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 0.5 | 934 | 27 | 48.6% | -6.4% | -12.5% to -0.5% |
| 1.0 | 836 | 24 | 48.6% | -6.4% | -12.7% to -0.3% |
| 1.5 | 750 | 20 | 49.6% | -4.7% | -11.3% to 1.7% |
| 2.0 | 671 | 16 | 49.2% | -5.5% | -12.4% to 1.3% |
| 3.0 | 503 | 11 | 49.8% | -4.3% | -12.7% to 4.0% |

### Total

- 1023 games: mean simulated total 43.81, mean closing total 44.00, mean actual total 44.93; MAE simulator 10.431, closing total 10.162; T1 coefficient on (sim total - close total) -0.227 (95% interval -0.636 to +0.200).

| |sim - close| >= | Bets | Pushes | Win rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 1.0 | 756 | 5 | 49.4% | -5.1% | -10.9% to 0.6% |
| 1.5 | 643 | 4 | 48.8% | -6.2% | -13.1% to 0.4% |
| 2.0 | 516 | 4 | 49.8% | -4.3% | -12.3% to 3.3% |
| 3.0 | 341 | 3 | 50.6% | -2.9% | -13.1% to 6.8% |

Mean total by season (simulated / closing / actual): 2022 43.52 / 43.97 / 43.87; 2023 42.46 / 42.87 / 43.70; 2024 44.37 / 44.33 / 45.82; 2025 44.89 / 44.84 / 46.32

## G3

### Spread

- 1023 games: MAE simulator 9.980, closing spread 9.537; T1 coefficient on (fair - close) +0.018 (95% interval -0.326 to +0.359).

| |fair - close| >= | Bets | Pushes | Cover rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 0.5 | 907 | 26 | 49.7% | -4.4% | -10.0% to 1.2% |
| 1.0 | 780 | 21 | 49.9% | -4.1% | -10.2% to 2.2% |
| 1.5 | 666 | 15 | 49.3% | -5.3% | -12.9% to 2.4% |
| 2.0 | 574 | 12 | 50.2% | -3.7% | -12.0% to 4.7% |
| 3.0 | 376 | 8 | 50.3% | -3.7% | -14.6% to 6.7% |

### Total

- 1023 games: mean simulated total 43.60, mean closing total 44.00, mean actual total 44.93; MAE simulator 10.402, closing total 10.162; T1 coefficient on (sim total - close total) -0.231 (95% interval -0.623 to +0.140).

| |sim - close| >= | Bets | Pushes | Win rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 1.0 | 735 | 7 | 48.8% | -6.3% | -12.6% to -0.1% |
| 1.5 | 611 | 6 | 48.9% | -6.0% | -13.1% to 0.7% |
| 2.0 | 508 | 5 | 49.5% | -5.0% | -12.4% to 2.1% |
| 3.0 | 297 | 3 | 51.0% | -2.3% | -12.8% to 8.2% |

Mean total by season (simulated / closing / actual): 2022 43.67 / 43.97 / 43.87; 2023 41.90 / 42.87 / 43.70; 2024 44.14 / 44.33 / 45.82; 2025 44.67 / 44.84 / 46.32

## G3 + Part A

### Spread

- 1023 games: MAE simulator 10.134, closing spread 9.537; T1 coefficient on (fair - close) -0.027 (95% interval -0.416 to +0.355).

| |fair - close| >= | Bets | Pushes | Cover rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 0.5 | 921 | 25 | 49.6% | -4.8% | -10.8% to 1.2% |
| 1.0 | 837 | 22 | 49.6% | -4.7% | -10.8% to 1.4% |
| 1.5 | 733 | 20 | 48.7% | -6.4% | -13.3% to 0.1% |
| 2.0 | 638 | 20 | 48.7% | -6.3% | -14.1% to 1.3% |
| 3.0 | 477 | 11 | 49.6% | -4.9% | -14.2% to 4.5% |

### Total

- 1023 games: mean simulated total 44.02, mean closing total 44.00, mean actual total 44.93; MAE simulator 10.390, closing total 10.162; T1 coefficient on (sim total - close total) -0.256 (95% interval -0.724 to +0.201).

| |sim - close| >= | Bets | Pushes | Win rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 1.0 | 759 | 5 | 49.2% | -5.5% | -10.8% to 0.1% |
| 1.5 | 621 | 4 | 48.3% | -7.2% | -13.8% to -0.5% |
| 2.0 | 504 | 4 | 49.0% | -5.9% | -13.2% to 1.5% |
| 3.0 | 320 | 2 | 50.0% | -4.1% | -13.9% to 5.2% |

Mean total by season (simulated / closing / actual): 2022 43.70 / 43.97 / 43.87; 2023 42.66 / 42.87 / 43.70; 2024 44.62 / 44.33 / 45.82; 2025 45.11 / 44.84 / 46.32

## Step C engine

### Spread

- 1023 games: MAE simulator 10.093, closing spread 9.537; T1 coefficient on (fair - close) -0.093 (95% interval -0.435 to +0.257).

| |fair - close| >= | Bets | Pushes | Cover rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 0.5 | 931 | 27 | 49.6% | -4.7% | -10.4% to 1.2% |
| 1.0 | 823 | 21 | 49.4% | -5.1% | -10.8% to 0.6% |
| 1.5 | 707 | 14 | 48.9% | -5.9% | -12.3% to 0.4% |
| 2.0 | 605 | 12 | 49.1% | -5.6% | -13.1% to 1.6% |
| 3.0 | 425 | 9 | 49.8% | -4.4% | -14.2% to 4.8% |

### Total

- 1023 games: mean simulated total 41.11, mean closing total 44.00, mean actual total 44.93; MAE simulator 10.740, closing total 10.162; T1 coefficient on (sim total - close total) -0.225 (95% interval -0.706 to +0.266).

| |sim - close| >= | Bets | Pushes | Win rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 1.0 | 868 | 7 | 49.1% | -5.6% | -12.5% to 1.1% |
| 1.5 | 803 | 7 | 48.7% | -6.4% | -13.2% to 0.3% |
| 2.0 | 727 | 7 | 49.4% | -5.0% | -12.2% to 2.0% |
| 3.0 | 536 | 3 | 49.5% | -4.8% | -12.7% to 3.1% |

Mean total by season (simulated / closing / actual): 2022 41.06 / 43.97 / 43.87; 2023 39.54 / 42.87 / 43.70; 2024 41.58 / 44.33 / 45.82; 2025 42.27 / 44.84 / 46.32

### 2022-2024 only (out of the engine's fit sample)

Spread:
- 767 games: MAE simulator 9.966, closing spread 9.396; T1 coefficient on (fair - close) -0.065 (95% interval -0.447 to +0.358).

| |fair - close| >= | Bets | Pushes | Cover rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 0.5 | 697 | 26 | 49.2% | -5.1% | -11.9% to 1.9% |
| 1.0 | 616 | 20 | 49.0% | -5.5% | -12.3% to 1.8% |
| 1.5 | 524 | 13 | 47.7% | -7.8% | -15.2% to -0.0% |
| 2.0 | 448 | 12 | 47.5% | -8.3% | -16.9% to 0.7% |
| 3.0 | 312 | 9 | 49.8% | -4.1% | -16.5% to 8.5% |

Total:
- 767 games: mean simulated total 40.73, mean closing total 43.72, mean actual total 44.46; MAE simulator 10.627, closing total 10.128; T1 coefficient on (sim total - close total) -0.341 (95% interval -0.880 to +0.221).

| |sim - close| >= | Bets | Pushes | Win rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 1.0 | 653 | 7 | 50.9% | -2.1% | -9.5% to 5.3% |
| 1.5 | 603 | 7 | 50.3% | -3.2% | -10.8% to 4.3% |
| 2.0 | 550 | 7 | 51.0% | -1.9% | -9.7% to 5.8% |
| 3.0 | 412 | 3 | 50.4% | -3.1% | -12.1% to 5.4% |

## Step C engine + Part A

### Spread

- 1023 games: MAE simulator 10.236, closing spread 9.537; T1 coefficient on (fair - close) -0.260 (95% interval -0.716 to +0.203).

| |fair - close| >= | Bets | Pushes | Cover rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 0.5 | 934 | 27 | 48.5% | -6.6% | -12.9% to -0.8% |
| 1.0 | 848 | 23 | 48.1% | -7.4% | -13.9% to -1.3% |
| 1.5 | 759 | 21 | 49.3% | -5.1% | -11.6% to 1.3% |
| 2.0 | 673 | 17 | 48.2% | -7.3% | -14.3% to -0.5% |
| 3.0 | 505 | 12 | 50.1% | -3.8% | -13.1% to 5.1% |

### Total

- 1023 games: mean simulated total 41.43, mean closing total 44.00, mean actual total 44.93; MAE simulator 10.712, closing total 10.162; T1 coefficient on (sim total - close total) -0.277 (95% interval -0.795 to +0.234).

| |sim - close| >= | Bets | Pushes | Win rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 1.0 | 861 | 8 | 49.1% | -5.6% | -12.2% to 0.7% |
| 1.5 | 772 | 7 | 49.5% | -4.8% | -11.7% to 2.1% |
| 2.0 | 677 | 7 | 49.1% | -5.6% | -12.3% to 1.2% |
| 3.0 | 519 | 4 | 49.1% | -5.5% | -12.9% to 1.9% |

Mean total by season (simulated / closing / actual): 2022 41.05 / 43.97 / 43.87; 2023 40.15 / 42.87 / 43.70; 2024 42.00 / 44.33 / 45.82; 2025 42.51 / 44.84 / 46.32

### 2022-2024 only (out of the engine's fit sample)

Spread:
- 767 games: MAE simulator 10.096, closing spread 9.396; T1 coefficient on (fair - close) -0.249 (95% interval -0.767 to +0.300).

| |fair - close| >= | Bets | Pushes | Cover rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 0.5 | 703 | 26 | 47.6% | -8.1% | -15.7% to -0.6% |
| 1.0 | 637 | 22 | 47.6% | -8.0% | -15.8% to -0.4% |
| 1.5 | 566 | 20 | 49.3% | -5.0% | -13.1% to 3.2% |
| 2.0 | 499 | 16 | 47.6% | -8.1% | -16.5% to 0.5% |
| 3.0 | 369 | 12 | 49.0% | -5.6% | -16.8% to 6.2% |

Total:
- 767 games: mean simulated total 41.07, mean closing total 43.72, mean actual total 44.46; MAE simulator 10.598, closing total 10.128; T1 coefficient on (sim total - close total) -0.405 (95% interval -0.979 to +0.162).

| |sim - close| >= | Bets | Pushes | Win rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 1.0 | 650 | 8 | 50.8% | -2.4% | -9.5% to 4.6% |
| 1.5 | 585 | 7 | 51.4% | -1.2% | -8.8% to 6.3% |
| 2.0 | 515 | 7 | 50.4% | -3.1% | -10.4% to 4.1% |
| 3.0 | 394 | 4 | 50.3% | -3.3% | -11.5% to 4.6% |

## Step C engine, factors centered on 2025

### Spread

- 1023 games: MAE simulator 10.115, closing spread 9.537; T1 coefficient on (fair - close) -0.144 (95% interval -0.490 to +0.197).

| |fair - close| >= | Bets | Pushes | Cover rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 0.5 | 902 | 27 | 48.8% | -6.1% | -11.5% to -0.6% |
| 1.0 | 797 | 22 | 48.4% | -6.9% | -12.7% to -1.0% |
| 1.5 | 705 | 19 | 49.3% | -5.3% | -11.9% to 1.4% |
| 2.0 | 611 | 14 | 48.6% | -6.6% | -13.8% to 0.9% |
| 3.0 | 432 | 8 | 49.5% | -5.0% | -14.3% to 4.1% |

### Total

- 1023 games: mean simulated total 42.66, mean closing total 44.00, mean actual total 44.93; MAE simulator 10.495, closing total 10.162; T1 coefficient on (sim total - close total) -0.236 (95% interval -0.678 to +0.207).

| |sim - close| >= | Bets | Pushes | Win rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 1.0 | 785 | 7 | 48.3% | -7.1% | -13.7% to -0.6% |
| 1.5 | 667 | 5 | 48.5% | -6.8% | -13.5% to -0.3% |
| 2.0 | 565 | 3 | 49.5% | -4.9% | -12.0% to 2.5% |
| 3.0 | 375 | 3 | 51.1% | -1.8% | -10.7% to 7.1% |

Mean total by season (simulated / closing / actual): 2022 42.56 / 43.97 / 43.87; 2023 41.11 / 42.87 / 43.70; 2024 43.21 / 44.33 / 45.82; 2025 43.77 / 44.84 / 46.32

### 2022-2024 only (out of the engine's fit sample)

Spread:
- 767 games: MAE simulator 9.974, closing spread 9.396; T1 coefficient on (fair - close) -0.085 (95% interval -0.456 to +0.316).

| |fair - close| >= | Bets | Pushes | Cover rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 0.5 | 673 | 26 | 48.1% | -7.2% | -13.6% to -0.5% |
| 1.0 | 591 | 21 | 47.5% | -8.1% | -15.3% to -0.9% |
| 1.5 | 517 | 18 | 49.1% | -5.2% | -13.7% to 3.4% |
| 2.0 | 446 | 14 | 48.1% | -7.0% | -16.0% to 2.3% |
| 3.0 | 312 | 8 | 48.7% | -6.3% | -18.5% to 5.4% |

Total:
- 767 games: mean simulated total 42.29, mean closing total 43.72, mean actual total 44.46; MAE simulator 10.414, closing total 10.128; T1 coefficient on (sim total - close total) -0.340 (95% interval -0.803 to +0.141).

| |sim - close| >= | Bets | Pushes | Win rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 1.0 | 594 | 7 | 50.1% | -3.7% | -10.9% to 3.4% |
| 1.5 | 510 | 5 | 49.7% | -4.4% | -12.4% to 3.2% |
| 2.0 | 439 | 3 | 50.5% | -3.0% | -11.1% to 5.0% |
| 3.0 | 291 | 3 | 52.4% | 0.8% | -9.2% to 11.2% |

## Step C engine + Part A, factors centered on 2025

### Spread

- 1023 games: MAE simulator 10.218, closing spread 9.537; T1 coefficient on (fair - close) -0.141 (95% interval -0.611 to +0.309).

| |fair - close| >= | Bets | Pushes | Cover rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 0.5 | 932 | 25 | 48.3% | -7.0% | -13.1% to -0.9% |
| 1.0 | 838 | 22 | 49.0% | -5.7% | -12.3% to 0.8% |
| 1.5 | 749 | 19 | 49.0% | -5.7% | -12.2% to 0.7% |
| 2.0 | 668 | 16 | 49.2% | -5.3% | -12.1% to 1.4% |
| 3.0 | 506 | 13 | 50.1% | -3.8% | -11.8% to 4.1% |

### Total

- 1023 games: mean simulated total 42.55, mean closing total 44.00, mean actual total 44.93; MAE simulator 10.523, closing total 10.162; T1 coefficient on (sim total - close total) -0.178 (95% interval -0.650 to +0.304).

| |sim - close| >= | Bets | Pushes | Win rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 1.0 | 803 | 7 | 49.0% | -5.9% | -12.0% to 0.2% |
| 1.5 | 688 | 5 | 48.6% | -6.6% | -13.0% to -0.2% |
| 2.0 | 578 | 3 | 48.7% | -6.4% | -13.3% to 0.5% |
| 3.0 | 410 | 3 | 48.9% | -6.0% | -14.7% to 2.8% |

Mean total by season (simulated / closing / actual): 2022 42.07 / 43.97 / 43.87; 2023 41.31 / 42.87 / 43.70; 2024 43.15 / 44.33 / 45.82; 2025 43.67 / 44.84 / 46.32

### 2022-2024 only (out of the engine's fit sample)

Spread:
- 767 games: MAE simulator 10.075, closing spread 9.396; T1 coefficient on (fair - close) -0.067 (95% interval -0.571 to +0.472).

| |fair - close| >= | Bets | Pushes | Cover rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 0.5 | 697 | 24 | 47.4% | -8.4% | -16.2% to -0.7% |
| 1.0 | 632 | 21 | 48.6% | -6.2% | -14.5% to 2.0% |
| 1.5 | 560 | 18 | 48.7% | -6.0% | -14.3% to 2.0% |
| 2.0 | 493 | 15 | 49.0% | -5.6% | -14.0% to 2.9% |
| 3.0 | 368 | 12 | 49.4% | -4.8% | -14.1% to 5.3% |

Total:
- 767 games: mean simulated total 42.18, mean closing total 43.72, mean actual total 44.46; MAE simulator 10.433, closing total 10.128; T1 coefficient on (sim total - close total) -0.307 (95% interval -0.834 to +0.245).

| |sim - close| >= | Bets | Pushes | Win rate | ROI | 95% interval |
|---|---|---|---|---|---|
| 1.0 | 607 | 7 | 50.7% | -2.6% | -9.0% to 3.8% |
| 1.5 | 523 | 5 | 50.0% | -3.8% | -10.6% to 2.5% |
| 2.0 | 444 | 3 | 50.1% | -3.6% | -11.3% to 3.9% |
| 3.0 | 317 | 3 | 49.7% | -4.5% | -14.2% to 5.3% |
