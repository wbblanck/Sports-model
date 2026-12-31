# Coverage information in the prop models: result (2026-12-31)

Rules: `docs/props_coverage_preregistration.md`. Numbers: `data/backtests/props_coverage.json`. Lines: DraftKings, 2024-2025. Research only;
nothing live changes. A fresh reviewer recomputed the six deciding rows with separate code; all matched, and no leak was found.

Way 1 nudges each model's saved chance (59 models). Way 2 refits the models that can take new inputs (36 models).
"Chance it helps" resamples whole weeks. The deciding rows average the models' chances.

## Receptions
| | Lines | Picks that changed | Won without | Won with | Change | 95% range | Chance it helps | Return without / with |
|---|---|---|---|---|---|---|---|---|
| Way 1 | 4,034 | 98 | 53.25% | 53.35% | +0.10 | -0.35 to +0.54 | 67% | -3.8% / -3.6% |
| Way 2 | 3,773 | 62 | 52.56% | 52.66% | +0.11 | -0.31 to +0.54 | 68% | -5.0% / -4.9% |

Accepted under the rule (above 50%), by a net 4 picks in each. Always taking the under won 54.0% and 53.9%. Way 1: 29 models up, 26 down; 24% of
200 shuffles did at least as well. Way 2: 19 up, 14 down; with shuffled columns 23 up, 10 down.

## Receiving yards
| | Lines | Picks that changed | Won without | Won with | Change | 95% range | Chance it helps | Return without / with |
|---|---|---|---|---|---|---|---|---|
| Way 1 | 4,126 | 38 | 50.02% | 50.12% | +0.10 | -0.17 to +0.39 | 75% | -5.8% / -5.7% |
| Way 2 | 3,861 | 65 | 49.62% | 49.34% | -0.28 | -0.75 to +0.21 | 12% | -6.6% / -7.1% |

Way 1 is accepted under the rule, by a net 4 picks; way 2 is not. Log loss got worse both ways (2% chance it helps). Way 1: 29 up, 28 down, and 47% of 200 shuffles did at least as well;
way 2: 17 up, 18 down. Always under won 52.6% and 52.4%.

## Passing yards
| | Lines | Picks that changed | Won without | Won with | Change | 95% range | Chance it helps | Return without / with |
|---|---|---|---|---|---|---|---|---|
| Way 1 | 973 | 24 | 49.85% | 49.02% | -0.82 | -2.06 to +0.40 | 9% | -6.2% / -7.8% |
| Way 2 | 915 | 44 | 49.95% | 51.69% | +1.75 | +0.22 to +3.35 | 99% | -6.0% / -2.7% |

Way 2 is accepted; way 1 is not. Way 2: 30 of the 44 changed picks won and 14 lost (2024: 14-9, 2025: 16-5), 25 quarterbacks, 42 games.
24 models up, 8 down. Six shuffles gave 0.00, +0.55, -0.44, -0.77, -0.11 and -0.22 (the first is the planned one, the reviewer ran the rest).
Weak points: the changed picks were near 50% (median half a point away); leaving out one model at a time gives +0.55 to +1.86; refitted
CatBoost and Engine B-1.1 did not change (0.00) and Engine B-1.2 fell 0.22. Always under won 49.3%.

Footnote, two-sided p after Holm over the six rows: 0.20 for passing yards way 2, 1.0 for the five remaining rows.

## Good price and a model that likes the side (reported, decides nothing)
Average of every model (way 1) and of the refitted models (way 2). Rule F1 made no yardage bets, because two other books almost never post the
same yardage line, so the yardage rows use the view with lines moved to match (added after the first scoring, Amendment 2).

| | Bets without / with | Won | Return |
|---|---|---|---|
| Receptions, F1, way 1 | 98 / 100 | 43.9% / 44.0% | -11.8% / -11.6% |
| Receptions, F1, way 2 | 98 / 97 | 42.9% / 42.3% | -13.7% / -15.1% |
| Receptions, lines moved, way 1 | 133 / 135 | 47.4% / 47.4% | -4.1% / -4.1% |
| Receptions, lines moved, way 2 | 132 / 131 | 47.0% / 45.8% | -4.8% / -7.2% |
| Receiving yards, lines moved, way 1 | 111 / 112 | 57.7% / 56.2% | +8.8% / +6.3% |
| Receiving yards, lines moved, way 2 | 118 / 116 | 55.9% / 55.2% | +5.7% / +4.1% |
| Passing yards, lines moved, way 1 | 61 / 61 | 55.7% / 55.7% | +4.5% / +4.5% |
| Passing yards, lines moved, way 2 | 64 / 63 | 53.1% / 57.1% | -0.5% / +7.1% |

Every return's 95% range includes zero.

## Gaps
- Not covered: Engine B-1.0, E-props-1, props mix v2. Nudged only, not refitted: T-props-1, T-props-2, TabICLv2, TabPFN v2, TabFM, tft_v1, c1, c2,
  c3, c6, r_tft, r_lgbm_tft, elo_v1, kalman_gs_v1, bayes_od_v1, constant_v1, both simulators, Engine A-1.0 and the projections.
- No free play labels for 2026 were found, so the inputs cannot be built for a live week yet. Whether 2024-2025 labels were out week by week was not checked.
- The label mix moves between seasons (Cover 1: 35% in 2023, 38% in 2024, 23% in 2025).
- The refitted Engine B-1.1, B-1.2 and B-1.2 + game forecasts differ from their saved chances by 0.8-0.95 points on average even without coverage;
  the cause was not found. With and without were run the same way.
- 2024-2025 is now used for this question. A confirmation needs a new season.
- Way 2's average covers only the lines that all 36 refitted models have; the engines, R-props-1 and CatBoost have fewer than the Market Hawk models.
- Inputs: `scripts/coverage_inputs_build.py`. The refitted and TabFM chances are local caches, not in the repo.
