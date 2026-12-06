# Follow-up to the bake-off: fit noise, a seed-averaged TabPFN and TabICLv2, their average, and a fairer CatBoost (pre-registration, 2026-12-05)

Will approved drafting this after a devil's-advocate review of docs/props_bakeoff.md (PR #12). It is **not yet approved to run**; a run needs Will's go-ahead after he reads this. It is committed before any follow-up code is written or any follow-up score is computed.

## Honest status of the evidence
The bake-off already read the 2022-2023 scores of every model named here (one seed each). This follow-up was chosen **because of what that run showed**: gaps of 1-2% that sit inside the fit noise seen in the placebo, CatBoost choosing the edge of its grid, and a three-way average that carried a clearly weak member. So this is exploration on seasons that are already spent for exploration. Any "win" is a hypothesis that needs one held-out confirm (below) and cannot go live or enter the price test on its own. "Nothing beats TabPFN" is a valid and, I expect, the likely result.

## Questions
1. **Fit noise:** how much does each model's CRPS move from one random seed to the next, and does averaging seeds improve it?
2. With that noise handled, does TabICLv2, or an average of TabPFN and TabICLv2, beat TabPFN, and does either beat Engine B-1.1?
3. Given a fair try (smaller trees, spread that varies with the forecast), does CatBoost come close?

## Seasons and data (docs/engine_preregistration.md still governs)
Fit 2018-2021, scored on 2022-2023 only, same warehouse, rows, features, targets and eligibility as the bake-off. 2024-2025 and 2026 are not fetched or read. No price is used. Markets: **pass_att, pass_yds, rush_att, rush_yds only** (the four where TabPFN is a candidate; TabICLv2 takes about 13 minutes per fit on the two receiving markets, and neither TabPFN nor a challenger is being carried there).

## Arms (one definition each, fixed now)
- **T5 (TabPFN, 5 seeds).** T-props-1 exactly as frozen (v2 weights, library defaults, context = all fit rows, since each of these four markets has fewer than 4,000), refit with `random_state` in {0, 1, 2, 3, 4}; seed 0 is the bake-off's run and is reused from its cache. The forecast is the plain average of the five CDFs.
- **I5 (TabICLv2, 5 seeds).** As in the bake-off, `random_state` in {42, 1, 2, 3, 4}; 42 is the bake-off's run (reused). Average of the five CDFs.
- **TI.** Equal-weight average of the T5 and I5 CDFs. No fitted weights.
- **C2 (CatBoost, fairer).** Mean from `CatBoostRegressor` with a wider grid chosen by leave-one-season-out squared error within 2018-2021 only: loss in {RMSE, Poisson}, depth in {2, 3, 4, 6}, trees in {50, 100, 150, 300, 600}, learning rate 0.05, L2 leaf regularization in {3, 10, 30}. Spread: a negative binomial size fitted separately in each third of the leave-one-season-out predicted means (so the spread can differ for small and large forecasts). Five seeds (`random_seed` 0-4), CDFs averaged. If the chosen setting is again a corner of this grid, that is reported as a limit, not fixed.
- **Comparators:** the frozen baseline and B-1.1 as before (reused from the bake-off cache; B-1.1 and baseline scores must match the recorded ones), and the bake-off's single-seed T-props-1 as a reference row.
- **Reported, not gated:** the single-seed rows of each model for the same markets, so the effect of averaging is visible.

## Statistics and decision rules
- Per row CRPS of arm minus comparator, week-clustered bootstrap (10,000 resamples, seed 0), two-sided p, as in the bake-off.
- **Fit noise (question 1):** per model and market, the SD across the five seeds of mean CRPS, as a share of CRPS, and the change from single seed to seed average. Descriptive.
- **Family H:** I5, TI and C2 against T5, 4 markets = 12 comparisons, Holm at 0.05. **Family B:** the same three arms against B-1.1, 12 comparisons, Holm at 0.05, separately.
- **The one winner rule.** In a market, a contender **displaces TabPFN** only if all of these hold: (1) it rejects in family H with a negative difference and its mean CRPS is at least 1% below T5's; (2) it rejects in family B with a negative difference against B-1.1; (3) it is better than T5 in the same direction in **all five** seed-matched pairs (contender seed s against T seed s, each pair's mean CRPS). Condition 3 is the guard against the problem found in the placebo (a single fit can swing by about 1%). If two qualify, the lower mean CRPS. Otherwise TabPFN stands (in the sense of: nothing here is a reason to change what it is used for).
- **Power:** per comparison the bootstrap SE, the smallest difference detectable at 80% power at the first Holm step (0.05 / 12), as a share of the comparator's CRPS, and whether it is below the 1% floor. The bootstrap does not include fit noise; that is what condition 3 and the seed SDs are for.
- **What a winner may do:** be proposed for one 2024-2025 confirm as its own frozen version, run once, level 0.05 divided by the number of new versions, with Will's approval first. Nothing is frozen, scheduled or put in front of the price test by this follow-up. If TI survives, the next proposal would be freezing it before the 2027 season to run forward; that needs its own pre-registration.

