# Tracking the best model per market: forecasts only (rules, 2026-12-05)

Will (2026-12-05), after seeing which model scored best in each market in the bake-off: "these should be tracked." This file is committed before any tracking code is written or any forecast is saved. It is **forecasts only**: no line, price, edge, side or pick appears anywhere, consistent with Will's 2026-12-04 choice for the TabPFN tab ("Forecasts only, no picks"). A picks list would need its own CLAUDE.md exception. TabPFN's price test (docs/props_tabpfn_price_preregistration.md) is untouched and still covers pass_att and rush_att only.

## What is tracked
| Market | Model tracked | Why (2022-23 CRPS, docs/props_bakeoff.md and docs/props_followup.md) | How strong the case is |
|---|---|---|---|
| pass_att | TabPFN, T-props-1 (frozen) | best of five (4.86 vs B-1.1 5.21) | passed its held-out 2024-25 check |
| rush_att | TabPFN, T-props-1 | best (2.74 vs 2.84) | passed its held-out 2024-25 check |
| pass_yds | TabPFN, T-props-1 | best (40.91 vs 42.04) | **failed** its 2024-25 check against B-1.1 (not distinguishable); the lead rests on 2022-23 |
| rush_yds | TabPFN, T-props-1 | best (16.75 vs 17.01) | **failed** its 2024-25 check against B-1.1 (not distinguishable) |
| rec | Engine B-1.1 (frozen) | best (1.194; TabICLv2 level at 1.196, TabPFN worst at 1.233) | already forecast every week for Test M |
| rec_yds | TabICLv2, **I-props-1 (new, frozen here)** | nominal best (16.19) of three level models: TabPFN 16.22, B-1.1 16.22 | **a tie**, not a win; never tested on 2024-25 |
"Best" means lowest error on seasons already used for exploration. For rec_yds it is a tie, tracked because Will asked for the best of each market, and a tie is the weakest of the six cases. Nothing here validates a model; it records what each would have said, forward, before kickoff.

## Sample, saving and grading
- **Sample:** regular-season games kicking off in weeks **14-18 of 2026**. Week 13 (already saved, pass_att and rush_att only) is shown as descriptive and is not in the graded sample. Only five weeks are left, so this is a first forward record, not a verdict.
- **Saving:** same rule as the TabPFN forecasts. Each game is saved once, before kickoff, from information known then (ESPN injury snapshot at most 72 hours old, projected active list), and never rewritten; a game that kicks off before it is saved is dropped, not back-filled. Runs are started by hand (no schedules, no cron).
- **Outputs:** for each player-game and market, the predictive distribution (CDF on the integer grid), its mean and quantiles, and the model name. Saved in `data/live/tabpfn_forecasts/` (TabPFN markets and rec_yds, with a `model` column) and `data/live/engine_forecasts/` (B-1.1, already produced by `scripts/engine_forecast.py`).
- **Grading, once, after week 18** (`scripts/props_track_grade.py`, written and committed before it is used; refuses earlier except `--interim`, which is descriptive): per market, CRPS of the tracked model, of Engine B-1.1 and of the frozen baseline on the same player-games, with outcomes from nflverse (a player on the active list who has no stat row and no snaps is void, as the books do). Paired differences of the tracked model minus B-1.1 and minus the baseline, week-clustered bootstrap (10,000 resamples, seed 0), Holm over the six markets at 0.05 within each comparison, and the smallest difference detectable at 80% power per market. For rec the tracked model *is* B-1.1, so only the baseline comparison is made. Results are labelled unvalidated, descriptive and underpowered where they are; "no difference" is a valid result.
- **Not a betting rule.** A good record here would justify a price pre-registration for that market, nothing more.

## Freezing the one new model
I-props-1 (rec_yds): TabICLv2 regressor, checkpoint `tabicl-regressor-v2-20260212.ckpt`, library defaults, `random_state=42`, CPU, context = **all** eligible 2018-2021 rec_yds rows (the same rows and features as in the bake-off), saved with their features and outcomes. `scripts/props_ml_freeze_i.py` writes the context file and a record of its hashes (rows, checkpoint, tabicl and torch versions, the baselines and B-1.1 parameter files, the fit-feature hash). The forecaster refuses if any hash no longer matches. Reads fit seasons only; no 2022+ outcome is read to build it.

## Not allowed
Changing the model for a market after seeing a 2026 result; adding a market or model to the table; saving or re-running a forecast after kickoff; any price, line or side on the tracking tab; a schedule.

