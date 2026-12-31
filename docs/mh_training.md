# Training Market Hawk's models for player props

Asked for by Will (2026-12-24): "Make sure that the market hawk models and the variants are proper trained for player props".
Code: `scripts/mh_training.py`, `scripts/mh_training_eval.py`. Settings and every setting tried:
`data/backtests/mh_training_settings.json`. The training and its test read no player-prop price (the mkt models use past
game lines, as before); only the "Price look" at the end does. The test says whether the forecasts are better, not whether a bet wins.

The first port (`scripts/allmodels_*.py`) is unchanged. The frozen paper rules (F1, F2, F4 and the touchdown rule) keep using it
through week 18; moving them to the new training needs a dated amendment.

## What was wrong in the first port
1. **Tree models stopped learning too early.** They kept the 100 small trees Market Hawk uses for game scores, where there are far
   fewer rows. For receiving yards, receptions, rushing yards and carries the best number on 2019-2021 was 200 to 600.
2. **Huber models ran low.** Huber loss aims below the average of a lopsided stat; their rushing and receiving yards forecasts were 10-12%
   under what players did (2019-2023).
3. **No learning during the season.** Market Hawk refits each week. The port learned once a season, so week 15 used nothing from weeks 1-14
   except through a player's own recent numbers.
4. **Very few rows for the two combined yardage props** (1,094 player-games for passing + rushing and 4,465 for rushing + receiving, 2012-2023), because only players who do a
   lot of both were kept for learning.
5. **Missing wind and temperature.** nflverse stopped filling them in 2026 week 5, and 81 outdoor games of 2022 and 30 of 2023 lack them too. The
   play-by-play file has the same reading as text for all 2026 outdoor games through week 15 and all but one older game. Where both exist (2,967 games) the two
   winds are equal in 89% and within 1 mph in 93%.
6. **Ridge penalty picked from one season** and five values; it jumped between 1 and 10,000 from year to year.
7. **Elo, Kalman and Bayes settings sat on the edge of their grids** for most props.
8. **TabPFN's level is unstable on touchdowns and interceptions.** Its average touchdown forecast was 0.16 in 2020, 0.37 in 2022, 0.12 in 2023 and
   0.40 in 2024, while players scored 0.31 to 0.36 every year. It also affects c1, c2, c3 and c6, which average it in.
9. **Not run at all:** tabpfn_v2, tft_v1, c1, c2, c3, c6, r_tft and r_lgbm_tft on longest reception, longest rush and longest completion.
   tabpfn_v2_wk, c1w, c2w, c3w and c6w were never built (Will, 2026-12-22: "Skip them for now").

