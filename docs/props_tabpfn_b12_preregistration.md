# TabPFN on Engine B-1.2's inputs (T-props-2): pre-registration (2026-12-09)

Requested by Will (2026-12-09, after the Mayfield 17.7-attempt finding): refit TabPFN on B-1.2's fixed inputs, and keep, for
each prop type, whichever model forecasts it best. Written and committed **before any outcome of 2022-2025 is scored for
this version**. Amends `docs/props_ridge_tabpfn_preregistration.md` for T-props-2; where they differ, this file rules.
It reads no price, changes nothing live, and does not touch the frozen T-props-1 forecast files, which stay as the record.

## Why
T-props-1 reads Engine B's `design.matrix`, and its fit sample is rows that were eligible and played, with `active_share`
(and `log_expected`, which divides by it) computed on those rows only. *Who played* leaks into the feature in the fit, but a
live forecast has no played rows, so it counts everyone on the list (Tampa's three quarterbacks gave a share of 2.24 where
the fit would have seen about 1). That is the whole reason T-props-1 and B-1.1 forecast Mayfield for about 17.7 attempts
against a line of 28.5 (`docs/engine_b12_preregistration.md`, "What was found"). Engine B-1.2 fixed it for B; T-props-2
applies the same fix to TabPFN. Nothing about TabPFN itself changes.

## T-props-2 (the only change from T-props-1)
- **Features.** `engine.challenger.design.matrix(rows, volume, route_share=False, use_list_share=True)` on the B-1.2 feature
  table (`scripts/engine_b12_features.py`, `player_game_b12.parquet`): the list is the live recipe, `design.list_share` is
  built on the whole team-game before any row is dropped, and nothing about who played enters it. No other feature is added.
- **Sample** (fit, exploration, confirm): `engine.challenger.model.sample` (eligible, played, and on the list) **and week >= 2**.
  Week 1 is skipped everywhere, as Will asked for B-1.2: the season-to-date team features are 0 in week 1 and never appear
  in the fit sample, which is what sank B-1.2's `pass_att` interval on 2025 week 1.
- **Model.** Exactly T-props-1: `TabPFNRegressor`, version 2 weights (file SHA-256 `2ab5a07d...0736`, the same file as
  T-props-1), CPU, library defaults, no ensembling or tuning; context = fixed random subsample (numpy seed 1) of at most
  4,000 fit-season rows of the market's sample, unstandardized matrix, raw target; P(Y <= k) = criterion CDF at k + 0.5 on
  the market's `KMAX` grid, made monotone and clipped (`propsml.arms.TabPFNDist`, `FrozenT`).
- **Markets: all six** (pass_att, pass_yds, rush_att, rush_yds, rec, rec_yds). T-props-1 carried four, but every volume input
  changes with the list share, so each market is re-asked rather than inherited.

## Seasons
| Seasons | Role |
|---|---|
| 2010-2017 | history for rolling features only |
| 2018-2021 | fit (TabPFN context rows) |
| 2022-2023 | exploration: the only seasons scored in this phase; nothing is tuned there, T-props-2 is scored as specified |
| 2024-2025 | confirm, once, weeks 2-18. Not fetched before the exploration result is committed |
| 2026 | untouched by any test here; Test M (frozen) is not touched |

## Comparators
(a) the frozen baseline per market (`data/backtests/engine_baselines.json`, unchanged). (b) **Engine B-1.2 from its saved
frozen parameters** (`data/backtests/engine_B-1.2_params.pkl.gz`, SHA-256 checked against `engine_params_sha256.json`),
forecast by the Test S procedure (`J.simulate`, 4,000 joint runs, seed 7, CRPS from the runs) on the same rows. B-1.2's
tail scales and family choices were tuned on 2022-2023, so on those seasons B-1.2 has a small head start over T-props-2;
the exploration is therefore conservative for T. Not compared: B-1.1 (it carries the skewed input), T-props-1 (same).

