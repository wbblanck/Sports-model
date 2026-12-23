# TabFM on every player-prop market: test rules (pre-registration, 2026-12-23)

Will asked (2026-12-23): "I want to add the model Tabfm to the player props and test it". This file and the code it names are
committed before any data for this work is fetched or read. It covers one exploration on 2022-2023 and one confirm on 2024-2025.
No price is used here. Whether TabFM helps pick a side **at a good price** is a separate test (see "Not in this test").

## The model, and its licence
| Item | What | Where checked (2026-12-23) |
|---|---|---|
| Model | TabFM, Google Research, a pretrained table model (paper arXiv:2609.37959); trained on synthetic tables only | paper and Hugging Face model card |
| Weights | `google/tabfm-1.1.0-pytorch`, revision `d7cfd3b8d184d7c8fed4210aeba9e1c967d45f2a`: `regression/model.safetensors` sha256 `6b75cf04d5ace29209dde0106c7969233fda9808983a145b3a742aaee0903d0e`, `classification/model.safetensors` sha256 `c34b2acf1274b2e7e2ccaf60b191e625a35da5416f1548dcd5b732f2aad1e717` (412 million numbers each) | downloaded and hashed |
| Code | pip `tabfm` 1.0.1 (Apache-2.0). The package names only the 1.0.0 weights; 1.1.0 is loaded from a local folder with its own `config.json` | package source |
| Licence of the weights | TabFM Non-Commercial License v1.0: testing and research "not tied to commercial gain, production deployment, or revenue generation"; "any revenue-generating activity" is not non-commercial; outputs may not be used for commercial or production purposes. This test is research. A plain reading (not legal advice) is that its forecasts may not be used to place real-money bets or run live | licence file on Hugging Face |
| Not tested | the older 1.0.0 weights (1.6 billion numbers); the "TabFM+" preset (32 members, added features, fitted member weights, about 6 times more passes), which this machine cannot finish for 15 markets | |

The model gives **one number** in regression (its expected value), not a range of outcomes. A prop needs the whole range, so
three versions ("arms") are built, below.

## Markets (15, every player market the repo tests)
pass_att, pass_cmp, pass_yds, rush_att, rush_yds, rec, rec_yds, pass_rush_yds, rush_rec_yds, tds (anytime touchdown), pass_td,
pass_int, long_rec, long_rush, long_cmp. Listed in `config/markets.yaml` but left out, because no model here has ever been
tested on them: targets, rush_tds, rec_tds, first_td, fantasy_pts.

## Inputs, rows and context: the same as TabPFN T-props-2
- **Inputs:** Engine B-1.2's leak-free matrix (`design.matrix(rows, volume, route_share=False, use_list_share=True)`) of the
  volume(s) behind the market, plus, for the nine markets outside the first six, the player's earlier games of that statistic
  (`arms_events_explore.inputs(..., list_share=True)`). No input is built from who went on to play.
- **Scored rows:** the market's usual test rows (Test S's for pass_att, pass_yds, rush_att, rush_yds, rec, rec_yds and pass_cmp;
  Test N's for the other eight), kept only where the player was on the pre-game list and played, weeks 2-18.
- **Context** (what the model reads): 2018-2021 fit rows of the market (B-1.2 sample), at most 4,000, the same subsample as
  TabPFN's (`arms.context_rows`, seed 1). Never changed between seasons.

## Arms
- **F-reg.** `TabFMRegressor` gives each row's expected value. The range comes from the model's own past misses: predict each of
  2018-2021 from the other three (context at most 4,000 of those three), then, for counts, one negative-binomial size; for yards
  and longest plays, the quantiles of the misses by tenth of the forecast (`allmodels_lib.fit_wrapper`).
- **F-cls.** `TabFMClassifier` gives the chance of each of at most 10 outcome classes. Classes: each value separately when the
  context has 10 or fewer distinct values, else cut at the context's tenths (equal cuts merged). Inside a class the shape is that
  of the context outcomes in it (the same for every player, a limit of this arm).
