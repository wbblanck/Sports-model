# Bake-off for player-prop distributions: TabICLv2 and CatBoost against TabPFN and Engine B-1.1 (pre-registration, 2026-12-04)

Will asked (2026-12-04) for a small, fair bake-off after seeing a list of tabular foundation models. This file is committed
before any data for it is fetched, built or read. It covers one exploration run on 2022-2023. Nothing here touches the
live TabPFN forecasts (T-props-1 weeks 13-14) or the price test (docs/props_tabpfn_price_preregistration.md).

## Question
Does TabICLv2 (a foundation model like TabPFN) or CatBoost (a gradient-boosted tree model) forecast player-game
distributions more accurately than TabPFN (T-props-1) and than Engine B-1.1, using exactly the same inputs?

## What was checked about the model list Will pasted (verified 2026-12-04, not taken on trust)
- TabICLv2: real. Code by the Soda team at Inria (github.com/soda-inria/tabicl), paper arXiv 2602.11139 (Feb 2026), classification and
  regression, pip package `tabicl` 2.2.1. The regressor returns 999 quantiles per row (levels 0.001-0.999), so it gives a full
  distribution, not just a mean.
- CatBoost: real, pip `catboost` 1.2.10.
- Not tested here, not verified, and out of scope: Mitra, TabDPT, TabFM, LimiX, MotherNet, TabR, LightGBM, FT-Transformer, SAINT,
  NODE, RealMLP, TALENT. Will asked for three challengers; any of these would be a later, separate pre-registration.
- "Your existing XGBoost model": the props engine is not an XGBoost model overall, but Engine B-1.1 does use XGBoost
  gradient-boosted quantiles for the three yardage markets (src/nflbet/engine/challenger/yardage.py) and negative-binomial /
  hurdle models for the count markets. So in the yardage markets B-1.1 already contains a boosted-tree model; CatBoost below is a
  different tree model, not the first one.

## Licences (checked 2026-12-04; research use, nothing is used for real money)
| Piece | Licence | Where checked |
|---|---|---|
| TabICL code | BSD-3-Clause (its `forecast` subfolder, not used, is Apache-2.0) | LICENSE in the GitHub repo; pip metadata |
| TabICLv2 weights (`jingang/TabICL`, `tabicl-regressor-v2-20260212.ckpt`) | BSD-3-Clause, as declared in the Hugging Face model card; no separate weights licence file seen | Hugging Face model card and API |
| CatBoost | Apache-2.0 | pip metadata |
| TabPFN code | Apache-2.0 | pip metadata |
| TabPFN v2 weights | Prior Labs licence (Apache-2.0 plus attribution); 2.5+ weights are non-commercial and are not used | as in docs/props_ridge_tabpfn_preregistration.md |
This is a read of public licence text, not legal advice. Attribution kept: TabICL (Inria Soda team), TabPFN (Prior Labs), CatBoost (Yandex).

## Seasons (docs/engine_preregistration.md still governs)
| Seasons | Role here |
|---|---|
| 2010-2017 | history for rolling features only |
| 2018-2021 | fit (CatBoost settings by leave-one-season-out, NB size, foundation-model context rows) |
| 2022-2023 | the only seasons scored. **Already used as exploration seasons** for B-1.1's tuning and for T-props-1's exploration; nothing found here is a confirmed result, only a hypothesis |
| 2024-2025 | not fetched, not read. T-props-1 already spent its one confirm there; a challenger that wins here would need its own, with Will's approval |
| 2026, 2027 | not fetched, not read. Test M and the live TabPFN forecasts are not touched |

Only nflverse 2010-2023 is fetched (`scripts/props_ml_ingest.py 2023`). No price of any kind is used.

## Inputs, sample and target (identical to the TabPFN exploration)
- Features: `engine.challenger.design.matrix(rows, volume, route_share=False)`; volume = attempts (pass_att, pass_yds), carries
  (rush_att, rush_yds), targets (rec, rec_yds). No feature is added. The matrix has no missing values (explicit flag, zero fill).
- Sample: `baselines.eligible(rows, market)` and played, as in Test S. Target: the market's raw outcome column.
- Markets: pass_att, pass_yds, rush_att, rush_yds, rec, rec_yds.

## Arms (one variant each; no tuning on 2022-2023, no second variant after seeing a result)
- **T-props-1 (TabPFN, reference).** Exactly as in docs/props_ridge_tabpfn_preregistration.md: v2 weights, CPU, library defaults,
  context = fixed random subsample (seed 1) of at most 4,000 fit rows. Re-run here on today's rebuilt warehouse so every arm is scored on
  the same rows; its scores must reproduce the recorded exploration scores (see Reproduction checks).
