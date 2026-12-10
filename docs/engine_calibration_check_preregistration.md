# Does Engine B-1.1's mean forecast spread out more than outcomes? Pre-registration (2026-12-10)

Requested by Will (2026-12-10, "Yes" to checking the engines for the over-reaction found in the research projection). Committed with its script
(`scripts/engine_calibration_check.py`, `tests/test_engine_calibration_check.py`) **before any engine forecast for the tune seasons is compared with an outcome for this question.**
Only synthetic-data unit tests have been run. Nothing here changes an engine, a tracker or a rule.

## Why, and what is not covered
`docs/props_recalibration_preregistration.md` (confirm on 2024-2025): the research projection `nflbet.props.player_proj` spreads out more than outcomes do (fitted slopes 0.72 to 0.89 in the passing markets; 0.09 for interceptions).
The engines are different models (boosted trees and fitted distributions, `docs/engine/MODEL_SPECIFICATION.md`), so nothing says they share the flaw. **Engine B forecasts six markets: `pass_att`, `pass_yds`, `rush_att`, `rush_yds`, `rec`, `rec_yds`; it has no interceptions market,
so this cannot check interceptions** (I wrongly listed interceptions when I offered this check). Engine A, B-1.0 and the pending B-1.2 are not checked.

## Design (exploration on the declared tune seasons; no test, no verdict)
- **Season role:** 2022-2023 are the engine's tune seasons, "anything may be chosen here" (`docs/engine_preregistration.md`). Engine B-1.1's boosters are fitted on 2018-2021, so 2022-2023 forecasts are out of sample for them; its tail scales were tuned on 2022-2023.
  **Nothing after 2023 is loaded** (the script rebuilds features from 2010-2023 raw data only). 2024-2025 (Test S, spent for B-1.1) and 2026 (Test M, prospective) are not touched.
- **Forecast:** the frozen B-1.1 parameters, loaded only if the file hashes as recorded; for every row of the Test S sample (eligible and played) of 2022-2023, the mean of 1,000 simulated marginal runs (seed 7). The copula and the box rule are not applied, so a forecast mean can differ slightly from the live engine's in the yardage markets.
- **Statistics per market:** pooled slope and intercept of actual on forecast mean; mean actual against mean forecast; terciles of forecast; and the cross-validated squared-error change of a per-position linear recalibration (`nflbet.props.recalibrate.fit_linear`), fitted on one tune season and scored on the other, in both directions.
- **Decision rule (registered):** a market is **flagged** if the cross-validated relative gain is at least 1.0% of squared error, both folds improve, and the pooled slope is below 0.95. Otherwise: leave the engine alone for that market.
- **Power analysis:** none. This is exploration with no test statistic and no pass or fail; the decision rule only decides whether a next step is worth proposing.

## What happens next
- Nothing is flagged: report it and stop. The engines stay as frozen.
- A market is flagged: that is a hypothesis from the tune seasons. Acting on it would be a **new engine version with a recalibration layer** (alpha and beta fitted on 2022-2023), frozen and tested once on 2024-2025 under `docs/engine_preregistration.md` (version count and Holm level increase by one), after Will's decision.
  It must be coordinated with the pending Engine B-1.2 switch decision. I will not change any engine, parameter or live forecast myself.

## Known answers first (tests/test_engine_calibration_check.py)
A calibrated forecast (slope 1) is not flagged; an over-spread one (slope 0.5 with an intercept) is flagged with both folds improving; a slope of 0.93 with a gain under 1% is not flagged; the registered seasons exclude 2024 onward and the thresholds are 1.0% and 0.95.

## Use
Analysis only: no price, no pick list, no order code. The engines never import research layers; this script sits in `scripts/`, outside the engine package.

## Result (2026-12-10, run once after Will's "Run")
`python scripts/engine_calibration_check.py` -> `data/backtests/engine_calibration_check_B-1.1.json`, `docs/engine_calibration_check_B-1.1.md`. Engine B-1.1 (frozen parameters, hash-checked), tune seasons 2022-2023, Test S sample, 1,000 marginal runs per row.
**No market is flagged.**

