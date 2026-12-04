# Ridge and TabPFN for player-prop distributions: pre-registration (2026-12-04)

Will asked (2026-12-04) whether "ridge v3" and/or TabPFN could be used for player props. This file is committed before
any data for these models is fetched, built or read. It covers the exploration phase only; the confirm run is a separate
step that waits for Will.

## What "ridge v3" is
No artifact called "ridge v3" exists in Sports-model, in NFL_ATS (all 47 branches of the 2026-12-02 backup) or in project
memory. The closest are NFL_ATS's `proj-players-v3` (ridge-penalized Poisson for team touchdowns and field goals) and its
market-disagreement model (ridge on spread residuals). Neither predicts player statistics, so nothing from either is
reused. Will was asked which one he meant; until he answers, the ridge arm below is specified from scratch and named
**R-props-1**. It makes no claim to be "ridge v3". If Will names a different model, that is a dated amendment, and the
amended arm counts in the tests below like any other.

## Question
Do a ridge-mean model with a fitted negative binomial spread (R-props-1) and TabPFN (T-props-1) forecast player-game
distributions more accurately than (a) the frozen simple baselines and (b) Engine B-1.1, using the same inputs?

## Seasons (docs/engine_preregistration.md still governs)
| Seasons | Role here |
|---|---|
| 2010-2017 | history for rolling features only |
| 2018-2021 | fit (ridge coefficients, ridge penalty by leave-one-season-out, TabPFN context rows) |
| 2022-2023 | exploration: the only seasons scored in this phase |
| 2024-2025 | untouched here: not fetched, not read. Confirm, once per frozen version, outcomes only |
| 2026, 2027 | untouched. Test M for A-1.0 and B-1.1 is frozen on 2026 weeks 11-18 and nothing here may touch it |

Only nflverse 2010-2023 is fetched. No price of any kind is used. Nothing chosen here is re-chosen on 2024-2025.

## Inputs, sample and target (identical to Engine B-1.1)
- Features: `engine.challenger.design.matrix(rows, volume, route_share=False)` from the shared feature table, volume =
  attempts (pass_att, pass_yds), carries (rush_att, rush_yds), targets (rec, rec_yds). No new feature is added.
- Sample: `baselines.eligible(rows, market)` and played, as in Test S (the frozen filter).
- Target: the market's outcome column (`baselines.MARKETS`), raw, not transformed.
- Markets: pass_att, pass_yds, rush_att, rush_yds, rec, rec_yds.

## Arms
**R-props-1 (ridge + negative binomial).** Features standardized with fit-season means and standard deviations. Mean =
ordinary ridge regression of the raw outcome, floored at 0.05. Penalty alpha from {0.1, 1, 10, 100, 1000, 10000} by
leave-one-season-out mean squared error within 2018-2021 (2022-2023 not used to choose it). Spread: one negative
binomial size per market, `scoring.fit_nb_size` on the leave-one-season-out predictions of the fit seasons (so the
size reflects out-of-sample error). Distribution: `scoring.nb_cdf` on the integer grid `KMAX` of
`scripts/engine_b_tune.py`. One variant only.

**T-props-1 (TabPFN).** `TabPFNRegressor`, version 2 weights (see Licence), CPU, library defaults. Context: a random
subsample (numpy seed 1) of at most 4,000 fit-season rows of the market's sample (all of them if fewer), fixed for every
test row. Features are the unstandardized matrix; target raw. The predictive distribution is the model's full output
(`output_type="full"`); P(Y <= k) is the criterion CDF at k + 0.5, for k = 0..KMAX, made monotone and clipped to [0, 1],
then scored with `scoring.crps` like every other arm. One variant only. No fine-tuning, no ensembling over seeds.

**Comparators.** (a) The frozen baseline per market (`data/backtests/engine_baselines.json`, constants unchanged).
(b) B-1.1 from the saved frozen parameters (`data/backtests/engine_B-1.1_params.pkl.gz`), forecast by the Test S
procedure (`scripts/engine_test_s_b.py`: 4,000 joint runs, seed 7, CRPS from the runs) on the same rows. The warehouse is
rebuilt today and nflverse revises its tables, so the feature hash will differ from the frozen record; the difference is
reported, and the comparator is not refit.

## Statistic and decision rules (exploration)
- Per row, CRPS of the arm minus CRPS of the comparator; week-clustered bootstrap (season-week clusters), 10,000
  resamples, seed 0; two-sided bootstrap p-value.
- **Family:** 2 arms x 6 markets = 12 comparisons against the baseline (gate G1), and the same 12 against B-1.1 (gate
  G2). Each family is Holm-corrected at 0.05, separately.
- **An arm-market is carried to the confirm step only if it passes G1 and G2.** "Nothing is carried" is a valid result.
  Passing G1 alone means the arm is no better than what is already frozen and is reported as such.
