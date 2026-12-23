# TabFM against real anytime touchdown prices

Rules: `docs/props_tabfm_td_preregistration.md`. Written by `scripts/props_tabfm_td.py report`. Research only.

Most books post only a "yes" price, so the house cut cannot be removed. **A good price here means it pays more than the
other books pay for the same player**, which is weaker than "better than the fair price". A bet needs that AND TabFM's chance
of a touchdown above the price's break-even. $5 flat, one bet per player and game.

**2024-2025 prices carry no times**, so two books may not have been live together: not evidence that a bet was available.

## Read this first (added 2026-12-23 after a fresh review; the run was not repeated)

The reviewer rebuilt all six tests with separate code and got the same numbers, so **the six results stand**. Corrections:

- **The 2023 rows below are wrong.** FanDuel's 2023 prices from week 16 on are bad: its middle price jumps from about +700 to
  +3100 while DraftKings and bet365 do not move. All of the 2023 profit came from those weeks. Without them (chosen after
  seeing the results): any good price TabFM likes 505 bets, +0.5% (page: 548, +19.9%); 3%+ above break-even 429 bets, +2.3%
  (page: +26.0%); 5%+ above the next book 320 bets, +5.7% (page: +35.3%). In the weekly top 25, the books' list scored 51.7%
  against TabFM's 47.1% (95% range for TabFM minus books: -8.3 to -1.2 points). The other 2023 rows and tables below still
  include the bad prices.
- **On the players it picked, TabFM was too confident.** 2024-2025: it said they would score 24.5% of the time, they scored
  17.8%, and the price needed 20.4%. Scored minus said is -6.6 points (95% range -10.1 to -3.2). Across all players it priced,
  its chances were much closer to what happened (24.8% said, 25.6% scored).
- **"Good price" filters very little** except in the 5% rule: the best price is almost always above the other books' average.
  In 2024-2025, 370 of the 403 players TabFM liked at the best price also passed it.
- **2024-2025 is almost all 2025** (366 of 370 bets). 2026 is weeks 8-11 only; its ranges are too wide to mean anything.
- **The error screen matters for the size of the loss, not the results.** Without it, 2024-2025 returns are -35.4%, -34.0% and
  -39.1% (617, 578 and 459 bets).
- 5,045 of 16,618 prices from 2023 were left out (no player id, or no matching regular-season game), not 2,971 as the rules say.
- A player with only special-teams snaps is voided here, where a book would usually count a loss. The reviewer put the effect
  at no more than about 2 points of return in 2024-2025.

