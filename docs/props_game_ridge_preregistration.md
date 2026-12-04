# Game-level ridge forecasts as features for player props: pre-registration (2026-12-04)

Will asked (2026-12-04, thread "Test ridge v3 for player props") whether market-hawk's game-level ridge forecast could
help player props. This file is committed before any data for this test is fetched, built or read. It covers the
exploration phase only. The confirm run is a separate step that waits for Will.

Related: `docs/props_ridge_tabpfn_preregistration.md` (draft PR #5, other thread) tested a player-level ridge (R-props-1)
on 2022-2023: better than the frozen baselines in all six markets, worse than Engine B-1.1 in all six. That is not
repeated here. This test asks a different question: does a **game-level** forecast, which B-1.1 does not have, add
information to B-1.1?

## Why there is something to test (checked in code, 2026-12-04)
- `src/nflbet/engine/challenger/design.py` builds B-1.1's inputs only from trailing 8-game team and opponent averages
  (volume, yards, plays, points scored and allowed). Its header says "nothing about the game itself enters", and
  `engine_b_tune_B-1.1.md` lists "backs with the game margin (Engine B has no margin variable)" as not modelled.
- market-hawk `ridge_v2` (commit 3d0b85f): ridge on point-in-time Elo and Kalman ratings, trailing points, EPA per
  play, expected-starter QB status (Out/Doubtful on the injury report dated before the prediction time) and schedule
  flags; it forecasts a game's home margin and total with a prediction time of kickoff minus 24 hours. It uses no
  betting line (`features.py`: "nflverse lines (unknown capture time)" are listed under "Not used").
- Prior evidence against a large gain: on market-hawk's own backtest the ridge forecast is a modest game predictor
  (margin MAE about 10.16 and total MAE about 10.65 pooled over 2018-2024, experiment 20261125-v2-epa-qb-01), and a
  TabPFN stack on ridge_v3 did not beat the line (branch claude/project-thread-tkl3o7). The closing line is not an
  allowed input here (engine rule: no price as an input).

## Question
Does adding ridge_v2's pre-game margin and total forecasts as two features to Engine B-1.1 lower CRPS in the six prop
markets, compared with B-1.1 itself?

## Seasons (docs/engine_preregistration.md governs)
| Seasons | Role here |
|---|---|
| 2010-2017 | history for rolling features (nflverse for props); market-hawk's own history for the ridge |
| 2018-2021 | fit (props-model coefficients; the ridge forecasts for these games are walk-forward, see below) |
| 2022-2023 | exploration: the only seasons scored in this phase |
| 2024-2025 | untouched here: not fetched, not read. Confirm, once per frozen version, outcomes only |
| 2026, 2027 | untouched. Test M for A-1.0 and B-1.1 is frozen on 2026 weeks 11-18; nothing here touches it |

Only nflverse 2010-2023 is fetched (`scripts/engine_ingest.py 2010-2023`), and for the ridge only games through
2023. No price of any kind is used. Nothing chosen here is re-chosen on 2024-2025.

## The game forecasts (G)
- **Source:** market-hawk at commit 3d0b85f, imported read-only from a checkout (not copied), model `ridge_v2`
  **without weather**. Weather stays out: it is the only difference between `ridge_v2` and `ridge_v3`, wind already
  failed for props (signal D, `docs/signals_report.md`), and market-hawk's backtests read recorded rather than
  forecast weather, which is optimistic.
- **Walk-forward for every game used, including the fit seasons:** each game's forecast comes from a ridge fit that
  used only games whose results were available 24 hours before that game's kickoff (market-hawk's weekly rolling
  origin, `season_wf_weekly_v1`, test seasons 2018-2023). A single ridge fitted on all history would give the fit
  seasons in-sample forecasts, and the props model would learn to trust them too much.
- **Columns:** home margin forecast and total forecast. Converted to the player's team's view: `g_margin` = forecast
  margin for the player's team (home margin for home players, its negative for away players), `g_total` = forecast
  total. Two columns per volume model, added to `design.matrix` after the existing columns, with a missing flag on
  `g_total` (value 0 and flag 1 when a game has no forecast). No other column is added, none removed, no transform.