- **Reported, not gated:** each arm against the other; coverage of the central 50/80/90% intervals against the
  coverage a perfect forecast would show; pinball loss at 0.05-0.95; mean bias; share predicted zero.
- **Power:** for every comparison the bootstrap standard error and the smallest difference detectable at 80% power at the
  first Holm step (alpha 0.05 / 12), in CRPS units and as a share of B-1.1's own improvement over the baseline in that
  market. A non-significant market with a detectable difference larger than B-1.1's improvement is reported as
  underpowered, not as "no effect".
- Not computed here: any blend of an arm with Engine B or A (the engine pre-registration forbids blending before each
  has its own Test M), any price comparison, any 2024+ outcome.

## Validation on known answers (run and passing before any real score is read)
1. **Hand cases:** ridge recovers exact coefficients from noiseless linear data; `nb_cdf` and `crps` on a degenerate and
   a two-point forecast give the hand-computed values; the TabPFN CDF-to-grid conversion on a toy criterion reproduces
   the criterion's own CDF at k + 0.5 and is monotone.
2. **Planted signal found, noise not found:** on synthetic negative-binomial data whose mean depends on two of thirty
   features, both arms beat the unconditional negative binomial in CRPS with a week-clustered interval below 0; with the
   outcome independent of every feature, neither does (interval contains 0 or lies above).
3. **Placebo on the real fit seasons:** R-props-1 refit with outcomes shuffled within season must pass neither gate in any
   market on 2022-2023. If it does, the code is wrong and the phase stops.

## Feasibility checks (reported with the results)
Licence, weights file hash, package version, wall time and memory per market, context size, and whether the 4,000-row
context needed the CPU override (`TABPFN_ALLOW_CPU_LARGE_DATASET`; older checkpoints cap CPU use at 1,000 rows by
default, the 3.x checkpoints at 5,000).

## Licence and data handling
- TabPFN code is Apache-2.0. Weights are licensed separately: the 2.5 and later weights are non-commercial, so only the
  version 2 weights (Prior Labs License: Apache 2.0 plus attribution) are used. Attribution: TabPFN, Prior Labs.
- Inference is local; no data leaves the machine. No access token is used or stored.
- Hugging Face was added to the environment's allowed hosts for the weights download only.

## If something passes: the confirm step (not run in this phase)
Per carried arm-market: freeze the fitted parameters, the context rows and their hash, the package and weights hashes;
run once on 2024-2025 regular-season weeks 1-18 against the same frozen baselines and B-1.1's recorded Test S scores,
with the statistic above and Holm over the carried comparisons, the level further divided by the number of new
versions run. The script refuses a second run. Will approves the run before it is made. Prices are tested only
prospectively and only under a new pre-registration after 2026; neither arm enters Test M, which is frozen.

## Not allowed
Reading or fetching 2024-2025 or 2026 data for these models; any price as an input or a test; tuning on anything but
2018-2021 (penalty, context seed) or 2022-2023 (nothing is tuned there; it is scored); adding a variant, feature or
market after seeing a 2022-2023 result; any cron schedule or polling job; any new pick list.

## Amendment 2026-12-04 (1): "ridge v3" identified (before any 2022-2023 outcome is scored)
Will pointed to wbblanck/market-hawk. There, `ridge_v3` is a **game-level** model (`src/nfl_market/models/ridge_model.py`,
`WeatherRidge`): ridge on point-in-time team features, plus nflverse EPA form and pre-game QB status (that is
`ridge_v2`), plus five game-weather columns (outdoor, wind, wind above 10 mph, degrees below 40 F, rain/snow). It
predicts a game's margin and total, with a median imputer with missing indicators, a StandardScaler, alpha from
{1, 10, 100, 1000, 10000} chosen by an inner split (fit on earlier seasons, mean absolute error on the latest), and a
normal distribution from the inner split's residual SD. market-hawk contains no TabPFN code or mention.
- What carries over to R-props-1: the recipe (standardized features, ridge, penalty chosen out of sample, spread from
  out-of-sample residuals). Differences, kept because they were registered above and nothing has been scored: the
  penalty is chosen by leave-one-season-out squared error rather than the last-season split, the grid adds 0.1, and the
  spread is a negative binomial rather than a normal, since props are non-negative counts and yards. Missing values are
  handled by Engine B's own matrix (an explicit missing flag and a zero fill), not a median imputer.
- What does not carry over: the game-level targets and team features (margin, total; EPA form), because Engine B's
  matrix already carries team volume and points and the player is the unit here.
