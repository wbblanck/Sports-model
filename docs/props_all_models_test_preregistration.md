# The fast models on every player-prop market, 2024-2025: test rules (frozen 2026-12-22, before this run)

Written and committed before any score of this run was computed. Code: `scripts/allmodels_test.py` (its `planned()` is
the list of tests). The draft that says how each model became a player model is
`docs/props_all_models_preregistration.md`; where the two differ, this file wins. Will chose "Fast models first"
(2026-12-22): the slow models are run later under these same rules.

**This is not a fresh held-out sample.** 2024-2025 outcomes of these players have been scored before (Test S, Test N,
Test N2 and earlier props work). None of the model and market pairs below has been scored on 2024-2025 with this score
against these comparators. Some of the models were looked at on those seasons in other ways: the simulators against
DraftKings prices on rec, rec_yds, rush_att, rush_yds, pass_att, pass_cmp and pass_yds (`gamesim_props_eval.md`,
`gamesim_players.md`), and the P1 projection against prices (`projection_props_confirm.md`).

## Markets (15)
pass_att, pass_cmp, pass_yds, rush_att, rush_yds, rec, rec_yds, pass_rush_yds, rush_rec_yds, tds (anytime touchdown),
pass_td, pass_int, long_rec, long_rush, long_cmp.

## Run now
| Group | Models | Markets | Seasons |
|---|---|---|---|
| Market Hawk (35) | constant_v1, ridge_v1, ridge_v2, ridge_v3, ridge_v3_int, ridge_v2_open, bias2, win10, w6, wins, xgb_v1, xgb_v2, xgb_v3, xgb_v3_shallow, xgb_v3_deep, xgb_v3_huber, xgb_v3_huber_35, elo_v1, kalman_gs_v1, bayes_od_v1, blend_rx2, blend_rx3, blend_rxe3, blend_rx, c4, c5, stack_v2, stack_eq_v2, oa, mkt, oa_mkt, xgb_huber_oa, blend_oa, lgbm, r_lgbm | 15 | 2024, 2025 |
| Projections | P1 projection, recalibrated projection | 15 | 2024, 2025 |
| Ridge and CatBoost | R-props-1, CatBoost | 15 | 2024, 2025 |
| Engine B new heads | B-1.0, B-1.1, B-1.2 | pass_cmp, tds, pass_td, pass_int, long_rec, long_rush, long_cmp | 2024, 2025 |
| Engine B with game forecasts | B-G | 15 | 2024, 2025 |
| Engine A | A-1.0 | pass_cmp | 2024, 2025 |
| Simulators | prop simulator, game simulator (team volume), game simulator (player by player) | the six of Test S, pass_cmp, tds, pass_td, pass_int, long_rec, long_rush, long_cmp | 2025 (fitted on 2024) |

## Counted now, run later
tabpfn_v2, tft_v1, c1, c2, c3, c6, r_tft, r_lgbm_tft (15 markets each); T-props-1 (the 11 markets other than pass_att,
pass_yds, rush_att, rush_yds, which were confirmed before); T-props-2 (the 9 markets outside Test S's six); TabICLv2 (the
14 markets other than rec_yds).

## Not run, and why
- tabpfn_v2_wk, c1w, c2w, c3w, c6w: Will chose to skip them ("Skip them for now", 2026-12-22).
- Already scored on 2024-2025, not rerun (their recorded results stand): B-1.0 and B-1.2 on Test S's six and the two
  combined markets; A-1.0 and B-1.1 on those and (A-1.0) on tds, pass_td, pass_int, long_rec, long_rush, long_cmp;
  T-props-1 on four markets; T-props-2 on six; TabICLv2 on rec_yds.
- The props mix: it blends a sportsbook's price with a simulator, so it has no forecast without a line and is not built
  for the new markets. It is not part of this no-price test.
- Market Hawk's research experiments on branch claude/project-thread-v7u3gy (closing-line training, quarterback ratings,
  situations, teasers) are game-level studies and are not on its player model list.

B-G had a confirm step written in `props_game_ridge_preregistration.md` (on main), for markets that passed its
2022-2023 exploration; none did, so it was not to run. It is run here, under this file's rules instead of those, because
Will asked for every model.

## How each model forecasts
- Refit once per season: the model for season s learns from 2012 to s-1 (Market Hawk models), with 2010-2011 as history.
  P1: exponents from season s-1. Recalibrated: 2014-2016. Rating settings are those chosen on 2019-2021
  (`props_all_models_ratings_log.json`); stack_v2's weights use 2019 to s-1.
- **Market Hawk models and the two projections** give one expected value; the shared wrapper (negative binomial for
  counts; forecast plus past misses at a similar forecast for yards and longest plays) is fitted on the model's forecasts
  of 2019 to s-1.
- **R-props-1, CatBoost, Engine B, Engine A and the simulators** keep their own distributions (the draft said the shared
  wrapper for some of them; that is changed here). R-props-1, CatBoost and Engine B are fitted on 2018-2021. Engine B's
  head family and its yard tail scales are those chosen on 2022-2023 (`engine_b_events_explore.json`,
  `engine_bg_events_explore.json`).
- B-G on the two combined markets is put together here for the first time (never tried on 2022-2023): B-G's own volumes
  and yards with B-1.1's frozen correlations.
- B-G needs Market Hawk's ridge_v2 game forecasts for 2024-2025 (`game_ridge_v2_forecasts_2018_2025.csv`; its 2018-2023
  rows are the committed ones). The 2025 forecasts are inputs only and no game forecast is scored against a result. Market
  Hawk's locked 2025 season was read for inputs, as Will approved, and each read is in its access log.