- **Game ids:** market-hawk's games are matched to nflverse `game_id` by season, week, home and away team. Unmatched
  games and games without a forecast are counted and reported; their rows keep the flag. If more than 2% of the
  scored rows have no forecast, the result is reported as such and the test is not graded until the cause is found.
- **Forecasts are saved** to `data/backtests/game_ridge_v2_forecasts_2018_2023.csv` with the market-hawk commit hash
  and a SHA-256 of the file before any prop outcome is joined.

## Arms
- **B-1.1 (comparator):** refit with the unchanged code on the same rows (`engine_b_tune.py` path: fit 2018-2021,
  yardage tail scales on 2022-2023, 4,000 runs per row, per-market runs drawn with seed `[1, i]`, no copula, which
  leaves marginals unchanged). Reproduction check: its CRPS per market must equal the `independent_crps` recorded in
  `data/backtests/engine_b_tune_B-1.1.json` within 1% (simulation noise and nflverse revisions). If not, reported
  and the refit comparator is still the one used, since both arms then go through identical code.
- **B-G (candidate):** the same code and settings with the two game columns added. **Everything else is fixed:** the
  family per market (`model.FAMILY`) is not re-chosen, no hyperparameter is tuned, one variant only.

## Statistic and decision rules (exploration)
- Per row: CRPS of B-G minus CRPS of B-1.1 (same rows, same seeds); week-clustered bootstrap (season-week clusters),
  10,000 resamples, seed 0, `engine.scoring.paired_bootstrap`; two-sided p-value from the same bootstrap.
- **Family:** 6 markets, Holm-corrected at 0.05 (`nflbet.quant.stats.holm`).
- **A market is carried to the confirm step only if all hold:** (1) Holm rejects; (2) the mean improvement is at
  least 1% of B-1.1's CRPS in that market (my choice, before data: under 1% a new engine version and its extra
  Test S level are not worth it; Will may veto); (3) the improvement has the same sign in 2022 and in 2023 on its own;
  (4) the placebo (below) shows no Holm rejection in that market. "Nothing is carried" is a valid result.
- **Reported, not gated:** B-G against the frozen baseline; coverage of the central 50/80/90% intervals against what a
  perfect forecast would show; pinball loss at 0.05-0.95; mean bias; by position; the fitted coefficients on `g_margin`
  and `g_total` for the count models.
- **Power:** for every market, the bootstrap SE and the smallest difference detectable at 80% power at the first Holm
  step: 3.480 x SE (two-sided 0.05 / 6 = 0.00833, so z = 2.638, plus 0.842 for 80% power), in CRPS units and as a
  percent of B-1.1's CRPS. A market that does not reject but has a detectable difference above the 1% floor is
  reported as underpowered, not as "no effect". Planning figure only, taken from the SEs of the other thread's
  ridge-vs-B-1.1 comparison (a different, noisier pair; a pair of nearly identical models should have a smaller SE),
  detectable difference as percent of B-1.1 CRPS: pass_att 2.5%, pass_yds 4.8%, rush_att 1.2%, rush_yds 2.0%,
  rec 0.6%, rec_yds 1.2%. So the 1% floor may be out of reach in pass_yds, pass_att and rush_yds at this sample
  size; the actual figures come with the result.
- Not computed here: any blend of B-G with Engine A or B, any price comparison, any 2024+ outcome.

## Validation on known answers (run and passing before any real score is read)
1. **Ridge reproduction:** the walk-forward `ridge_v2` forecasts, scored against 2018-2023 results, reproduce
   market-hawk's recorded per-season MAE (margin: 2018 9.990, 2019 10.535, 2020 10.038, 2021 11.107, 2022 8.901,
   2023 10.424; total: 11.041, 10.940, 10.657, 11.065, 10.614, 10.417; experiment 20261125-v2-epa-qb-01) within 0.02. If
   not, the phase stops.
2. **Point in time:** changing one game's final score changes no forecast for that game or any game before it, and a
   game's forecast does not change when its own kickoff-day injury reports dated after the cut-off are altered.