**More bad prices, inside 2024-2025 (found by another of the project's threads, checked here; no result changes).** Comparing the
same player across books: FanDuel 2024 weeks 1-14 are far longer than the others (DraftKings' break-even is 3.6 to 7.7 times
FanDuel's in the middle case), and BetMGM 2025 weeks 16-18 are about twice as generous as DraftKings and FanDuel. Without all
three bad sets (chosen after the run, shown beside the locked rows and not replacing them):

| 2024-2025 rule | Locked: bets, return | Without bad prices: bets, return, 95% range |
|---|---|---|
| any good price TabFM likes | 370, -3.8% | 315, -6.7%, -30.3% to +17.0% |
| TabFM 3%+ above break-even | 331, +2.3% | 277, -0.1%, -25.9% to +25.7% |
| 5%+ above the next book, TabFM 3%+ | 211, +12.3% | 157, +11.4%, -27.5% to +50.3% |

All three would still be NOT SHOWN. On the 315 picks TabFM said 24.7% would score, 18.4% did, and the price needed 21.2%.
Its weekly lists still do not beat the books' (top 5: 46.7% against 48.9%; top 10: 43.9% against 45.1%; top 25: 39.8% each).

## Are TabFM's yes picks accurate?

Each week's likeliest scorers, TabFM's list against the books' list (their average price), among players two or more books priced.

| Games | Picks a week | TabFM's scored | Books' scored | TabFM minus books, 95% range |
|---|---|---|---|---|
| 2023 | 5 | 53.8% | 64.6% | -24.6 to +4.6 points |
| 2023 | 10 | 51.5% | 56.2% | -14.6 to +5.4 points |
| 2023 | 25 | 47.1% | 49.8% | -7.7 to +2.5 points |
| 2024-2025 | 5 | 46.7% | 48.9% | -8.6 to +5.1 points |
| 2024-2025 | 10 | 43.9% | 45.1% | -4.8 to +1.9 points |
| 2024-2025 | 25 | 39.2% | 40.0% | -3.3 to +1.6 points |
| 2026 | 5 | 55.0% | 55.0% | +0.0 to +0.0 points |
| 2026 | 10 | 40.0% | 42.5% | -15.0 to +7.5 points |
| 2026 | 25 | 30.0% | 31.0% | -3.0 to +0.0 points |

When TabFM or the books give a chance in a range, how often the player scored (books' figures include the house cut):

| Games | Chance given | Players, TabFM | TabFM said | Scored | Players, books | Books said | Scored |
|---|---|---|---|---|---|---|---|
| 2023 | 0-10% | 41 | 9.2% | 14.6% | 27 | 8.2% | 22.2% |
| 2023 | 10-20% | 630 | 15.6% | 16.3% | 349 | 16.3% | 11.5% |
| 2023 | 20-30% | 645 | 24.9% | 31.0% | 554 | 24.9% | 21.8% |
| 2023 | 30-40% | 343 | 34.4% | 38.5% | 472 | 34.7% | 36.2% |
| 2023 | 40-50% | 168 | 43.7% | 48.8% | 274 | 44.6% | 39.8% |
| 2023 | 50-60% | 18 | 53.3% | 72.2% | 142 | 54.0% | 50.0% |
| 2023 | 60-100% | 5 | 65.6% | 60.0% | 32 | 64.7% | 65.6% |
| 2024-2025 | 0-10% | 35 | 8.9% | 5.7% | 42 | 7.9% | 7.1% |
| 2024-2025 | 10-20% | 608 | 15.3% | 17.1% | 312 | 15.8% | 12.2% |
| 2024-2025 | 20-30% | 581 | 24.5% | 25.6% | 492 | 24.9% | 18.3% |
| 2024-2025 | 30-40% | 285 | 34.1% | 36.5% | 392 | 34.7% | 32.7% |
| 2024-2025 | 40-50% | 107 | 44.4% | 39.3% | 234 | 44.3% | 32.9% |
| 2024-2025 | 50-60% | 47 | 54.2% | 51.1% | 130 | 54.5% | 43.1% |
| 2024-2025 | 60-100% | 9 | 63.2% | 33.3% | 70 | 65.2% | 51.4% |
| 2026 | 0-10% | 6 | 8.7% | 0.0% | 5 | 7.0% | 0.0% |
| 2026 | 10-20% | 76 | 15.7% | 15.8% | 27 | 16.1% | 14.8% |
| 2026 | 20-30% | 47 | 23.7% | 29.8% | 65 | 25.3% | 16.9% |
| 2026 | 30-40% | 21 | 33.9% | 19.0% | 32 | 34.1% | 31.2% |
| 2026 | 40-50% | 13 | 44.3% | 69.2% | 17 | 44.9% | 29.4% |
| 2026 | 50-60% | 4 | 51.6% | 25.0% | 15 | 54.1% | 40.0% |
| 2026 | 60-100% | 1 | 62.3% | 100.0% | 7 | 68.1% | 71.4% |

The yes bets of each rule (good price and TabFM likes them):

| Games | Rule | Picks | TabFM said they'd score | Scored | Needed to break even |
|---|---|---|---|---|---|
| 2023 | any good price TabFM likes | 548 | 25.7% | 25.7% | 21.7% |
| 2023 | TabFM 3%+ above break-even | 474 | 25.6% | 26.2% | 21.0% |
| 2023 | 5%+ above the next book, TabFM 3%+ | 367 | 24.4% | 26.4% | 19.6% |
| 2024-2025 | any good price TabFM likes | 370 | 24.5% | 17.8% | 20.4% |
| 2024-2025 | TabFM 3%+ above break-even | 331 | 24.2% | 18.1% | 19.6% |
| 2024-2025 | 5%+ above the next book, TabFM 3%+ | 211 | 21.1% | 16.6% | 16.2% |
| 2026 | any good price TabFM likes | 23 | 21.3% | 17.4% | 18.0% |
| 2026 | TabFM 3%+ above break-even | 19 | 19.0% | 15.8% | 15.1% |
| 2026 | 5%+ above the next book, TabFM 3%+ | 6 | 12.0% | 16.7% | 9.1% |

## The six betting tests

| Games | Rule | Bets | Won | Return | 95% range | p, corrected | Result | Smallest return it could detect |
|---|---|---|---|---|---|---|---|---|
| 2024-2025 | any good price TabFM likes | 370 | 66 | -3.8% | -26.8% to +19.2% | 1.00 | NOT SHOWN | 40% |
| 2024-2025 | TabFM 3%+ above break-even | 331 | 60 | +2.3% | -22.2% to +26.9% | 1.00 | NOT SHOWN | 43% |
| 2024-2025 | 5%+ above the next book, TabFM 3%+ | 211 | 35 | +12.3% | -21.2% to +45.8% | 1.00 | NOT SHOWN | 59% |
| 2026 | any good price TabFM likes | 23 | 4 | +8.5% | -252.8% to +269.7% |  | CAN'T TELL | 198% |
| 2026 | TabFM 3%+ above break-even | 19 | 3 | +19.5% | -307.3% to +346.3% |  | CAN'T TELL | 233% |
| 2026 | 5%+ above the next book, TabFM 3%+ | 6 | 1 | +33.3% | -563.8% to +630.4% |  | CAN'T TELL | 535% |
| 2023, wrong prices (see top) | any good price TabFM likes | 548 | 141 | +19.9% | -8.2% to +48.1% |  | not judged |  |
| 2023, wrong prices (see top) | TabFM 3%+ above break-even | 474 | 124 | +26.0% | -6.8% to +58.8% |  | not judged |  |
| 2023, wrong prices (see top) | 5%+ above the next book, TabFM 3%+ | 367 | 97 | +35.3% | -3.1% to +73.8% |  | not judged |  |

**PASS:** 100+ bets over 10+ weeks, ahead, and it survives the correction for six tests. **NOT SHOWN:** it did not.
**CAN'T TELL:** under 100 bets or 10 weeks. 2023 is not judged: TabFM's version was picked using 2022-2023 results.

## Beside them (not tests)

| Games | Rule | Price alone, all players | Price alone, TabFM's players | TabFM alone | Price AND TabFM |
|---|---|---|---|---|---|
| 2023 | any good price TabFM likes | 3,570, -11.4% | 1,822, +2.0% | 555, +18.4% | 548, +19.9% |
| 2023 | TabFM 3%+ above break-even | 3,570, -11.4% | 1,822, +2.0% | 479, +24.7% | 474, +26.0% |
| 2023 | 5%+ above the next book, TabFM 3%+ | 2,638, -9.5% | 1,095, +5.2% | 479, +24.7% | 367, +35.3% |
| 2024-2025 | any good price TabFM likes | 3,753, -20.9% | 1,519, -15.1% | 403, -6.2% | 370, -3.8% |
| 2024-2025 | TabFM 3%+ above break-even | 3,753, -20.9% | 1,519, -15.1% | 360, -1.5% | 331, +2.3% |
| 2024-2025 | 5%+ above the next book, TabFM 3%+ | 2,503, -26.3% | 652, -12.8% | 360, -1.5% | 211, +12.3% |
| 2026 | any good price TabFM likes | 369, +0.8% | 165, -16.7% | 23, +8.5% | 23, +8.5% |
| 2026 | TabFM 3%+ above break-even | 369, +0.8% | 165, -16.7% | 19, +19.5% | 19, +19.5% |
| 2026 | 5%+ above the next book, TabFM 3%+ | 124, +41.2% | 26, -7.8% | 19, +19.5% | 6, +33.3% |

## TabFM's chances against the books'

Log loss on each player-game with a TabFM chance, lower is better. The books' figure is their average break-even chance, which
includes the house cut.

| Games | Player-games | TabFM | Books | TabFM's average chance | Books' average | Scored |
|---|---|---|---|---|---|---|
| 2023 | 1,850 | 0.573 | 0.561 | 25.3% | 31.4% | 29.1% |
| 2024-2025 | 1,672 | 0.545 | 0.546 | 24.8% | 31.8% | 25.6% |
| 2026 | 168 | 0.520 | 0.526 | 23.3% | 31.3% | 24.4% |
