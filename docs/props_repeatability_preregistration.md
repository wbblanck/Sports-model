# Interception repeatability and tuned memory for prop projections: Pre-registration (2026-12-10)

Requested by Will (2026-12-10, "Yes" to drafting the two checks an expert review suggested). Committed with its code (`src/nflbet/props/repeatability.py`,
`scripts/int_repeatability_eval.py`, `scripts/props_memory_ladder_eval.py`, `tests/test_repeatability.py`, `tests/test_props_memory_ladder.py`)
**before any outcome of the confirm seasons below is read for these questions.** Only synthetic-data unit tests have been run. Nothing here changes a live tracker, rule or engine.

## Why, and what is already known
`docs/ftn_flags_t1_diagnosis.md` (exploratory, 2022-2023): the `pass_int` projection had a slope of actual on projection of -0.05 and a constant beat it; the FTN
interception-worthy (IW) rate added nothing once the projection was shrunk. Two gaps an expert review named: (A) the repeatability of interceptions and of IW was never tested
directly, at the level where the data are plentiful (pass attempts, not QB-games); (B) the projection's memory (half-life 4 games) was never tuned per market, so "projection too spread out"
may be fixed at the source rather than patched. **Already seen (disclosed):** the 2022-2023 `pass_int` diagnosis; the FTN T1 confirm run (2024-2025) used IW flags and printed squared error on
2024-2025 `pass_int` rows, but no repeatability statistic. Part B also overlaps `docs/props_recalibration_preregistration.md` (same markets and confirm seasons, committed, confirm not yet run): the two are
separate families, each with its own Holm correction, and part B reports the linear-recalibration error next to the tuned-memory error as a descriptive column.

## Part A: attempt-level repeatability of QB interceptions
- **Data:** regular-season pass attempts of 2022-2025 with a complete FTN row (no spikes or kneels), joined on `(game_id, play_id)` as in the FTN tests. Per attempt: interception (0/1) and IW (0/1).
- **Models (all pre-game: a QB's strictly earlier games, the league's strictly earlier weeks, any season from 2022):**
  M0 league interception rate; M1 `(xi + m lam) / (n + m)`; M2 `lam x ((xw + mw lamw) / (n + mw)) / lamw`; M3 `(1 - omega) M1 + omega M2`.
  n, xi, xw = the QB's earlier attempts, interceptions, IW throws; lam, lamw = league pooled rates. m, mw in {50, 100, 200, 400, 800, 1600, 3200, infinity}, omega in {0, 0.1, ..., 1}.
  m, mw, omega minimise log loss on the fit seasons (ties: more shrinkage). Rows need at least 5,000 earlier league attempts (the first weeks of 2022 are history only).
