# Simulator vs the Tuesday opening line: descriptive results

Pre-registration: docs/gamesim_open_preregistration.md (amendments 1-2). Statistic definitions are there; intervals are 95% cluster-bootstrap percentile (10000 resamples, seed 7); p is one-sided for 'above 0'.
Lines file sha256 `139db62ffd0aacac9eb4f49129408269144106f1b5cf2a8fae0d256a09c50855`. Per-game lines are not committed; only these aggregates are.

## 2024 (256 games)

### G3 (primary, registered family)

- **O1_spread**: +0.383 [-0.212, +0.989] p=0.1135 n=243
- **O1_total**: -0.296 [-1.066, +0.499] p=0.7783 n=243
- **O2_spread**: +0.063 [-0.022, +0.137] p=0.0656 n=243
- **O2_total**: +0.130 [+0.065, +0.201] p=0.0001 n=243
- **O3_spread**: ROI -9.1% [-25.9%, +8.5%] p=0.8548, 163 bets, 16 weeks, covers 47.5%
- **O3_total**: ROI -16.2% [-28.3%, -5.1%] p=0.9978, 147 bets, 16 weeks, covers 43.8%
- **C1_spread_vs_close**: +0.233 [-0.425, +0.954] p=0.2732 n=243
- **C3_spread_vs_close**: ROI -5.6% [-21.8%, +11.6%] p=0.7470, 166 bets, 16 weeks, covers 49.4%
- **C1_total_vs_close**: -0.322 [-1.072, +0.510] p=0.7962 n=243
- **C3_total_vs_close**: ROI -12.5% [-27.4%, +3.0%] p=0.9434, 143 bets, 16 weeks, covers 45.8%
- **S_price_spread**: ROI -8.9% [-25.6%, +8.9%] p=0.8449, 163 bets, 16 weeks, covers 47.5%
- **S_samesource_spread**: ROI -10.2% [-36.9%, +37.2%] p=0.7028, 33 bets, 9 weeks, covers 46.9%
- **S_price_total**: ROI -16.3% [-28.4%, -5.1%] p=0.9978, 147 bets, 16 weeks, covers 43.8%
- **S_samesource_total**: ROI -4.5% [-49.8%, +31.2%] p=0.5953, 22 bets, 7 weeks, covers 50.0%
- spread MAE vs result (n 243): sim 10.342, open 9.893, close 9.774; mean CLV toward O3 side 0.2361963190184049
- totals (n 243): mean sim 44.15, open 44.40, close 44.28, actual 45.74; MAE sim 9.835, open 9.568, close 9.650
- O3 spread by threshold: 0.5: 218 bets, cover 47.2%, ROI -9.7%; 1.0: 195 bets, cover 46.8%, ROI -10.3%; 1.5: 163 bets, cover 47.5%, ROI -9.1%; 2.0: 136 bets, cover 49.3%, ROI -5.9%; 3.0: 98 bets, cover 45.8%, ROI -12.2%
- O3 total by threshold: 0.5: 208 bets, cover 46.1%, ROI -11.8%; 1.0: 178 bets, cover 46.0%, ROI -12.0%; 1.5: 147 bets, cover 43.8%, ROI -16.2%; 2.0: 119 bets, cover 46.2%, ROI -11.8%; 3.0: 70 bets, cover 48.6%, ROI -7.3%

### G2 (information-matched, descriptive)

