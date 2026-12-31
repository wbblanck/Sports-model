# Does coverage information improve the prop models' picks on receptions, receiving yards and passing yards? (rules)

Will, 2026-12-31: "for the player prop models, can you back test if this data improve the models picks on receptions, receiving yards, and
passings yard?" Research only: no engine, tracker, dashboard or frozen test changes. Committed before any model is asked again with coverage.

**Already looked at.** 2024-2025 outcomes have been seen many times for these markets, and the simulator's coverage test (docs/gamesim_shells.md)
was scored on them today. No prop model has been run with coverage, so this is a backtest, not a fresh confirmation. Reading engine chances at
2024-2025 prices is what Will asks for here; the edge audit did the same on his order. Nothing found here may tune an engine.

## The information
nflverse's coverage labels exist from 2018 to 2025 (checked 2026-12-31; the simulator test's documents say 2022-2025, which was wrong). There
are none for 2026, so 2026 is not in this backtest. Every number uses only games of earlier weeks. Settings are the ones frozen for the simulator
test, nothing new is chosen: man / Cover 3 / two-deep zone, a receiver's last 16 targeted games pulled 25 targets toward his position; for an
offense man / zone, pulled 800 plays toward no change.
- For a receiver against this week's defense: expected change (log) in his share of targets, catch rate and yards per catch.
- For an offense against this week's defense: expected change in completions, sacks, interceptions and yards per completion.
- For the defense: its expected man share and two-deep share, each minus the league's.

## Two ways to give it to the models
**Way 1, every model.** The model's saved chance of the over is moved on the log-odds scale by b1 x matchup + b2 x man + b3 x two-deep, the same b
for every model. Matchup is share + catch for receptions, share + catch + yards for receiving yards, and for passing yards the expected change
in yards per dropback (0.345 x completion shift + yards per completion - 0.061 x sack shift - 0.023 x interception shift). The b's come from a
logistic fit on earlier seasons only (2020-2023 for 2024, 2020-2024 for 2025): did the player go over the middle of ridge_v3's forecast, with
ridge_v3's own chance as the starting point. No prop line is used in the fit.

Models: constant_v1, ridge_v1, ridge_v2, ridge_v3, ridge_v3_int, ridge_v2_open, bias2, win10, w6, wins, xgb_v1, xgb_v2, xgb_v3, xgb_v3_shallow,
xgb_v3_deep, xgb_v3_huber, xgb_v3_huber_35, elo_v1, kalman_gs_v1, bayes_od_v1, blend_rx2, blend_rx3, blend_rxe3, blend_rx, c4, c5, stack_v2,
stack_eq_v2, oa, mkt, oa_mkt, xgb_huber_oa, blend_oa, lgbm, r_lgbm, P1 projection, recalibrated projection, Engine A-1.0, Engine B-1.1, Engine
B-1.2, Engine B-1.2 + game forecasts, R-props-1, CatBoost, player_sim (S1's simulator), player_sim_recalibrated, game_sim_props, T-props-1,
T-props-2, TabICLv2, tabpfn_v2, tft_v1, c1, c2, c3, c6, r_tft, r_lgbm_tft, TabFM, and the averages "every model" and "the 42 models". The props
mix is added for 2025 only (its weights were fitted on 2024), through its simulator part.

**Way 2, refitted.** The model is fitted again, exactly as its existing test fits it, with ten columns added: the three receiver changes, the four
offense changes, the two defense numbers, and a flag for no information. Models: the fitted Market Hawk models (the list above from ridge_v1 to
r_lgbm, without elo_v1, kalman_gs_v1 and bayes_od_v1, which take no inputs), Engine B-1.1, Engine B-1.2, Engine B-1.2 + game forecasts, R-props-1
and CatBoost. A model that cannot be rerun is named with the reason. T-props-1, T-props-2, TabICLv2, tabpfn_v2, tft_v1, TabFM and the blends that
use them are slow to refit and get way 1 only; the simulators, Engine A and the projections cannot take a new column and get way 1 only.

**Not covered:** Engine B-1.0 (its inputs used who played), E-props-1 (2022-2023 only on file), props mix v2 (fitted on 2024-2025).

## Picks and scores, each prop type on its own, never combined
Lines: 2024-2025, DraftKings' line for each player and game (the edge audit's saved offers). Pushes and players who did not play are out.
1. **Pick the side (decides).** Over if the chance is above 50%, else under. Score: share of picks that win, with coverage minus without.
2. **Good price and model (reported).** The live rule F1: a price better than the other books' fair price (all four methods, two or more other books)
   AND the model's chance above break-even; one bet per player and game at the best price edge. Number of bets, share won, return, with and without.
3. Return of the picks in 1 at DraftKings' price, and log loss at DraftKings' line (reported).

## Decision
For each prop type the row "average of every model" decides, once for way 1 and once for way 2 (the average of the refitted models): coverage is
accepted for that prop type and way if the share of winning picks goes up and the chance it helps is above 50% (whole weeks resampled 20,000 times).
Every model's own row is given the same reading. The number of models that improve is shown next to the number that improve when the coverage
columns are shuffled between players within a season (way 1: 200 shuffles; way 2: one shuffle). A change that does nothing passes about half the time.
Footnote: two-sided p with Holm over the six deciding rows.

**What it can see.** Before any result is read, `count` prints how many picks change sides and the smallest change in winning share that would show
80% of the time (2.8 x square root of the changed picks / all picks); it is committed with the settings.

## Checks
Hand cases; a game's own plays never enter its row; a planted coverage effect is found and shuffled columns give none; way 2 without the
columns against the saved chances; a fresh reviewer recomputes the deciding rows.

## Amendment 1, 2026-12-31 (before any 2024-2025 result was read)
The count step showed the refitted ridge models moving receptions by 21 points on average, with real and with shuffled columns alike. Cause: the
new sack column. The labels leave out every sack and scramble of 2018-2022 (0% labeled; 98.5% or more from 2023), so until then that column should be exactly zero but held rounding dust of
1e-16; the ridge code divided by that spread and its 2023 forecasts came out in the billions, which spoiled the spread used for 2024 and 2025.
The coverage inputs are now rounded to ten decimals, and every refit with real or shuffled columns was run again. A first fix, inside the scaling
step and with a wrong explanation (an old input), had no effect and was taken out. Only forecasts and pick counts had been looked at.

## Amendment 2, 2026-12-31 (after the first scoring; reported rows only)
Rule F1 needs two other books on the same line, which gave no receiving yards or passing yards bets. A second good-price view was added in
which the other books' lines are moved to the bet's line with the edge audit's table (`moved_line`). It decides nothing. The deciding rows did
not change. The fresh reviewer also ran five more shuffles of way 2.
