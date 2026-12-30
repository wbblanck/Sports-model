# Target depth and red-zone work in the player-prop forecasts

Rules: `docs/props_newinputs_preregistration.md`. Research only; no engine, tracker or dashboard changed.

**Not included:** TabICLv2, tabpfn_v2, tft_v1, c1, c2, c3, c6, r_tft, r_lgbm_tft, and T-props-1 outside its four frozen markets (passing attempts and yards, rushing attempts and yards).

**Accepted (2024-2025 average below zero): 26 of 39 models.** A negative change means better forecasts.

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
| T-props-1 | -0.020% | 54% | -0.305% to +0.254% | 6,348 | +0.384% | not run | yes |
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
| T-props-2 | +0.106% | 7% | -0.036% to +0.250% | 31,506 | +0.303% | not run | no |
| B-G | +0.351% | 0% | +0.169% to +0.539% | 33,790 | +0.342% | +0.360% | no |
| B-1.2 | +0.376% | 0% | +0.133% to +0.634% | 32,653 | +0.606% | +0.551% | no |
| B-1.1 | +0.388% | 0% | +0.204% to +0.578% | 33,790 | +0.357% | +0.382% | no |
| TabFM | +0.473% | 2% | +0.028% to +0.940% | 31,506 | +0.753% | not run | no |

## Read this with the table (added after a fresh review)

- The changes are small: the best is -0.199% of the score. Only 3 models have a 95% range wholly below zero (R-props-1, xgb_huber_oa, xgb_v3_huber_35).
- 13 of the 26 accepted models did not improve on 2022-2023.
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

## Found by the review of the TabPFN and side results

- T-props-2 first ran with its frozen inputs rounded to single precision in the run with the columns and not in the saved run without them, in six markets. Precision alone moves TabPFN. Those six were rerun at the frozen precision; the figures here are the rerun.
- A departure from the rules: anytime/count touchdowns, passing + rushing yards and rushing + receiving yards are built from two volumes, and each appended the 22 columns, so these three got them twice (44). Not rerun. Leaving the three markets out of the average, 30 of 39 models improve (verdict differs for xgb_v1 -0.019%, blend_rxe3 -0.022%, w6 -0.101%, stack_v2 -0.051%).
- Engine B simulations give different draws on more than one processor thread. Saved scores and side chances were made on one thread and match each other row for row.

## T-props-2 and T-props-1 by market, 2024-2025

| model | market | without | with | change |
|---|---|---|---|---|
| T-props-2 | long_cmp | 8.0450 | 8.0244 | -0.256% |
| T-props-2 | long_rec | 6.7003 | 6.7059 | +0.084% |
| T-props-2 | long_rush | 5.5716 | 5.5798 | +0.147% |
| T-props-2 | pass_att | 5.2631 | 5.2432 | -0.377% |
| T-props-2 | pass_cmp | 3.6737 | 3.6802 | +0.177% |
| T-props-2 | pass_int | 0.4249 | 0.4318 | +1.626% |
| T-props-2 | pass_rush_yds | 48.9230 | 49.1418 | +0.447% |
| T-props-2 | pass_td | 0.6617 | 0.6583 | -0.513% |
| T-props-2 | pass_yds | 44.1231 | 44.0873 | -0.081% |
| T-props-2 | rec | 1.2194 | 1.2166 | -0.230% |
| T-props-2 | rec_yds | 15.9944 | 16.0264 | +0.200% |
| T-props-2 | rush_att | 2.6850 | 2.6871 | +0.078% |
| T-props-2 | rush_rec_yds | 22.9757 | 23.1295 | +0.669% |
| T-props-2 | rush_yds | 16.6642 | 16.6860 | +0.131% |
| T-props-2 | tds | 0.5929 | 0.5899 | -0.515% |
| T-props-1 | pass_att | 4.8437 | 4.8490 | +0.109% |
| T-props-1 | pass_yds | 41.5262 | 41.2716 | -0.613% |
| T-props-1 | rush_att | 2.6012 | 2.6045 | +0.128% |
| T-props-1 | rush_yds | 16.3354 | 16.3840 | +0.298% |

## By market, 2024-2025 (descriptive; not picked from)

