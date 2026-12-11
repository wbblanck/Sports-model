# Engine B-1.2: pre-registration (2026-12-09, before any 2024-2025 outcome is read for it)

Requested by Will (2026-12-09, thread "Explain TabPFN opposite-side flag": "it needs to be rebuilt now"). Amends
`docs/engine_preregistration.md`; where the two differ, this file rules for B-1.2. **A model version for outcome accuracy only.
It reads no price. It changes nothing live until Will says so.**

## What was found
Week 13's forecasts for Baker Mayfield (Engine B-1.1 and TabPFN T-props-1) averaged about 17.7 pass attempts against a line of
28.5. Cause, from the code: `design.matrix` builds `active_share` (and `log_expected`, which divides by it) from the rows it is
given. B-1.1 fits and scores on `eligible & played` rows, so the share counts only players who played: *who played* leaks into
the feature. A live forecast has no played rows, so it counts every eligible player on the list; Tampa listed three quarterbacks
and the share came out at 2.24 instead of about 1. Rebuilding week 13 and running the frozen B-1.1 model: Mayfield 17.70
(saved 17.87), 23.6 with one backup off the list, 29.6 with both off. The effect is confined to the quarterback room almost
entirely: on 2022-2023, rebuilding the input as a live forecast sees it moves CRPS (lower is better) for pass_att 5.20 -> 5.49,
rush_att 2.84 -> 2.86, rec 1.532 -> 1.530 (exploration on the tune seasons only, `scripts/volume_share_tune.py`).

## B-1.2 (the only change from B-1.1)
1. **The list.** For every regular-season team-game the list is the live recipe, `forecast.projected_active`: the latest weekly
   roster row before the game's week with status ACT or INA at QB/RB/WR/TE (a depth chart corrects it in 2025), minus anyone
   the nflverse injury report for that week lists Out or Doubtful (stand-in for the ESPN statuses live). `listed` marks it.
2. **The share.** `design.list_share` computes, per team-game and volume, the share of the team's last-8-game volume held by
   the *listed* players that are *eligible* for that volume's market (`baselines.eligible`), on the whole team-game before any
   row is dropped. `active_share` and `log_expected` read it. Nothing about who played enters it. Everything else in
   `design.matrix`, the count and yardage models, the families (chosen on the tune seasons), tails (tune) and copula (fit)
   is B-1.1's, refitted: fit 2018-2021, tune 2022-2023, history 2010-2017.
3. **The sample.** From B-1.2 the fit and Test S sample is eligible rows that played **and were on the list** (`model.sample`),
   because a live forecast covers only listed players. Week 1 has no list (no earlier roster that season), so week-1 rows
   fall outside the sample; the sample is weeks 2-18. 91% of played rows are listed in 2018-2023 and 98% in 2025.
4. **TabPFN is not part of this.** T-props-1 reads the same table and has the same input; its own new version needs its own
   pre-registration and freeze.

## Test S for B-1.2 (once, 2024-2025 weeks 2-18)
- Same as the engine pre-registration: frozen baselines (`engine_baselines.json`, unchanged), six markets, 4,000 joint runs,
  week-clustered bootstrap of (engine CRPS minus baseline CRPS), two-sided level **0.05 / 6 / 3** (third version of Engine B,
  after B-1.0 and B-1.1). Pass per market: the interval is entirely below 0.
- Reported, not tested: coverage of the central 50/80/90% intervals, pinball loss, and for each market B-1.1 *as it runs
  live* (its frozen parameters on the same B-1.2 rows with the same list share: what B-1.1's forecasts amount to when the
  input is the live one) with the paired CRPS difference B-1.2 minus B-1.1, clustered by week. B-1.1's old Test S numbers were
  scored on its leaky input and on weeks 1-18; they are not compared here.
- Frozen before the run: parameters, family choices and their hashes in `data/backtests/engine_b_frozen_B-1.2.json`; the
  script refuses a second run, a record mismatch, or a dirty tree (`engine_test_s_b.py --run-once`).
- "B-1.2 does not pass" is a valid result.

## What a pass does
Nothing by itself. B-1.2 would replace B-1.1 in Test M and the paper fills only if it passes all six markets **and** Will
approves the switch (as for B-1.1, amendment 2026-11-18 (3)); live forecasts use B-1.1's parameters until then.

## Not allowed
Choosing anything on 2024-2025 or on prospective weeks; adding a feature or market because a result looked good; any price as an
input; changing the sample or criterion after the 2024-2025 run; carrying anything from the exploration above except the input
change itself.

## Disclosure
Read before this file: the week-13 diagnosis; a 2023 starter-only-list backtest (`docs/qb_starter_list_result.md`, a tune
season); the tune-season comparison of input variants (`scripts/volume_share_tune.py`, which also tried aligning the windows (within 1% of the plain live-style input on each volume, not adopted) and
dropping the input (worse)). No 2024-2025 outcome has been read for B-1.2. The 2024-2025
nflverse tables were ingested earlier in this sandbox for week-13 feature rebuilds (features only); their outcomes were not
compared with any forecast.

## Freeze (2026-12-09, before any 2024-2025 outcome was read for B-1.2)
Tuned on 2022-2023 by `scripts/engine_b_tune.py` (`docs/engine/engine_b_tune_B-1.2.md`): on the live-style input B-1.2 beats the
frozen baselines in all six markets there (CRPS engine vs baseline: pass_att 5.362 vs 6.151, pass_yds 43.71 vs 53.43, rush_att
2.868 vs 3.120, rush_yds 17.18 vs 18.63, rec 1.199 vs 1.224, rec_yds 16.33 vs 17.26; each interval entirely below 0). Family choices
by the unchanged tuning procedure: pass_att, rush_att, rec hurdle; pass_yds, rush_yds, rec_yds quantile+zero (pass_yds was
"quantile" in B-1.1; it changed on these seasons). Frozen in `data/backtests/engine_b_frozen_B-1.2.json` (params
`bdf77130cd5b6f44`, boosters `770b193a40b2f3dae807b50da4c7049`, baselines `8aad13ce106cb79b`, fit+tune features
`9f324933cd061bd9`); parameters saved in `engine_B-1.2_params.pkl.gz` (SHA-256 in `engine_params_sha256.json`); saving refitted from
scratch and reproduced the frozen record. `scripts/engine_test_s_b.py --run-once` runs Test S once from a clean tree.

## Amendment 2026-12-09 (2): week 1 is skipped (Will's instruction, after Test S)
Test S for B-1.2 was run once and failed pass_att at the registered level; that verdict stands. A descriptive check found that the one week
that broke it, 2025 week 1 (30 rows, CRPS +9.0 over the baseline), has team season-to-date features of 0 (a value the fit never saw: no
fit or tune season has a listed week-1 row) and is in the sample only because the 2025 dated depth chart supplies a week-1 list
(`docs/engine/b12_pass_att_diagnosis.md`). Will asked that week 1 be skipped for B-1.2. Change: `model.FIRST_WEEK = 2`, `model.sample`
keeps weeks 2 and later, and `engine_forecast.py` makes no B-1.2 forecast for week 1. The fit and tune samples have no week-1 rows, so
the frozen parameters, hashes and the Test S result as recorded are unchanged. The result without week 1 is descriptive, not a new test.
