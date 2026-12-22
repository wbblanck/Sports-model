# Simulator vs the Tuesday opening line: heldout results

Pre-registration: docs/gamesim_open_preregistration.md (amendments 1-6). Statistic definitions are there; intervals are 95% cluster-bootstrap percentile (10000 resamples, seed 7); p is one-sided for 'above 0'.
Lines file sha256 `1a5c85c902287d3b411aa30b74d529f24923dc00218da93ff8738364be0daeae`. Per-game lines are not committed; only these aggregates are.

## 2026h (192 games)

### G3 (primary, registered family)

- **O1_spread**: +0.229 [-0.814, +1.241] p=0.3248 n=192
- **O1_total**: -0.058 [-1.129, +0.995] p=0.5351 n=192
- **O2_spread**: +0.097 [+0.045, +0.148] p=0.0003 n=192
- **O2_total**: -0.006 [-0.076, +0.060] p=0.6021 n=192
- **O3_spread**: ROI -5.1% [-23.7%, +15.2%] p=0.7008, 129 bets, 13 weeks, covers 49.6%
- **O3_total**: ROI -7.7% [-26.1%, +9.6%] p=0.7926, 120 bets, 13 weeks, covers 48.3%
- **C1_spread_vs_close**: -0.175 [-1.150, +0.950] p=0.6092 n=192
- **C3_spread_vs_close**: ROI -21.0% [-42.1%, +1.5%] p=0.9654, 121 bets, 13 weeks, covers 41.2%
- **C1_total_vs_close**: -0.634 [-1.611, +0.425] p=0.8836 n=192
- **C3_total_vs_close**: ROI -7.5% [-22.8%, +8.5%] p=0.8215, 130 bets, 13 weeks, covers 48.5%
- **S_price_spread**: ROI -4.9% [-23.5%, +15.6%] p=0.6929, 129 bets, 13 weeks, covers 49.6%
- **S_samesource_spread**: ROI -4.5% [-33.9%, +26.4%] p=0.6185, 64 bets, 13 weeks, covers 50.0%
- **S_price_total**: ROI -7.9% [-26.1%, +9.3%] p=0.8029, 120 bets, 13 weeks, covers 48.3%
- **S_samesource_total**: ROI -8.8% [-38.3%, +16.0%] p=0.7325, 67 bets, 13 weeks, covers 47.8%
- spread MAE vs result (n 192): sim 9.714, open 9.312, close 9.224; mean CLV toward O3 side 0.3643410852713178
- totals (n 192): mean sim 44.50, open 45.16, close 44.80, actual 46.02; MAE sim 11.212, open 10.930, close 10.581
- O3 spread by threshold: 0.5: 172 bets, cover 48.2%, ROI -7.7%; 1.0: 144 bets, cover 49.3%, ROI -5.7%; 1.5: 129 bets, cover 49.6%, ROI -5.1%; 2.0: 102 bets, cover 48.5%, ROI -7.2%; 3.0: 74 bets, cover 50.7%, ROI -3.1%
- O3 total by threshold: 0.5: 165 bets, cover 47.9%, ROI -8.6%; 1.0: 148 bets, cover 48.0%, ROI -8.4%; 1.5: 120 bets, cover 48.3%, ROI -7.7%; 2.0: 97 bets, cover 51.5%, ROI -1.6%; 3.0: 60 bets, cover 53.3%, ROI +1.8%

### G2 (information-matched, descriptive)

