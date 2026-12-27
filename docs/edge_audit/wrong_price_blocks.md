# Were any saved prices of the audit's 11 stats wrong for whole weeks? (check added 2026-12-23)

A labeled check beside the locked results, not a replacement. No locked file, result or rule is changed. It was asked for after three sets of anytime touchdown prices turned out to belong to some other bet: FanDuel 2023 weeks 16-18,
FanDuel 2024 weeks 1-14 and BetMGM 2025 weeks 16-18 (`anytime_td.md`, part 2).

**How a wrong block is found** (`scripts/edge_block_check.py scan`, prices only, no result read). After the audit's own screen, for every two books in every week and stat with 10 or more shared players: the share of players whose main lines are
within 25% or 1 of each other, and the share of shared lines whose no-vig chances are within 10 points. Below 60% on either is a block. The cut was set for anytime touchdown first, where the wrong blocks were at 53% or less and everything else at 75% or more.

**Found.** 2,520 line comparisons and 1,940 chance comparisons. One block: **DraftKings' rushing + receiving yards, 2023 weeks 6 to 10** (29% to 73% against FanDuel, 31% to 58% against bet365, while FanDuel and bet365 agree with each other). What
those 526 prices are is unknown. Every other comparison is at 78% or more. The three anytime touchdown blocks do not show in the 11 stats: in those same weeks FanDuel's and BetMGM's lines and chances for these stats agree with the other books'.
FanDuel's 2024 file has only 28 two-sided prices in all, too few to check.

**What it can touch.** 2023 is not a judged season for props (judged: 2024-2025, and 2026 apart), so it can reach only the "all seasons" columns and the models blended with the market, whose weights are learned from earlier seasons.

**What it did touch** (`rerun`, then `compare`; `data/backtests/edge_audit/blocks_check.csv`). Every prop table was run again without those 526 prices, with the audit's own code. Only the block's own props take rebuilt offers.

| Table | Judged rows that move | Largest judged change (100+ bets) | Judged labels that change | All-seasons rows that move | Largest all-seasons change (100+ bets) | All-seasons labels that change |
|---|---|---|---|---|---|---|
| Main (2024-25), 6,874 rows | 74 | 0.86 points | 0 | 2,039 | 0.98 points | 28 |
| Main, better-number version, 6,874 rows | 77 | 0.95 points | 2 | 4,562 | 12.2 points | 91 |
| Part 2 models, 1,630 rows | 15 | 0.70 points | 0 | 493 | 0.99 points | 7 |
| Part 2 models, better-number version, 1,630 rows | 14 | 0.37 points | 1 | 1,130 | 4.6 points | 20 |
| 2026, best prices, early prices and better-number versions, both parts (six tables) | 173 | 0.83 points | 0 | the same rows | the same | 0 |
| Alternate lines, 2024-25, 6,772 rows | 0 | none | 0 | 67 | no row has 100 bets | 0 |
| Alternate lines, 2026, 6,772 rows | 0 | none | 0 | 0 | none | 0 |

- Every judged row that moves is a model blended with the market. Of the rows the report is built on, one judged row moves: "All props", the average of the 42 models blended with the market, from +1.61% to +1.25% on 625 bets. It was Inconclusive and stays so.
- The three judged labels that change, all in the better-number version and all blended with the market under "All props": ridge_v2_open (+4.5% on 685 bets to +5.4% on 683, Inconclusive to Promising), stack_eq_v2 (+5.6% on 680 to +5.4% on 678, Promising to
  Inconclusive) and T-props-1 (+5.1% to +5.5% on 656, Inconclusive to Promising). None is Validated before or after.
- The large all-seasons change is the engine paper rule on passing touchdowns, interceptions and combined yards, better-number version, B-1.1 as run live: +3.6% on 107 bets to +15.8% on 86. Its judged seasons do not move.
- In the report's rows, two all-seasons labels change: T1 with T-props-1 (+3.5% on 1,069 bets to +3.6% on 1,068, Inconclusive to Promising) and P1 at any venue posting DraftKings' line, better-number version (101 bets to 96, Inconclusive to can't tell).

The locked files stay as they are. A reader who quotes an all-seasons figure from the better-number tables should use this check beside it.

**Also seen.** 16 ESPN BET lines in 2024 have two prices for the same line, and which one was kept could differ from run to run (0.12 units on 12,152 bets). It is far smaller than anything above and was held fixed here.
