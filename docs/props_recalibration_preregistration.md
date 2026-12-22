# Does the prop projection over-react to recent history? Pre-registration (2026-12-10)

Requested by Will (2026-12-10, "Sure" to a written pre-registration after the FTN T1 diagnosis). Committed with its code
(`src/nflbet/props/recalibrate.py`, `scripts/props_recalibration_eval.py`, `tests/test_props_recalibration.py`) **before any outcome of the seasons
below is read for this question.** Only synthetic-data unit tests have been run. Nothing here changes a live tracker, rule or engine.

## Why, and what is already known (so this is not mistaken for a fresh discovery)
`docs/ftn_flags_t1_diagnosis.md` (exploratory, 2022-2023): for QB interceptions the projection had a slope of actual on projection of -0.05 (1.0 is calibrated),
and a constant beat it by 0.080 in squared error, the same in cross-validation by season. The projection is `usage x team_factor^a x opp_factor^b` with usage an
exponentially weighted mean of the player's earlier games (half-life 4 games), so the likely cause is over-reaction to recent history. That is a hypothesis from
one market on two seasons. This test asks whether it holds on seasons nobody has read for it, and in which other markets it shows up.
Also already seen (disclosed): 2022-2023 `pass_int` (the diagnosis above) and the 2022-2023 level bias of yardage (docs/reviews/2026-12-04_sim_and_column_review.md, on a
branch, sum actual / sum projected 0.94 to 0.99). The FTN T1 confirm run printed `pass_int` squared error on 2024-2025 rows (0.7272) but no slope.
A separate pre-registration (branch claude/project-thread-3pn8mq) tests a level factor on 2026 weeks 4-18 for yardage; this one is about the slope, uses no 2026 data, and the two do not share a verdict.

## Model
`adjusted = alpha + beta x proj`, fitted by least squares of actual on proj, **separately per position group within a market** (QB; RB; WR, TE and RB for the
receiving markets). `proj` is the current projection with (a, b) fitted per market on the fit seasons (`player_proj.fit`). (alpha, beta) = (0, 1) is the current projection.
beta below 1 means the projection spreads out more than outcomes do. A group with fewer than 100 fit rows or a constant projection keeps (0, 1).

