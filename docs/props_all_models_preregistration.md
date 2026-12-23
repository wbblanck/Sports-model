# Every model on every player-prop market (draft of 2026-12-22; see the frozen test file below)

**The frozen rules of the fast models' 2024-2025 test are `docs/props_all_models_test_preregistration.md`; where they differ
from this draft, that file wins.** Explore results on 2022-2023 are in `docs/props_all_models_explore*.md`.

Will (2026-12-22): "You should have back tested all the models"; chose "Yes, build all of them"; then "Add all the market
hawk models while you're at it" and "There's a few new models that just got added". This file says how each model that
does not forecast a player today becomes one. It is a draft: settings marked "chosen on 2022-2023" are filled in and this
file is frozen before anything is scored on 2024-2025. **2024-2025 outcomes have already been looked at for these
markets (Test S, Test N, Test N2 and earlier props work), so this is not a fresh held-out sample.**

## Markets (15)
Passing attempts, completions and yards; rushing attempts and yards; receptions and receiving yards; passing + rushing and
rushing + receiving yards; anytime touchdown, passing touchdowns, interceptions; longest reception, rush and completion.

## Seasons, rows, baselines
- Models are refit once per season on all seasons from 2012 to the one before it (2010-2011 are history only), as Market
  Hawk trains on all past games. Market Hawk refits weekly; only `tabpfn_v2_wk` does that here. **The engines and
  baselines were fitted on 2018-2021 only, so these models see more data than they did.**
- Explore on 2022-2023 (every attempt logged), freeze, then score 2024-2025 once.
- Rows and baselines: Test S's six markets as in Test S, the eight new ones as in Test N (the two combined markets on
  the Engine B rows, both parts eligible). Completions uses the passing attempts rows; its baseline is chosen on
  2022-2023 the same way as the others.

## One shape around every forecast
Each model gives one number per player-game (its expected value). The same wrapper turns it into a distribution for every
model, fitted on forecasts made for seasons the model had not seen (2019 on): a negative binomial for counts (anytime
touchdown is the chance of one or more), and for yards and longest plays the forecast plus the spread of past misses at a
similar forecast (ten groups by forecast size).
Score: log loss for anytime touchdown, CRPS for the rest.

## Inputs
- **P:** the player's own earlier games, usage shares, position, depth rank, team and opponent history: Engine B's inputs
  without its two that are built from who went on to play (`active_share`, `log_expected`).
- **G:** Market Hawk's game columns (Elo and Kalman ratings, rest, flags, week, league scoring), from the player's side,
  made by Market Hawk's own code (`scripts/mh_game_inputs.py`, commit stored in the file).
- **E:** its EPA and quarterback-status columns. **W:** its five weather columns (recorded weather: optimistic).
- **OA:** opponent-adjusted EPA ratings. **MKT:** ratings from the closing lines of past games only (a price as an input;
  the engines forbid this, these are not engines).

## Market Hawk models (48)
| Model | Player version |
|---|---|
| constant_v1 | position mean over the training rows |
| ridge_v1, v2, v3 | ridge on P+G, P+G+E, P+G+E+W; penalty from 1 to 10,000 by an inner season split |
| ridge_v3_int | ridge_v3 plus weather x offence EPA |
| ridge_v2_open | ridge_v2 without the game week's injury list and depth chart |
| xgb_v1, v2, v3 | XGBoost (100 trees, depth 3, rate 0.03, min child 20) on the ridge v1, v2, v3 inputs |
| xgb_v3_shallow, deep | depth 2 with 200 trees; depth 4 with 300 trees at rate 0.02 |
| xgb_v3_huber, huber_35 | xgb_v3 with pseudo-Huber loss (slope 10), on xgboost 3.4.1 and on 3.5.0 |
| xgb_huber_oa | xgb_v3_huber plus OA |
| oa, mkt, oa_mkt | ridge_v3 plus OA, plus MKT, plus both |
| bias2 | ridge_v3 plus its average miss over the last two seasons and this one so far, by position |
| win10, w6, wins | ridge_v3 trained on the last 10 seasons; rows weighted by 0.5^(age/6); targets clipped at 1st and 99th percentiles |
| lgbm | LightGBM (4 leaves, 100 trees, at least 100 rows a leaf) on P+G+E+W+OA+MKT |
| tft_v1 | small Temporal Fusion Transformer over the player's last 16 games (hidden 16, dropout 0.3, 5 seeds); count markets use a Poisson output instead of the median |
| tabpfn_v2, tabpfn_v2_wk | TabPFN on P+G+E+W, context sampled as T-props does; refit each season, or each week |
| elo_v1 | a running rating per player plus one per opponent, both moved by the miss after each game, pulled toward the position mean between seasons; step sizes chosen on 2019-2021 |
| kalman_gs_v1 | the player's level as a drifting value seen with noise; drift and variance ratios chosen on 2019-2021 (no opponent term) |
| bayes_od_v1 | position mean + player effect + opponent effect with normal priors, refit weekly, older games weighted less; priors and half-life chosen on 2019-2021 |
| stack_v2, stack_eq_v2 | weighted (weights from earlier seasons) and equal mean of the elo, kalman, ridge_v2 and xgb_v2 versions |
| blend_rx2, rx3, rxe3 | equal mean: ridge_v3 with xgb_v2; with xgb_v3; with xgb_v3 and elo_v1 |
| blend_rx, blend_oa | equal mean: ridge_v3 with xgb_v3_huber; oa with xgb_huber_oa |
| c1, c2, c3 | equal mean: (ridge_v3, xgb_v3, tabpfn_v2); (xgb_v3, tabpfn_v2); (ridge_v3, tabpfn_v2) |
| c4, c5, c6 | equal mean: the three xgb_v3 (plain, huber, shallow); those with ridge_v3; those with ridge_v3 and tabpfn_v2 |
| c1w, c2w, c3w, c6w | c1, c2, c3, c6 with tabpfn_v2_wk |
| r_lgbm, r_tft, r_lgbm_tft | equal mean: oa_mkt with lgbm; with tft_v1; with both |

**Not run (Will, 2026-12-22):** tabpfn_v2_wk, c1w, c2w, c3w, c6w. One weekly-sized TabPFN run took 143 seconds on this
machine and 2022-2023 with its past misses needs 1,320 of them; Will chose to skip the five for now. 43 of the 48 are run.

tabpfn_v2 uses TabPFN v2 weights with Market Hawk's 4 estimators and at most 4,000 context rows.

Where a Market Hawk setting was chosen for game points (pseudo-Huber slope, LightGBM leaf size, transformer size), it is
carried over unchanged unless the 2022-2023 log shows it was re-chosen there.

## Sports-model models in the same frame
- T-props-1, T-props-2, TabICLv2, CatBoost: their own inputs, a forecast for each new market, then the wrapper.
- P1 projection: its number, then the wrapper. R-props-1, B-G, recalibrated projection: as their own documents say, plus
  the same method on the new markets.
- Still to be written here: touchdowns, interceptions and longest plays for Engine B (B-1.0, B-1.1, B-1.2) and both
  simulators, and the props mix.

## Verdicts
- Each model and market: score minus the baseline's, weeks resampled together, at least 200,000 draws.
- **One Holm family over every model x market test at 0.05**, PASS / WORSE / NOT SHOWN. With several hundred tests only
  large differences can pass; the smallest detectable difference per market is computed from 2022-2023 and written here
  before the freeze. Also reported, not tested: each model against Engine B-1.1 and against the best baseline on the same
  rows.
- Before any 2024-2025 score: known answers (a planted signal is found, noise is not), and a fresh reviewer of the code.