- **Weather is not added.** It is the only thing that separates `ridge_v3` from `ridge_v2`, and wind has already been
  tested on exactly this question: signal D (wind, pass_yds and rec_yds), trained 2019-2021 and confirmed on 2022-2023,
  failed (`docs/signals_report.md`). 2022-2023 wind outcomes have therefore been seen, a weather arm would not be a
  fresh test, and adding it now would be adding a variant because of what 2022-2023 showed. It stays out.
- The arms, the family (2 x 6 = 12 comparisons per gate), the statistic and the rules above are unchanged.
- Code check done before this amendment: `tests/test_props_ml.py` (hand cases; planted signal found and noise not
  found for both arms). It caught one bug in the TabPFN CDF conversion (a grid built per row instead of one grid for
  all rows), fixed before any real outcome was scored.

## Result of the exploration run (2026-12-04; `docs/props_ridge_tabpfn_explore.md`)
The run was made once, by the script committed before it ran, with no change to any arm. Summary, all on 2022-2023:
- Validation 3 (placebo): ridge on shuffled outcomes was worse than the baseline in all six markets; it passed no gate.
- B-1.1 forecast from its saved frozen parameters on today's rebuilt warehouse reproduced its recorded tune-season CRPS
  in all six markets (engine_b_tune_B-1.1.md), so the comparator is the frozen one.
- G1 (vs baseline): R-props-1 rejects in 6 of 6; T-props-1 in 5 of 6 (not `rec`, where it is worse).
- G2 (vs B-1.1): R-props-1 rejects in 0 of 6 (worse in all six); T-props-1 rejects in 4 of 6 (pass_att, pass_yds,
  rush_att, rush_yds), is level on rec_yds and worse on rec.
- Carried to a confirm run, if Will approves one: T-props-1 in pass_att, pass_yds, rush_att, rush_yds. Nothing has been
  run on 2024-2025.

## Amendment 2026-12-04 (2): confirm run procedure for T-props-1 (Will: "Run it", before any 2024-2025 data is fetched)
Written and committed before the freeze, before 2024-2025 is fetched and before anything is scored on it. It makes concrete
the "confirm step" above; nothing in the arms, features, sample or statistic changes.
- **Version and freeze.** T-props-1 is its context: for each carried market (pass_att, pass_yds, rush_att, rush_yds), the
  fixed random subsample (seed 1, at most 4,000 rows) of the 2018-2021 eligible rows, saved with their features and
  outcomes in `data/backtests/props_tabpfn_T-props-1_context.npz`. `scripts/props_ml_freeze.py` writes it and
  `..._frozen.json`, which records the context hashes, the TabPFN package version and the SHA-256 of the v2 weights file,
  and the hashes of the baselines file and B-1.1's saved parameters. rec and rec_yds are not carried (rec: worse than the
  baseline; rec_yds: level with B-1.1). The freeze reads fit seasons only.
- **Run.** `scripts/props_ml_confirm.py --run-once`, committed before it is run, on 2024-2025 regular-season weeks 1-18
  in the same sample as Test S. Per market the paired CRPS difference of T-props-1 against (G1) the frozen baseline and
  (G2) Engine B-1.1 re-forecast from its saved parameters by the Test S procedure (4,000 joint runs, seed 7); week-
  clustered bootstrap, 10,000 resamples, seed 0, two-sided p; Holm over the four markets within each comparison at level
  0.05 divided by the number of versions of T tested (this is the first, so 0.05). A market passes when it rejects in
  both comparisons with a negative difference. Reported: coverage, pinball loss, rows and weeks.
- **Refusals.** The script refuses a second run, uncommitted changes, or a frozen record that no longer matches.
- **After it.** Passing markets go to the price test (docs/props_tabpfn_price_preregistration.md); a market that fails is
  dropped from it. A later version of T is a new test and divides the level again.
- **Known difference from Test S.** B-1.1's features for 2024-2025 are rebuilt from today's nflverse tables, which are revised
  daily, so B-1.1 may score slightly differently from its recorded Test S numbers. Both are shown.

## Result of the confirm run (2026-12-04; `docs/props_tabpfn_confirm.md`)
Run once at commit `e3ee41dc6a` with the frozen T-props-1 and no change to the pre-registered procedure. Engine B-1.1's
re-forecast reproduced its recorded Test S CRPS in all four markets (so the rebuilt warehouse did not move it).
- pass_att and rush_att **PASS** (beat the frozen baseline and B-1.1, Holm, level 0.05).
- pass_yds and rush_yds **FAIL** the B-1.1 comparison: both beat the frozen baseline, but the difference from B-1.1 is
  not distinguishable from 0 (pass_yds -0.323, interval -0.795 to +0.145; rush_yds -0.116, interval -0.253 to +0.019).
- So the price test (docs/props_tabpfn_price_preregistration.md) covers pass_att and rush_att only. Nothing else was read.