## Rows (6 markets, regular season, the projection's 3-game minimum)
| Market | Players | Floor (the projection's own usage, pre-game) |
|---|---|---|
| `pass_yds`, `pass_att`, `pass_int` | QBs | `pass_att` usage >= 20 (as the FTN and pressure tests) |
| `rush_yds` | RB (with FB) | `rush_yds` usage >= 25 |
| `rec` | WR, TE, RB | `rec` usage >= 2 |
| `rec_yds` | WR, TE, RB | `rec_yds` usage >= 20 |

## Seasons (my choice, mirrors the FTN test; Will can change before the run)
- **Burn-in and power analysis: 2018.** **Fit (a, b, alpha, beta): 2019-2023** (includes the two seasons disclosed above as seen for `pass_int` and level bias).
  **Confirm once: 2024-2025 pooled.** 2026 is not loaded by the script (kept for a later price test).
- 2024-2025 are the repo's explored seasons for other prop questions, never read for projection slope. No engine is touched; nothing here is carried into an engine.

## Test (family of 6; Holm at 0.05)
Metric: on confirm rows, mean of (adjusted - actual)^2 minus (current - actual)^2; week-clustered bootstrap (season-week clusters, 4,000 resamples, seed 7);
p = two-sided percentile-bootstrap p; Holm step-down over the 6 markets at 0.05. A market **passes** if beta < 1 in **every** fitted position group on the fit
seasons, the mean difference is below 0, and Holm rejects. A fitted beta at or above 1 means no over-reaction: FAIL by rule.
Descriptive only, no verdict: alpha and beta by group; MAE both ways; the current projection's mean (actual - projection); the difference by confirm season;
mean projection against mean actual by projection tercile; and the squared error of a level-only correction (slope fixed at 1, level fitted on the fit seasons).
`beats_level_only` says whether the recalibration beat the level-only correction on the confirm rows: it separates "slope" from "the projection runs high".
The pass rule does not require it.

## Power analysis (step 1, before fit or confirm data are read)
`python scripts/props_recalibration_eval.py --power`, on 2018 weeks 5+. For each market and a range of true beta in {0, 0.25, 0.5, 0.75, 0.9}: plant outcomes
`group mean + beta x (proj - group mean) + permuted residuals of the fitted 2018 line`, take the squared-error gain of the true model, scale its week-clustered
standard error to the 36 confirm weeks. Power = P(z > 2.64), the Holm first-step level 0.05 / 6 two-sided. Optimistic: it assumes beta is known. Appended as a dated
addendum; it changes no rule. Low power is reported, a market with power under 0.5 at beta = 0.5 is labeled **underpowered** before confirm is read, and a FAIL there
is read as "cannot tell".

## Known answers first (tests/test_props_recalibration.py, run before real data)
Planted slope 0.5 with intercept 0.4 is recovered (beta in [0.4, 0.6]); beta = 1 stays near the identity; pure noise gives a flat line at the mean; an exact line is recovered
exactly; a small or constant group keeps (0, 1); groups are fitted separately; the level-only hand case; the row builder on a synthetic league (positions and floors, QB starters for the QB markets);
the registered seasons exclude 2026.

## Use
A pass only means a linear recalibration makes the research projection `nflbet.props.player_proj` more accurate. The prop engines never import it and are unaffected.
Any betting use needs its own pre-registration against prices on a season not yet seen. Anything that reads `player_proj` for these markets would need its own check.
"Nothing passes" is a valid result. This adds no pick list.

## Addendum 1 (2026-12-10): power analysis on 2018 weeks 5+, before fit or confirm data were read
`python scripts/props_recalibration_eval.py --power` -> `data/backtests/props_recalibration_power.json`. Only 2018 was loaded for this step (the script loads 2018-2025 stats for
history, but the power step reads 2018 rows only). 36 confirm weeks, z = 2.638 (Holm first step 0.05 / 6, two-sided). Power by true beta:

| Market | Rows (2018 wk 5+) | Beta fitted on 2018 | beta = 0.25 | 0.5 | 0.75 | 0.9 |
|---|---|---|---|---|---|---|
| `pass_yds` | 339 | QB 0.70 | 1.00 | 0.98 | 0.56 | 0.09 |
| `pass_att` | 339 | QB 0.53 | 1.00 | 0.97 | 0.43 | 0.07 |
| `pass_int` | 339 | QB 0.17 | 0.96 | 0.75 | 0.23 | 0.03 |
| `rush_yds` | 531 | RB 0.77 | 1.00 | 0.99 | 0.70 | 0.13 |
| `rec` | 1,594 | RB 0.73, TE 0.90, WR 0.74 | 1.00 | 1.00 | 1.00 | 0.40 |
| `rec_yds` | 1,673 | RB 0.71, TE 0.87, WR 0.71 | 1.00 | 1.00 | 1.00 | 0.52 |

Reading: no market is labeled underpowered by the rule (power at beta = 0.5 is at least 0.75 everywhere). The tests can find a slope of 0.5 or lower in every market, and a slope of 0.75 reliably only
in the receiving markets and, less so, `rush_yds` and `pass_yds`. A true slope near 0.9 would usually be missed in all six. A FAIL therefore means "no large over-reaction", not "calibrated".
Optimistic as stated above (beta known). Descriptive only: the in-sample 2018 slopes are all below 1, which is the hypothesis, not evidence for it. This changes no rule; the confirm run still happens once.

## Result (2026-12-10, confirm run once on 2024-2025, after Will's "Run now")
`python scripts/props_recalibration_eval.py` -> `data/backtests/props_recalibration.json`, `docs/props_recalibration_report.md`. Fit 2019-2023. Verdicts by the rules above: **PASS `pass_int`, `rec`, `rec_yds`; FAIL `pass_yds`, `pass_att`, `rush_yds`.**

| Market | Rows | beta (fit) | MSE current -> adjusted | Difference (95% interval) | p | Relative gain | Verdict |
|---|---|---|---|---|---|---|---|
| `pass_int` | 1,061 | QB 0.09 | 0.7217 -> 0.6730 | -0.0488 (-0.0772 to -0.0199) | 0.0005 | 6.8% | **PASS** |
| `rec` | 4,756 | RB 0.77, TE 0.86, WR 0.89 | 4.6262 -> 4.5593 | -0.0669 (-0.1061 to -0.0291) | 0.0003 | 1.4% | **PASS** |
| `rec_yds` | 4,663 | RB 0.72, TE 0.80, WR 0.83 | 945.12 -> 926.30 | -18.83 (-28.91 to -8.64) | 0.0003 | 2.0% | **PASS** |
| `pass_yds` | 1,061 | QB 0.83 | 7191.4 -> 7145.3 | -46.1 (-136.3 to +45.8) | 0.32 | 0.6% | FAIL (Holm keep) |
| `pass_att` | 1,061 | QB 0.79 | 109.49 -> 108.81 | -0.68 (-2.01 to +0.70) | 0.33 | 0.6% | FAIL (Holm keep) |
| `rush_yds` | 1,596 | RB 0.83 | 1147.7 -> 1140.4 | -7.3 (-26.4 to +11.3) | 0.45 | 0.6% | FAIL (Holm keep) |

Descriptive: every fitted beta is below 1; both confirm seasons improve in every market except `rush_yds` 2024 (+13.6, 2025 -27.4). `pass_int`: the projection's lowest tercile ran 0.34 projected against 0.56 actual and the highest 0.95 against 0.65; the constant per group
(squared error 0.6821 on `pass_int` in the part B table) beat the current projection (0.7330 on that table's rows). The recalibration beat the level-only correction in `pass_int`, `rec`, `rec_yds` and `pass_yds` but not `pass_att` or `rush_yds` (`beats_level_only` in the JSON).
The three FAILs show a smaller gain (0.6%) in the same direction, but the tests could not separate it from chance (power analysis, addendum 1: 0.43 to 0.70 at a true slope of 0.75 and 0.07 to 0.13 at 0.9); they read "cannot tell", not "calibrated".
A pass only means a linear recalibration makes the research projection more accurate. Not a betting rule; any betting use needs its own pre-registration against prices. The confirm seasons are spent for this question.