- **O1_spread**: -0.300 [-0.963, +0.500] p=0.7809 n=243
- **O1_total**: -0.493 [-1.121, +0.180] p=0.9309 n=243
- **O2_spread**: +0.017 [-0.061, +0.099] p=0.3388 n=243
- **O2_total**: +0.102 [+0.027, +0.179] p=0.0038 n=243
- **O3_spread**: ROI -14.6% [-29.7%, +1.5%] p=0.9613, 159 bets, 16 weeks, covers 44.5%
- **O3_total**: ROI -14.4% [-27.4%, -2.0%] p=0.9897, 153 bets, 16 weeks, covers 44.6%
- **C1_spread_vs_close**: -0.341 [-0.896, +0.435] p=0.8301 n=243
- **C3_spread_vs_close**: ROI -10.0% [-23.5%, +3.6%] p=0.9256, 156 bets, 16 weeks, covers 47.1%
- **C1_total_vs_close**: -0.465 [-1.075, +0.172] p=0.9271 n=243
- **C3_total_vs_close**: ROI -2.6% [-16.1%, +11.0%] p=0.6527, 148 bets, 16 weeks, covers 51.0%
- **S_price_spread**: ROI -14.4% [-29.6%, +1.8%] p=0.9587, 159 bets, 16 weeks, covers 44.5%
- **S_samesource_spread**: ROI -11.0% [-48.6%, +32.8%] p=0.7169, 29 bets, 9 weeks, covers 46.4%
- **S_price_total**: ROI -14.5% [-27.5%, -2.1%] p=0.9900, 153 bets, 16 weeks, covers 44.6%
- **S_samesource_total**: ROI -15.4% [-42.4%, +22.7%] p=0.8193, 26 bets, 8 weeks, covers 44.0%
- spread MAE vs result (n 243): sim 10.584, open 9.893, close 9.774; mean CLV toward O3 side 0.1069182389937107
- totals (n 243): mean sim 43.90, open 44.40, close 44.28, actual 45.74; MAE sim 9.884, open 9.568, close 9.650
- O3 spread by threshold: 0.5: 213 bets, cover 44.4%, ROI -14.7%; 1.0: 183 bets, cover 43.8%, ROI -15.9%; 1.5: 159 bets, cover 44.5%, ROI -14.6%; 2.0: 135 bets, cover 45.5%, ROI -12.9%; 3.0: 97 bets, cover 40.4%, ROI -22.1%
- O3 total by threshold: 0.5: 217 bets, cover 46.9%, ROI -10.1%; 1.0: 182 bets, cover 45.2%, ROI -13.3%; 1.5: 153 bets, cover 44.6%, ROI -14.4%; 2.0: 124 bets, cover 43.9%, ROI -16.1%; 3.0: 80 bets, cover 48.8%, ROI -6.9%

## 2025 (256 games)

### G3 (primary, registered family)

- **O1_spread**: +0.119 [-0.499, +0.836] p=0.3608 n=256
- **O1_total**: -0.467 [-1.563, +0.553] p=0.8101 n=256
- **O2_spread**: +0.081 [+0.020, +0.157] p=0.0035 n=256
- **O2_total**: +0.083 [+0.008, +0.141] p=0.0165 n=256
- **O3_spread**: ROI +4.4% [-6.6%, +16.2%] p=0.2222, 182 bets, 17 weeks, covers 54.7%
- **O3_total**: ROI -18.0% [-31.6%, -5.2%] p=0.9975, 149 bets, 17 weeks, covers 43.0%
- **C1_spread_vs_close**: -0.292 [-0.925, +0.409] p=0.7978 n=256
- **C3_spread_vs_close**: ROI -2.3% [-15.2%, +10.5%] p=0.6225, 171 bets, 17 weeks, covers 51.2%
- **C1_total_vs_close**: -0.400 [-1.389, +0.515] p=0.7999 n=256
- **C3_total_vs_close**: ROI -14.4% [-26.4%, -1.5%] p=0.9855, 145 bets, 17 weeks, covers 44.8%
- **S_price_spread**: ROI +4.4% [-6.7%, +16.0%] p=0.2193, 182 bets, 17 weeks, covers 54.7%
- **S_samesource_spread**: ROI +0.9% [-18.2%, +24.1%] p=0.4604, 53 bets, 13 weeks, covers 52.8%
- **S_price_total**: ROI -18.2% [-31.7%, -5.6%] p=0.9979, 149 bets, 17 weeks, covers 43.0%
- **S_samesource_total**: ROI -12.8% [-38.9%, +21.5%] p=0.7923, 46 bets, 12 weeks, covers 45.7%
- spread MAE vs result (n 256): sim 10.423, open 10.129, close 9.934; mean CLV toward O3 side 0.4065934065934066
- totals (n 256): mean sim 44.68, open 45.06, close 44.79, actual 46.32; MAE sim 10.604, open 10.299, close 10.273
- O3 spread by threshold: 0.5: 229 bets, cover 55.8%, ROI +6.4%; 1.0: 204 bets, cover 53.5%, ROI +2.1%; 1.5: 182 bets, cover 54.7%, ROI +4.4%; 2.0: 149 bets, cover 54.8%, ROI +4.5%; 3.0: 108 bets, cover 50.9%, ROI -2.7%
- O3 total by threshold: 0.5: 225 bets, cover 47.1%, ROI -10.1%; 1.0: 191 bets, cover 46.6%, ROI -11.0%; 1.5: 149 bets, cover 43.0%, ROI -18.0%; 2.0: 115 bets, cover 47.0%, ROI -10.4%; 3.0: 54 bets, cover 48.1%, ROI -8.1%