| Market | Rows | Mean actual | Mean forecast | Slope | CV relative gain |
|---|---|---|---|---|---|
| `pass_att` | 1,089 | 30.35 | 30.59 | 0.99 | -0.04% |
| `pass_yds` | 1,089 | 215.5 | 219.4 | 1.11 | +0.36% |
| `rush_att` | 2,029 | 10.63 | 10.75 | 0.94 | -0.10% |
| `rush_yds` | 2,029 | 46.68 | 47.66 | 1.04 | -0.68% |
| `rec` | 4,738 | 3.471 | 3.569 | 1.05 | -0.14% |
| `rec_yds` | 4,738 | 39.76 | 40.99 | 1.10 | +0.47% |

Reading: the engine's mean forecasts are about as spread out as the outcomes (slopes 0.94 to 1.11, none meaningfully below 1), so the over-reaction found in the research projection is not present in Engine B-1.1 on these seasons. The forecast mean is 0.8% to 3.1% above the actual mean in all six markets
(a small level excess, the same direction as the research projection's), but a linear recalibration gains at most 0.47% cross-validated, under the 1% rule. Limits: tune seasons only (the engine's tail scales were tuned on them), marginal means without the copula or box rule, B-1.1 only; Engine A, B-1.0 and B-1.2 are not checked.
No engine change is proposed. Exploration only; no 2024 onward data were loaded.

## Amendment 2026-12-10 (before any B-1.2 run): also Engine B-1.2
Will asked (2026-12-10, "This needs to be tested with b 1.2") for the same check on Engine B-1.2 (branch `claude/project-thread-yi59u6`: frozen `data/backtests/engine_B-1.2_params.pkl.gz`, hash in its `engine_params_sha256.json`, list-share input built by `scripts/engine_b12_features.py`).
Same design and decision rule as above, unchanged: tune seasons 2022-2023 only, no 2024 onward data loaded, 1,000 marginal runs per row, flag if CV relative gain >= 1.0% in both folds and pooled slope < 0.95. The sample is B-1.2's own Test S sample (`model.sample`: eligible, played, listed, week >= 2). Nothing about B-1.2 has been run. Outputs: `data/backtests/engine_calibration_check_B-1.2.json`, `docs/engine_calibration_check_B-1.2.md`. The script takes its version from the engine module it imports; the B-1.1 outputs were renamed to carry the version. Still exploration with no verdict; engine code is not changed.

## Result, Engine B-1.2 (2026-12-10, run once, per the amendment above)
Run from a checkout of the B-1.2 branch (frozen parameters hash-checked, list-share inputs, B-1.2 Test S sample, tune seasons 2022-2023, 1,000 marginal runs per row). `data/backtests/engine_calibration_check_B-1.2.json`, `docs/engine_calibration_check_B-1.2.md`.
**No market is flagged.**

| Market | Rows | Mean actual | Mean forecast | Slope | CV relative gain |
|---|---|---|---|---|---|
| `pass_att` | 1,022 | 30.30 | 30.52 | 0.948 | +0.08% |
| `pass_yds` | 1,022 | 216.0 | 218.6 | 1.109 | -0.40% |
| `rush_att` | 1,872 | 10.75 | 10.79 | 0.952 | -0.55% |
| `rush_yds` | 1,872 | 47.18 | 48.16 | 1.031 | -0.29% |
| `rec` | 4,396 | 3.514 | 3.593 | 1.046 | -0.22% |
| `rec_yds` | 4,396 | 40.29 | 41.24 | 1.100 | +0.29% |

Reading: same as B-1.1. Slopes are 0.95 to 1.11, so the forecasts are about as spread as the outcomes; the over-reaction of the research projection is not present. `pass_att` has a slope of 0.948, just under the 0.95 line, but a linear recalibration gains only 0.08%, so it is not flagged (the rule needs both). Forecast means sit 0.4% to 2.1% above actual means in all six markets, a small level excess, not corrected by slope. Limits as for B-1.1: tune seasons only, marginal means, B-1.2 and B-1.1 only; Engine A and B-1.0 not checked. No engine change is proposed; nothing about 2024 onward was read.