- **O1_spread**: +0.111 [-0.791, +1.113] p=0.4119 n=192
- **O1_total**: -0.498 [-1.642, +0.533] p=0.8146 n=192
- **O2_spread**: +0.041 [-0.003, +0.078] p=0.0326 n=192
- **O2_total**: -0.041 [-0.111, +0.036] p=0.8668 n=192
- **O3_spread**: ROI -7.4% [-24.1%, +10.9%] p=0.7985, 126 bets, 13 weeks, covers 48.4%
- **O3_total**: ROI -11.2% [-25.8%, +2.2%] p=0.9501, 129 bets, 13 weeks, covers 46.5%
- **C1_spread_vs_close**: -0.105 [-0.951, +0.867] p=0.5962 n=192
- **C3_spread_vs_close**: ROI -20.0% [-40.3%, -0.8%] p=0.9795, 129 bets, 13 weeks, covers 41.7%
- **C1_total_vs_close**: -0.955 [-2.045, +0.087] p=0.9651 n=192
- **C3_total_vs_close**: ROI -14.2% [-28.7%, +0.4%] p=0.9718, 138 bets, 13 weeks, covers 44.9%
- **S_price_spread**: ROI -7.1% [-23.8%, +11.3%] p=0.7901, 126 bets, 13 weeks, covers 48.4%
- **S_samesource_spread**: ROI -3.1% [-33.3%, +24.7%] p=0.6034, 68 bets, 12 weeks, covers 50.7%
- **S_price_total**: ROI -11.2% [-25.7%, +2.1%] p=0.9518, 129 bets, 13 weeks, covers 46.5%
- **S_samesource_total**: ROI -15.2% [-38.2%, +6.1%] p=0.9207, 72 bets, 13 weeks, covers 44.4%
- spread MAE vs result (n 192): sim 9.773, open 9.312, close 9.224; mean CLV toward O3 side 0.21031746031746032
- totals (n 192): mean sim 44.14, open 45.16, close 44.80, actual 46.02; MAE sim 11.303, open 10.930, close 10.581
- O3 spread by threshold: 0.5: 175 bets, cover 47.6%, ROI -8.7%; 1.0: 150 bets, cover 47.9%, ROI -8.2%; 1.5: 126 bets, cover 48.4%, ROI -7.4%; 2.0: 97 bets, cover 48.4%, ROI -7.3%; 3.0: 72 bets, cover 47.1%, ROI -9.7%
- O3 total by threshold: 0.5: 174 bets, cover 46.6%, ROI -11.1%; 1.0: 150 bets, cover 46.7%, ROI -10.9%; 1.5: 129 bets, cover 46.5%, ROI -11.2%; 2.0: 109 bets, cover 46.8%, ROI -10.7%; 3.0: 66 bets, cover 53.0%, ROI +1.2%

## 2026 wk 2-12 (already read) (163 games)

### G3 (primary, registered family)

- **O1_spread**: +0.034 [-1.077, +1.188] p=0.4580 n=163
- **O1_total**: +0.478 [-0.429, +1.417] p=0.1419 n=163
- **O2_spread**: +0.111 [+0.050, +0.167] p=0.0009 n=163
- **O2_total**: -0.022 [-0.097, +0.047] p=0.7475 n=163
- **O3_spread**: ROI -5.3% [-26.9%, +17.7%] p=0.6771, 107 bets, 11 weeks, covers 49.5%
- **O3_total**: ROI -5.5% [-21.3%, +9.4%] p=0.7501, 101 bets, 11 weeks, covers 49.5%
- **C1_spread_vs_close**: -0.346 [-1.391, +0.923] p=0.6925 n=163
- **C3_spread_vs_close**: ROI -21.6% [-46.9%, +5.6%] p=0.9436, 100 bets, 11 weeks, covers 40.8%
- **C1_total_vs_close**: -0.122 [-0.993, +0.883] p=0.5886 n=163
- **C3_total_vs_close**: ROI -2.7% [-20.1%, +14.5%] p=0.6294, 106 bets, 11 weeks, covers 50.9%
- **S_price_spread**: ROI -5.1% [-27.0%, +18.0%] p=0.6743, 107 bets, 11 weeks, covers 49.5%
- **S_samesource_spread**: ROI -2.8% [-36.4%, +31.5%] p=0.5627, 55 bets, 11 weeks, covers 50.9%
- **S_price_total**: ROI -5.6% [-21.2%, +9.0%] p=0.7675, 101 bets, 11 weeks, covers 49.5%
- **S_samesource_total**: ROI +2.0% [-21.2%, +21.2%] p=0.4213, 58 bets, 11 weeks, covers 53.4%
- spread MAE vs result (n 163): sim 9.668, open 9.175, close 9.120; mean CLV toward O3 side 0.3691588785046729
- totals (n 163): mean sim 44.58, open 45.36, close 45.02, actual 45.90; MAE sim 10.910, open 10.706, close 10.390
- O3 spread by threshold: 0.5: 149 bets, cover 48.3%, ROI -7.6%; 1.0: 122 bets, cover 49.2%, ROI -6.0%; 1.5: 107 bets, cover 49.5%, ROI -5.3%; 2.0: 84 bets, cover 48.1%, ROI -7.8%; 3.0: 59 bets, cover 48.2%, ROI -7.6%
- O3 total by threshold: 0.5: 140 bets, cover 48.6%, ROI -7.3%; 1.0: 124 bets, cover 49.2%, ROI -6.1%; 1.5: 101 bets, cover 49.5%, ROI -5.5%; 2.0: 82 bets, cover 53.7%, ROI +2.4%; 3.0: 48 bets, cover 54.2%, ROI +3.4%

### G2 (information-matched, descriptive)

