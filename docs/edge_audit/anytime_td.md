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

## Part 2: rules (written before any bet, return or accuracy figure of these forecasts on priced players)

The TabFM thread locked its anytime touchdown rules first (`docs/props_tabfm_td_preregistration.md` at commit 419728c, branch `claude/project-thread-lnqs0d`). These are the same rules, so the models can be compared. Its results page was not
opened before this was locked; its thread said that TabFM's 2023 profit came from the wrong FanDuel prices below.

**Good price.** Most books post no "no" price, so the house cut cannot be removed and there is no fair price. A price is good when it pays more than the other books pay for the same player.
- Break-even chance = 1 / decimal odds. **Price edge** = the average break-even of the other books minus this book's. At least one other book. A quote under half the others' average is dropped as an error, then everything is worked out again.
- "Yes" side only. One bet per player and game, the largest price edge, $5 flat. Pinnacle counts as another book but is not bet. No snap and no stat line: void.

| Rule | Bet only when |
|---|---|
| All | the price is good and the model's chance is above the price's break-even |
| T1 | the price is good and the model's chance is 3%+ above break-even (chance / break-even - 1) |
| TO | the price pays 5%+ more than the next book and the model's chance is 3%+ above break-even |

**Prices.** 2023: DraftKings, FanDuel, bet365. 2024-2025: DraftKings, FanDuel, BetMGM, BetRivers from the Action Network files, and ESPN BET. None of these carries a time, so two books may not have been live together: **not evidence that a bet
was available.** 2026: the Endzone archive (weeks 8-11), Novig and Pinnacle, each player taken at one moment. 2024 has two books for few players after week 1, so 2024-2025 is close to 2025 alone.

**One difference from the TabFM test: wrong prices dropped.** The TabFM thread warned about FanDuel's 2023 prices. Checked here on prices alone, every pair of books in every week with 10 or more shared players: in three sets, a book's prices
disagree with every other book's. In each, at most 53% of shared players have break-evens within a factor of 1.67 of the other book's; everywhere else it is 75% or more. The error screen above keeps those that land just above half, and they
would then look like the best price.
- FanDuel 2023, weeks 16-18 (18% to 23% within that factor)
- FanDuel 2024, weeks 1-14 (0% to 12%)
- BetMGM 2025, weeks 16-18 (22% to 53%): **may be real**, see below

**BetMGM 2025 weeks 16-18: every number is shown with and without them.** They were dropped here on the price gap alone, before any result (commit e368c89). After that, and before this lock, Will said that BetMGM's price on Audric Estime in week 16
could be real, and the TabFM thread checked those weeks against results: BetMGM's quotes scored 8.6% against 12.1% implied, the same ratio as its earlier weeks (14.6% against 19.7%), which does not look like another bet. That check used outcomes,
so it does not change what is judged: the judged tests stay without those weeks as committed, and the same 2024-2025 numbers with them kept in stand beside, unjudged. If a verdict would differ, the report says so. The two FanDuel sets stay out in
both (the TabFM thread's check: 8.4% implied and 18.1% scored in 2023; 1 scorer in 440 quotes in 2024).

**Accuracy of the yes picks, reported first** (Will: "What matters for anytime TD is predicting accurately on the yes's"). For each model, among priced players it covers:
- each week's 5, 10 and 25 likeliest scorers against the same number by the books' average price: the share that scored;
- how often the player scored when the chance was in a 10-point range; for each rule's picks, the share that scored, what the model said and what the price needed; log loss.
- **One test per model, added here** (the TabFM test reports this without pass or fail; with this many models some will look good by luck): the weekly top 10, 2024-2025, the model's share that scored minus the books', one-sided t over weeks, Holm over
  all judged models at 0.05. Needs 10+ weeks.

**Betting tests.** Each model x rule x 2024-2025 and 2026. **PASS:** 100+ bets, 10+ weeks, return above zero, and the one-sided p (week-clustered) survives Holm at 0.05 over every such test that has 100+ bets and 10+ weeks before voids; that list is fixed
in the lock from bet counts alone. **CAN'T TELL:** under 100 bets or 10 weeks. Otherwise **NOT SHOWN**. 2026 has 4 weeks of prices at two books, so its rows cannot pass; they are reported. The p corrected over six, as the TabFM test does for its one
model, is saved beside it for comparison and decides nothing.

**Not judged:** 2023 (several models were tuned on 2022-2023). player_sim and game_sim_props (no chance for a player who ended without a stat line, 34 of the 1,650 priced player-games of 2025 that the models cover; that is known only after the game and flatters
them). TabFM: its thread shared its chances; it is shown on these prices for comparison and judged by its own test.

**Power.** The lock holds, for each cell, the smallest true return found 80% of the time at the first Holm step, from bet counts and prices alone. Longshot prices make returns swing widely, so these are large; a model that is a few percent ahead can end as
NOT SHOWN.

**Also reported, not tested:** price alone on all players and on the model's players; the model alone at its best price.

**Who gets a chance.** The models' sample: players with enough recent carries or targets who played. Of the priced player-games at two or more books that is 1,868 of 3,797 in 2023, 183 of 379 in 2024 (155 of them in week 1), 1,650 of 3,754 in 2025 and 168 of 427 in 2026. The rest have no model chance and cannot be bet here.

**Checks before the run.** Hand cases and a planted signal and noise (`tests/test_edge_td.py`); touchdown results against the audit's own counts for 11,476 player-games (0 differ); the price table before the dropped weeks against the TabFM test's own code
(22,539 prices, all equal). The run needs its committed lock, refuses a second run, and a fresh reviewer checks the verdicts.

**Two notes on the forecasts, before the lock.**
- T-props-1 is not exactly repeatable. Three runs of the same 175 player-games (2026 week 15; two of them alone, one among 2,489) differ by 0.7 to 0.8 points on average and 5.4 at most, whether or not other players are asked about. The slow models
  (T-props-1 except in 2026, T-props-2, TabICLv2, tabpfn_v2, tft_v1 and the blends with them) were asked only about priced player-games. The chances judged are the ones fingerprinted in the lock.
- The game simulator's saved 2026 volumes had been overwritten with week 15 alone by a replay on 2026-12-23, after the audit's own chances were made. They were made again; all 145,384 of the audit's 2026 simulator chances come out identical.

## Part 3: how the paper rule is chosen from this test (written before any result)

Will chose on 2026-12-23 to record anytime touchdown on paper as its own fourth rule, beside F1, F2 and F4, written and locked after this test and before the first game it counts. So that the choice is not made by picking the
best-looking row afterwards, it is fixed here:
- If any model x rule cell for 2024-2025 is a PASS, the paper rule uses the passing cell with the smallest corrected p.
- If none passes, it uses F1's own idea: the average of every quick model, rule "All" (a good price, and the model's chance above the price's break-even). Its bets that also meet T1 and TO are counted apart.
- Either way it is one rule, yes side only, $5 on paper, no orders, with its own record. The test results are not evidence for the paper rule beyond their verdicts.
