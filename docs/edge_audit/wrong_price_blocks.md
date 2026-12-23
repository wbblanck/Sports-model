# Were any saved prices of the audit's 11 stats wrong for whole weeks? (check added 2026-12-23)

A labeled check beside the locked results, not a replacement. No locked file, result or rule is changed. It was asked for after three sets of anytime touchdown prices turned out to belong to some other bet: FanDuel 2023 weeks 16-18,
FanDuel 2024 weeks 1-14 and BetMGM 2025 weeks 16-18 (`anytime_td.md`, part 2).

**How a wrong block is found** (`scripts/edge_block_check.py scan`, prices only, no result read). After the audit's own screen, for every two books in every week and stat with 10 or more shared players: the share of players whose main lines are
within 25% or 1 of each other, and the share of shared lines whose no-vig chances are within 10 points. Below 60% on either is a block. The cut was set for anytime touchdown first, where the wrong blocks were at 53% or less and everything else at 75% or more.

**Found.** 2,520 line comparisons and 1,940 chance comparisons. One block: **DraftKings' rushing + receiving yards, 2023 weeks 6 to 10** (29% to 73% against FanDuel, 31% to 58% against bet365, while FanDuel and bet365 agree with each other). What
those 526 prices are is unknown. Every other comparison is at 79% or more. The three anytime touchdown blocks do not show in the 11 stats: in those same weeks FanDuel's and BetMGM's lines and chances for these stats agree with the other books'.
FanDuel's 2024 file has only 28 two-sided prices in all, too few to check.

**What it can touch.** 2023 is not a judged season for props (judged: 2024-2025, and 2026 apart), so it can reach only the "all seasons" columns and the models blended with the market, whose weights are learned from earlier seasons.