### G2 (information-matched, descriptive)

- **O1_spread**: -0.071 [-0.752, +0.572] p=0.5709 n=256
- **O1_total**: +0.026 [-1.250, +1.255] p=0.4839 n=256
- **O2_spread**: +0.028 [-0.029, +0.102] p=0.1721 n=256
- **O2_total**: +0.052 [-0.002, +0.098] p=0.0283 n=256
- **O3_spread**: ROI +1.4% [-9.2%, +11.6%] p=0.3912, 181 bets, 17 weeks, covers 53.1%
- **O3_total**: ROI -9.9% [-26.0%, +4.9%] p=0.8975, 161 bets, 17 weeks, covers 47.2%
- **C1_spread_vs_close**: -0.298 [-0.992, +0.350] p=0.8073 n=256
- **C3_spread_vs_close**: ROI -5.6% [-16.0%, +5.3%] p=0.8480, 181 bets, 17 weeks, covers 49.4%
- **C1_total_vs_close**: +0.114 [-1.023, +1.205] p=0.4212 n=256
- **C3_total_vs_close**: ROI -11.0% [-27.7%, +4.2%] p=0.9157, 148 bets, 17 weeks, covers 46.6%
- **S_price_spread**: ROI +1.4% [-9.2%, +11.7%] p=0.3840, 181 bets, 17 weeks, covers 53.1%
- **S_samesource_spread**: ROI -4.5% [-24.2%, +15.3%] p=0.6682, 48 bets, 13 weeks, covers 50.0%
- **S_price_total**: ROI -10.2% [-26.2%, +4.5%] p=0.9053, 161 bets, 17 weeks, covers 47.2%
- **S_samesource_total**: ROI -10.6% [-34.3%, +22.0%] p=0.7557, 47 bets, 13 weeks, covers 46.8%
- spread MAE vs result (n 256): sim 10.500, open 10.129, close 9.934; mean CLV toward O3 side 0.23756906077348067
- totals (n 256): mean sim 44.44, open 45.06, close 44.79, actual 46.32; MAE sim 10.600, open 10.299, close 10.273
- O3 spread by threshold: 0.5: 227 bets, cover 53.8%, ROI +2.7%; 1.0: 205 bets, cover 54.7%, ROI +4.4%; 1.5: 181 bets, cover 53.1%, ROI +1.4%; 2.0: 148 bets, cover 54.4%, ROI +3.9%; 3.0: 108 bets, cover 46.7%, ROI -10.7%
- O3 total by threshold: 0.5: 229 bets, cover 45.0%, ROI -14.1%; 1.0: 192 bets, cover 46.4%, ROI -11.5%; 1.5: 161 bets, cover 47.2%, ROI -9.9%; 2.0: 124 bets, cover 47.6%, ROI -9.2%; 3.0: 60 bets, cover 51.7%, ROI -1.4%