## Attempts (2019-2021 choose, 2022-2023 looked at beside it)
Everything below was tried on 2019-2021 with 2022-2023 printed beside it, so 2022-2023 is a check, not a clean test. Raw output of the trials: `data/backtests/mh_training_trials.txt`.
- Trees 50 to 900 in the first trials, 50 to 600 in the final choice, for xgb_v1, xgb_v2, xgb_v3, shallow, deep, Huber (bend 10, and 0.75 of the stat's standard deviation) and LightGBM: kept, picked per prop type.
- Poisson loss for the seven count props: against xgb_v3 with its best number of trees, lower error in 2022-2023 on passing attempts, carries and passing touchdowns, higher on completions,
  receptions, touchdowns and interceptions. It is not a Market Hawk model, so it is left out here and listed as an idea.
- Ridge penalty from three seasons, 13 values: kept. Refits during the season: kept for all (linear models weekly; trees before weeks 1, 5, 9, 13, for computing time).
- Learning from every player who played instead of those above the usage bar: ridge got worse on 9 of 15 props by up to 6%; trees level.
  Kept only for the two combined props, with the narrower "passing attempts" or "carries" rows (squared error 1% to 6% lower in the settings file).
- Straightening a count forecast with a line fitted on its own past ("level"): helped 2020-2021 on passing attempts, completions and receptions, not on carries,
  touchdowns, passing touchdowns or interceptions. Used on those three only.

## Check on 2022-2023, before freezing
The 35 quick models over 15 props: score 0.53% lower (better), 95% range 0.33 to 0.74. Better in 406 of 525 model-and-prop pairs. By prop, passing touchdowns
(0.09% worse) and longest completion (0.19% worse) were the two that did not improve. Nothing was changed after this look.
Full table: `data/backtests/mh_training_check.json`.

## Test rules (frozen 2026-12-24, committed before any 2024-2026 score of the new training)
- **Rows:** the same players as the all-models test, 2024 and 2025 plus 2026 weeks 1-15. These seasons were scored before with the first port, so
  this is not a fresh sample; no new setting was picked on them.
- **Forecasts:** settings as saved. A forecast for a season learns from 2012 to the refit week. Spread from the model's own forecasts of 2019 to the season before.
- **Score:** log loss of "one or more" for anytime touchdown, CRPS for the rest. Change = new score over old score, minus 1, in percent. A model's figure is the plain
  average over the 15 props, a prop's over the 35 models.
- **Main test:** the average over all 525 pairs, the whole bundle of fixes together. Whole weeks drawn together within each season, 20,000 draws, seed 0, two-sided, 0.05.
- **Then** 35 models and 15 props, one Holm family of 50.
- **What the test can see** (80% power, from the 2022-2023 spread): 0.24% for the bundle; for one model 0.15% to 0.84%; for one prop 0.16% to 0.9%, except
  rushing + receiving 1.9% and passing + rushing 4.1%.
- **Decision (Will, 2026-12-24: accept what is more likely to help than hurt):** the new training of a prop type is proposed when its estimate is better than the old. Significance is
  reported last.
- **Also reported, no verdict:** each season alone; and, with the old models untouched, 2026 weeks 5-15 with and without the wind.
- The new forecasts use the wind recorded at the game. Live forecasts have only a weather forecast, so 2022, 2023 and 2026 flatter the new training a little; 2024 and 2025, with 8
  games filled in, do not.

## Slow models (rules frozen the same day, before their run)
- tabpfn_v2: for anytime touchdown, passing touchdowns and interceptions, TabPFN's classifier (outcomes 0 to 6, the forecast is the average of its chances) replaces the regressor if its squared error is lower on
  2019-2021; one decision per prop type. Same weights family (v2), 4 estimators, same 4,000 context rows, weather filled in. The other props keep their saved forecasts.
- tabpfn_v2 and tft_v1 are run on the three longest-play props with the first port's settings and the filled-in weather.
- c1, c2, c3, c6, r_tft and r_lgbm_tft: same recipes, with the new parts. The level step follows the prop type's decision above.
- Old against new on the same seasons and score, as a second table with its own Holm family of 8 models. On the longest plays there is no old forecast, so those are compared with ridge_v3 (new training) and
  are not counted in the 8.

## Price look (rules written 2026-12-24, before it was run; no verdict)
Will's goal is a bet with both a good price and a model that likes the side, so the retrained models are also put through rules F1 and F2 on the edge audit's saved prices (2024-2025, and 2026 weeks 5-15).
Both conditions required: the price beats the other books' fair price under all four house-cut methods, and the average of the 46 quick models is above the break-even chance. F1: any side, two or more other books.
F2: unders, one or more. Run twice: with the average as the audit saved it (it must give the audit's own bet counts), and with the 35 Market Hawk chances replaced by the retrained ones; the 11 other models stay the same.
Reported: bets, return, the paired difference by week, and the log loss of the average's chance on every offered line beside the other books' fair chance. These seasons, prices and rules have all been read
before and a return on a few hundred bets moves by 10 points or more by luck, so this can show a large change only. It changes no paper record. `python scripts/mh_training_prices.py`.

## Results
### 35 quick models, 2024, 2025 and 2026 weeks 1-15 (run once, 2026-12-24)
47,720 player-game outcomes over 51 weeks. `data/backtests/mh_training_test.json`.
- **All 525 pairs: score 0.49% lower (better), 95% range 0.36 to 0.62, chance it helps over 99.9%.** 2024: 0.42%. 2025: 0.59%. 2026: 0.44%. p 0.0001.
- **All 35 models and all 15 props have a better estimate.** 435 of 525 pairs are better. After Holm over 50 tests, 45 stand; elo_v1, kalman_gs_v1, rushing yards, rushing + receiving yards and longest completion do not.

| Prop type | Change in score | 95% range | Chance it helps |
|---|---|---|---|
| Passing attempts | -0.56% | -0.91 to -0.22 | over 99.9% |
| Completions | -0.57% | -0.79 to -0.34 | over 99.9% |
| Passing yards | -0.53% | -0.72 to -0.35 | over 99.9% |
| Carries | -0.41% | -0.54 to -0.28 | over 99.9% |
| Rushing yards | -0.13% | -0.28 to +0.01 | 96.3% |
| Receptions | -0.34% | -0.49 to -0.20 | over 99.9% |
| Receiving yards | -0.17% | -0.24 to -0.10 | over 99.9% |
| Passing + rushing yards | -3.33% | -4.94 to -1.77 | over 99.9% |
| Rushing + receiving yards | -0.20% | -0.61 to +0.21 | 83.7% |
| Anytime touchdown | -0.24% | -0.31 to -0.18 | over 99.9% |
| Passing touchdowns | -0.31% | -0.48 to -0.14 | over 99.9% |
| Interceptions | -0.18% | -0.28 to -0.08 | over 99.9% |
| Longest reception | -0.11% | -0.16 to -0.07 | over 99.9% |
| Longest rush | -0.20% | -0.33 to -0.07 | 99.8% |
| Longest completion | -0.04% | -0.18 to +0.10 | 70.5% |

| Model | Change in score | 95% range | Chance it helps |
|---|---|---|---|
| constant_v1 | -0.37% | -0.53 to -0.20 | over 99.9% |
| ridge_v1 | -0.30% | -0.45 to -0.14 | over 99.9% |
| ridge_v2 | -0.32% | -0.46 to -0.17 | over 99.9% |
| ridge_v3 | -0.36% | -0.51 to -0.20 | over 99.9% |
| ridge_v3_int | -0.37% | -0.54 to -0.19 | over 99.9% |
| ridge_v2_open | -0.26% | -0.41 to -0.10 | over 99.9% |
| bias2 | -0.40% | -0.55 to -0.24 | over 99.9% |
| win10 | -0.43% | -0.58 to -0.27 | over 99.9% |
| w6 | -0.50% | -0.66 to -0.33 | over 99.9% |
| wins | -0.34% | -0.48 to -0.19 | over 99.9% |
| xgb_v1 | -0.48% | -0.67 to -0.29 | over 99.9% |
| xgb_v2 | -0.55% | -0.76 to -0.34 | over 99.9% |
| xgb_v3 | -0.68% | -0.89 to -0.48 | over 99.9% |
| xgb_v3_shallow | -0.46% | -0.66 to -0.27 | over 99.9% |
| xgb_v3_deep | -0.39% | -0.63 to -0.13 | 99.8% |
| xgb_v3_huber | -1.08% | -1.35 to -0.82 | over 99.9% |
| xgb_v3_huber_35 | -1.22% | -1.50 to -0.95 | over 99.9% |
| elo_v1 | -0.09% | -0.17 to -0.01 | 98.9% |
| kalman_gs_v1 | -0.10% | -0.23 to +0.04 | 92.5% |
| bayes_od_v1 | -0.28% | -0.38 to -0.18 | over 99.9% |
| blend_rx2 | -0.35% | -0.51 to -0.20 | over 99.9% |
| blend_rx3 | -0.44% | -0.61 to -0.28 | over 99.9% |
| blend_rxe3 | -0.32% | -0.45 to -0.19 | over 99.9% |
| blend_rx | -0.65% | -0.85 to -0.45 | over 99.9% |
| c4 | -0.72% | -0.92 to -0.51 | over 99.9% |
| c5 | -0.62% | -0.80 to -0.44 | over 99.9% |
| stack_v2 | -0.42% | -0.60 to -0.25 | over 99.9% |
| stack_eq_v2 | -0.16% | -0.26 to -0.05 | 99.7% |
| oa | -0.37% | -0.52 to -0.22 | over 99.9% |
| mkt | -0.44% | -0.59 to -0.28 | over 99.9% |
| oa_mkt | -0.44% | -0.58 to -0.29 | over 99.9% |
| xgb_huber_oa | -1.04% | -1.32 to -0.78 | over 99.9% |
| blend_oa | -0.63% | -0.83 to -0.44 | over 99.9% |
| lgbm | -1.03% | -1.28 to -0.79 | over 99.9% |
| r_lgbm | -0.56% | -0.74 to -0.37 | over 99.9% |

### 8 slow models, same seasons (run once, 2026-12-24)
`data/backtests/mh_training_slow.json`. 12 props where an old forecast exists: score 0.46% lower (better), range 0.34 to 0.57.

| Model | Change in score | 95% range | On the three longest plays, against retrained ridge_v3 |
|---|---|---|---|
| tabpfn_v2 | -0.91% | -1.06 to -0.74 | -0.40% (-0.74 to -0.08) |
| tft_v1 | +0.04% | +0.01 to +0.06 | -0.13% (-0.46 to +0.20) |
| c1 | -0.42% | -0.58 to -0.26 | -0.40% (-0.61 to -0.19) |
| c2 | -0.54% | -0.70 to -0.37 | -0.32% (-0.63 to -0.02) |
| c3 | -0.44% | -0.58 to -0.30 | -0.49% (-0.73 to -0.25) |
| c6 | -0.58% | -0.78 to -0.39 | -0.34% (-0.57 to -0.11) |
| r_tft | -0.28% | -0.38 to -0.18 | -0.30% (-0.51 to -0.10) |
| r_lgbm_tft | -0.52% | -0.68 to -0.36 | -0.30% (-0.52 to -0.08) |

- TabPFN's classifier was chosen for all three small counts on 2019-2021. On 2024-2026 it changes tabpfn_v2 by -3.61% on anytime touchdowns, -6.96% on interceptions and -0.33% on passing touchdowns.
- Limits of that: tabpfn_v2's gain is mostly interceptions and touchdowns (six of its 12 props are unchanged by design), and 2025 shows none (2024 0.92%, 2025 0.00%, 2026 1.82%). The passing touchdown range includes zero. Its
  touchdown forecast is steady now but still 4% to 18% low each season (0.28 to 0.30 a player against 0.31 to 0.36); interceptions run 3% to 16% high, about like ridge_v3.
- The level step made tabpfn_v2 worse on passing attempts (+0.29%, range 0.08 to 0.50), and tft_v1 slightly worse on passing attempts, completions and receptions (each range includes zero, the average over 12 props does not).
- **tft_v1 on the 12 older props keeps its old version.** This was decided after seeing the result: only the level step was new for it. The other seven move to the new training.
- Holm over the 8 models (worked out by hand from the saved p-values): the seven better ones stand, and so does tft_v1 being worse.
- All eight now have forecasts for longest reception, rush and completion, 2019-2026.

### Wind missing in 2026 weeks 5-15 (first port, 105 outdoor games)
24 of the 35 models use the weather columns. With the recorded wind put back, the average forecast of the 35 models moved by:
passing touchdowns +4.7%, anytime touchdown +3.4%, longest rush -2.9%, interceptions -1.8%, passing + rushing yards -1.2%, longest reception +1.2%, longest completion -1.1%, rushing + receiving yards -1.0%, completions -1.0%,
rushing yards -0.9%, passing attempts -0.9%, receiving yards +0.6%, passing yards -0.3%, receptions +0.3%, carries +0.2%. ridge_v3 moved most: touchdowns +10.8%, passing touchdowns +10.6%, longest rush -7.2%.
Scores of the affected models improved by 0.08% on average (9 props better, 6 worse; `data/backtests/mh_training_wind.json`). The saved week 16 forecasts have the same gap for their outdoor games; week 16 itself was not measured, because it needs forecast wind.

### Price look (both conditions required)
| Rule | Seasons | First port | Retrained | Difference (95% range) |
|---|---|---|---|---|
| F1 | 2024-2025 | 178 bets, -3.9% | 177 bets, -3.3% | +0.5 points (-1.3 to +2.3) |
| F1 | 2026 weeks 5-15 | 239 bets, +6.4% | 245 bets, +4.8% | -1.6 points (-3.4 to +0.3) |
| F2 | 2024-2025 | 427 bets, +8.6% | 426 bets, +9.3% | +0.6 points (-1.3 to +2.4) |
| F2 | 2026 weeks 5-15 | 295 bets, -0.1% | 296 bets, +0.2% | +0.3 points (-3.0 to +3.0) |

The rules pick almost the same bets either way (176 to 420 shared), and the ranges include zero. On all offered lines the average of the 46 models is a worse guide than the other books' own fair chance with either training: log loss 0.712 against 0.688
on 8,681 lines of 2024-2025, and 0.705 against 0.682 on 9,004 lines of 2026. It also says "over" too seldom: 44% where 47% went over, and 46% where 49% did. The first look at 2026 stopped because this
machine lacked 2026 results, and an average was first clipped at 1% instead of the audit's 0.1%; both were corrected and the look rerun under the same rules.

## On the dashboard
The All models page shows the retrained models from week 16 of 2026 on, asked for by Will (2026-12-24): "Make sure the dashboard is updated too". `scripts/mh_training_week.py` makes a week's file,
`data/live/model_forecasts/<season>_w<week>/retrained.parquet`, beside the first versions' `forecasts.parquet`, which stays as saved. It is display only. The paper records (F1, F2, F4, the touchdown rule and the
count of models that agree) read their own saved chances and keep the first versions through week 18.
- Players and injury list are those of the week's first forecast, so the page has one list of players. Depth charts are the newest when the file is made (Tanner McKee became Philadelphia's first quarterback on them on December 23, after the first forecast). A rerun of 2026 weeks 1-15 by this code gives the test's saved forecasts back exactly.
- Weather of a coming outdoor game: the Open-Meteo forecast (mean wind and temperature and total rain or snow from kickoff through three hours later, as Market Hawk reads it); if that is refused, the newest wind and rain saved
  by the wind-and-rain tracker with the usual cold; if there is none, the average of that stadium's games of the month since 2010, dry. `retrained.json` names the source for each game.
  Week 16 of 2026 uses the Open-Meteo forecast for all 9 outdoor games. This machine was refused, so Will approved reading it once through Firecrawl; the hours went in as the optional file of the `weather` step.