| market | models that improve | median change | best change | worst change |
|---|---|---|---|---|
| long_cmp | 12 of 38 | +0.112% | -0.548% (xgb_huber_oa) | +0.784% (win10) |
| long_rec | 12 of 38 | +0.033% | -0.091% (oa_mkt) | +0.517% (TabFM) |
| long_rush | 15 of 38 | +0.075% | -0.443% (TabFM) | +0.278% (xgb_v3) |
| pass_att | 25 of 39 | -0.072% | -0.473% (w6) | +0.965% (TabFM) |
| pass_cmp | 21 of 38 | -0.033% | -0.649% (w6) | +1.009% (TabFM) |
| pass_int | 24 of 38 | -0.100% | -0.314% (xgb_v3) | +3.598% (TabFM) |
| pass_rush_yds | 7 of 38 | +0.290% | -0.311% (B-1.2) | +1.597% (TabFM) |
| pass_td | 20 of 38 | -0.006% | -0.741% (TabFM) | +0.725% (CatBoost) |
| pass_yds | 28 of 39 | -0.173% | -2.470% (R-props-1) | +0.548% (ridge_v2_open) |
| rec | 37 of 38 | -0.420% | -0.630% (xgb_v1) | +0.116% (TabFM) |
| rec_yds | 3 of 38 | +0.048% | -0.005% (bias2) | +0.893% (TabFM) |
| rush_att | 15 of 39 | +0.030% | -0.432% (TabFM) | +0.662% (B-1.2) |
| rush_rec_yds | 16 of 38 | +0.132% | -0.911% (CatBoost) | +0.927% (w6) |
| rush_yds | 27 of 39 | -0.053% | -0.755% (R-props-1) | +0.459% (B-1.1) |
| tds | 34 of 38 | -0.095% | -0.515% (T-props-2) | +1.364% (TabFM) |

## Picking the side of DraftKings' line, 2024-2025 (amendment 1)

Over if the model puts the chance of over above 50%, otherwise under. No price is read, so this says nothing by itself about money. T-props-1 covers 4 markets and the rest cover 11. Models do not all have the same lines (B-1.2, TabFM, T-props-2 and T-props-1 have fewer), so compare a model with itself, not one model with another.

**Share of winning picks goes up: 19 of 39 models.** With the columns, 0 of 39 beat always taking the under on the same lines.

| model | lines | without | with | change (points) | chance it helps | 95% range | always under |
|---|---|---|---|---|---|---|---|
| TabFM | 15,926 | 51.09% | 51.76% | +0.67 | 99% | +0.10 to +1.23 | 52.42% |
| ridge_v3 | 16,984 | 51.79% | 52.04% | +0.25 | 87% | -0.18 to +0.68 | 52.72% |
| oa_mkt | 16,984 | 51.51% | 51.75% | +0.24 | 89% | -0.13 to +0.62 | 52.72% |
| wins | 16,984 | 51.81% | 52.05% | +0.24 | 84% | -0.24 to +0.70 | 52.72% |
| stack_eq_v2 | 16,984 | 51.82% | 52.01% | +0.19 | 93% | -0.06 to +0.45 | 52.72% |
| mkt | 16,984 | 51.55% | 51.72% | +0.16 | 77% | -0.28 to +0.58 | 52.72% |
| T-props-2 | 15,926 | 50.75% | 50.90% | +0.16 | 82% | -0.17 to +0.49 | 52.42% |
| ridge_v3_int | 16,984 | 51.78% | 51.88% | +0.11 | 67% | -0.35 to +0.55 | 52.72% |
| blend_rx2 | 16,984 | 51.76% | 51.83% | +0.07 | 62% | -0.36 to +0.49 | 52.72% |
| oa | 16,984 | 51.87% | 51.94% | +0.07 | 63% | -0.31 to +0.47 | 52.72% |
| ridge_v2 | 16,984 | 51.73% | 51.79% | +0.06 | 62% | -0.32 to +0.46 | 52.72% |
| c5 | 16,984 | 51.60% | 51.66% | +0.06 | 62% | -0.29 to +0.39 | 52.72% |
| xgb_v2 | 16,984 | 51.51% | 51.57% | +0.06 | 61% | -0.31 to +0.42 | 52.72% |
| blend_oa | 16,984 | 51.84% | 51.89% | +0.05 | 59% | -0.35 to +0.43 | 52.72% |
| ridge_v1 | 16,984 | 51.65% | 51.70% | +0.04 | 55% | -0.49 to +0.57 | 52.72% |
| xgb_v1 | 16,984 | 51.46% | 51.48% | +0.02 | 53% | -0.40 to +0.44 | 52.72% |
| ridge_v2_open | 16,984 | 51.81% | 51.83% | +0.02 | 54% | -0.34 to +0.39 | 52.72% |
| T-props-1 | 5,154 | 52.29% | 52.31% | +0.02 | 52% | -0.57 to +0.61 | 52.66% |
| win10 | 16,984 | 51.94% | 51.96% | +0.02 | 52% | -0.46 to +0.51 | 52.72% |
| B-G | 16,984 | 52.38% | 52.38% | -0.01 | 48% | -0.35 to +0.35 | 52.72% |
| bias2 | 16,984 | 51.99% | 51.98% | -0.01 | 47% | -0.55 to +0.54 | 52.72% |
| CatBoost | 16,984 | 52.52% | 52.50% | -0.02 | 46% | -0.34 to +0.30 | 52.72% |
| stack_v2 | 16,984 | 51.97% | 51.95% | -0.02 | 43% | -0.31 to +0.27 | 52.72% |
| lgbm | 16,984 | 51.46% | 51.43% | -0.03 | 42% | -0.34 to +0.26 | 52.72% |
| xgb_v3 | 16,984 | 51.58% | 51.55% | -0.04 | 43% | -0.49 to +0.41 | 52.72% |
| blend_rx | 16,984 | 51.98% | 51.91% | -0.06 | 37% | -0.45 to +0.32 | 52.72% |
| xgb_v3_shallow | 16,984 | 51.52% | 51.42% | -0.10 | 27% | -0.43 to +0.23 | 52.72% |
| B-1.2 | 16,097 | 51.67% | 51.56% | -0.11 | 30% | -0.55 to +0.29 | 52.51% |
| R-props-1 | 16,984 | 52.47% | 52.35% | -0.12 | 26% | -0.47 to +0.23 | 52.72% |
| xgb_v3_huber_35 | 16,984 | 51.73% | 51.60% | -0.13 | 25% | -0.53 to +0.28 | 52.72% |
| xgb_huber_oa | 16,984 | 51.67% | 51.53% | -0.14 | 26% | -0.57 to +0.28 | 52.72% |
| c4 | 16,984 | 51.70% | 51.55% | -0.15 | 22% | -0.53 to +0.24 | 52.72% |
| w6 | 16,984 | 51.83% | 51.68% | -0.15 | 25% | -0.58 to +0.29 | 52.72% |
| B-1.1 | 16,984 | 52.48% | 52.33% | -0.15 | 22% | -0.53 to +0.26 | 52.72% |
| blend_rxe3 | 16,984 | 52.05% | 51.88% | -0.17 | 12% | -0.47 to +0.11 | 52.72% |
| blend_rx3 | 16,984 | 52.01% | 51.80% | -0.21 | 14% | -0.58 to +0.17 | 52.72% |
| r_lgbm | 16,984 | 51.78% | 51.54% | -0.24 | 10% | -0.61 to +0.13 | 52.72% |
| xgb_v3_huber | 16,984 | 51.79% | 51.45% | -0.34 | 6% | -0.77 to +0.09 | 52.72% |
| xgb_v3_deep | 16,984 | 52.24% | 51.81% | -0.44 | 6% | -1.05 to +0.10 | 52.72% |