## Statistic and decision rules
- Per row, CRPS of T-props-2 minus CRPS of the comparator, week-clustered bootstrap (season-week clusters), 10,000
  resamples, seed 0, two-sided p.
- **Exploration (2022-2023).** Gate G1 (vs frozen baseline) and G2 (vs B-1.2), each Holm-corrected at 0.05 over the six
  markets, separately. A market is **carried** to the confirm only if it passes G1 and G2 with a negative mean.
  "Nothing is carried" is a valid result.
- **Confirm (2024-2025, weeks 2-18, once).** Per carried market, the same two comparisons; Holm over the carried markets
  within each comparison at level **0.05 / 2** (this is the second version of T that is confirmed: T-props-1 was the
  first, the project rule is that each later version divides the level again). A market **passes** when it rejects in both.
  The script refuses a second run, a dirty tree, or a frozen record that no longer matches.
- **Reported, not gated:** T-props-2 minus B-1.2 in all six markets on 2024-2025 (so each prop type has a
  "which model forecasts it better" answer, with an interval, even where the gate does not apply); coverage of the central
  50/80/90% intervals against the coverage a perfect forecast would show; pinball loss at 0.05-0.95; mean bias; share
  predicted zero; rows and weeks per market.
- **Power.** For every comparison the bootstrap standard error and the smallest difference detectable at 80% power at the
  first Holm step, in CRPS units and as a share of B-1.2's own gain over the baseline. A non-significant market with a
  detectable difference above that gain is reported as underpowered, not as "no effect".
- **Not computed:** any blend of T with Engine A or B, any price comparison, any 2026 outcome.

## Validation on known answers (run and passing before any real score is read)
1. **Hand cases:** the existing `tests/test_props_ml.py` (CRPS and negative binomial hand cases, CDF-to-grid conversion,
   planted signal found and noise not found for TabPFN) and `tests/test_engine.py::test_list_share_...` (the list share
   counts the list, not who played, and is unchanged by dropping rows). New: a test that the sample filter drops week 1 and
   unlisted rows and that the frozen-context file reloads to identical forecasts.
2. **Leak check on real data (what this version exists to fix):** on every scored 2022-2023 row, `list_share_<volume>` must
   equal the value recomputed from the list alone: the sum of the earlier-games volume (last 8 games) of the listed,
   market-eligible players of that team-game, divided by the team's, with the `played` column never read. The check also
   confirms the feature is unchanged when every row of a player who did not play is deleted from a copy of the table after
   the share is built. Reported with the number of rows checked; any mismatch stops the phase.
3. **Placebo on the real fit seasons:** T-props-2 refit with outcomes shuffled within season (numpy seed 5) must reject G1 in
   **no** market on 2022-2023. If it rejects in any, the code is wrong and the phase stops before anything is carried.

## Feasibility (reported)
Weights hash, package versions (tabpfn 10.3.0, torch 2.15.0, scikit-learn 1.9.1: scikit-learn 1.10 breaks the tabpfn 10.3.0
import, so the sandbox pins it below 1.10), wall time and memory per market, context size.

## Freeze (after exploration, before 2024-2025 is fetched)
Per carried market the fixed context rows (features and outcomes) saved in `data/backtests/props_tabpfn_T-props-2_context.npz`
with their hashes, plus a record of the TabPFN and torch versions, the weights hash, the hashes of the baselines file and of
B-1.2's parameters, and of the fit-season B-1.2 feature table. `scripts/props_tb12_confirm.py --run-once` runs the confirm.

## What a pass does
Nothing live by itself. A passing market becomes a candidate for the per-prop "best model" forecast tracking
(`docs/props_best_model_tracking.md`, forecasts only), only for games that kick off after the freeze commit and only with
Will's approval; frozen T-props-1 files are never regenerated. A failed market stays with whichever of B-1.2 or the baseline
did better, as Will's rule says (drop failed markets).

## Not allowed
Choosing anything on 2022-2025 or on 2026 weeks (context seed, size, features, markets, sample); adding a feature or market
because a result looked good; any price as an input; changing the sample or criteria after the exploration run; fetching
2024-2025 before the exploration is committed; any cron or polling job.

