# TabFM against real prop lines

Rules: `docs/props_tabfm_price_preregistration.md`. Written by `scripts/props_tabfm_price.py report`. Research only: TabFM's
weights are licensed for non-commercial use, and nothing here is a pick. A bet needs a good price (better than the other
books' fair price) AND TabFM's chance above the price's break-even. $5 flat, one bet per player, stat and game.

## The six tests

| Games | Rule | Bets | Won-lost | Return | 95% range | p, corrected | Result | Smallest return it could detect |
|---|---|---|---|---|---|---|---|---|
| 2024-2025 | All props | 529 | 259-270 | -0.3% | -7.7% to +7.0% | 1.00 | NOT SHOWN | 14% |
| 2024-2025 | T1 (TabFM 3%+) | 484 | 232-252 | -2.3% | -10.8% to +6.2% | 1.00 | NOT SHOWN | 15% |
| 2024-2025 | TO (outlier price, TabFM 3%+) | 63 | 29-34 | -2.3% | -28.7% to +24.2% |  | CAN'T TELL | 41% |
| 2026 | All props | 360 | 174-186 | -2.9% | -13.6% to +7.7% | 1.00 | NOT SHOWN | 17% |
| 2026 | T1 (TabFM 3%+) | 328 | 163-165 | -0.1% | -10.4% to +10.2% | 1.00 | NOT SHOWN | 18% |
| 2026 | TO (outlier price, TabFM 3%+) | 25 | 10-15 | -14.6% | -58.4% to +29.2% |  | CAN'T TELL | 65% |

**PASS:** 100+ bets over 10+ weeks, ahead, and the result survives the correction for six tests. **NOT SHOWN:** it did not.
**CAN'T TELL:** too few bets.

## The same rules with price alone and with TabPFN

| Games | Rule | Price alone: bets, return | With TabFM | With TabPFN (T-props-2) |
|---|---|---|---|---|
| 2024-2025 | All props | 934, -4.1% | 529, -0.3% | 541, -1.5% |
| 2024-2025 | T1 (TabFM 3%+) | not a separate row | 484, -2.3% | 507, -1.3% |
| 2024-2025 | TO (outlier price, TabFM 3%+) | not a separate row | 63, -2.3% | 57, -8.5% |
| 2026 | All props | 819, +0.4% | 360, -2.9% | 350, -2.3% |
| 2026 | T1 (TabFM 3%+) | not a separate row | 328, -0.1% | 321, -2.2% |
| 2026 | TO (outlier price, TabFM 3%+) | not a separate row | 25, -14.6% | 24, -2.3% |

## Does TabFM's liking the side add anything? (good-priced bets only, every prop)

| Games | TabFM likes it: bets, return | TabFM does not: bets, return | Difference | 95% range |
|---|---|---|---|---|
| 2024-2025 | 372, -1.6% | 334, -4.1% | +2.5% | -11.1% to +16.0% |
| 2026 | 320, -1.6% | 272, -0.5% | -1.1% | -16.1% to +13.9% |

## Other views (not tests)

| View | Rule | Bets | Won-lost | Return | 95% range |
|---|---|---|---|---|---|
| 2024-2025, better-number fair price | All props | 1,411 | 697-714 | -2.4% | -8.3% to +3.4% |
| 2024-2025, better-number fair price | T1 (TabFM 3%+) | 1,288 | 625-663 | -3.9% | -10.1% to +2.2% |
| 2024-2025, better-number fair price | TO (outlier price, TabFM 3%+) | 62 | 29-33 | -0.7% | -27.0% to +25.6% |
| 2026, better-number fair price | All props | 692 | 332-360 | +0.6% | -11.4% to +12.5% |
| 2026, better-number fair price | T1 (TabFM 3%+) | 644 | 317-327 | +3.3% | -10.6% to +17.1% |
| 2026, better-number fair price | TO (outlier price, TabFM 3%+) | 25 | 10-15 | -14.6% | -58.4% to +29.2% |
| 2026, earliest price | All props | 212 | 119-93 | +10.8% | -3.0% to +24.7% |
| 2026, earliest price | T1 (TabFM 3%+) | 193 | 112-81 | +14.6% | -3.1% to +32.3% |
| 2026, earliest price | TO (outlier price, TabFM 3%+) | 4 | 4-0 | +102.2% | +34.2% to +170.2% |

**Beside the earliest-price rows:** price alone, with no model, returned +7.4% on 457 bets in the same view. Among good-priced bets,
those TabFM liked returned +14.1% (162) and those it did not +13.9% (145).

Closing-line value, 2026 earliest price (how much better the price taken was than the fair price near kickoff):

| Rule | Bets with a closing price | Value | 95% range |
|---|---|---|---|
| All props | 170 | -1.06% | -2.02% to -0.10% |
| T1 (TabFM 3%+) | 155 | -0.75% | -1.88% to +0.38% |
| TO (outlier price, TabFM 3%+) | 1 | +1.44% | too few |

All seasons 2023-2025 (2023 helped choose TabFM's version):

| Rule | Bets | Return |
|---|---|---|
| All props | 1,135 | +4.5% |
| T1 (TabFM 3%+) | 1,029 | +3.1% |
| TO (outlier price, TabFM 3%+) | 139 | +19.4% |

2023 alone (price alone against TabFM, every prop):

| Price alone: bets, return | With TabFM |
|---|---|
| 1,071, +0.7% | 606, +8.6% |

## Coverage

2023-2025: TabFM lacks a chance for 285 of the 32,750 lines TabPFN has (256 of them week 1). 2026: TabFM lacks a chance for 0 of the 38,516 lines TabPFN has (0 of them week 1).

## Every audit rule with TabFM

**Promising** (the audit's label): ahead, one-sided p 0.10 or less before any correction, and still ahead without its five biggest
wins and without its best market. It is not a pass.

**2024-2025:** 55 rules with TabFM, 13 with enough bets, 1 of those ahead, 1 labelled Promising by the audit's rule (with TabFM and TabFM blended with the market, 1 against 1.5 expected by luck).
Corrected over all 892 tests that needed both (14 of them TabFM's), TabFM's best is All props (TabFM) with p 1.00 (uncorrected 0.533). The same method reproduces 167 of 167 of the audit's own corrected values.

- Promising: Unders only (2024 exploration): 378 bets, +9.7% (price alone under the same rule: 743 bets, +11.7%)

**2026:** 55 rules with TabFM, 11 with enough bets, 5 of those ahead, 0 labelled Promising by the audit's rule (with TabFM and TabFM blended with the market, 0 against 1.4 expected by luck).
Corrected over all 776 tests that needed both (12 of them TabFM's), TabFM's best is All props (TabFM) with p 1.00 (uncorrected 0.724). The same method reproduces 141 of 141 of the audit's own corrected values.


