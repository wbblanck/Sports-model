# Week-1 term: results (2026-12-17; registration `docs/week1_term_preregistration.md`, amendments 1-2)

Confirm run once on 2022-2025 week 1 with the frozen explore coefficients. Numbers are from `data/backtests/week1_explore.json`, `week1_confirm.json`, `week1_desc2026.json` (pinned cache `nflverse_cache_2026-12-10`, hashes verified before the run). Change = adjusted minus fair, so negative means a smaller error. Intervals are 95% game-level paired bootstrap (4,000 resamples, seed 7).

## Primary (registered)
| | n | fair MAE | adjusted MAE | MAE change | 95% interval | two-sided p (Holm family of 1) |
|---|---|---|---|---|---|---|
| Bundle (W1a + W1b), explore coefficients a = -3.041 (SE 2.195), b = -0.017 (SE 0.565) | 64 | 9.123 | 9.074 | -0.048 | -0.763 to +0.656 | 0.918 |

The interval includes zero, so by the registered rule the result is **inconclusive**. It is not a pass.

## Descriptive (all reported, none dropped)
- **Games:** 64 in 2022-2025 (16 per season), 79 in explore. An earlier message of mine and the power step used 65 confirm games; the correct count is 64. The smallest detectable MAE change at 80% power is 1.05 points with 64 games (explore in-sample SD 3.003, 2.8 x SD / sqrt(64)), against 1.04 stated earlier.
- **Squared error:** RMSE 12.289 fair vs 12.226 adjusted; MSE change -1.535 (interval -19.065 to +17.087).
- **Pieces alone (each refit on explore):** W1a alone a = -3.079: MAE change -0.051 (-0.765 to +0.654). W1b alone b = -0.487: MAE change +0.055 (-0.331 to +0.442).
- **Fit without 2020:** a = -3.057, b = -0.384: confirm MAE change +0.161 (-0.742 to +1.061).
- **By season (bundle MAE change, 16 games each):** 2022 -0.054 (-1.555 to +1.466); 2023 -1.156 (-2.335 to +0.374); 2024 +0.497 (-0.916 to +1.817); 2025 +0.519 (-0.839 to +1.787).
- **Fair margin in 2022-2025 week 1:** mean residual (actual minus fair) -1.587, MAE 9.123. nflverse closing spread MAE on the same games 8.820. Mean absolute gap between the closing spread and the fair margin 2.928, and between the closing spread and the adjusted margin 3.371.
- **Expanding window (fit on all earlier week-1 games from 2017, score each season 2019-2025, 112 games):** pooled MAE change +0.177 (-0.442 to +0.808); RMSE 13.382 fair vs 13.616 adjusted. Coefficients a by season: -0.25, -2.41, -2.49, -3.04, -2.90, -3.52, -3.72 (2019 to 2025).
- **Market target (explore, closing spread minus fair on the same terms):** a = -0.926 (SE 0.482), b = 0.189 (SE 0.124).
- **2026 week 1 (descriptive, 16 games):** fair MAE 12.102, adjusted 12.482, change +0.380 (-0.976 to +1.728); closing spread MAE 11.281; mean residual -1.364.

## Limits stated in the registration
One week per season gives 64 confirm games; the interval width reflects that. The G2 configuration only. No bets, no ROI. Nothing here changes the engine, the held-out check or any tracker. Whether a week-1 term enters the simulator is Will's decision.
