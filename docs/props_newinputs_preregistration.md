# Do target depth and red-zone work improve the player-prop forecasts? (rules, written before any forecast)

Will, 2026-12-24: "Yeah add target depth and red zone work". Research only. No engine, tracker, dashboard or frozen test
changes. Written before any model was run with the new inputs. Code: `scripts/newinputs.py`.

**Already looked at.** 2024-2025 outcomes have been seen many times for these markets; these columns have not been run on
them. Deep and outside target share were among the play-by-play columns tried on 2022-2023 on 2026-12-04, which did not
pass the bar used then.

## The new inputs (one fixed set, the same for every market, no variants)
From play-by-play, for each player, from his last 8 played games and again from the previous season. Each game's own plays
never enter its own row. Two-point tries, kneels and spikes are left out.
1. Average depth of his targets (air yards per target), and a flag when he had no target.
2. Share of his targets thrown 20 or more air yards.
3. Average depth of his own throws, and a flag when he had no throw.
4. His carries, targets and pass attempts inside the opponent's 20, each per game.
5. His carries plus targets inside the 5, per game.
6. His share of his team's carries plus targets inside the 20.
7. A flag when he had no earlier game in that window.

That is 11 columns per window, 22 in all.

## Models
Each is refit exactly as its existing test fits it, with the 22 columns added to its inputs and nothing else changed.
Settings, chosen heads, frozen TabFM arms and blend recipes stay as chosen without the columns.

- **First run:** TabFM; Engine B-1.1; Engine B-1.2; B-G; ridge_v1, ridge_v2, ridge_v3, ridge_v3_int, ridge_v2_open, bias2,
  win10, w6, wins; xgb_v1, xgb_v2, xgb_v3, xgb_v3_shallow, xgb_v3_deep, xgb_v3_huber, xgb_v3_huber_35; oa, mkt, oa_mkt,
  xgb_huber_oa, lgbm; blend_oa, r_lgbm, blend_rx2, blend_rx3, blend_rxe3, blend_rx, c4, c5, stack_v2, stack_eq_v2;
  R-props-1.
- **Second run (slower, same rules):** CatBoost, TabICLv2, T-props-1, T-props-2, tabpfn_v2, tft_v1, c1, c2, c3, c6, r_tft,
  r_lgbm_tft.
- **Left out, because they cannot take a new input without being rebuilt:** constant_v1, elo_v1, kalman_gs_v1,
  bayes_od_v1, P1 projection, recalibrated projection, prop simulator, game simulator (team volume), game simulator
  (player by player), Engine A-1.0, the props mix. Their forecasts still sit unchanged inside the blends that use them.

A model that cannot be refit or rerun as above is reported as not run, with the reason.

## Rows and scores
The rows of each model's existing test, the same with and without the columns. Score: CRPS; log loss for anytime
touchdown. Lower is better. Seasons: 2024-2025 decides. 2022-2023 is reported beside it and decides nothing.

## Decision
For each model: the percent change in mean score in each of its markets, then the plain average of those percents over
its markets. **The new inputs are accepted for that model if the 2024-2025 average is below zero** (more likely to help
than hurt, Will's standard of 2026-12-24). Reported first: the average, the share of 20,000 whole-week resamples (seed 0,
same weeks for every market) in which it is below zero, its 95% range, and the row count. Per-market changes are shown and
are not picked from. Accepting here changes nothing live; that needs a dated amendment and Will's word.

**Footnote statistics.** Two-sided p from the same resamples, with Holm correction across the models run.
**Power.** Adding five weather columns (ridge_v2 to ridge_v3, xgb_v2 to xgb_v3) moved the same average with a standard
error of 0.06% to 0.07% of the score over 36 weeks of 2024-2025, so a change near 0.2% is detected 80% of the time at the
5% level. Smaller changes can be accepted under the decision rule and still be noise; the reported chance says how likely.

## Checks
- Hand cases, including that changing a game's own plays leaves its row unchanged (`tests/test_newinputs.py`).
- Air yards and targets match nflverse's player totals on all 37,582 player-games of 2023-2024; throws plus spikes match
  its attempts on 37,581.
- Without the columns, each rerun must reproduce the saved forecasts of the existing test.
- **Shuffled control** (Engine B and the fitted Market Hawk models): the same 22 columns with rows mixed up within each
  season. It shows how far a score moves from columns that carry nothing. Descriptive.
- A fresh reviewer checks the verdicts.

## Amendment 2026-12-24 (1): picking the side of real lines (written before any side was counted)
Will, 2026-12-24: "Are you comparing to properly picking which side of the line?" Added after the accuracy results were
seen; it does not change the accuracy verdicts above.

- **Lines:** 2024-2025, DraftKings' line for each player-game and market (`dk_line` in the edge audit's saved offers, the
  file its lock names). 11 markets: passing attempts, completions, yards and touchdowns, interceptions, rushing attempts and
  yards, receptions, receiving yards, passing + rushing and rushing + receiving yards. Anytime touchdown and the three
  longest-play markets have no line in that file and are not covered. These lines carry no time.
- **Pick:** over if the model's chance of going over is above 50%, otherwise under. A result equal to the line, or a player
  who did not play, is left out.
- **Compared:** the share of picks that win, with and without the columns, on the same lines; whole weeks resampled (20,000
  draws, seed 0). A model accepts the columns on this measure if its share goes up. All lines pooled decides; markets are
  shown and not picked from. "Always under" on the same lines is shown beside it.
- **Models:** every model reported in the accuracy table, starting with TabFM (its forecasts were saved; the others are
  rerun, unchanged, to save theirs).
- This is a model-only measure: no price is read, so it says nothing by itself about making money.