- The average on the page is still the average of the quick models (35 retrained and 11 of this project). The 8 slow models and T-props-1 are shown, not averaged.
- Touchdowns and the three longest plays show Market Hawk's models only. This project's other models were not forecast there for this page.
- **Weeks 17 and 18:** after `edge_week.py save` and `model_forecasts.py`, on the same machine, run the steps listed at the top of `scripts/mh_training_week.py`. Without them the page goes back to the first versions and says so.

## Ideas not tried here
- Learn the level only from players with a posted line (the averages say "over" too seldom there).
- Poisson loss for counts.
- Weekly refits for the tree models (now every four weeks).

## Review
A fresh reviewer (2026-12-24) rebuilt ridge_v3 and xgb_v3 forecasts of 2025 from scratch (same to 11 decimals), rescored three pairs with its own code, and reproduced the 0.49%, the 435 pairs, the 45 of 50 and the price look. The
gain does not come from the recorded wind: 0.50% on 2024-2025, 0.45% indoors, 0.48% on games whose weather was never missing. It found wrong counts in this file, now corrected. One caution: the
spread of count props is picked from a coarse grid shared by old and new; a finer one makes the gain 0.48% overall and can move a single count pair by 0.3 points. Not checked: whether every upstream input is strictly from before the game
(shared by old and new training).
A second fresh reviewer (same day) checked the slow models: row order, no later games in training, and three pairs rescored with its own code (-3.61%, -6.95% and -0.18%, as here). It asked for the limits listed under the slow models. Not
checked: refitting TabPFN or the transformer.