- **Seasons:** power analysis on 2022; **fit 2022-2023; confirm once on 2024-2025 pooled.** 2026 is not loaded (kept for the FTN T1 replication and later price tests).
- **Tests (family of 3, Holm at 0.05), metric = mean per-attempt log loss, challenger minus null (negative = challenger better), bootstrap over QB-season clusters (4,000 resamples, seed 7):**
  - **A:** M1 vs M0. Passes if the fitted m is finite, the difference is below 0 and Holm rejects. (Does a QB's interception history help at all?)
  - **B:** M3 vs M1. Passes if the fitted omega is above 0, the difference is below 0 and Holm rejects. (Does IW add to interceptions?)
  - **C:** M2 vs M1. Passes if the difference is below 0 and Holm rejects. (Is IW alone a better predictor than interceptions alone?)
  The direction is part of each pass rule (the FTN T1 pass rule lacked it).
- **Descriptive only:** mean log loss of each model; predicted versus actual interceptions in the confirm sample; difference by confirm season; fitted m, mw, omega.

## Part B: tuned memory (half-life) for the six prop markets
- Same six markets, positions, usage floors and rows as `docs/props_recalibration_preregistration.md` (floors set with the half-life of 4 games; every half-life is scored on those same rows).
- The projection defines one `HALF_LIFE` for the player's usage and for the opponent allowance; both change together. Half-life in {2, 4, 8, 16, 32, 64, 1000} games per market, chosen by squared error on the fit seasons with (a, b) refitted for each (ties: closest to 4).
- **Seasons:** power on 2018 weeks 5+; **fit 2019-2023; confirm once on 2024-2025 pooled.**
- **Test (family of 6, Holm at 0.05):** mean of (tuned - actual)^2 minus (current - actual)^2 on confirm rows; week-clustered bootstrap (4,000, seed 7). A market passes if the tuned half-life is not 4, the difference is below 0 and Holm rejects.
- **Descriptive only:** squared error of a constant per position group and of the current projection with the linear recalibration; both fitted on the fit seasons.

## Power analysis (step 1, before the confirm data are read)
Reported as a dated addendum; changes no rule. Low power is reported and a test still runs once; a market or test with power under 0.5 at its moderate planted effect is labeled underpowered and a FAIL there reads "cannot tell".
- **A:** plant outcomes drawn from M1 (m = 400) on 2022 attempts, null M0. **B:** plant M3 (m = mw = 400, omega 0.25, 0.5, 1), null M1. **C:** plant M2 (mw = 400), null M1. 20 simulated outcome sets each; standard error from the QB-season bootstrap, scaled to an assumed 2x the 2022 number of QB-seasons for the two confirm seasons. Power = P(z > 2.39), Holm first step 0.05 / 3.
- **Part B:** on 2018 weeks 5+, plant the projection of half-life 8, 16 or 32 plus permuted residuals of that projection, null = half-life 4; standard error scaled to 36 confirm weeks; z = 2.64 (0.05 / 6).
Both are optimistic (the planted effect is known to the test).

## Known answers first (run before real data)
`tests/test_repeatability.py`: priors use strictly earlier games and weeks (a game's own count cannot move its priors); burn-in rows dropped; hand case of M1, M2, M3 and log loss; planted repeatable skill gives a finite m
and test A passes, no skill gives heavy shrinkage and test A does not pass; the script's power step runs on synthetic data; the registered seasons exclude 2026.
`tests/test_props_memory_ladder.py`: the half-life is restored after collection and rows are identical across half-lives; persistent player levels pick long memory, a random walk picks short memory;
a grid of only the current half-life changes nothing.

## Use
A pass only means these quantities are more accurate to predict this way. Neither part is a betting rule; any betting use needs its own pre-registration against prices on a season not yet seen. The prop engines never import the research projection and are unaffected.
Anything that reads `player_proj` would need its own check. "Nothing passes" is a valid result. This adds no pick list.

## Addendum 1 (2026-12-10): power analyses, before any confirm data were read
`python scripts/int_repeatability_eval.py --power` (loads 2022 only; `--power` first loaded 2022-2025 in the committed draft, changed to 2022 before it was run) -> `data/backtests/int_repeatability_power.json`;
`python scripts/props_memory_ladder_eval.py --power` (loads 2018 only) -> `data/backtests/props_memory_ladder_power.json`. "Moderate effect" for the underpowered label is fixed here: omega = 0.5 (part A, test B), true half-life 16 (part B).
One code change in part B before its first run: the rows are the half-life-4 floor rows that every half-life on the grid can score (the first power run stopped on a row-count mismatch of one row, 339 against 338; no outcome was inspected). It changes no rule.

**Part A** (101 QB-season clusters in 2022, 13,464 attempts; confirm assumed at 202 clusters; z = 2.39):

| Test | Planted truth | Power |
|---|---|---|
| A: M1 vs M0 | M1 with m = 400 | 0.32 |
| B: M3 vs M1 | omega 0.25 / 0.5 / 1.0 | 0.15 / 0.22 / 0.28 |
| C: M2 vs M1 | M2 with mw = 400 | 0.21 |

**Part B** (z = 2.64; power by true half-life against the current 4):

| Market | Rows (2018 wk 5+) | 8 | 16 | 32 |
|---|---|---|---|---|
| `pass_yds` | 337 | 0.07 | 0.37 | 0.39 |
| `pass_att` | 337 | 0.08 | 0.20 | 0.30 |
| `pass_int` | 337 | 0.09 | 0.21 | 0.37 |
| `rush_yds` | 522 | 0.16 | 0.46 | 0.50 |
| `rec` | 1,541 | 0.48 | 0.91 | 0.96 |
| `rec_yds` | 1,606 | 0.57 | 0.85 | 0.95 |

Reading: **all three part A tests are labeled underpowered** (A 0.32; B 0.22 at omega 0.5; C 0.21), and so are `pass_yds`, `pass_att`, `pass_int` and `rush_yds` in part B (power under 0.5 at half-life 16). A FAIL there means "cannot tell",
not "no effect"; a PASS would be informative. `rec` and `rec_yds` can reliably find a half-life of 16 or more. Optimistic as stated (the planted effect is known to the test). The simulated planted truths use the 2022 QB mix with 400-attempt shrinkage, so they are illustrative, not a forecast.
This changes no rule beyond the one above; each confirm still runs once.

## Result (2026-12-10, confirm run once on 2024-2025, after Will's "Run now")
`python scripts/int_repeatability_eval.py` -> `data/backtests/int_repeatability.json`, `docs/int_repeatability_report.md`;
`python scripts/props_memory_ladder_eval.py` -> `data/backtests/props_memory_ladder.json`, `docs/props_memory_ladder_report.md`.

**Part A (37,895 confirm attempts, 211 QB-season clusters; fit 2022-2023: m = infinity, mw = 1600, omega = 1.0).** Verdicts: **A FAIL, B PASS, C PASS.**
- **A (interception history beats the league rate): FAIL.** The fit chose infinite shrinkage, so M1 equals the league rate and the difference is zero up to rounding (the printed p = 0.007 is a rounding artifact; the rule needs a finite m). A QB's past interceptions carried no repeatable information at the attempt level in 2022-2023.
- **B and C pass, and are the same comparison here:** omega = 1 makes M3 equal to M2 and M1 equals M0, so both compare the shrunk interception-worthy rate with the league rate. Log loss -0.000179 per attempt (95% interval -0.000303 to -0.000059), p = 0.002; 2024 -0.000209, 2025 -0.000149. Mean log loss 0.09901 -> 0.09883.
- **Descriptive checks (made after the result, on the spent confirm seasons):** the league interception-worthy flag rate fell from 4.90% (2022) to 3.11% (2024) and 2.98% (2025) while the actual interception rate (2.02% in 2024, 2.03% in 2025) came in below the league-rate prediction (2.15%, 2.10%), so part of the gain could be level drift. Rescaling each model's predictions per season to the actual total leaves a gain of -0.000157 (95% interval -0.000271 to -0.000042, p = 0.006), so most of it is not level drift.
- Read plainly: the interception-worthy rate has a small repeatable between-QB signal (about 0.2% of log loss); interception history has none. This reverses part of the game-level reading in `docs/ftn_flags_t1_diagnosis.md`, which was made with a miscalibrated baseline at the QB-game level.

**Part B (rows common to all half-lives, 1,007 to 4,009 per market).** Verdicts: **PASS `pass_int`, `rec_yds`; FAIL `pass_yds`, `pass_att`, `rush_yds`, `rec`.**

| Market | Tuned half-life | MSE current -> tuned | Difference (95% interval) | p | Verdict |
|---|---|---|---|---|---|
| `pass_int` | 32 | 0.7330 -> 0.6937 | -0.0393 (-0.0589 to -0.0189) | 0.002 | **PASS** |
| `rec_yds` | 8 | 1030.4 -> 1018.8 | -11.7 (-19.6 to -4.1) | 0.0015 | **PASS** |
| `rec` | 8 | 4.8495 -> 4.8475 | -0.0019 (-0.0531 to +0.0479) | 0.98 | FAIL |
| `pass_yds` | 8 | 6972.0 -> 7035.3 | +63.2 (-68.7 to +194.9) | 0.35 | FAIL (worse) |
| `pass_att` | 8 | 103.51 -> 104.76 | +1.25 (-0.17 to +2.70) | 0.08 | FAIL (worse) |
| `rush_yds` | 4 | 1203.5 -> 1203.5 | 0 | 1.0 | FAIL (no change) |

Descriptive: the linear recalibration of the current projection had lower squared error than the tuned-memory projection in every market (`pass_int` 0.6801 against 0.6937, `rec_yds` 1008.3 against 1018.8, `pass_yds` 6901.9 against 7035.3), and a constant per position group (0.6821) was close to the recalibrated `pass_int` projection. These comparisons were not tested.
The fit-season errors by half-life are in the JSON. A pass only means better accuracy; not a betting rule. The confirm seasons are spent for these questions.
