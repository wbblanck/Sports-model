# Does any model add to DraftKings' line? DRAFT rules (2026-12-22, nothing run)

Will said yes to writing these on 2026-12-22. **Draft: nothing below runs until he has read it.** It is frozen by a commit that removes the word DRAFT. So far
only counts of matched lines and a simulation with made-up results have been computed; no real result was read for this question.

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
| Anytime touchdown (yes price only) | 2,692 | 2,650 |
| **All** | **10,813** | **10,509** |

Longest reception, longest rush and longest completion have no saved 2024-2025 lines, so they cannot be tested.

## Models (43)
- **Market Hawk (35):** constant_v1, ridge_v1, ridge_v2, ridge_v3, ridge_v3_int, ridge_v2_open, bias2, win10, w6, wins, xgb_v1, xgb_v2, xgb_v3, xgb_v3_shallow,
  xgb_v3_deep, xgb_v3_huber, xgb_v3_huber_35, elo_v1, kalman_gs_v1, bayes_od_v1, blend_rx2, blend_rx3, blend_rxe3, blend_rx, c4, c5, stack_v2, stack_eq_v2, oa, mkt,
  oa_mkt, xgb_huber_oa, blend_oa, lgbm, r_lgbm.
- **Projections (2):** P1 projection, recalibrated projection.
- **Engines (2):** Engine A-1.0, Engine B-1.2.
- **Rebuilt so they no longer know who played (3):** Engine B-1.2 plus game forecasts, CatBoost, R-props-1. Same settings as before; only the "who is active" input is
  replaced by B-1.2's (the players listed before the game).
- **One bundle (1):** the plain average of the other 42 models' chances (on the log-odds scale) where at least 20 of them have a forecast.

**Left out, and why**
- Engine B-1.0, Engine B-1.1, the first version of Engine B plus game forecasts, and the first versions of CatBoost and R-props-1 use an input built from who played. It
  could look like knowledge the line does not have.
- The prop simulator and both game simulators forecast only players who recorded a stat, and only 2025.
- tabpfn_v2_wk, c1w, c2w, c3w and c6w, the five weekly TabPFN models: Will chose to skip them for now.
- The props mix and TabPFN side rule: the mix already contains DraftKings' price, and the side rule picks sides from T-props-1, which is paused.
- Market Hawk's research experiments (branch claude/project-thread-v7u3gy), left out of the earlier all-models test too.
- T-props-1, T-props-2, TabICLv2, tabpfn_v2, tft_v1, c1, c2, c3, c6, r_tft and r_lgbm_tft: the slow models, paused.

## Test
- For each model, one logistic regression over both seasons: log-odds(over) = a + b x log-odds(DraftKings) + **c** x log-odds(model). Anytime touchdown has its own a
  and b, because only its yes price exists. DraftKings' chance has the house cut removed, except for anytime touchdown (next point). Model chances are kept between 0.001 and 0.999.
- **All four house-cut methods:** proportional, additive, power and Shin. The whole test is run with each. A model's p-value is the **largest** of its four, so it passes only
  if it adds to the line whichever way the cut is removed; that needs no extra correction. On two-way prices with a cut, additive and Shin are the same number. Anytime
  touchdown has only a yes price, so none of the four can be applied to it; its own a and b take up the cut.
- **c is the model's weight. c = 0 means the model adds nothing to the line.** The model forecasts themselves were made before each season, as in
  `docs/props_all_models_test_preregistration.md`.
- Weeks are the independent units (week-clustered standard error, t distribution, weeks - 1 degrees of freedom). One-sided 0.025 for c above zero, Holm over 43.
- **ADDS TO THE LINE:** passes Holm. **NOT SHOWN:** does not.
- Run once.

**Results:** graded as in `docs/props_all_models_test_preregistration.md`. Players who did not play are void. Whole-number lines, prices with one side missing, a house
cut of 10% or more, and lines with a proportional no-vig chance outside 35-65% are left out (the same props
for all four methods).

**One weight per model over all 12 stats.** A model that helps on one stat only can be missed by this. Its per-stat weights are shown but not judged.

**Reported, not judged:** each model's c per stat; the same fitted on 2024 and scored on 2025; the four house-cut methods side by side; and a money replay on 2025 with the 2024 weights: every side whose chance
makes DraftKings' price worth at least 3% per unit, with bets, wins and return.

## What the test can find
Simulated with made-up results on real 2024-2025 DraftKings prices and Engine B-1.2's real chances (B-1.2's view beyond the line has a standard deviation of 0.485 in
log-odds). 300 simulated runs each, at the strictest Holm step (0.025 / 43), with 21,322 props:

| True weight c | 0 | 0.05 | 0.075 | 0.10 | 0.125 | 0.15 | 0.20 |
|---|---|---|---|---|---|---|---|
| Found | 0% | 6% | 23% | 53% | 83% | 96% | 100% |

The size of the sample is reached by using the six original stats' prices more than once, so read this as a guide. Fitting on 2024 and scoring on 2025 was also tried
in simulation: at c = 0.20, with the 12,483 props of the six stats, it was found 8% of the time. That is why it is only reported.

## What a result would mean
- 2024 and 2025 have been used many times here, including for this question with Engine B-1.2 and T-props-2 on the six original stats (nothing added,
  `docs/props_anchored_results.md`). Engines A-1.0 and B-1.1 were also compared with these lines on the newer stats.
- So "adds to the line" is a candidate, not a proven edge. Its weights would be frozen and checked once on 2027 games, under rules written before that season.
- mkt, oa_mkt, lgbm, r_lgbm and both projections use closing game lines, which may be later than the prop price. A pass by one of them says so.

## Before the run
Hand cases; a planted weight found and pure noise not; every rebuilt model checked against its earlier score; a fresh reviewer.