- **O1_spread**: +0.004 [-1.071, +1.230] p=0.4968 n=163
- **O1_total**: -0.056 [-1.241, +0.890] p=0.5235 n=163
- **O2_spread**: +0.040 [-0.014, +0.083] p=0.0632 n=163
- **O2_total**: -0.071 [-0.138, -0.010] p=0.9898 n=163
- **O3_spread**: ROI -4.4% [-24.9%, +16.0%] p=0.6681, 104 bets, 11 weeks, covers 50.0%
- **O3_total**: ROI -12.4% [-26.7%, -0.2%] p=0.9785, 109 bets, 11 weeks, covers 45.9%
- **C1_spread_vs_close**: -0.150 [-1.177, +1.015] p=0.6109 n=163
- **C3_spread_vs_close**: ROI -19.6% [-44.9%, +3.5%] p=0.9502, 107 bets, 11 weeks, covers 41.9%
- **C1_total_vs_close**: -0.542 [-1.750, +0.514] p=0.8420 n=163
- **C3_total_vs_close**: ROI -11.4% [-28.4%, +5.3%] p=0.9069, 112 bets, 11 weeks, covers 46.4%
- **S_price_spread**: ROI -4.1% [-24.7%, +16.5%] p=0.6660, 104 bets, 11 weeks, covers 50.0%
- **S_samesource_spread**: ROI +2.2% [-33.0%, +32.6%] p=0.4729, 57 bets, 10 weeks, covers 53.6%
- **S_price_total**: ROI -12.4% [-26.6%, -0.2%] p=0.9781, 109 bets, 11 weeks, covers 45.9%
- **S_samesource_total**: ROI -9.2% [-33.4%, +11.9%] p=0.8020, 61 bets, 11 weeks, covers 47.5%
- spread MAE vs result (n 163): sim 9.706, open 9.175, close 9.120; mean CLV toward O3 side 0.19230769230769232
- totals (n 163): mean sim 44.16, open 45.36, close 45.02, actual 45.90; MAE sim 11.056, open 10.706, close 10.390
- O3 spread by threshold: 0.5: 147 bets, cover 47.9%, ROI -8.2%; 1.0: 122 bets, cover 48.3%, ROI -7.5%; 1.5: 104 bets, cover 50.0%, ROI -4.4%; 2.0: 77 bets, cover 49.3%, ROI -5.5%; 3.0: 57 bets, cover 47.3%, ROI -9.4%
- O3 total by threshold: 0.5: 148 bets, cover 46.6%, ROI -11.0%; 1.0: 127 bets, cover 46.5%, ROI -11.3%; 1.5: 109 bets, cover 45.9%, ROI -12.4%; 2.0: 94 bets, cover 46.8%, ROI -10.6%; 3.0: 55 bets, cover 52.7%, ROI +0.7%

## 2026 wk 13-14 (unread before this run) (29 games)

### G3 (primary, registered family)

- **O1_spread**: +1.169 [+1.169, +1.970] p=0.0001 n=29
- **O1_total**: -2.883 [-3.077, -2.853] p=1.0000 n=29
- **O2_spread**: +0.030 [-0.022, +0.077] p=0.2453 n=29
- **O2_total**: +0.071 [-0.053, +0.201] p=0.2440 n=29
- **O3_spread**: ROI -4.5% [-26.6%, +27.3%] p=0.7561, 22 bets, 2 weeks, covers 50.0%
- **O3_total**: ROI -19.6% [-65.3%, +43.2%] p=0.7548, 19 bets, 2 weeks, covers 42.1%
- **C1_spread_vs_close**: +0.760 [+0.760, +1.662] p=0.0001 n=29
- **C3_spread_vs_close**: ROI -18.2% [-36.4%, +6.1%] p=0.7561, 21 bets, 2 weeks, covers 42.9%
- **C1_total_vs_close**: -3.065 [-3.531, -2.840] p=1.0000 n=29
- **C3_total_vs_close**: ROI -28.4% [-41.3%, -13.2%] p=1.0000, 24 bets, 2 weeks, covers 37.5%
- **S_price_spread**: ROI -3.6% [-25.2%, +27.6%] p=0.7561, 22 bets, 2 weeks, covers 50.0%
- **S_samesource_spread**: ROI -15.2% [-52.3%, +14.5%] p=0.7561, 9 bets, 2 weeks, covers 44.4%
- **S_price_total**: ROI -19.9% [-65.5%, +42.7%] p=0.7548, 19 bets, 2 weeks, covers 42.1%
- **S_samesource_total**: ROI -78.8% [-100.0%, -4.5%] p=1.0000, 9 bets, 2 weeks, covers 11.1%
- spread MAE vs result (n 29): sim 9.974, open 10.086, close 9.810; mean CLV toward O3 side 0.3409090909090909
- totals (n 29): mean sim 44.03, open 44.09, close 43.62, actual 46.72; MAE sim 12.915, open 12.190, close 11.655
- O3 spread by threshold: 0.5: 23 bets, cover 47.8%, ROI -8.7%; 1.0: 22 bets, cover 50.0%, ROI -4.5%; 1.5: 22 bets, cover 50.0%, ROI -4.5%; 2.0: 18 bets, cover 50.0%, ROI -4.5%; 3.0: 15 bets, cover 60.0%, ROI +14.5%
- O3 total by threshold: 0.5: 25 bets, cover 44.0%, ROI -16.0%; 1.0: 24 bets, cover 41.7%, ROI -20.5%; 1.5: 19 bets, cover 42.1%, ROI -19.6%; 2.0: 15 bets, cover 40.0%, ROI -23.6%; 3.0: 12 bets, cover 50.0%, ROI -4.5%