## Amendment 1 (2026-12-05, before any tracking forecast was saved): where things are saved, and the baseline
Written while building the tracking code; no 2026 week-14 forecast, outcome or price had been read.
- **Folders.** The Outputs line above said the tracked TabPFN markets and rec_yds go to `data/live/tabpfn_forecasts/`. They go instead to `data/live/props_track_forecasts/` (same file layout, plus a `model` column). Reason: the agreement tracker's TabPFN side rule (docs/agreement_rules.md, frozen) reads every row in `tabpfn_forecasts/`, so adding yardage rows there would silently widen a frozen rule. pass_att and rush_att stay in `tabpfn_forecasts/`, where the price test and the agreement tracker read them; the grader reads each market from the right folder.
- **Baseline.** Grading against the frozen baseline needs its mean for each player-game as known before kickoff. Rebuilding features after the games would be slower and easier to get wrong, so the forecaster now also saves `baselines.parquet` next to `forecasts.parquet` (game, player, market, the frozen baseline's name, its size, and its mean). The tracking run saves it for all four non-attempt markets plus rec; the default run saves it for pass_att and rush_att. Extra files and columns only: the default run's forecasts are unchanged, and the week-13 forecasts already saved have no baseline file, so week 13 has no baseline comparison (it is descriptive anyway).
- **Grader details settled.** B-1.1's saved histogram of 4,000 runs per player-game (`data/live/engine_forecasts/`, engine B) is turned into a CDF on the market's grid and scored with the same CRPS as the others. Rows are kept only if the tracked model, B-1.1 and the baseline all cover the player-game. The graded run (`--run-once`) refuses before a day after the last week-18 kickoff in the tracking manifest, with uncommitted changes, or if its result file exists.
- **Limit.** With five weeks, the week-clustered bootstrap has only five clusters, so intervals are rough. The report says so, and "no" means "cannot tell".

## Amendment 2 (2026-12-05, after the I-props-1 confirm, before any week-14 forecast was saved)
The 2024-25 confirm for I-props-1 (docs/props_ticl_confirm_preregistration.md, result in docs/props_ticl_confirm.md) was **not a pass**: on 4,637 receiving-yards player-games, TabICLv2 beat the frozen baseline (CRPS 15.895 vs 16.990, p = 0.0002) but was level with Engine B-1.1 (15.895 vs 15.912; difference -0.017, 95% interval -0.091 to +0.052, p = 0.64; the smallest difference the sample could detect was about 0.10). As decided in the pre-registration before the number was known, rec_yds is now tracked as **Engine B-1.1** (already forecast weekly; no extra run), and I-props-1 is removed from the tracking run. The frozen I-props-1 files stay in the repo as a record. The tracking run now covers pass_yds and rush_yds (TabPFN), and saves the baseline's mean for rec and rec_yds as well. The grader treats rec and rec_yds alike: B-1.1 against the baseline only.

## Amendment 3 (2026-12-06, before any week-14 forecast was saved): the same rule for pass and rush yards
Will (2026-12-06), on being told TabPFN's pass_yds and rush_yds also failed their 2024-25 check against B-1.1 and were still being tracked: "treat them the same way" as receiving yards. Those two markets are therefore tracked as **Engine B-1.1**, like rec and rec_yds. Final table: **pass_att and rush_att: TabPFN T-props-1** (passed 2024-25); **pass_yds, rush_yds, rec, rec_yds: Engine B-1.1** (no extra run: `scripts/engine_forecast.py` already forecasts them every week).
- The separate tracking run (`--track`) and `data/live/props_track_forecasts/` are removed; nothing was ever saved there. The normal run (`python scripts/props_ml_forecast.py 2026 14`) now also saves the frozen baseline's mean for all six markets in `baselines.parquet`, which is all the grader needs for the B-1.1 markets.
- Grading: the four B-1.1 markets are compared with the baseline only; pass_att and rush_att with both the baseline and B-1.1. The Holm family for the baseline comparison is six markets; for the B-1.1 comparison, two.
- The dashboard's TabPFN tab shows only pass and rush attempts. The other four are on the Engine tab as before.
- Consequence: the tracking list is now two TabPFN markets plus a record of what B-1.1 already does. That is what the evidence supports. Amendments 1-3 supersede the table above where they differ.

## Amendment 4 (2026-12-22, before the graded run and before any week-18 game): the "after week 18" check
The grader decided that week 18 was over from `data/live/props_track_forecasts/2026_w18/manifest.json`, a folder Amendment 3
removed, so `--run-once` would always have refused. It now reads the nflverse schedule and refuses until one day after the last
week-18 kickoff, whether or not any week-18 TabPFN forecast was saved. So that the one run is not used up on part of the data,
it also refuses until Engine B-1.1 forecasts exist for each of weeks 14-18 and nflverse has player stats and snap counts for every
game of those weeks. Sample, statistic, comparisons and pass rule are unchanged.

## Amendment (2026-12-23): where the runs happen
Will (2026-12-22): the hand-run jobs are to run with Refresh all. This replaces "Runs are started by hand" above; the sample,
the saving rule, the models and the grading are unchanged. From week 16 the TabPFN forecasts are saved by the Refresh all
workflow (cron-job.org timers or by hand), on GitHub's machines, for games kicking off within 6 hours of the run, with an ESPN
injury snapshot fetched in the same run. The frozen record check passes there, but the numbers are not identical to the ones
made in a Claude session: in a test on 2026-12-22 (2026 week 16, HOU at PHI, 8 forecast rows) the largest gap was 0.023 in a
cumulative probability and 0.48 passing attempts in a mean. A repeat on the same machine, with 4 and with 2 threads, was
identical. Each run records `made_on` (github or session) in the manifest.

## Amendment 2026-12-23 (Will approved: "Fix the grading only"): results of a player the stats list at another position
nflverse's stats list Travis Hunter as a cornerback while the snap counts list him at receiver. The table results are graded on dropped his stat
row and then added him back with zeros, so every prop of his was graded as if he had no catch. Results now come from `player_week.graded`, which takes
the position from the snap counts in a week he took offensive snaps at QB, RB, WR or TE. The engines' inputs still come from `player_week.build`:
nothing in a frozen engine or its forecasts changes. In 2026 he is the only player whose stats had been replaced by zeros.
*A second mistake of the same kind, found by the reviewer of this fix and corrected with it:* the table had no row for a fullback, so a fullback who played was graded
void, against the rule that only a player without an offensive snap is void. He now counts as a running back in the grading table.
- **What it changed here.** Nothing so far: the scores of weeks 14-15 are the same in all six markets with the old and the new table (week 13 has no saved baselines, so no scores).

## Amendment (2026-12-27 UTC): week 16 backups made in a session
HOU at PHI, GB at CHI, BUF at DEN and LA at SEA have their forecasts and baselines from backups made in a Claude session and
committed before kickoff, because main held none (data/live/tabpfn_forecasts/2026_w16/NOTE.md). The sample, the grading and the
pass rules are unchanged.