## 2026a (163 games)

### G3 (primary, registered family)

- **O1_spread**: -0.009 [-1.093, +1.171] p=0.5023 n=163
- **O1_total**: +0.164 [-0.972, +1.168] p=0.3604 n=163
- **O2_spread**: +0.083 [+0.011, +0.144] p=0.0144 n=163
- **O2_total**: -0.047 [-0.124, +0.028] p=0.8923 n=163
- **O3_spread**: ROI -10.5% [-31.2%, +9.6%] p=0.8457, 109 bets, 11 weeks, covers 46.7%
- **O3_total**: ROI -11.0% [-26.0%, +2.3%] p=0.9431, 103 bets, 11 weeks, covers 46.6%
- **C1_spread_vs_close**: -0.286 [-1.295, +0.935] p=0.6855 n=163
- **C3_spread_vs_close**: ROI -19.7% [-39.6%, -0.5%] p=0.9761, 100 bets, 11 weeks, covers 41.8%
- **C1_total_vs_close**: -0.374 [-1.590, +0.774] p=0.7454 n=163
- **C3_total_vs_close**: ROI -8.0% [-22.3%, +7.0%] p=0.8505, 110 bets, 11 weeks, covers 48.2%
- **S_price_spread**: ROI -10.4% [-31.2%, +9.9%] p=0.8424, 109 bets, 11 weeks, covers 46.7%
- **S_samesource_spread**: ROI -8.1% [-42.0%, +27.3%] p=0.6648, 54 bets, 10 weeks, covers 48.1%
- **S_price_total**: ROI -11.1% [-25.9%, +2.1%] p=0.9474, 103 bets, 11 weeks, covers 46.6%
- **S_samesource_total**: ROI -3.0% [-25.9%, +18.5%] p=0.5957, 61 bets, 11 weeks, covers 50.8%
- spread MAE vs result (n 163): sim 9.726, open 9.175, close 9.120; mean CLV toward O3 side 0.26605504587155965
- totals (n 163): mean sim 44.29, open 45.36, close 45.02, actual 45.90; MAE sim 11.015, open 10.706, close 10.390
- O3 spread by threshold: 0.5: 143 bets, cover 48.9%, ROI -6.4%; 1.0: 126 bets, cover 48.4%, ROI -7.4%; 1.5: 109 bets, cover 46.7%, ROI -10.5%; 2.0: 79 bets, cover 45.3%, ROI -12.8%; 3.0: 56 bets, cover 46.2%, ROI -11.0%
- O3 total by threshold: 0.5: 145 bets, cover 45.5%, ROI -13.1%; 1.0: 122 bets, cover 46.7%, ROI -10.8%; 1.5: 103 bets, cover 46.6%, ROI -11.0%; 2.0: 82 bets, cover 50.0%, ROI -4.5%; 3.0: 54 bets, cover 55.6%, ROI +6.1%

### G2 (information-matched, descriptive)

