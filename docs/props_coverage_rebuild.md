# Coverage inside the engines, the simulators and the props mix: result (2026-12-31)

Rules: `docs/props_coverage_rebuild_preregistration.md`. Numbers: `data/backtests/props_coverage_rebuild.json`; Engine B's rows are from
`data/backtests/props_coverage.json`. DraftKings' lines, 2024-2025 (props mixes: 2025). Research only; nothing live changes. A fresh reviewer
recomputed all 21 deciding rows with separate code; all matched, and no fault found changes a verdict.

"Accepted" is the rule written first: the share of winning picks goes up and the chance it helps is above 50%. 6 of the 21 rows pass, 15 do not. A
change that does nothing passes about half the time. Two-sided p after Holm is 1.00 in all 21.

## Receptions
| Model | Lines | Picks changed | Won without | Won with | Change | 95% range | Chance it helps | Return without / with | Accepted |
|---|---|---|---|---|---|---|---|---|---|
| Engine A-1.0 | 4,034 | 85 | 52.43% | 52.35% | -0.07 | -0.54 to +0.40 | 38% | -4.9% / -5.1% | no |
| player simulator | 5,246 | 105 | 52.78% | 52.92% | +0.13 | -0.23 to +0.48 | 76% | -4.5% / -4.3% | yes |
| player layer, older simulator | 5,246 | 89 | 52.80% | 52.63% | -0.17 | -0.51 to +0.17 | 16% | -4.3% / -4.7% | no |
| player layer, next version | 5,246 | 67 | 53.39% | 53.45% | +0.06 | -0.21 to +0.33 | 66% | -2.9% / -2.9% | yes |
| player game simulator | 4,892 | 136 | 52.47% | 52.64% | +0.16 | -0.28 to +0.59 | 77% | -4.7% / -4.4% | yes |
| props mix | 2,583 | 5 | 57.10% | 56.99% | -0.12 | -0.24 to +0.00 | 2% | -2.3% / -2.6% | no |
| props mix v2 | 2,583 | 3 | 57.14% | 57.10% | -0.04 | -0.24 to +0.11 | 36% | -2.3% / -2.4% | no |
| Engine B-1.1 (refitted earlier) | 3,773 | 83 | 52.96% | 53.46% | +0.50 | +0.08 to +0.95 | 99% | -4.4% / -3.5% | yes |
| Engine B-1.2 (refitted earlier) | 3,773 | 76 | 52.90% | 52.96% | +0.05 | -0.42 to +0.49 | 60% | -4.7% / -4.6% | yes |
| Engine B-1.2 + game forecasts (refitted earlier) | 3,773 | 72 | 52.58% | 52.85% | +0.27 | -0.11 to +0.65 | 91% | -5.3% / -4.7% | yes |

Good price and a model that likes the side (reported; bets, share won, return, without then with):

| Model | Rule F1 without | with |
|---|---|---|
| Engine A-1.0 | 97, 41.2%, -16.8% (-37 to +1) | 96, 40.6%, -17.9% (-39 to -1) |
| player simulator | 125, 44.8%, -8.7% (-22 to +7) | 127, 43.3%, -11.7% (-25 to +5) |
| player layer, older simulator | 125, 45.6%, -7.1% (-22 to +10) | 125, 40.8%, -17.6% (-33 to +1) |
| player layer, next version | 127, 47.2%, -5.1% (-19 to +13) | 127, 47.2%, -4.8% (-18 to +13) |
| player game simulator | 127, 47.2%, -3.5% (-22 to +16) | 125, 48.0%, -1.7% (-21 to +16) |
| props mix | 103, 52.4%, +4.1% (-16 to +25) | 101, 53.5%, +6.1% (-14 to +27) |
| props mix v2 | 103, 53.4%, +6.0% (-13 to +25) | 102, 53.9%, +7.1% (-12 to +27) |