3. **Hand cases:** margin sign for home and away players; missing flag set exactly where there is no forecast.
4. **Planted signal found, noise not:** on synthetic negative-binomial volumes whose mean depends on the game margin,
   B-G beats B-1.1 with a week-clustered interval below 0; with outcomes independent of the game forecast, it does
   not (interval contains 0 or lies above).
5. **Placebo on the real data:** `g_margin` and `g_total` shuffled across games within each season-week (the link
   between a forecast and its own game is broken, the marginal distribution is kept), B-G refit, scored on 2022-2023.
   It must show no Holm rejection in any market. If it does, the code is wrong and the phase stops.

## Not allowed
Reading or fetching 2024-2025 or 2026 data for this test; any price or betting line as an input; weather; adding or
changing a column, family, market or hyperparameter after seeing a 2022-2023 result; any cron schedule or polling
job; any new pick list.

## If something passes: the confirm step (not run in this phase)
Per carried market: freeze B-G (version label B-1.2, parameters hashed, ridge forecast file hashed, market-hawk commit
recorded) and run Test S once on 2024-2025 under the engine rules (docs/engine_preregistration.md): against the frozen
baselines and against B-1.1's recorded scores, week-clustered bootstrap, level 0.05 divided by 6 markets and by the
number of Engine B versions run on 2024-2025, this one included (3). Two things need Will first: (1) the ridge
forecasts for 2025 require reading market-hawk's locked 2025 holdout (an access-log entry there; `read_holdout`); if he
declines, the run is 2024 only and is declared so before it is made; (2) approval of the run itself. The script refuses
a second run. B-G does not enter Test M (frozen) or the paper fills; live use would need a 2026 forecast feed and its
own pre-registration.

## Feasibility to report with the results
Whether the market-hawk pipeline and its nflverse inputs (play-by-play EPA, injury reports) could be fetched and run
here; the number of games without a forecast; wall time and memory.

## Result of the exploration run (2026-12-04; `docs/props_game_ridge_explore.md`)
Run once by `scripts/props_game_ridge_explore.py`, committed before it ran, with no change to any arm. Nothing is
carried to a confirm run.
- Validation 1 (ridge reproduction): exact, differences about 1e-15 in all six seasons, margin and total. Validation 2
  (point in time): scrambling every score from week 10 of 2020 changed no forecast up to week 10 and all 122 later ones;
  an injury row dated after a game's prediction time changed nothing, one dated before changed the forecast. Validations
  3 and 4 are `tests/test_props_game_ridge.py`. Validation 5 (placebo): no Holm rejection in the improvement direction.
- B-1.1 refit reproduced its recorded tune-season CRPS to 0.00% in all six markets. No scored row lacked a forecast.
- B-G minus B-1.1: no market passes Holm; gains between -0.07% and +0.11% of B-1.1's CRPS, none near the 1% floor. The
  smallest difference detectable at 80% power was 0.03% to 0.45% of B-1.1's CRPS by market, so a gain of 1% would have been
  seen; the planning figures above were too pessimistic (the paired standard errors for two near-identical models are
  much smaller than for ridge-vs-B-1.1).

Implementation notes (nothing here changes a rule above):
- Forecasts are matched to feature rows by nflverse `game_id`, with relocated franchises mapped to the current code
  (OAK to LV); a first attempt matching raw team codes left 445 rows of the 2018-2019 Raiders without a forecast, fixed
  before any scoring.
- nflverse `games.csv` is a single file that contains later seasons. It was cut to seasons through 2023 by the season
  column before anything else read it; no 2024+ row was inspected, and the 2025 holdout was never loaded.
- The pre-registered placebo rule said "no Holm rejection"; it is read as no rejection in the improvement direction (a
  worsening from noise columns is not a code bug). No placebo market rejected in either direction.
- The feature table for 2010-2023 was built by `scripts/props_game_ridge_build_features.py` (the same pipeline as
  `engine_feature_check.py`, whose 2024-2025 seasons and leakage scramble were not run here).
