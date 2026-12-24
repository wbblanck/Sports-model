# Target depth and red-zone work in the player-prop forecasts

Rules: `docs/props_newinputs_preregistration.md`. Research only; no engine, tracker or dashboard changed.

**Not included:** the rest of the second run (TabICLv2, T-props-1, T-props-2, tabpfn_v2, tft_v1, c1, c2, c3, c6, r_tft, r_lgbm_tft).

**Accepted (2024-2025 average below zero): 25 of 37 models.** A negative change means better forecasts.

| model | change in score, 2024-25 | chance it helps | 95% range | rows | 2022-23 | shuffled columns, 2024-25 | accepted |
|---|---|---|---|---|---|---|---|
| R-props-1 | -0.199% | 98% | -0.381% to -0.020% | 33,790 | -0.083% | +0.121% | yes |
| xgb_huber_oa | -0.164% | 100% | -0.267% to -0.068% | 33,790 | -0.084% | -0.082% | yes |
| xgb_v3_huber_35 | -0.094% | 99% | -0.184% to -0.010% | 33,790 | +0.011% | -0.036% | yes |
| ridge_v2 | -0.075% | 82% | -0.234% to +0.080% | 33,790 | +0.072% | +0.140% | yes |
| blend_rx3 | -0.055% | 84% | -0.164% to +0.054% | 33,790 | -0.016% | +0.004% | yes |
| c5 | -0.055% | 88% | -0.145% to +0.034% | 33,790 | -0.022% | -0.003% | yes |
| blend_oa | -0.054% | 83% | -0.164% to +0.055% | 33,790 | +0.031% | +0.057% | yes |
| mkt | -0.049% | 73% | -0.210% to +0.112% | 33,790 | -0.000% | +0.143% | yes |
| xgb_v3_deep | -0.043% | 69% | -0.208% to +0.119% | 33,790 | -0.047% | +0.000% | yes |
| ridge_v1 | -0.042% | 68% | -0.214% to +0.131% | 33,790 | +0.049% | +0.191% | yes |
| lgbm | -0.042% | 87% | -0.115% to +0.029% | 33,790 | -0.052% | -0.001% | yes |
| bias2 | -0.039% | 69% | -0.200% to +0.117% | 33,790 | -0.019% | +0.113% | yes |
| xgb_v3_shallow | -0.039% | 74% | -0.157% to +0.074% | 33,790 | +0.005% | +0.014% | yes |
| c4 | -0.039% | 78% | -0.139% to +0.056% | 33,790 | +0.021% | +0.013% | yes |
| xgb_v3_huber | -0.035% | 76% | -0.133% to +0.061% | 33,790 | +0.005% | -0.008% | yes |
| wins | -0.032% | 65% | -0.191% to +0.125% | 33,790 | +0.038% | +0.162% | yes |
| xgb_v3 | -0.028% | 66% | -0.152% to +0.090% | 33,790 | -0.060% | -0.025% | yes |
| r_lgbm | -0.024% | 69% | -0.114% to +0.068% | 33,790 | -0.018% | +0.083% | yes |
| blend_rx2 | -0.023% | 66% | -0.130% to +0.090% | 33,790 | -0.002% | +0.048% | yes |
| ridge_v3 | -0.021% | 60% | -0.181% to +0.136% | 33,790 | +0.012% | +0.154% | yes |
| ridge_v3_int | -0.016% | 58% | -0.175% to +0.135% | 33,790 | +0.000% | +0.109% | yes |
| oa_mkt | -0.013% | 57% | -0.157% to +0.133% | 33,790 | +0.065% | +0.157% | yes |
| blend_rx | -0.009% | 56% | -0.127% to +0.107% | 33,790 | -0.003% | +0.025% | yes |
| xgb_v2 | -0.003% | 52% | -0.108% to +0.110% | 33,790 | -0.081% | +0.044% | yes |
| oa | -0.002% | 51% | -0.144% to +0.141% | 33,790 | +0.050% | +0.254% | yes |
| xgb_v1 | +0.006% | 46% | -0.112% to +0.128% | 33,790 | -0.026% | +0.012% | no |
| stack_eq_v2 | +0.011% | 35% | -0.044% to +0.069% | 33,790 | +0.028% | +0.017% | no |
| blend_rxe3 | +0.012% | 40% | -0.085% to +0.108% | 33,790 | +0.020% | -0.003% | no |
| win10 | +0.018% | 40% | -0.124% to +0.159% | 33,790 | +0.010% | +0.123% | no |
| w6 | +0.025% | 37% | -0.133% to +0.180% | 33,790 | -0.145% | +0.073% | no |
| stack_v2 | +0.028% | 24% | -0.055% to +0.108% | 33,790 | -0.009% | +0.013% | no |
| ridge_v2_open | +0.076% | 17% | -0.082% to +0.237% | 33,790 | +0.125% | +0.207% | no |
| CatBoost | +0.097% | 10% | -0.051% to +0.246% | 33,790 | +0.052% | not run | no |
| B-G | +0.351% | 0% | +0.169% to +0.539% | 33,790 | +0.342% | +0.360% | no |
| B-1.2 | +0.376% | 0% | +0.133% to +0.634% | 32,653 | +0.606% | +0.551% | no |
| B-1.1 | +0.388% | 0% | +0.204% to +0.578% | 33,790 | +0.357% | +0.382% | no |
| TabFM | +0.473% | 2% | +0.028% to +0.940% | 31,506 | +0.753% | not run | no |

