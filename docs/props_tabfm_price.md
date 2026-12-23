# TabFM against real prop lines

Rules: `docs/props_tabfm_price_preregistration.md`. Written by `scripts/props_tabfm_price.py report`. Research only: TabFM's
weights are licensed for non-commercial use, and nothing here is a pick. A bet needs a good price (better than the other
books' fair price) AND TabFM's chance above the price's break-even. $5 flat, one bet per player, stat and game.

**Read every number before 2026 with this:** the 2023-2025 prop prices carry no times, so two books may not have been live
together. A price edge there may use a price that did not exist when the bet was offered. **It is not evidence that the bet was
available.** "2026" means weeks 5-15.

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

Price alone is the rule without any model (for T1 that is every good price; for TO it is the audit's outlier-price rule O1).
TabFM gives no chance for many priced props, so the fair comparison is price alone on the props TabFM covers.

| Games | Rule | Price alone, all props | Price alone, TabFM's props | With TabFM | With TabPFN (T-props-2) |
|---|---|---|---|---|---|
| 2024-2025 | All props | 934, -4.1% | 706, -2.8% | 529, -0.3% | 541, -1.5% |
| 2024-2025 | T1 (TabFM 3%+) | 934, -4.1% | 706, -2.8% | 484, -2.3% | 507, -1.3% |
| 2024-2025 | TO (outlier price, TabFM 3%+) | 119, +7.3% | 97, +6.8% | 63, -2.3% | 57, -8.5% |
| 2026 | All props | 819, +0.4% | 592, -1.1% | 360, -2.9% | 350, -2.3% |
| 2026 | T1 (TabFM 3%+) | 819, +0.4% | 592, -1.1% | 328, -0.1% | 321, -2.2% |
| 2026 | TO (outlier price, TabFM 3%+) | 70, -5.9% | 47, -5.1% | 25, -14.6% | 24, -2.3% |

## Does TabFM's liking the side add anything? (good-priced bets only, every prop)

| Games | TabFM likes it: bets, return | TabFM does not: bets, return | Difference | 95% range |
|---|---|---|---|---|
| 2024-2025 | 372, -1.6% | 334, -4.1% | +2.5% | -11.1% to +16.0% |
| 2026 | 320, -1.6% | 272, -0.5% | -1.1% | -16.1% to +13.9% |

Here the one best-priced bet per prop is taken first and TabFM is asked about it afterwards, so there are fewer liked bets
than in the tests, where the best-priced side TabFM likes is taken.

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

**Beside the earliest-price rows:** price alone returned +7.4% on 457 bets, and +14.0% on the 307 of them on TabFM's props,
so TabFM did not do better than price alone there. Price alone's closing-line value was -0.85%. Among good-priced bets,
those TabFM liked returned +14.1% (162) and those it did not +13.9% (145).

Closing-line value, 2026 earliest price (how much better the price taken was than the fair price near kickoff):

| Rule | Bets with a closing price | Value | 95% range |
|---|---|---|---|
| All props | 170 | -1.06% | -2.02% to -0.10% |
| T1 (TabFM 3%+) | 155 | -0.75% | -1.88% to +0.38% |
| TO (outlier price, TabFM 3%+) | 1 | +1.44% | too few |

The closing line does not back the earliest-price returns: with TabFM the price taken was on average worse than the fair price
near kickoff, and the All props and T1 return ranges both include zero.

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

## TabFM's chances against the market's

Log loss on one line per prop, lower is better. A coin flip scores 0.693.

| Games | Props | TabFM | Market's fair price | TabFM's average chance of the over | How often the over hit |
|---|---|---|---|---|---|
| 2023-2025 | 13,453 | 0.721 | 0.689 | 45.2% | 48.0% |
| 2026 | 4,275 | 0.716 | 0.684 | 47.4% | 49.7% |

TabFM's chances were less accurate than the price's own, so a good return in one season is weak evidence of skill.

## Coverage

2023-2025: TabFM gives no chance for 6,045 of 19,498 priced props. 2026: TabFM gives no chance for 1,884 of 6,159 priced props. It forecasts only eligible players on its pre-game list, from week 2, and players who did not play have none.

## Every audit rule with TabFM

**Promising** (the audit's label): ahead, one-sided p 0.10 or less before any correction, and still ahead without its five biggest
wins and without its best market. It is not a pass.

**2024-2025:** 55 rules with TabFM, 13 with enough bets, 1 of those ahead, 1 labelled Promising by the audit's rule (with TabFM and TabFM blended with the market, 1 against 1.5 expected by luck).
Corrected over all 892 tests that needed both (14 of them TabFM's), TabFM's closest is Unders only (2024 exploration) (TabFM): p 0.014 before correction, 1.00 after. The same method reproduces 167 of 167 of the audit's own corrected values.

- Promising: Unders only (2024 exploration): 378 bets, +9.7% (price alone under the same rule: 743 bets, +11.7%)
  On TabFM's props, price alone returned +12.5% on 552. In 2026 the same rule with TabFM returned -1.6% on 274 (price alone +2.1% on 546). The rule was picked in an earlier exploration of 2024, one of the judged seasons.

**2026:** 55 rules with TabFM, 11 with enough bets, 5 of those ahead, 0 labelled Promising by the audit's rule (with TabFM and TabFM blended with the market, 0 against 1.4 expected by luck).
Corrected over all 776 tests that needed both (12 of them TabFM's), TabFM's closest is All props (TabFM + market, weighted on earlier seasons): p 0.238 before correction, 1.00 after. The same method reproduces 141 of 141 of the audit's own corrected values.

## Correction added 2026-12-23
This test left out anytime TD. The reason given in the rules ("only 2026 has any of them priced by two venues") is wrong for
anytime TD: 2023-2025 have "yes" prices at two or more books. The harness reused here drops "yes"-only prices, and Claude did
not check. It has since been tested: `docs/props_tabfm_td.md`.