## Validation on known answers (before any real score is read)
1. Hand cases: the seed average of CDFs is monotone, within [0, 1] and equals the plain mean of its inputs; the tercile-spread negative binomial reduces to the single-size one when all sizes are equal; CatBoost recovers a noiseless nonlinear mean.
2. Planted signal found, noise not found, on synthetic data, for C2 and for the seed-averaged and pooled constructions (extends tests/test_props_bakeoff.py).
3. Placebo for C2 only (refit on outcomes shuffled within season, three shuffles, compared with the feature-free empirical distribution, fail = interval entirely below 0 and at least 1% below): C2 has a new spread and a new grid. T5 and I5 add only averaging, which cannot create information; their single-seed placebo was run in the bake-off.

## Reproduction checks
Bake-off cached single-seed scores for T and I reload and match the report; B-1.1 and baseline match their recorded values.

## Cost and logistics
About 1.5-2 hours of CPU in the cloud sandbox (TabPFN and TabICLv2: four extra seeds on four markets; CatBoost grid is the cheap part). No scheduled runs. Results cached per market and seed so an interruption resumes without changing a number.

## Not allowed
Reading 2024+ data; any price; tuning on 2022-2023; a second variant, extra market, extra arm or extra comparison after seeing a follow-up result; a blend weight fitted on 2022-2023; cron schedules; any new pick list; touching the live TabPFN forecast files or the frozen T-props-1 record.

## Amendment 2026-12-05 (1): implementation readings, before any follow-up score is computed
Written while building the code (tests/test_props_followup.py, 9 passing; src/nflbet/propsml/followup.py; scripts/props_followup.py). Nothing here changes an arm, the sample or a rule; it settles three ambiguities:
- **C2 grid selection is done once, with seed 0,** per market, over loss x depth x trees x L2 (2 x 4 x 5 x 3 = 120 settings, by leave-one-season-out squared error within 2018-2021). The five seeds then refit that one chosen setting; the thirds of the predicted mean and the size in each third are refitted per seed from that seed's leave-one-season-out predictions.
- **Seed-matched pairs for condition 3:** for seed s, T uses `random_state` s, TabICLv2 uses {42, 1, 2, 3, 4} for s = 0..4 (42 is its own default and the bake-off run), CatBoost uses `random_seed` s; TI seed s is the average of T seed s and I seed s. Condition 3 compares each contender's seed-s mean CRPS with TabPFN's seed-s mean CRPS and needs the contender lower in all five.
- **C2 placebo:** shuffles of the fit outcomes within season with seeds 5, 11, 12 (grid selected per shuffle with seed 0), compared with the feature-free empirical distribution; the placebo fails if any of the 12 cells (4 markets x 3 shuffles) has an interval entirely below 0 with a mean at least 1% below it. There is no amendment path for this stage: a failure stops the follow-up.
Seed 0 for TabPFN and seed 42 for TabICLv2 reuse the bake-off's cached CDFs unchanged (reproduction table in the report).

## Result of the run (2026-12-05; `docs/props_followup.md`)
Placebo for C2 passed (12 of 12 cells). Run once; no change to any arm or rule; the seed-0 TabPFN and seed-42 TabICLv2 scores reproduced the bake-off exactly. **No contender displaces TabPFN in any of the four markets.**
Seed noise on real data is 0.04-0.2% of CRPS for TabPFN and TabICLv2, so the 0.9% placebo swing does not carry over and TabPFN's 1.3-1.7% lead over TabICLv2 (all five seed pairs, all four markets) is not noise. The TabPFN + TabICLv2 average was 0.2-0.5% worse than TabPFN (none significant after Holm) and beat B-1.1 in all four markets, as did TabPFN alone, by more. The fairer CatBoost was 1.8-16% worse than TabPFN.