## Disclosure
Read before this file: everything in `docs/engine_b12_preregistration.md` and its results (B-1.2's Test S on 2024-2025 and its
descriptive 2026 comparison, so those seasons' outcomes were seen for B-1.2 and for T-props-1, which is why the level is
divided by 2); T-props-1's confirm result (`docs/props_tabpfn_confirm.md`). In this sandbox nflverse 2010-2023 raw tables were
fetched and the B-1.2 feature table for 2010-2023 was built (`scripts/props_tb12_ingest.py`) shortly before this file was
committed; no outcome was scored. Nothing from 2024 or later was fetched here.

## Result of the exploration run (2026-12-10; `docs/props_tabpfn_b12_explore.md`)
Run once by `scripts/props_tb12_explore.py --placebo`, committed before it ran, no change to the arm. 2022-2023 weeks 2-18.
- Validation 2 (leak check): the stored list share equals the list-only rebuild and does not move without the `played`
  column, on 16,806 rows per volume, difference 0. Validation 3 (placebo, TabPFN on shuffled outcomes): rejects G1 in no
  market (pass_yds is the closest, p = 0.052 before any Holm step; the other five are worse than the baseline). B-1.2
  reproduced its recorded tune-season CRPS (pass_att 5.362, baseline 6.151).
- G1 (vs frozen baseline): rejects in 5 of 6 (not `rec`, where T-props-2 is worse).
- G2 (vs B-1.2): rejects in pass_att (-0.219), rush_att (-0.080), rush_yds (-0.167); not pass_yds (-0.558, p 0.033, above the
  Holm threshold), not rec_yds (level), and `rec` is worse (+0.051).
- **Carried to the confirm: pass_att, rush_att, rush_yds.**

## Amendment 2026-12-10 (before 2024-2025 is fetched): freeze and confirm procedure
Makes concrete the "Freeze" and "Confirm" sections above; the arm, sample, statistic and levels are unchanged.
- The freeze saves the context rows (the seed-1 subsample of the 2018-2021 sample, with its features and outcomes) for **all
  six** markets, so that the reported-not-gated comparison with B-1.2 exists for every prop type on 2024-2025; the **gate**
  applies to the three carried markets only (Holm over 3 within each comparison, level 0.05 / 2). Contexts use fit seasons only.
- `scripts/props_tb12_freeze.py` writes `data/backtests/props_tabpfn_T-props-2_context.npz` and `..._frozen.json`;
  `scripts/props_tb12_confirm.py --run-once` runs the confirm and refuses a second run, a dirty tree or a record mismatch.
- B-1.2 is re-forecast from its saved parameters on the 2024-2025 rows rebuilt from today's nflverse tables (as for T-props-1);
  its recorded Test S numbers are shown beside it.
- 2024-2025 raw tables are fetched only after the freeze commit is pushed.

## Result of the confirm run (2026-12-10; `docs/props_tabpfn_b12_confirm.md`)
Run once at commit `6f7c4d30d8` with the frozen T-props-2, no change to the procedure, 2024-2025 weeks 2-18, level 0.05 / 2,
Holm over the three carried markets. B-1.2 re-forecast from its saved parameters (2024-2025 rebuilt from today's nflverse).
- **pass_att PASSES**: beats the frozen baseline (-1.072, interval -1.332 to -0.827) and B-1.2 (-0.189, -0.272 to -0.106).
- **rush_att FAILS** the B-1.2 comparison (level: +0.000, -0.031 to +0.032); **rush_yds FAILS** (-0.032, -0.182 to +0.111). Both
  beat the baseline.
- Reported, not gated: pass_yds T slightly better than B-1.2 but not distinguishable (-0.535, -1.123 to +0.032); rec_yds level
  (-0.004); rec B-1.2 better (+0.047, +0.039 to +0.056).
- Nothing else was read. T-props-2 is a candidate for pass_att only; any use for forecasts (per-prop tracking) needs Will's approval.