## Read this with the table (added after a fresh review)

- The changes are small: the best is -0.199% of the score. Only 3 models have a 95% range wholly below zero (R-props-1, xgb_huber_oa, xgb_v3_huber_35).
- 12 of the 25 accepted models did not improve on 2022-2023.
- The models share parts (the blends are built from the others), so the count of accepted models is not a count of separate confirmations.
- Real columns beat shuffled ones in 32 of 35 models, so they carry some information. For many models the cost of 22 more columns eats most of it. TabFM has no shuffled control.
- R-props-1: on passing yards and rushing yards its gain comes from the spread it puts around a forecast changing (the added columns make it choose a stronger penalty), while its point forecasts got slightly worse there (the reviewer's check, not pre-registered). Across all 15 markets shuffled columns move it +0.121%.

## Real columns against shuffled ones, 2024-2025 (added after review; descriptive)

| model | change | chance the real ones help | 95% range |
|---|---|---|---|
| R-props-1 | -0.319% | 100% | -0.536% to -0.095% |
| oa | -0.254% | 100% | -0.426% to -0.083% |
| ridge_v1 | -0.232% | 99% | -0.410% to -0.050% |
| ridge_v2 | -0.214% | 99% | -0.390% to -0.036% |
| wins | -0.193% | 99% | -0.364% to -0.025% |
| mkt | -0.191% | 98% | -0.370% to -0.009% |
| ridge_v3 | -0.174% | 98% | -0.337% to -0.010% |
| B-1.2 | -0.171% | 76% | -0.621% to +0.285% |
| oa_mkt | -0.170% | 97% | -0.342% to +0.001% |
| bias2 | -0.152% | 95% | -0.332% to +0.029% |
| ridge_v2_open | -0.130% | 92% | -0.307% to +0.054% |
| ridge_v3_int | -0.125% | 94% | -0.286% to +0.036% |
| blend_oa | -0.110% | 97% | -0.225% to +0.006% |
| r_lgbm | -0.106% | 98% | -0.210% to -0.005% |
| win10 | -0.104% | 88% | -0.285% to +0.071% |
| xgb_huber_oa | -0.082% | 97% | -0.166% to +0.001% |
| blend_rx2 | -0.071% | 92% | -0.170% to +0.028% |
| blend_rx3 | -0.059% | 83% | -0.180% to +0.065% |
| xgb_v3_huber_35 | -0.057% | 94% | -0.132% to +0.015% |
| xgb_v3_shallow | -0.053% | 82% | -0.162% to +0.057% |
| c4 | -0.052% | 85% | -0.147% to +0.041% |
| c5 | -0.052% | 85% | -0.145% to +0.044% |
| xgb_v2 | -0.047% | 83% | -0.142% to +0.048% |
| w6 | -0.047% | 68% | -0.233% to +0.148% |
| xgb_v3_deep | -0.043% | 76% | -0.161% to +0.076% |
| lgbm | -0.041% | 83% | -0.122% to +0.040% |
| blend_rx | -0.034% | 72% | -0.148% to +0.077% |
| xgb_v3_huber | -0.028% | 74% | -0.111% to +0.056% |
| B-G | -0.008% | 51% | -0.257% to +0.242% |
| stack_eq_v2 | -0.006% | 57% | -0.063% to +0.050% |
| xgb_v1 | -0.006% | 53% | -0.115% to +0.106% |
| xgb_v3 | -0.003% | 51% | -0.117% to +0.113% |
| B-1.1 | +0.008% | 47% | -0.269% to +0.284% |
| stack_v2 | +0.015% | 37% | -0.076% to +0.106% |
| blend_rxe3 | +0.016% | 38% | -0.082% to +0.112% |

## By market, 2024-2025 (descriptive; not picked from)

| market | models that improve | median change | best change | worst change |
|---|---|---|---|---|
| long_cmp | 11 of 37 | +0.126% | -0.548% (xgb_huber_oa) | +0.784% (win10) |
| long_rec | 12 of 37 | +0.033% | -0.091% (oa_mkt) | +0.517% (TabFM) |
| long_rush | 15 of 37 | +0.052% | -0.443% (TabFM) | +0.278% (xgb_v3) |
| pass_att | 24 of 37 | -0.072% | -0.473% (w6) | +0.965% (TabFM) |
| pass_cmp | 21 of 37 | -0.037% | -0.649% (w6) | +1.009% (TabFM) |
| pass_int | 24 of 37 | -0.113% | -0.314% (xgb_v3) | +3.598% (TabFM) |
| pass_rush_yds | 7 of 37 | +0.284% | -0.311% (B-1.2) | +1.597% (TabFM) |
| pass_td | 19 of 37 | -0.000% | -0.741% (TabFM) | +0.725% (CatBoost) |
| pass_yds | 26 of 37 | -0.173% | -2.470% (R-props-1) | +0.548% (ridge_v2_open) |
| rec | 36 of 37 | -0.420% | -0.630% (xgb_v1) | +0.116% (TabFM) |
| rec_yds | 3 of 37 | +0.046% | -0.005% (bias2) | +0.893% (TabFM) |
| rush_att | 15 of 37 | +0.029% | -0.432% (TabFM) | +0.662% (B-1.2) |
| rush_rec_yds | 16 of 37 | +0.114% | -0.911% (CatBoost) | +0.927% (w6) |
| rush_yds | 27 of 37 | -0.060% | -0.755% (R-props-1) | +0.459% (B-1.1) |
| tds | 33 of 37 | -0.092% | -0.300% (win10) | +1.364% (TabFM) |

## Footnotes

- Holm correction across the 37 models at 5%: xgb_huber_oa, B-G, B-1.1 (two-sided p; either direction).
- Reruns without the columns against the saved 2024-2025 scores: 524 of 532 model-markets match row for row and the largest gap in a mean score is 0.017%, so the committed reproduction check is not met exactly. 8 model-markets have no saved score to compare with. For every model except TabFM both arms are refit by the same code on today's feature tables. TabFM was not rerun without the columns: its saved forecasts are used, and its old inputs in the new run were set to the saved values.
- Each market's figures are in `data/backtests/props_newinputs.json`.