## Week 17 of 2026 made again with XGBoost 3.4.1 (2026-12-31)
The first week 17 save made every XGBoost model with 3.5.0. The tests above used 3.4.1 for all of them but `xgb_v3_huber_35`. `retrained`, `depthfix` and `backupfix` were made
again with 3.4.1 on the same tables. Run with 3.5.0, the same steps give back every published row (57,156, 47,544 and 385; in `retrained` the 8 slow models were not remade in that run). The 7 XGBoost models, the 12 blends made with them
(`c1`, `c2` and `c6` among them) and the average change. Every other model is identical. BAL at CIN keeps its first save, because it kicks off on the night the new files were made.
The average moves little, over the other 15 games:

| Prop | Average change | Largest |
|---|---|---|
| Passing yards | 0.53 | 2.8 |
| Passing attempts | 0.07 | 0.32 |
| Completions | 0.03 | 0.18 |
| Passing touchdowns, chance of 2 or more | 0.1 points | 0.5 points |
| Interceptions, chance of 1 or more | 0.02 points | 0.1 points |
| Passing + rushing yards | 0.48 | 1.5 |
| Longest completion | 0.13 | 0.55 |
| Rushing yards | 0.08 | 0.39 |
| Rushing attempts | 0.01 | 0.05 |
| Longest rush | 0.03 | 0.14 |
| Receiving yards | 0.07 | 0.71 |
| Receptions | 0.005 | 0.03 |
| Longest reception | 0.03 | 0.16 |
| Rushing + receiving yards | 0.28 | 1.1 |
| Touchdowns, chance to score | 0.04 points | 0.2 points |

The first save is in the data files' git history (commit 185685b, and daf403a for `backupfix`).