- **I-props-1 (TabICLv2).** `tabicl.TabICLRegressor`, checkpoint `tabicl-regressor-v2-20260212.ckpt`, CPU, library defaults
  (8 ensemble members, `random_state=42`, no KV cache, AMP setting left at "auto"; the effective setting is recorded). Context = **all**
  fit rows of the market (no subsample; TabICL has no 4,000-row cap, and for pass_att, pass_yds, rush_att and rush_yds this is
  the same rows TabPFN gets; for rec and rec_yds TabICL sees all 9,598 where TabPFN sees 4,000, which is TabICL's normal use and is
  stated as a difference, not hidden). Distribution: the 999 `raw_quantiles` per row, made non-decreasing, turned into a CDF on the
  integer grid k = 0..KMAX like this: F(x) = 0 below the lowest quantile, 1 at or above the highest, and straight-line interpolation of
  level against value in between (equal values: the CDF takes the higher level). Mass below 0 counts at 0, as for TabPFN. The 0.1%
  tails at each end are therefore placed on the end quantiles. One variant only.
- **C-props-1 (CatBoost).** Mean by `CatBoostRegressor`, spread by one negative-binomial size per market fitted exactly as for the
  ridge arm (`scoring.fit_nb_size` on the leave-one-season-out predictions of the fit seasons, means floored at 0.05). Fixed:
  learning rate 0.05, `random_seed=0`, 4 threads, other settings library defaults. Chosen by leave-one-season-out mean squared error
  within 2018-2021 only: loss in {RMSE, Poisson}, depth in {4, 6}, number of trees in {150, 400, 800} (12 settings). The chosen
  setting is refit on all of 2018-2021. **Limit stated in advance:** this arm has one spread number per market (like the ridge arm and
  unlike the foundation models); a CatBoost with feature-dependent spread (quantile or uncertainty losses) is not tested here and
  would be a separate pre-registration. A loss for C-props-1 means "CatBoost mean plus one spread", not "CatBoost can never win".
- **Comparators.** (a) the frozen baseline per market (`data/backtests/engine_baselines.json`, constants unchanged); (b) B-1.1 from
  its saved frozen parameters (hash-checked), forecast by the Test S procedure (4,000 joint runs, seed 7); (c) T-props-1 above.
- **Descriptive only, cannot win:** E-props-1, the equal-weight average of the three arms' CDFs (T, I, C), no fitted weights. Will's
  list suggested a three-way combination; it is computed and reported, never gated, and could only become a candidate through its own
  pre-registration and confirm.

## Statistic and decision rules
- Per row, CRPS of the arm minus CRPS of the comparator (negative = arm better); week-clustered bootstrap (season-week clusters),
  10,000 resamples, seed 0, two-sided p. Same functions as the exploration script (`scoring.crps`, `crps_samples`).
- **Family H (head to head with TabPFN):** I vs T and C vs T in 6 markets = 12 comparisons, Holm at 0.05.
- **Family B (vs Engine B-1.1):** I vs B-1.1 and C vs B-1.1 in 6 markets = 12 comparisons, Holm at 0.05, separately from H.
- **Reported, not gated:** each arm vs the frozen baseline (family G1, Holm over 18 = 3 arms x 6), I vs C, E vs T and vs B-1.1, T vs B-1.1
  (reproduces the earlier gate), coverage of the central 50/80/90% intervals against what a perfect forecast would show, pinball
  loss, mean bias, share predicted zero.
- **Practical floor:** a difference counts as a win only if the arm's mean CRPS is at least 1% lower than the comparator's mean
  CRPS in that market (the floor used in docs/props_game_ridge_preregistration.md), in addition to the Holm rejection.
