# Anytime touchdown for the audit's models (added 2026-12-23)

**Why.** The audit dropped every price without a "no" side, because its fair price needs both sides. So no model was tested on anytime touchdown, although two or more books posted a "yes" price for 5,737 player-games in 2023
(from week 4), 856 in 2024, 4,033 in 2025 and 487 in 2026. `methodology_v1.md` lists the market under "no second price"; for the yes side that is wrong. Will asked why it was left out, and said: "What matters for anytime TD
is predicting accurately on the yes's." The locked audit files, results and rules F1, F2 and F4 are not changed by this addition.

## Part 1: models and forecasts (written before any score or return of these forecasts was looked at)

Each model gives one number per player-game: the chance of one or more touchdowns (rushing, receiving, special teams, recovered fumble in the end zone, as the audit's tables count them). `scripts/edge_td.py` runs the audit's own
programs, unchanged, on this one stat. Fits and settings are the audit's: Market Hawk models refitted before every season on earlier seasons only; Engines A-1.0 and B-1.2, R-props-1, CatBoost, T-props-1, T-props-2 and TabICLv2 fitted on 2018-2021 and frozen.

| Included | Seasons |
|---|---|
| Market Hawk family: constant_v1, ridge_v1, ridge_v2, ridge_v3, ridge_v3_int, ridge_v2_open, bias2, win10, w6, wins, xgb_v1, xgb_v2, xgb_v3, xgb_v3_shallow, xgb_v3_deep, xgb_v3_huber, xgb_v3_huber_35, elo_v1, kalman_gs_v1, bayes_od_v1, blend_rx2, blend_rx3, blend_rxe3, blend_rx, c4, c5, stack_v2, stack_eq_v2, oa, mkt, oa_mkt, xgb_huber_oa, blend_oa, lgbm, r_lgbm | 2023-2026 |
| P1 projection, recalibrated projection | 2023-2026 |
| A-1.0, B-1.2, B-1.2 + game forecasts, R-props-1, CatBoost | 2023-2026 |
| T-props-1, T-props-2 (TabPFN), TabICLv2 | 2023-2026 |
| tabpfn_v2, tft_v1 and the blends c1, c2, c3, c6, r_tft, r_lgbm_tft | 2023-2026 |
| player_sim, game_sim_props: touchdowns drawn from each player's rate over his last 8 games (`scripts/sim_events.py`) | 2025-2026; the constants of that step were chosen on 2024 |
| average of the 42 quick models, average of every quick model | 2023-2026 |

The point-forecast models (the first, second and fifth rows) forecast the expected number of touchdowns; a negative binomial fitted on their own forecasts of 2019 to the season before turns it into a chance, as for the audit's other counts.

**Left out, and why**

| Model | Reason |
|---|---|
| B-1.0 | uses information from after the game (who went on to play) |
| B-1.1 | as run live it has no touchdown forecast; the version tested on 2024-25 took its usage share from who went on to play |
| E-props-1 | a plain average of T-props-1, TabICLv2 and CatBoost, which are all tested |
| player_sim_recalibrated | its correction was never fitted for touchdowns |
| props mix (M1) | built on DraftKings' two-sided price; there is none |
| the player-by-player game simulator | uses who went on to play |
| spread and total models (M064 to M133) | forecast teams, not players |

**Already seen.** Accuracy on touchdowns in 2024-2025 for most of the quick models, against a simple baseline, is in `docs/props_all_models_test.md`, and Engine A-1.0's at DraftKings' price alone in Test N. So 2024-2025 is not fresh for
those models. None of them was judged on whether it picks better than the posted yes price, or together with a price rule.
Player simulators give no chance to a player who played without a stat line that week, which leaves out player-games that mostly ended without a touchdown; their results are read with that in mind.

## Part 2: rules

Shared with the TabFM test and added here by commit and file once that thread has locked them.
