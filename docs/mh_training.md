# Training Market Hawk's models for player props

Asked for by Will (2026-12-24): "Make sure that the market hawk models and the variants are proper trained for player props".
Code: `scripts/mh_training.py`, `scripts/mh_training_eval.py`. Settings and every setting tried:
`data/backtests/mh_training_settings.json`. No price is read here. This says whether the forecasts are better, not whether a bet wins.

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
Everything below was tried on 2019-2021 with 2022-2023 printed beside it, so 2022-2023 is a check, not a clean test.
- Trees 50 to 900 for xgb_v1, xgb_v2, xgb_v3, shallow, deep, Huber (bend 10, and 0.75 of the stat's standard deviation) and LightGBM: kept, picked per prop type.
- Poisson loss for the seven count props: against xgb_v3 with its best number of trees, lower error in 2022-2023 on passing attempts, carries and passing touchdowns, higher on completions,
  receptions, touchdowns and interceptions. It is not a Market Hawk model, so it is left out here and listed as an idea.
- Ridge penalty from three seasons, 13 values: kept. Refits during the season: kept for all (linear models weekly; trees before weeks 1, 5, 9, 13, for computing time).
- Learning from every player who played instead of those above the usage bar: ridge got worse on 9 of 15 props by up to 6%; trees level.
  Kept only for the two combined props, with the narrower "passing attempts" or "carries" rows (squared error 2% to 9% lower).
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
- The new forecasts use the wind recorded at the game. Live forecasts have only a weather forecast, so 2022, 2023 and 2026 flatter the new training a little; 2024 and 2025, with 9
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
