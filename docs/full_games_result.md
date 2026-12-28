# Quarterbacks who become starters: what was tested and what came out (2026-12-27)

Rules, choice and amendments: [full_games_preregistration.md](full_games_preregistration.md). Numbers:
`data/backtests/full_games_confirm.csv` (every run, subset, range and p) and `full_games_confirm_weeks.parquet`
(weekly sums behind the all-row, changed-row and posted-line figures). Code: `scripts/full_games_*.py`.

## The two faults
1. A player's average over his last 8 games counts a short relief appearance as a full game.
2. The nflverse depth chart keeps a starter who is ruled out at number 1, so the model reads his replacement as a
   listed backup.

## The fixes, chosen on 2022-2023
- **Depth chart fix (D):** count quarterback ranks over the players on the pregame list only.
- **Skip relief games (K6):** for the quarterback expected to start, games under 50% of snaps do not count.

K6 did not beat today's rule on Engine B. On the quick models it did (0.9991) but lost to D. It won for the props
simulator and the weighted projection, which read no depth chart.

Scores on 2022-2023 after the correction below (under 1 is better than today): Engine B, D 0.9996 against K6 1.0000;
quick models, D 0.9987, D6 0.9987 (a tie, D moves fewer rows), K6 0.9991. The pre-registration's table has the first run's D figures.

## 2024-2025 result
Change in the model's error, negative is better. "Chance it helps" is the share of 4,000 week-resamples where the
error went down.

| Model | Fix | Props | All props (95% range) | Chance it helps | Props the fix moved by over 5% | Props with a DraftKings line (95% range) | Passing attempts |
|---|---|---|---|---|---|---|---|
| Engine B-1.1 | D | 15,622 | −0.20% (−0.37 to −0.03) | 99% | −5.1% on 175 | −0.09% (−0.33 to +0.12) | −0.95% |
| Engine B-1.2 | D | 14,552 | −0.36% (−0.57 to −0.15) | 100% | −4.4% on 250 | −0.17% (−0.46 to +0.10) | −1.22% |
| 35 quick models | D | 33,790 | −0.35% (−0.58 to −0.14) | 100% | −3.3% on 905 | −0.11% (−0.38 to +0.14) | −1.37% |
| TabPFN T-props-1 | D | 6,348 | −0.09% (−0.24 to +0.04) | 90% | −5.9% on 104 | −0.04% (−0.20 to +0.10) | −0.08% |
| TabPFN T-props-2 | D | 5,938 | −0.47% (−0.75 to −0.20) | 100% | −6.0% on 210 | −0.20% (−0.54 to +0.10) | −0.91% |
| R-props-1 | D | 5,938 | −0.64% (−1.03 to −0.24) | 100% | −2.7% on 326 | −0.38% (−0.89 to +0.07) | −1.50% |
| CatBoost | D | 5,938 | −0.77% (−1.07 to −0.48) | 100% | −2.8% on 865 | −0.73% (−1.13 to −0.36) | −1.16% |
| Engine A-1.0 | D | 15,622 | +0.05% (−0.03 to +0.14) | 14% | +2.3% on 184 | 0.00% (−0.06 to +0.05) | +0.20% |
| Props simulator | K6 | 15,132 | −1.47% (−2.31 to −0.64) | 100% | −8.9% on 611 | −2.04% (−3.05 to −1.09) | −5.0% |
| Weighted projection | K6 | 15,232 | −1.69% (−3.23 to −0.30) | 100% | −2.6% on 639 | −2.98% (−4.91 to −1.18) | −5.5% |

Rounded chances of 100% are 99.5% or higher, not certainty.

- **On props that had a DraftKings line, the depth chart fix's gain cannot be told from zero for any model but
  CatBoost.** The range column shows it. The K6 gains for the props simulator and the weighted projection do hold
  there. That column is descriptive, and "chance it helps" is for all props.
- Receptions and receiving yards do not change (Engine A moves 80 rows of each by a hair, net 0.00%).
- "Props the fix moved by over 5%" for the quick models means rows that `ridge_v3` moved. On those rows the weighted
  projection (−14% to +10%) and R-props-1 (−5.8% to +1.0%) cannot be told from zero either.
- Of the 35 quick models, 30 improve by 0.25% to 0.58% and none gets worse. `constant_v1`, `ridge_v2_open`,
  `bayes_od_v1`, `kalman_gs_v1` and `elo_v1` do not read these inputs and do not change.
