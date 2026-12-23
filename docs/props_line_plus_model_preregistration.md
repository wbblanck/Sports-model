# Does any model add to DraftKings' line? Rules (2026-12-22)

Will said yes to writing these, asked how an expert statistician and betting researcher would review them, and said yes to the changes, a fresh review and then the run.
Code: `scripts/line_plus_model.py`, `src/nflbet/quant/line_test.py`; tests `tests/test_line_test.py`, `tests/test_line_plus_model.py`. Frozen by the commit that adds the line
"Frozen" at the end. Every model's chances were made before that commit; making them reads no 2024-2025 result, except that a season's model learns from the seasons before it
and that some known-answer checks recompute accuracy scores already on record.

## Question
DraftKings' price gives a chance for every prop. Does also knowing a model's chance predict the result better than the price alone? A model can be worse than
the price overall and still add something to it.

## Prices
DraftKings lines of 2024 and 2025 (`data/props/an_props_*.csv`), weeks 2-18, with the screens of `docs/engine_newmarkets_preregistration.md`. They carry no
timestamps. Props that match a row the models forecast:

| Stat | 2024 | 2025 |
|---|---|---|
| Passing attempts | 453 | 449 |
| Completions | 450 | 451 |
| Passing yards | 462 | 455 |
| Passing touchdowns | 382 | 403 |
| Interceptions thrown | 460 | 434 |
| Carries | 723 | 651 |
| Rushing yards | 816 | 854 |
| Receptions | 1,926 | 1,861 |
| Receiving yards | 1,990 | 1,886 |
| Passing + rushing yards | 131 | 135 |
| Rushing + receiving yards | 328 | 280 |
| Anytime touchdown (yes price only) | 2,691 | 2,649 |
| **All** | **10,812** | **10,508** |

Longest reception, longest rush and longest completion have no saved 2024-2025 lines, so they cannot be tested.

## Models (43)
- **Market Hawk (35):** constant_v1, ridge_v1, ridge_v2, ridge_v3, ridge_v3_int, ridge_v2_open, bias2, win10, w6, wins, xgb_v1, xgb_v2, xgb_v3, xgb_v3_shallow,
  xgb_v3_deep, xgb_v3_huber, xgb_v3_huber_35, elo_v1, kalman_gs_v1, bayes_od_v1, blend_rx2, blend_rx3, blend_rxe3, blend_rx, c4, c5, stack_v2, stack_eq_v2, oa, mkt,
  oa_mkt, xgb_huber_oa, blend_oa, lgbm, r_lgbm.
- **Projections (2):** P1 projection, recalibrated projection.
- **Engines (2):** Engine A-1.0, Engine B-1.2.
- **Rebuilt so they no longer know who played (3):** Engine B-1.2 plus game forecasts, CatBoost, R-props-1. Same settings as before; only the "who is active" input is
  replaced by B-1.2's (the players listed before the game).
- **The average of the other 42 (1):** the plain average of their chances on the log-odds scale, where at least 20 of them have a forecast.

**Left out, and why**
- Engine B-1.0, Engine B-1.1, the first version of Engine B plus game forecasts, and the first versions of CatBoost and R-props-1 use an input built from who played. It
  could look like knowledge the line does not have.
- The prop simulator and both game simulators forecast only players who recorded a stat, and only 2025.
- tabpfn_v2_wk, c1w, c2w, c3w and c6w, the five weekly TabPFN models: Will chose to skip them for now.
- The props mix and TabPFN side rule: the mix already contains DraftKings' price, and the side rule picks sides from T-props-1, which is paused.
- Market Hawk's research experiments (branch claude/project-thread-v7u3gy), left out of the earlier all-models test too.
- T-props-1, T-props-2, TabICLv2, tabpfn_v2, tft_v1, c1, c2, c3, c6, r_tft and r_lgbm_tft: the slow models, paused.

## Test
- **Per model, one logistic regression over both seasons:** log-odds(over) = a + b x log-odds(DraftKings) + **c** x log-odds(model), with **its own a and b for each of the 12 stats**.
  Without that, a lean of DraftKings' prices on a whole stat could be credited to a model that knows nothing about players. Model chances are kept between 0.001 and 0.999.
- **c is the model's weight. c = 0 means it adds nothing to the line.** One weight per model over all 12 stats: a model that helps on one stat only can be missed.
- **Statistic:** the week-clustered t statistic of the score for c at c = 0, one-sided for c above zero. The 34 weeks (17 in each season) are the independent units.
- **All four house-cut methods:** proportional, additive, power and Shin. A model must pass with every one. On two-way prices with a cut, additive and Shin are the same number.
  Anytime touchdown has only a yes price, so none of the four applies; its own a and b take up the cut.