## Receiving yards
| Model | Lines | Picks changed | Won without | Won with | Change | 95% range | Chance it helps | Return without / with | Accepted |
|---|---|---|---|---|---|---|---|---|---|
| Engine A-1.0 | 4,126 | 116 | 50.02% | 49.78% | -0.24 | -0.71 to +0.22 | 15% | -5.9% / -6.3% | no |
| player simulator | 5,596 | 103 | 49.75% | 49.52% | -0.23 | -0.60 to +0.12 | 10% | -6.4% / -6.9% | no |
| player layer, older simulator | 5,596 | 104 | 50.04% | 49.82% | -0.21 | -0.50 to +0.05 | 6% | -5.8% / -6.2% | no |
| player layer, next version | 5,596 | 101 | 50.23% | 50.11% | -0.13 | -0.45 to +0.20 | 23% | -5.4% / -5.6% | no |
| player game simulator | 5,229 | 168 | 50.51% | 50.20% | -0.31 | -0.81 to +0.19 | 11% | -4.9% / -5.5% | no |
| props mix | 2,703 | 29 | 52.61% | 52.87% | +0.26 | -0.21 to +0.78 | 85% | -0.8% / -0.3% | yes |
| props mix v2 | 2,703 | 8 | 52.90% | 52.83% | -0.07 | -0.32 to +0.18 | 28% | -0.2% / -0.3% | no |
| Engine B-1.1 (refitted earlier) | 3,861 | 156 | 48.85% | 49.16% | +0.31 | -0.29 to +0.95 | 84% | -8.1% / -7.5% | yes |
| Engine B-1.2 (refitted earlier) | 3,861 | 125 | 48.95% | 48.98% | +0.03 | -0.60 to +0.62 | 54% | -7.9% / -7.8% | yes |
| Engine B-1.2 + game forecasts (refitted earlier) | 3,861 | 114 | 49.08% | 49.13% | +0.05 | -0.44 to +0.58 | 57% | -7.6% / -7.5% | yes |

Good price and a model that likes the side (reported; bets, share won, return, without then with):

| Model | Other books' lines moved to match without | with |
|---|---|---|
| Engine A-1.0 | 127, 53.5%, +1.3% (-18 to +18) | 125, 52.0%, -1.6% (-20 to +14) |
| player simulator | 175, 56.0%, +5.7% (-8 to +19) | 177, 55.9%, +5.6% (-7 to +18) |
| player layer, older simulator | 173, 60.7%, +14.7% (+3 to +25) | 173, 60.1%, +13.6% (+3 to +23) |
| player layer, next version | 171, 64.3%, +21.6% (+10 to +32) | 170, 64.7%, +22.3% (+11 to +32) |
| player game simulator | 59, 55.9%, +6.1% (-28 to +36) | 62, 56.5%, +7.1% (-25 to +36) |
| props mix | 1, 0.0%, -100.0% (-100 to -100) | 1, 0.0%, -100.0% (-100 to -100) |
| props mix v2 | 1, 0.0%, -100.0% (-100 to -100) | 1, 0.0%, -100.0% (-100 to -100) |

