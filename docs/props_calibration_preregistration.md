# Level calibration of the yardage projection: pre-registration (2026-12-04)

Requested by Will (2026-12-04, "Would calibration help?" then "Sure" to a written pre-registration). Committed with its code
(`src/nflbet/props/calibration.py`, `scripts/props_calibration_eval.py`, `tests/test_props_calibration.py`) **before any 2026 outcome or any
2024-2025 outcome is read for this question.** Only the toy-data unit tests have been run. Nothing here changes a live tracker, rule or engine.

## Why, and what is already known (so nobody mistakes this for a fresh discovery)
Review of the column tests (docs/reviews/2026-12-04_sim_and_column_review.md) found that `nflbet.props.player_proj` over-projects yardage.
Computed in that review: sum of actual / sum of projected yards was 0.974, 0.961, 0.945 in 2019-2021 (pass, rush, receiving) and 0.986, 0.943, 0.942 in
2022-2023, and a plain level factor exp(k) fitted on 2019-2021 lowered 2022-2023 squared error by 14.7, 16.7, 14.5 (relative to 6772, 1172, 1138: 0.2%, 1.4%, 1.3%).
**So 2022-2023 has already been read for this idea and cannot be the judging sample.** This test asks whether the same correction holds on a season nobody has read for it.

## Model
`adjusted = proj x exp(k)`, one k per market, `proj` the current projection with (a, b) fitted on the fit seasons (`player_proj.fit`). k on the grid
-0.30 to 0.30 in steps of 0.005 minimizing squared error on fit-season rows (ties: smaller |k|). k = 0 is the current projection.

## Rows
Same as the column tests: regular season, projection's 3-game minimum, `pass_yds` QBs with usage >= 150, `rush_yds` RBs (with FBs) with usage >= 25,
`rec_yds` WRs and TEs with usage >= 25 (`pbp_columns.floor_rows`).

## Seasons
- **Fit (k and a, b): 2019-2023.** Includes 2022-2023, disclosed above as already seen.
- **Judged once: 2026 weeks 4-18** (week 4 is the first week with the 3-game minimum for most rows). The registered run refuses to run before week 18 data exist;
  `--interim` gives a descriptive look and is never a verdict. No peeking at 2026 outcomes for this question before the registered run other than via `--interim`, and
  an interim look is reported as such.
- **Descriptive only:** 2022-2023 (seen) and 2024-2025 (explored seasons in this repo; not fresh). Reported next to the verdict, never part of it.
- 2018 only for the power analysis.

## Test (3 tests, Holm at 0.05)
On 2026 weeks 4-18 rows: mean of (adjusted - actual)^2 minus (current - actual)^2, week-clustered bootstrap (4,000 resamples, seed 7, `pressure.cluster_boot`);
p = two-sided percentile-bootstrap p (`pressure.boot_p`); Holm step-down over the three markets (`pressure.holm`). A market **passes** if k is not 0, the mean
difference is below 0, Holm rejects, **and** the relative gain (-diff / current MSE) is at least 0.5%. The floor is mine and was set knowing the 2022-2023 relative gains
(0.2% pass, 1.4% rush, 1.3% receiving), so it is not blind: pass yards is expected to be under it, and that is fine. With only 15 week clusters the bootstrap is coarse;
a pass or fail is read with that in mind.

## Descriptive extras (no verdict)
k by fit season; sum actual / sum projected in the judged sample; and, for the "why does it over-project" question, bias (sum actual / sum projected) by week of season
(4-8, 9-13, 14-18) and by usage quartile within market, in 2019-2025 (both written to the JSON). These are only to help find the source of the bias; any fix at the source needs its own pre-registration.

## Power analysis (step 1, before 2026 or 2024-2025 outcomes are read)
As in the column tests, on 2018 weeks 5+ with outcomes `proj x exp(k) + permuted residuals`, power = P(z > z for 0.05 / 3, two-sided), standard error scaled to 15 clusters.
Planted k in {-0.075, -0.05, -0.03, -0.015, +0.03}. Reported as a dated addendum. A market with power under 0.5 at k = -0.05 is labeled **underpowered** before 2026 is read,
and a FAIL there is read as "cannot tell".
Note (from the column review): this analysis, like the earlier one, plants a known effect; here the fit is a single number on a fine grid, so the grid problem that
inflated the column tests' power is small, but fit noise still lowers real power a little.

## Known answers first (`tests/test_props_calibration.py`, run before real data)
Grid ends and k = 0; hand case (outcomes exactly 5% below projection give k = -0.05, identical outcomes give 0); planted -6% bias with noise gives k in [-0.08, -0.04], no bias gives
|k| <= 0.02; ties prefer the smaller |k|. The Holm and bootstrap helpers have their own tests (existing).

## Use
A pass only says a level factor makes the projection more accurate on 2026. Any betting use needs its own pre-registration against prices; the prop engine is unaffected
(engines never import research layers). "Nothing passes" is a valid result.

## Addendum 1 (2026-12-04, after Will's approval): power analysis on 2018, before any 2026 or 2024-2025 outcome was read
`python scripts/props_calibration_eval.py --power` -> `data/backtests/props_calibration_power.json`. 2018 weeks 5+, standard error scaled to 15 clusters, Holm first-step level 0.05 / 3.

| Market | Rows (2018 wk 5+) | Power at k = -0.075 | -0.05 | -0.03 | -0.015 | +0.03 | Label |
|---|---|---|---|---|---|---|---|
| pass_yds | 329 | 0.50 | 0.26 | 0.10 | 0.03 | 0.10 | underpowered |
| rush_yds | 531 | 0.21 | 0.11 | 0.05 | 0.02 | 0.05 | underpowered |
| rec_yds | 1,201 | 0.47 | 0.22 | 0.11 | 0.03 | 0.09 | underpowered |

Reading: with 15 week clusters and three markets, a level correction of 5% is unlikely to reach Holm significance even if it is real (power 0.11 to 0.26). All three markets are therefore
labeled **underpowered before 2026 is read**, and a FAIL on any of them means "cannot tell", not "no bias". A PASS would be informative. The registered run stays as written; no rule was changed.