- **Order and level (one-sided 0.025 in all):**
  1. **The average of the 42 models** is tested at 0.0125 (t with 33 degrees of freedom, largest p of the four methods).
  2. **The 42 models** are tested with Romano and Wolf's step-down: 100,000 draws of random signs per week, the same signs for all models, so that models that resemble each
     other are not corrected as if they were unrelated. Their level is 0.0125, or 0.025 if the average passed.
- **ADDS TO THE LINE:** passes. **NOT SHOWN:** does not. Run once.

**Results:** graded as in `docs/props_all_models_test_preregistration.md`. Players who did not play are void. Whole-number lines, prices with one side missing, a house cut of 10%
or more, and lines with a proportional no-vig chance outside 35-65% are left out (the same props for all four methods). Two anytime-touchdown lines whose name rule picked
the wrong player (Jermar Jefferson, Mack Wilson) are left out.

**Reported beside every verdict, not judged**
- **Worth betting:** the share of props where the fitted chance beats DraftKings' price, and the average edge there. It is fitted on the same results, so it flatters:
  with made-up results in which no model adds anything it was about 14% of props. The same figure without the model stands beside it.
- c with constant_v1 (which knows only the stat and position) in the regression too: how much of a weight is left beyond the height of the line.
- c by house-cut method and by stat.
- Weights from 2024 used on 2025: change in log loss, and a money replay (sides with a 3% edge or more: bets, wins, return), beside the same replay without the model.

## What the test can find
Made-up results on the real prices and all 42 models' real chances, with a player-blind lean of 0.1 log-odds planted on every stat (up for half of them, down for the
others) (`python scripts/line_plus_model.py power`). The average model's view beyond the line has a standard deviation of 0.39 in log-odds, Engine B-1.2's 0.43.

| | c = 0 | 0.05 | 0.10 | 0.15 | 0.20 |
|---|---|---|---|---|---|
| The average adds with weight c: the average passes | 1% | 22% | 69% | 99% | 100% |
| Only Engine B-1.2 adds with weight c: B-1.2 passes | | 9% | 55% | 92% | 100% |
| Only Engine B-1.2 adds with weight c: the average passes | | 16% | 61% | 94% | 100% |

The middle number of correlations between two models' views beyond the line is 0.77, so a model can pass because it resembles the one that adds something. With nothing
adding, any pass at all came up in 14 of 660 runs (2.1%; limit 2.5%). 100 runs for each other entry.

## What a result would mean
- 2024 and 2025 have been used many times here, including for this question with Engine B-1.2 and T-props-2 on the six original stats (nothing added,
  `docs/props_anchored_results.md`). Engines A-1.0 and B-1.1 were also compared with these lines on the newer stats.
- So "adds to the line" is a candidate, not a proven edge, and not a verdict that bets on it make money. Its weights would be frozen and checked once on 2027 games, under rules
  written before that season.
- **The prices have no timestamps.** A model may know something from after the price was taken: Engine B-1.2 and the three rebuilt models read that week's injury report, Engine A-1.0
  the game-day active list (published about 90 minutes before kickoff), and both projections that game's closing line (mkt, oa_mkt, lgbm and r_lgbm use closing lines of past
  games only). This cannot be repaired. A pass by one of them says so.
- **Two known faults that a pass must name:** both projections use a league average that includes later games of the same season, and the Market Hawk models with weather inputs use
  the recorded weather, not a forecast.

## Review and freeze
A fresh reviewer (2026-12-22) checked the code and rules before any result was read: the statistic against an independent one, the false-pass rate with made-up results, 192
Market Hawk chances, all prices against the source files, and the rebuilt models' inputs. Changed because of it: the note on which models use closing lines or the active list. The
rebuilt CatBoost and Engine B plus game forecasts were still being computed, so their files were not reviewed; their code was.

**Frozen 2026-12-22.** Chances file `data/cache/line_plus_model/chances.parquet`, sha256 `e8a566dadfcb3a00bad4bae8177ba60db8d0ff3adcc6ac4d1f811d75eaca52e5` (checked by the run).
B-1.2 and B-1.2 plus game forecasts have no forecast for 46 of the 21,320 props, CatBoost and R-props-1 for 43.