- **O1_spread**: +0.018 [-1.075, +1.232] p=0.4968 n=163
- **O1_total**: -0.267 [-1.377, +0.689] p=0.6886 n=163
- **O2_spread**: +0.043 [-0.013, +0.087] p=0.0577 n=163
- **O2_total**: -0.069 [-0.135, -0.012] p=0.9921 n=163
- **O3_spread**: ROI -4.4% [-24.8%, +14.4%] p=0.6731, 98 bets, 11 weeks, covers 50.0%
- **O3_total**: ROI -10.1% [-22.9%, +2.2%] p=0.9417, 104 bets, 11 weeks, covers 47.1%
- **C1_spread_vs_close**: -0.151 [-1.196, +1.008] p=0.6124 n=163
- **C3_spread_vs_close**: ROI -20.7% [-43.1%, -0.9%] p=0.9809, 106 bets, 11 weeks, covers 41.3%
- **C1_total_vs_close**: -0.744 [-2.000, +0.364] p=0.9095 n=163
- **C3_total_vs_close**: ROI -10.5% [-25.0%, +4.0%] p=0.9148, 113 bets, 11 weeks, covers 46.9%
- **S_price_spread**: ROI -4.3% [-24.6%, +14.7%] p=0.6695, 98 bets, 11 weeks, covers 50.0%
- **S_samesource_spread**: ROI +6.8% [-27.0%, +39.1%] p=0.3537, 51 bets, 10 weeks, covers 56.0%
- **S_price_total**: ROI -10.1% [-22.9%, +2.1%] p=0.9445, 104 bets, 11 weeks, covers 47.1%
- **S_samesource_total**: ROI +0.5% [-20.1%, +25.0%] p=0.4949, 57 bets, 11 weeks, covers 52.6%
- spread MAE vs result (n 163): sim 9.747, open 9.175, close 9.120; mean CLV toward O3 side 0.16326530612244897
- totals (n 163): mean sim 44.18, open 45.36, close 45.02, actual 45.90; MAE sim 11.089, open 10.706, close 10.390
- O3 spread by threshold: 0.5: 141 bets, cover 49.6%, ROI -5.0%; 1.0: 125 bets, cover 47.5%, ROI -8.9%; 1.5: 98 bets, cover 50.0%, ROI -4.4%; 2.0: 78 bets, cover 49.3%, ROI -5.6%; 3.0: 53 bets, cover 42.0%, ROI -18.7%
- O3 total by threshold: 0.5: 139 bets, cover 46.0%, ROI -12.1%; 1.0: 117 bets, cover 47.0%, ROI -10.3%; 1.5: 104 bets, cover 47.1%, ROI -10.1%; 2.0: 87 bets, cover 48.3%, ROI -7.8%; 3.0: 57 bets, cover 50.9%, ROI -2.9%

## pooled (675 games)

### G3 (primary, registered family)

- **O1_spread**: +0.209 [-0.219, +0.641] p=0.1756 n=662
- **O1_total**: -0.223 [-0.754, +0.305] p=0.7876 n=662
- **O2_spread**: +0.076 [+0.033, +0.118] p=0.0003 n=662
- **O2_total**: +0.064 [+0.018, +0.107] p=0.0035 n=662
- **O3_spread**: ROI -4.0% [-13.1%, +5.3%] p=0.8030, 454 bets, 44 weeks, covers 50.2%
- **O3_total**: ROI -15.5% [-23.3%, -8.2%] p=1.0000, 399 bets, 44 weeks, covers 44.2%
- **C1_spread_vs_close**: -0.084 [-0.534, +0.380] p=0.6435 n=662
- **C3_spread_vs_close**: ROI -7.5% [-16.6%, +1.9%] p=0.9420, 437 bets, 44 weeks, covers 48.4%
- **C1_total_vs_close**: -0.371 [-0.893, +0.161] p=0.9134 n=662
- **C3_total_vs_close**: ROI -12.0% [-20.0%, -3.6%] p=0.9979, 398 bets, 44 weeks, covers 46.1%
- **S_price_spread**: ROI -3.9% [-13.0%, +5.4%] p=0.7951, 454 bets, 44 weeks, covers 50.2%
- **S_samesource_spread**: ROI -5.2% [-22.0%, +13.4%] p=0.7072, 140 bets, 32 weeks, covers 49.6%
- **S_price_total**: ROI -15.7% [-23.3%, -8.4%] p=1.0000, 399 bets, 44 weeks, covers 44.2%
- **S_samesource_total**: ROI -6.8% [-23.0%, +10.0%] p=0.7818, 129 bets, 30 weeks, covers 48.8%
- spread MAE vs result (n 662): sim 10.222, open 9.807, close 9.674; mean CLV toward O3 side 0.31167400881057267
- totals (n 662): mean sim 44.39, open 44.89, close 44.65, actual 46.00; MAE sim 10.423, open 10.131, close 10.073
- O3 spread by threshold: 0.5: 590 bets, cover 51.0%, ROI -2.7%; 1.0: 525 bets, cover 49.8%, ROI -4.8%; 1.5: 454 bets, cover 50.2%, ROI -4.0%; 2.0: 364 bets, cover 50.7%, ROI -3.1%; 3.0: 262 bets, cover 48.0%, ROI -8.0%
- O3 total by threshold: 0.5: 578 bets, cover 46.3%, ROI -11.5%; 1.0: 491 bets, cover 46.4%, ROI -11.3%; 1.5: 399 bets, cover 44.2%, ROI -15.5%; 2.0: 316 bets, cover 47.5%, ROI -9.4%; 3.0: 178 bets, cover 50.6%, ROI -3.5%