## Comparators and verdicts
- Rows: Test S's sample for its six markets and pass_cmp (on the passing attempts rows); Test N's for the other eight.
  A simulator is compared on the rows it has a forecast for, against the comparators' scores on those same rows.
- Score: log loss of "one or more" for tds (probabilities kept in [0.0001, 0.9999], as Test N), CRPS for the rest.
- **Test 1, each model against the frozen simple baseline** (Test S's and Test N's; pass_cmp's chosen on 2022-2023 by the
  same rule is B3, the mean of the last 8 games).
- **Test 2, each model against the engine used for that market today:** B-1.2 for pass_att and pass_yds (the paper
  fills from 2026 week 16, `engine/paper_rules.md` amendment 2026-12-22); B-1.1 for rush_att, rush_yds, rec, rec_yds and
  the two combined markets; A-1.0 for tds, pass_td, pass_int, long_rec, long_rush, long_cmp. No engine is used for
  pass_cmp. B-1.2 has no week 1 game and only players on its list, so Test 2 on those two markets uses the rows it has
  (1,051 of 1,115; its scores there are the ones recorded beside T-props-2's confirm run).
- Difference = model minus comparator, per player-game; whole weeks resampled together, 200,000 draws, seed 0, two-sided.
- **One Holm family of 1,572 tests at 0.05.** 1,275 are run now; the 297 run later count from the start as not rejected,
  so a PASS or WORSE of this run cannot be undone by adding them, and a NOT SHOWN could change.
- PASS: rejected and the model's score is lower. WORSE: rejected and it is higher. NOT SHOWN: not rejected.

## What the test can detect
Smallest true difference found with 80% probability at the first Holm step (0.05 / 1,572), using the week-to-week spread
of ridge_v3 minus the baseline on 2022-2023 (36 weeks, as 2024-2025 has). The simulators have 18 weeks and can detect
less.

| Market | Baseline score 2022-2023 | Detectable difference | As share of the baseline | At 0.05 |
|---|---|---|---|---|
| pass_att | 6.1885 | 0.4445 | 7.2% | 0.2490 |
| pass_cmp | 4.2539 | 0.3823 | 9.0% | 0.2141 |
| pass_yds | 53.6011 | 5.2813 | 9.9% | 2.9582 |
| rush_att | 3.1251 | 0.1365 | 4.4% | 0.0765 |
| rush_yds | 18.5536 | 0.6125 | 3.3% | 0.3431 |
| rec | 1.2210 | 0.0192 | 1.6% | 0.0108 |
| rec_yds | 17.1499 | 0.3331 | 1.9% | 0.1866 |
| pass_rush_yds | 50.1472 | 7.2412 | 14.4% | 4.0560 |
| rush_rec_yds | 22.8890 | 2.2982 | 10.0% | 1.2873 |
| tds | 0.5556 | 0.0151 | 2.7% | 0.0085 |
| pass_td | 0.5704 | 0.0286 | 5.0% | 0.0160 |
| pass_int | 0.4250 | 0.0166 | 3.9% | 0.0093 |
| long_rec | 7.0281 | 0.1145 | 1.6% | 0.0641 |
| long_rush | 5.8485 | 0.2222 | 3.8% | 0.1245 |
| long_cmp | 8.7338 | 0.4329 | 5.0% | 0.2425 |

## Limits, known before the run
- **An input built from who played.** B-1.0 and B-1.1 build `active_share` (and `log_expected`, which uses it) from the
  eligible players who went on to play, which a forecast does not know (the fault B-1.2 fixed). It is in: B-1.0 and B-1.1
  new heads, B-G, R-props-1, CatBoost, and the B-1.1 comparator of Test 2. The player-by-player game simulator likewise
  shares out each team's targets and carries among the players who have a stat row that week. These are marked † in the
  result, and their verdicts are not like-for-like with models that do not use it. Test N2's recorded result for that
  simulator on the two combined markets has the same fault.
- Market Hawk models and the projections learn from more seasons than the engines and baselines (fitted on 2018-2021).
- Weather inputs are the recorded weather, which is better than a forecast. mkt, oa_mkt, lgbm, r_lgbm, the projections
  and the prop simulator (team volume) use closing lines. Both projections' league average includes later games of the
  same season (P1's own code).
- The simulators forecast only players who have a stat row that week.
- With 36 weeks (18 for the simulators) the far tail of a week bootstrap is rough; a p-value near the Holm line should be
  read that way.
- No price is used, so nothing here says a model would make money.

## Running it
Checks before the freeze: a practice run of every stage with test outcomes replaced by 0; B-1.1 and the baselines
reproduce Test S's recorded scores; R-props-1, CatBoost, Engine B's heads, B-G and the Market Hawk models reproduce their
2022-2023 explore numbers (each stage stops if not); a planted gain is found and noise is not (`tests/test_allmodels.py`);
a fresh reviewer of the code. Then each stage is run once, then `report` once. A fault found after any score has been seen
is fixed only by a dated amendment here, with both versions reported.

## Note, 2026-12-22: one fix after the freeze, before any model's score existed
The first comparator stage stopped on its own check: the frozen baselines of pass_rush_yds, rush_rec_yds and long_rec did
not equal Test N's on 29 rows, because Test N built a player's history from 2023 on and this code from 2011 on. The eight
new markets' baselines are now computed as Test N did. Only the `rows` stage (rows and outcomes) had been saved.