### By market (descriptive; not picked from)

| market | models that go up | median change (points) | highest share with the columns | always under |
|---|---|---|---|---|
| pass_att | 25 of 39 | +0.21 | 53.9% (B-1.1, 958 lines) | 52.0% |
| pass_cmp | 21 of 38 | +0.26 | 52.8% (CatBoost, 956 lines) | 51.3% |
| pass_int | 13 of 38 | -0.58 | 56.8% (ridge_v1, 950 lines) | 52.4% |
| pass_rush_yds | 15 of 38 | -0.18 | 55.5% (xgb_v3, 281 lines) | 53.4% |
| pass_td | 19 of 38 | +0.12 | 54.2% (c4, 837 lines) | 49.3% |
| pass_yds | 25 of 39 | +0.51 | 52.7% (B-G, 973 lines) | 50.1% |
| rec | 19 of 38 | +0.01 | 53.8% (R-props-1, 4,034 lines) | 54.0% |
| rec_yds | 17 of 38 | -0.05 | 51.8% (R-props-1, 4,126 lines) | 52.6% |
| rush_att | 19 of 39 | +0.00 | 55.6% (B-G, 1,456 lines) | 54.8% |
| rush_rec_yds | 18 of 38 | -0.15 | 54.2% (xgb_v3_deep, 646 lines) | 52.6% |
| rush_yds | 9 of 39 | -0.23 | 53.1% (blend_rxe3, 1,767 lines) | 52.7% |

## Footnotes

- Holm correction across the 39 models at 5%: xgb_huber_oa, B-G, B-1.1 (two-sided p; either direction).
- Reruns without the columns against the saved 2024-2025 scores: 524 of 532 model-markets match row for row and the largest gap in a mean score is 0.017%, so the committed reproduction check is not met exactly. B-1.1 passing attempts and yards and six B-1.2 markets have no saved score to compare with. TabFM and T-props-2 were not rerun without the columns: their saved forecasts are used, and their old inputs in the new run are the saved values. T-props-1 was run both ways here; without the columns its 2024-2025 means against its own confirm run are pass_att 4.8437 (recorded 4.8437), pass_yds 41.5262 (recorded 41.5262), rush_att 2.6012 (recorded 2.6011), rush_yds 16.3354 (recorded 16.3355).
- Each market's figures are in `data/backtests/props_newinputs.json`.