### G2 (information-matched, descriptive)

- **O1_spread**: -0.125 [-0.569, +0.344] p=0.7017 n=662
- **O1_total**: -0.278 [-0.796, +0.250] p=0.8455 n=662
- **O2_spread**: +0.029 [-0.012, +0.070] p=0.0862 n=662
- **O2_total**: +0.038 [-0.005, +0.079] p=0.0396 n=662
- **O3_spread**: ROI -5.7% [-14.3%, +3.0%] p=0.9030, 438 bets, 44 weeks, covers 49.3%
- **O3_total**: ROI -11.6% [-20.1%, -3.6%] p=0.9977, 418 bets, 44 weeks, covers 46.2%
- **C1_spread_vs_close**: -0.278 [-0.704, +0.171] p=0.8909 n=662
- **C3_spread_vs_close**: ROI -10.7% [-18.9%, -2.5%] p=0.9952, 443 bets, 44 weeks, covers 46.7%
- **C1_total_vs_close**: -0.370 [-0.882, +0.152] p=0.9169 n=662
- **C3_total_vs_close**: ROI -7.8% [-16.5%, +0.8%] p=0.9638, 409 bets, 44 weeks, covers 48.3%
- **S_price_spread**: ROI -5.6% [-14.2%, +3.2%] p=0.8972, 438 bets, 44 weeks, covers 49.3%
- **S_samesource_spread**: ROI -1.5% [-18.9%, +16.3%] p=0.5643, 128 bets, 32 weeks, covers 51.6%
- **S_price_total**: ROI -11.7% [-20.3%, -3.8%] p=0.9979, 418 bets, 44 weeks, covers 46.2%
- **S_samesource_total**: ROI -6.7% [-21.1%, +9.4%] p=0.8012, 130 bets, 32 weeks, covers 48.8%
- spread MAE vs result (n 662): sim 10.345, open 9.807, close 9.674; mean CLV toward O3 side 0.1735159817351598
- totals (n 662): mean sim 44.18, open 44.89, close 44.65, actual 46.00; MAE sim 10.458, open 10.131, close 10.073
- O3 spread by threshold: 0.5: 581 bets, cover 49.4%, ROI -5.6%; 1.0: 513 bets, cover 49.1%, ROI -6.1%; 1.5: 438 bets, cover 49.3%, ROI -5.7%; 2.0: 361 bets, cover 50.0%, ROI -4.5%; 3.0: 258 bets, cover 43.4%, ROI -16.6%
- O3 total by threshold: 0.5: 585 bets, cover 45.9%, ROI -12.2%; 1.0: 491 bets, cover 46.1%, ROI -11.9%; 1.5: 418 bets, cover 46.2%, ROI -11.6%; 2.0: 335 bets, cover 46.4%, ROI -11.4%; 3.0: 197 bets, cover 50.3%, ROI -4.1%