### G2 (information-matched, descriptive)

- **O1_spread**: +0.606 [+0.606, +1.826] p=0.0001 n=29
- **O1_total**: -2.798 [-3.154, -1.181] p=1.0000 n=29
- **O2_spread**: +0.035 [-0.017, +0.089] p=0.2453 n=29
- **O2_total**: +0.082 [-0.069, +0.297] p=0.2440 n=29
- **O3_spread**: ROI -21.9% [-26.6%, -15.2%] p=1.0000, 22 bets, 2 weeks, covers 40.9%
- **O3_total**: ROI -4.5% [-42.7%, +33.6%] p=0.7548, 20 bets, 2 weeks, covers 50.0%
- **C1_spread_vs_close**: +0.230 [+0.230, +1.630] p=0.0001 n=29
- **C3_spread_vs_close**: ROI -21.9% [-26.6%, -15.2%] p=1.0000, 22 bets, 2 weeks, covers 40.9%
- **C1_total_vs_close**: -3.157 [-3.157, -2.632] p=1.0000 n=29
- **C3_total_vs_close**: ROI -26.6% [-41.3%, -11.9%] p=1.0000, 26 bets, 2 weeks, covers 38.5%
- **S_price_spread**: ROI -21.1% [-25.2%, -15.2%] p=1.0000, 22 bets, 2 weeks, covers 40.9%
- **S_samesource_spread**: ROI -30.6% [-52.3%, -18.2%] p=1.0000, 11 bets, 2 weeks, covers 36.4%
- **S_price_total**: ROI -4.8% [-42.6%, +32.9%] p=0.7548, 20 bets, 2 weeks, covers 50.0%
- **S_samesource_total**: ROI -47.9% [-72.7%, -4.5%] p=1.0000, 11 bets, 2 weeks, covers 27.3%
- spread MAE vs result (n 29): sim 10.152, open 10.086, close 9.810; mean CLV toward O3 side 0.29545454545454547
- totals (n 29): mean sim 44.04, open 44.09, close 43.62, actual 46.72; MAE sim 12.690, open 12.190, close 11.655
- O3 spread by threshold: 0.5: 28 bets, cover 46.4%, ROI -11.4%; 1.0: 28 bets, cover 46.4%, ROI -11.4%; 1.5: 22 bets, cover 40.9%, ROI -21.9%; 2.0: 20 bets, cover 45.0%, ROI -14.1%; 3.0: 15 bets, cover 46.7%, ROI -10.9%
- O3 total by threshold: 0.5: 26 bets, cover 46.2%, ROI -11.9%; 1.0: 23 bets, cover 47.8%, ROI -8.7%; 1.5: 20 bets, cover 50.0%, ROI -4.5%; 2.0: 15 bets, cover 46.7%, ROI -10.9%; 3.0: 11 bets, cover 54.5%, ROI +4.1%

## Verdict: Holm at 0.05 on the six G3 tests (O3 also needs 30+ bets in 10+ weeks)

| test | p | Holm level | pass |
|---|---|---|---|
| O2_spread | 0.0003 | 0.0083 | PASS |
| O1_spread | 0.3248 | 0.0100 | FAIL |
| O1_total | 0.5351 | 0.0125 | FAIL |
| O2_total | 0.6021 | 0.0167 | FAIL |
| O3_spread | 0.7008 | 0.0250 | FAIL |
| O3_total | 0.7926 | 0.0500 | FAIL |