- **F-avg.** The average of the F-reg and F-cls chances, row by row.
- **Settings, fixed:** 8 ensemble members (the library's default is 32; 8 matches TabPFN's and TabICLv2's defaults), 2 members
  for F-reg's past-miss fits, library default seed, default bfloat16 arithmetic, 4 threads, CPU. No tuning.

Every arm is turned into the chance of at most k for k = 0, 1, 2, ... (`KMAX` per market as in earlier tests), mass below 0
counted at 0, and scored by the same functions as every other model.

## Score
Lower is better. Log loss of "one or more" for tds (chances kept in [0.0001, 0.9999]); CRPS (the average distance between the
forecast range and what happened) for the other 14.

## Phase 1: exploration on 2022-2023 (already used by many models; nothing here is a result)
All three arms on all 15 markets. **The one rule:** in each market the arm with the lowest mean score on 2022-2023 is frozen.
No other arm, setting, input or market is added afterwards. All three scores are reported.

## Phase 2: confirm on 2024-2025, once
These seasons have been scored by many other models, but never by TabFM. Each market's frozen arm is compared, row by row on the
same rows, with:
1. **the frozen simple baseline** of the market (15 tests);
2. **the engine used for the market today** (14 tests; pass_cmp has none): B-1.2 for pass_att and pass_yds, B-1.1 for rush_att,
   rush_yds, rec, rec_yds and the two combined markets, A-1.0 for tds, pass_td, pass_int and the three longest plays. B-1.1 has
   one input built from who played, which TabFM does not have;
3. **TabPFN T-props-2**, same inputs, rows and context (15 tests).

Baseline and engine row scores are those of the 2026-12-22 all-models run (`/mnt/project-files/all_models_cache_2026-12-22/test/scores/`);
their means must reproduce the recorded ones before use. TabPFN is computed here by the same recipe
(`arms_events_explore.forecast`); on the six markets where T-props-2 was frozen, its scores must reproduce the recorded ones
within 0.5%.

- **One Holm family of 44 tests at 0.05**, two-sided, whole weeks resampled together, 200,000 draws, seed 0.
- **PASS:** the difference survives Holm and TabFM's score is lower. **WORSE:** survives and higher. **NOT SHOWN:** neither.
- No minimum size of difference; the size and its 95% range are reported beside each verdict.
- Also reported, not tested: where TabFM would rank among the models of the 2026-12-22 run in each market on the same rows.
- **Power:** before the confirm, the smallest difference detectable with 80% probability at the first Holm step (0.05 / 44) is
  computed from 2022-2023 week-to-week spread and written into the freeze record.

## Checks before any real score is read
1. Hand cases: class cuts and class-to-range conversion; point forecast to range; scoring of a known range.
2. Planted signal found, noise not: with the real weights, on made-up data where the outcome depends on two inputs, F-reg and
   F-cls beat a forecast that ignores the inputs; on pure noise neither does.
3. Placebo on real data (2022-2023): context outcomes shuffled within season, 1 member. An arm must not beat the shape of the
   context outcomes alone (no inputs) by 1% or more with its week range entirely below 0, in any market. A flagged cell is
   repeated with five more shuffles and passes if the mean of the six is not 1% or more better.

## Data and order
nflverse only. Phase 1 fetches 2010-2023; 2024-2025 is fetched only after the freeze record is committed. No 2026 game is read.
Weights are not committed. `scripts/props_tabfm.py` (stages `placebo`, `explore`, `freeze`, `tabpfn`, `confirm`, `report`) saves
every unit it finishes, so an interrupted run resumes without changing a number. `confirm` refuses to run without a committed
freeze record and refuses a second report. A fault found after a confirm score has been seen is fixed only by a dated amendment
here with both versions reported. A fresh reviewer checks the verdicts before they are reported.

## Not in this test
- **Price.** Will's goal is to bet only when the price is good and a model likes the side. This test says only how accurate TabFM
  is. A price-and-model test of TabFM needs its own locked rules (to be agreed with the running fair-price audit) before any
  price is joined to a TabFM chance. TabFM's full range is saved for every scored row so that test can be run.
- No live forecasts, no dashboard entry, no pick list, no order code, no schedule.

## Amendment 2026-12-23 (1): same outcomes for every model (before any 2024-2025 data is fetched)
In the confirm, TabFM and TabPFN are scored on the outcomes the 2026-12-22 run recorded
(`all_models_cache_2026-12-22/test/rows/`), the same numbers the baseline and engine scores were graded on. Rows where today's
nflverse gives a different outcome are counted and reported. A script stage `report` that writes the result page from the two
record files was added. Nothing else changes.

## Freeze record, 2026-12-23
`data/backtests/props_tabfm_freeze.json`: each market's version by the one rule, the 2022-2023 scores, the leak check (45 of 45
cells passed) and the smallest detectable differences. TabPFN, run by the same code on the six markets it had been explored on
before, gave the recorded scores (largest gap 0.03%).

## Amendment 2026-12-23 (2): the context is pinned to one build (before any 2024-2025 forecast)
Rebuilding the tables with 2024-2025 added changed inputs of a few 2018-2021 context rows (2 of 3,475 rushing rows: the list
share). As "the context never changes between seasons", TabFM (and TabPFN on the nine markets without a frozen context file) read
the 2022-2023 build's context rows in the confirm. Outcomes of the context rows were identical.

## Amendment 3 (2026-12-23, after the confirm; no score or verdict changes)
From the fresh reviewer's pass, which reproduced all 44 verdicts with its own code.
- "B-1.1 has one input built from who played" was wrong: it has two (`active_share` and `log_expected`).
- The check that recorded baseline and engine means reproduce was not in the confirm code. It is now in
  `scripts/props_tabfm_check.py` and was run after the confirm: all matched.
- The same script sets TabFM beside Engine B-1.2, which has no who-played input, in the six markets compared with B-1.1.
  Added after the results were seen: descriptive only, no verdict, not part of the family of 44.
- Amendment 2 named 2 rushing rows. The same build difference also touched tds, long_rush and rush_rec_yds inputs
  (no outcome changed).