- **The one winner rule.** In each market, a contender (I or C) **displaces TabPFN** only if it (1) rejects in family H with a negative difference and the 1% floor against T, and
  (2) rejects in family B with a negative difference against B-1.1. If both contenders qualify, the one with the lower mean CRPS.
  If neither qualifies, **TabPFN stands** in that market (and is reported separately as "level", "better" or "worse" than each
  contender when family H rejects in TabPFN's favour). There is no overall winner across markets: the result is a per-market table.
- **What a winner may do:** only be proposed for a confirm on 2024-2025 (frozen as its own version, run once, Holm level 0.05 divided
  by the number of new versions, Will's approval first). Nothing goes live and nothing enters the price test, which stays T-props-1 on pass_att
  and rush_att. "No contender displaces TabPFN" is a valid result.
- **Power:** per comparison, the bootstrap SE and the smallest difference detectable at 80% power at the first Holm step
  (0.05 / 12), in CRPS units, as a share of the comparator's CRPS, and whether it is below the 1% floor. A non-significant comparison
  whose detectable difference exceeds 1% is reported as underpowered, not as "no difference".

## Validation on known answers (run and passing before any real score is read)
1. **Hand cases:** the quantile-to-CDF conversion on a toy quantile function (levels j/1000 mapped to values j) gives F(500.5) = 0.5005, 0 below
   the lowest value, 1 above the highest, is monotone and handles ties; CatBoost arm on noiseless nonlinear data recovers it; the Poisson-loss
   prediction type returns means, not log means (checked against the training mean).
2. **Planted signal found, noise not found:** on synthetic negative-binomial data whose mean depends on two of thirty features, each of
   T, I and C beats the unconditional NB in CRPS with a week-clustered interval below 0; with the outcome independent of every feature, none does
   (interval contains 0 or lies above).
3. **Placebo on the real fit seasons:** each of T, I and C refit with outcomes shuffled within season must not beat the frozen baseline
   (interval entirely below 0) in any market on 2022-2023. If one does, the code is wrong and the phase stops. (Running them costs about as much as the real run.)

## Reproduction checks (reported with the results)
- T-props-1 CRPS per market against the recorded values in `data/backtests/props_ridge_tabpfn_explore.json`; B-1.1 against its recorded tune
  CRPS (docs/engine/engine_b_tune_B-1.1.md). The warehouse is rebuilt today and nflverse tables are revised, so small differences are
  reported; comparisons use today's scores for every arm. A difference above 1% for T or B-1.1 in any market is flagged.
- Weights and package versions: SHA-256 of the TabICL checkpoint and TabPFN v2 weights, package versions, wall time and memory.

## Not allowed
Reading or fetching 2024+ data for this work; any price; tuning on 2022-2023; a second variant, an extra feature, extra market, or an
added comparison after seeing a 2022-2023 result; any blend weight fitted on 2022-2023; any cron schedule or polling job; any new pick list;
touching the live TabPFN forecast files or the frozen T-props-1 record.

## Run procedure
`scripts/props_bakeoff.py` (committed before it is run) writes `docs/props_bakeoff.md` and `data/backtests/props_bakeoff.json`; it refuses to run
with uncommitted changes, refuses a second run if the result file exists, and reads 2010-2023 only. Results are reported in plain
language alongside the tables.

## Amendment 2026-12-04 (1): wording fixes, before any data is read or any arm is scored
The 2010-2023 warehouse was built (ingest only, nothing scored) after the commit above. Three clarifications, none changes an arm, a sample or a statistic:
- **Where the 1% floor applies.** The winner rule is the operative text: the floor applies to the head-to-head test against TabPFN (family H, condition 1). Condition 2
  (versus B-1.1) is the same test as the earlier G2 gate and has no floor; whether the floor is also met there is reported next to it. The general sentence under "Practical floor" is read as
  describing family H.
- **Order of the run.** `scripts/props_bakeoff.py --stage placebo` (validation 3) runs first and writes its own result file; `--stage real` refuses to start unless that file exists and
  shows no market where a shuffled-outcome arm beat the baseline, so no real score is read before validation passes. Validation 1 and 2 are `tests/test_props_bakeoff.py`
  (12 tests, passing before the run).
- **Reproduction sources.** T-props-1 and B-1.1 CRPS per market are compared with `data/backtests/props_ridge_tabpfn_explore.json`; B-1.1 also with
  `data/backtests/engine_b_tune_B-1.1.json` (`engine_crps`). Intermediate per-market scores are cached in `data/cache/bakeoff/` (ignored by git) so an interrupted run resumes without changing any number.

## Amendment 2026-12-04 (2): the placebo reference was wrong; it is replaced before any real score is read
The placebo stage (validation 3) was started as registered. It was stopped after its first two markets because TabPFN and TabICLv2, refit on **shuffled** outcomes, beat the frozen baseline in
pass_yds (week-clustered intervals entirely below 0). Registered text: "If one does, the code is wrong and the phase stops." The phase was stopped and diagnosed before anything else was run. Partial log of that run (arm trained on shuffled outcomes, minus frozen baseline, CRPS):

| Market | Arm | Mean diff | Interval |
|---|---|---|---|
| pass_att | T-props-1 | +0.003 | -0.185 to +0.185 |
| pass_att | I-props-1 | +0.018 | -0.169 to +0.199 |
| pass_att | C-props-1 | +0.280 | +0.121 to +0.435 |
| pass_yds | T-props-1 | -2.336 | -4.846 to -0.057 |
| pass_yds | I-props-1 | -2.700 | -5.054 to -0.565 |
| pass_yds | C-props-1 | +1.428 | -0.161 to +2.900 |

**Diagnosis (no arm was involved; fit-season outcomes and the frozen baselines only).** A forecast that ignores every feature, the plain empirical distribution of the fit-season outcomes, also scores better
than the frozen baseline in pass_yds: baseline CRPS 53.601, feature-free empirical distribution 51.545 (interval of the difference -4.5 to +0.2), feature-free negative binomial 55.292. The frozen baseline
(a single negative binomial from simple means) is a poor description of the lumpy pass-yards distribution (starters near 250 yards, backups near 0), and a foundation model that learns the shape of the
outcome distribution without any use of the features beats it by shape alone. In the five other markets the feature-free empirical distribution is worse than the baseline (rush_att 3.736 vs 3.125,
rush_yds 20.077 vs 18.554, rec 1.400 vs 1.221, rec_yds 19.326 vs 17.150) or level (pass_att 6.208 vs 6.189). So the shuffled-outcome result is a reference problem, not leakage: the shuffled arms had
no access to the test outcomes, and their scores are about the feature-free distribution's (pass_yds: -2.3, -2.7 vs -2.1 for the empirical distribution).
**Replacement criterion for validation 3 (chosen from this diagnosis, before any real score is read):** each arm refit on shuffled outcomes is compared with the **feature-free empirical distribution of
the fit-season outcomes** (what an arm should converge to when the features carry no information). The placebo passes if, in no market and for no arm, the interval lies entirely below 0 **and** the
mean difference is at least 1% below that feature-free CRPS. The comparison with the frozen baseline is still computed and reported, and the original criterion's verdict is stored beside the new one (`passed_original_criterion`).
This is a change to a validation rule made after seeing a validation result; it is flagged in the report. It cannot change which arm wins: the winner rule and the families are untouched, and the placebo
only decides whether the run may proceed. The placebo stage is re-run in full (the partial run saved nothing).

## Amendment 2026-12-04 (3): one placebo cell tripped the amended criterion; checked over more shuffles before any real score is read
The full placebo stage was re-run with the amendment-2 criterion (arm refit on shuffled outcomes versus the feature-free empirical distribution; fail = interval entirely below 0 and at least 1% below).
17 of 18 market-arm cells passed. One cell failed: **I-props-1 (TabICLv2) in pass_yds**, 1.25% below the feature-free distribution (-0.644 CRPS, interval -0.881 to -0.418) after the one shuffle (seed 5) the stage uses.
Because a shuffle has no information in it, this is either leakage (code error) or fit-to-fit noise that the week bootstrap, which holds the fitted model fixed, cannot see. A diagnostic on fit-season and
tune-season outcomes only (no arm of interest, no real-run score) separated the two: smoothing the feature-free distribution does not help (kernel bandwidth 5/10/20 yards: +0.00%, +0.02%, +0.08% vs the
empirical distribution), and TabICLv2 refit on five *other* shuffles of the pass_yds fit outcomes (seeds 11-15) scored -0.06%, +1.55%, +0.01%, +0.09%, +0.19% against it (interval of the +1.55% one: +0.59 to +1.01, i.e. significantly
**worse**). The result swings both ways by about a percent depending only on the random shuffle, which is what fit noise looks like and is not what leakage looks like (leakage would be one-sided and large). The code path
cannot see test outcomes in any case (fit gets only the shuffled fit outcomes; test outcomes enter only the score).
**Replacement for flagged cells:** `scripts/props_bakeoff.py --stage placebo-seeds` (committed before it is run) repeats every flagged cell over five more shuffles (seeds 11-15) and passes the placebo if,
for each flagged cell, the mean over the six shuffles (the original and the five) is not 1% or more below the feature-free distribution. Unflagged cells keep their single-shuffle result. This is the third change to
validation 3 and is flagged in the report. A consequence is recorded now, before any real score: fit noise for TabICLv2 in pass_yds is of the order of one percent of CRPS (SD of the six shuffles will be reported), so the
bootstrap interval for any real comparison involving it understates the uncertainty; the winner rule is unchanged (its 1% floor is a floor against exactly this), and the report states the caveat next to the verdict.
The winner rule and families are untouched; the placebo only decides whether the run proceeds.

## Result of the run (2026-12-04; `docs/props_bakeoff.md`)
Run once by `scripts/props_bakeoff.py --stage real` after the placebo passed (amendments 2 and 3). No change to any arm, sample or rule after the run started; the script was fixed twice for reporting-code crashes
that happened after every score had been cached (a wrong key for B-1.1's tune record, a path expression), which changed no number. TabPFN and B-1.1 reproduced their recorded scores exactly in all six markets.
Per-market verdict by the one winner rule: **TabPFN stands in all six markets; no contender qualified.** TabICLv2 was clearly worse than TabPFN in pass_yds, rush_att and rush_yds (Holm, at least 1%), not distinguishable in
pass_att and rec_yds, and better in rec (-3.0%) without beating B-1.1 there. CatBoost (one spread number per market) was worse than TabPFN in five markets by 3-15%. The equal-weight average (descriptive) was no better than TabPFN
in pass_att, pass_yds, rush_att, rush_yds. Nothing is proposed for a 2024-2025 confirm; the live TabPFN forecasts and price test are unchanged.