- The weighted projection gets slightly worse on rushing attempts (+0.28%) and rushing yards (+0.23%).
- Holm over the 10 rows: all stay under 0.05 except Engine B-1.1 (0.072), T-props-1 (0.39) and Engine A (0.39).

By the rule of 2026-12-24, every model in the table except Engine A takes its fix. T-props-1's case is weak (range
−0.24 to +0.04). Engine A already marks a recent starter and gets very slightly worse.

## A correction to the first run
A fresh review found that the first version of D used something not known before kickoff: in Engine B-1.1's table a
starter who was inactive on game day has no row, so the backup was moved up. D was fixed, the choice on 2022-2023 run
again (same answer: D, by less), and the confirm repeated for Engine B-1.1, Engine A, the quick models and T-props-1
(T-props-1 had not finished, so it has no first figure). That is a second look at 2024-2025 for them. Engine B-1.2,
T-props-2, R-props-1 and CatBoost read the full pregame list and were never affected.

| Model | All props, first run (wrong) | Corrected | Passing attempts, first run | Corrected |
|---|---|---|---|---|
| Engine B-1.1 | −0.50% | −0.20% | −2.16% | −0.95% |
| 35 quick models | −0.91% | −0.35% | −3.43% | −1.37% |
| Engine A-1.0 | +0.08% | +0.05% | +0.32% | +0.20% |

## Rattler (week 15, when he threw 35 passes): an illustration, not the tested models
These edit the frozen engines' inputs for his one row at forecast time, with the fitted numbers as they are. The
confirmed fix also refits the model on the new ranks, so a switched-on version may say something a little different.

| Edit to his row | Engine B-1.1 passes, yards | Engine B-1.2 passes, yards |
|---|---|---|
| None (as built) | 21.3, 133 | 25.1, 186 |
| Chart rank set to 1 (the adopted fix) | 26.5, 175 | 29.4, 198 |
| Relief games skipped only | 26.7, 215 | 28.7, 212 |
| Both | 31.3, 231 | 32.8, 230 |

Relief-game skipping was not adopted for either engine. The script for this table was a one-off and is not committed.

## Not run
- The 8 slow all-model versions: tabpfn_v2, tft_v1, c1, c2, c3, c6, r_tft, r_lgbm_tft.
- TabICLv2, Engine "B-1.2 + game forecasts", `player_sim`, `game_sim_props`, the props mix blend and mix v2.
- Engine A's touchdown, interception and longest-play markets and Engine B's combined markets.
- R-props-1 and CatBoost on completions, passing touchdowns, interceptions and touchdowns.
- The simple baselines, which stay as they are so the yardstick does not move.

## On the All models page (Will, 2026-12-28)
The depth chart fix is on that page from week 17, through `scripts/depth_fix_week.py` (run after step 4 of the week's
forecasts). It adds `depthfix.parquet` beside the saved files, which do not change, and no paper record reads it.

- Fixed there: the 35 quick Market Hawk models (every prop type), and B-1.2, R-props-1 and CatBoost (passing and
  rushing attempts and yards). Each is refitted on past seasons with ranks counted the same way. The quick models' spread and level are still set from
  their published past forecasts, made with the old ranks; the confirm set them from forecasts with the new ranks. On week
  16, switching between the two (2021-2025 forecasts in both) moved the mean chance of the 35 models by 0.0008 on average
  and 0.054 at most.
- Not fixed there: B-1.1 (as run live) and T-props-1, whose page versions take inputs that were not the tested ones;
  A-1.0, B-1.2 + game forecasts, the simulators, the projections and the 8 slow Market Hawk models, which did not take
  the fix or were not tested with it.
- Checked on week 16 (not published): Spencer Rattler was the one starter it moved. The mean of the 35 quick models for
  Rattler went from 21.6 to 26.3 passes on the same inputs. The other 29 starters moved by -0.25 to +0.39 passes. The 24
  backups read lower, 1.5 passes on average and at most 4.3. Receptions and receiving yards did not move.

## Still not switched on
No live pick, tracker or frozen record changed. The live Engine B, the TabPFN page and the weekly record forecasts
read the depth chart as published.
- `engine_forecast.py`, `props_ml_forecast.py` and `edge_week.py` pass the full depth chart.
- The live list of absent players also drops injured reserve and suspended players; the history test dropped only Out
  and Doubtful.
- A Questionable starter who then sits is still not handled.
