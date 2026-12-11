# TabICLv2 on Engine B-1.2's inputs (I-props-2), receiving yards: pre-registration (2026-12-10)

Requested by Will (2026-12-10: "Yes. Better to know than assume", on refitting TabICLv2 on B-1.2's inputs for receiving yards). Written and
committed **before any outcome of 2022-2025 is scored for this version**. Mirrors `docs/props_tabpfn_b12_preregistration.md` (T-props-2).
It reads no price, changes nothing live, and leaves the frozen I-props-1 files as the record.

## Why
I-props-1 (TabICLv2, rec_yds) tied Engine B-1.1 on 2024-2025 (15.895 vs 15.912, interval -0.091 to +0.052, `docs/props_ticl_confirm.md`). Its
inputs come from `props_ml_explore.prep`, which keeps only eligible players who played before `design.matrix` builds `active_share` and
`log_expected`, so *who played* leaks into the feature in the fit while a live forecast counts the whole list (the skew documented in
`docs/engine_b12_preregistration.md`). T-props-2 fixed that for TabPFN; this asks whether the fix changes TabICLv2's result on rec_yds.

## I-props-2 (the only change from I-props-1)
- **Features.** `design.matrix(rows, "targets", route_share=False, use_list_share=True)` on the B-1.2 table (`player_game_b12.parquet`), via
  `propsml.b12.prep`; list share built on the whole team-game before rows are dropped.
- **Sample** (fit, exploration, confirm): eligible, played, listed, **week >= 2** (week 1 skipped everywhere).
- **Model.** `TabICLRegressor`, checkpoint `tabicl-regressor-v2-20260212.ckpt`, `random_state` 42, CPU, library defaults, **all** fit rows as
  context, no tuning or ensembling; CDF from the raw quantiles on the integer grid (`propsml.bakeoff.TabICLDist`, `FrozenI`).
- **Market:** rec_yds only (the one I-props-1 was tracked for).

## Seasons
2010-2017 history; **2018-2021 fit** (context); **2022-2023 exploration** (scored once, nothing tuned); **2024-2025 weeks 2-18 confirm once**;
2026 untouched. 2024-2025 raw tables are already in this sandbox from the T-props-2 confirm; no I-props-2 outcome on them is read before
the freeze commit.

## Comparators
(a) the frozen baseline (`engine_baselines.json`, B4 for rec_yds); (b) **Engine B-1.2** from its saved frozen parameters (hash-checked), Test S
procedure (4,000 joint runs, seed 7), on the same rows. Reported, not tested: T-props-2 on the same rows (frozen contexts). B-1.2 has a small
head start on 2022-2023 (its tails and families were tuned there), so the exploration is conservative for I.

## Statistic and rules
- Per row, CRPS of I-props-2 minus CRPS of the comparator; week-clustered bootstrap, 10,000 resamples, seed 0, two-sided p.
- **Exploration (2022-2023):** one market, two comparisons, each at 0.05 (one market, so no Holm). **Carried** to the confirm only if it
  rejects in both with a negative mean. "Not carried" is a valid result and ends the line.
- **Confirm (2024-2025 weeks 2-18, once):** the same two comparisons at level **0.05 / 2** (the second version of I confirmed: I-props-1 was the
  first). **Pass** = rejects in both. The script refuses a second run, a dirty tree or a mismatched frozen record.
- **Reported, not gated:** coverage of the central 50/80/90% intervals against a perfect forecast; pinball loss; mean bias; share predicted zero;
  rows and weeks; the standard error and the smallest difference detectable at 80% power, and as a share of B-1.2's gain over the baseline
  (a non-significant result with a detectable difference above that gain is "underpowered", not "no effect").
- Not computed: blends with any engine or TabPFN, any price, any 2026 outcome.

## Validation on known answers (before any real score is read)
1. The existing hand cases in `tests/test_props_ml.py` and `tests/test_props_bakeoff.py` (CDF-from-quantiles conversion, planted signal found and noise
   not, frozen-context round trip).
2. Leak check on the real 2022-2023 rows (as T-props-2): stored list share equals the list-only rebuild and does not move without the `played` column.
3. Placebo: I-props-2 refit with outcomes shuffled within season (seed 5) must reject G1 on 2022-2023 in no market. If it does, the code is
   wrong and the phase stops.
4. Known-answer check after the freeze: the frozen context reloaded from its `.npz` reproduces the exploration run's CDFs for the first 300 rows
   exactly (max difference <= 1e-6); `--run-once` refuses if it has not passed on the commit.

## Freeze (after exploration, before any 2024-2025 outcome is scored for I-props-2)
The context (features and outcomes of all fit rows) in `data/backtests/props_tabicl_I-props-2_context.npz` with the checkpoint SHA-256, tabicl and
torch versions, the hashes of the baselines file and B-1.2's parameters, written by `scripts/props_ti2.py freeze` and committed before `confirm`.

## What a pass does
Nothing live. It would make I-props-2 a candidate for rec_yds in the per-prop "best model" tracking, for games after the freeze commit and only with
Will's approval. A fail leaves rec_yds with whichever of B-1.2 or the baseline did better.

## Not allowed
Choosing anything on 2022-2025 or 2026 (context size, seed, features, market, sample); adding a market or feature because a result looked good;
any price as an input; changing the criterion after the exploration run; any cron or polling job.

## Disclosure
Read before this file: `docs/props_ticl_confirm.md` (I-props-1 on 2024-2025, rec_yds), the T-props-2 results (rec_yds: T-props-2 level with
B-1.2 on 2024-2025, -0.004), the bake-off on 2022-2023 (`docs/props_bakeoff.md`). No I-props-2 probability has been scored on any season.

## Result of the exploration run (2026-12-10; `docs/props_tabicl_b12_explore.md`)
Run once by `scripts/props_ti2.py explore --placebo`, committed before it ran, no change to the arm. 2022-2023 weeks 2-18, 4,396 rows, 34 weeks.
- Leak check: stored list share equals the list-only rebuild, difference 0 on 16,806 rows per volume. Placebo (shuffled outcomes): worse than the
  baseline (+2.016), passes no gate.
- G1 (vs baseline): I-props-2 16.303 against 17.257, -0.953 (-1.098 to -0.800): **rejects**.
- G2 (vs B-1.2): 16.303 against 16.332, -0.029 (-0.098 to +0.042), p 0.42: **does not reject**. The smallest difference detectable at 80% power was 0.101
  (11% of B-1.2's gain over the baseline), so a difference as large as 0.1 yards would have been seen; the model is level with B-1.2, not underpowered for a meaningful gap.
- **Not carried to the confirm.** Per the rule above this ends the line: no freeze, no 2024-2025 run for I-props-2, and `scripts/props_ti2.py freeze|check|confirm` stay unused.
  rec_yds stays with B-1.2 (or B-1.1 as tracked until Will decides).