## Passing yards
| Model | Lines | Picks changed | Won without | Won with | Change | 95% range | Chance it helps | Return without / with | Accepted |
|---|---|---|---|---|---|---|---|---|---|
| Engine A-1.0 | 973 | 9 | 50.05% | 50.15% | +0.10 | -0.61 to +0.73 | 63% | -5.8% / -5.6% | yes |
| player simulator | 1,004 | 9 | 50.10% | 49.60% | -0.50 | -1.01 to +0.00 | 2% | -5.8% / -6.7% | no |
| player layer, older simulator | 1,004 | 7 | 50.00% | 49.70% | -0.30 | -0.80 to +0.20 | 12% | -5.8% / -6.3% | no |
| player layer, next version | 1,004 | 2 | 49.90% | 50.10% | +0.20 | +0.00 to +0.50 | 94% | -6.0% / -5.6% | yes |
| player game simulator | 947 | 23 | 50.69% | 49.74% | -0.95 | -1.98 to +0.10 | 3% | -4.7% / -6.5% | no |
| props mix | 503 | 4 | 51.49% | 51.49% | +0.00 | -0.80 to +0.79 | 49% | -2.5% / -2.5% | no |
| props mix v2 | 503 | 9 | 49.90% | 49.30% | -0.60 | -1.78 to +0.79 | 18% | -5.5% / -6.7% | no |
| Engine B-1.1 (refitted earlier) | 915 | 36 | 50.16% | 50.16% | +0.00 | -1.30 to +1.33 | 50% | -5.6% / -5.6% | no |
| Engine B-1.2 (refitted earlier) | 915 | 72 | 49.62% | 49.40% | -0.22 | -2.14 to +1.65 | 41% | -6.7% / -7.1% | no |
| Engine B-1.2 + game forecasts (refitted earlier) | 915 | 81 | 50.71% | 51.04% | +0.33 | -1.57 to +2.18 | 63% | -4.6% / -4.0% | yes |

Good price and a model that likes the side (reported; bets, share won, return, without then with):

| Model | Other books' lines moved to match without | with |
|---|---|---|
| Engine A-1.0 | 61, 50.8%, -4.9% (-28 to +21) | 61, 50.8%, -4.9% (-29 to +22) |
| player simulator | 67, 50.7%, -4.9% (-28 to +17) | 66, 50.0%, -6.3% (-29 to +15) |
| player layer, older simulator | 60, 58.3%, +9.8% (-25 to +36) | 62, 59.7%, +12.3% (-19 to +37) |
| player layer, next version | 63, 60.3%, +13.5% (-18 to +38) | 65, 61.5%, +15.8% (-17 to +40) |
| player game simulator | 5, 60.0%, +14.1% (-62 to +90) | 5, 60.0%, +14.1% (-62 to +90) |
| props mix | 0 | 0 |
| props mix v2 | 0 | 0 |

## What to know when reading it
- **Random noise is as large as the effect.** Amendment 1 blamed noise on Engine A only; the reviewer found it in the simulators too. Running the player
  simulator twice without coverage, with another seed, flipped 66 receptions picks, 75 receiving yards picks and 16 passing yards picks; coverage
  flipped 105, 104 and 9. Two pairs of Engine A seeds without coverage differ on 94, 145 and 23 picks. The ranges above do not include this noise.
- **Shuffled coverage** (Engine A, player simulator, older player layer; five runs each, in the json) also moves results both ways. It is a weaker
  control than planned: the offense's part is damped and Engine A's shuffles use one seed.
- **The props mix barely listens to its simulator.** Its fitted weight is -0.01 to -0.05 against 1.12 to 1.41 for DraftKings' own price, so coverage
  moves its chances by 0.02 to 0.04 points on a typical line.
- Log loss (reported): receptions slightly better in all 7 models (65-92% chance), receiving yards worse in 6 of 7, passing yards worse in 6 of 7. The
  models are close relatives, so these are not seven separate confirmations.
- The player game simulator came from the earlier runs, whose coverage history starts in 2022; for the rest it starts in 2018.
- In the simulators the team rescaling uses the players who ended with a stat line that week, a small piece of same-week information in the arm with
  coverage. Its size was not measured.
- "Without" gives back Engine A's saved chances exactly (first seed) and the simulators' within draw noise (0.5 to 0.7 points on a typical line). The next
  version's player layer had no saved chances to compare with.
- 2024-2025 had been used before; this is not a fresh confirmation. No free 2026 coverage labels were found, so none of this can run live yet.
- Not covered: Engine B-1.0 (its inputs used who played).
- The two player layers' receiving yards returns in the lines-moved table (+14% to +22%, with or without coverage) were not a question of this test. That
  view was added after an earlier scoring, many models were looked at, the simulators have no chance for a player who ended without a stat line, and the
  next version's league tables are fitted on 2025. Treat them as something to check, not as a result.
