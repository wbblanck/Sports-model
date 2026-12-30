# TabFM on Kalshi's time-stamped anytime touchdown prices

Rules: `docs/props_tabfm_kalshi_preregistration.md`. Written by `scripts/props_tabfm_kalshi.py report`. Research only.

Yes only, at Kalshi's ask plus its fee. A bet in the six tests needs a good price (Kalshi cheaper than the sportsbooks'
average) AND TabFM. **2025's sportsbook prices have no times**, and 2025 is not a fresh season: TabFM's results on it were
already seen at sportsbook prices.

## Read this first (added by hand after the run)

- **One of the six tests had enough bets, 2025 "All", and it did not pass:** 119 bets, -20.7%. The other five can't tell.
  The smallest return that test could detect was 64%, so this does not show the picks lose.
- **TabFM predicted touchdowns less accurately than Kalshi's price.** Log loss, TabFM minus Kalshi (above zero means Kalshi
  is closer): +0.018 in 2025 (95% range 0.008 to 0.028) and +0.018 in 2026 (0.012 to 0.025).
- **The 2026 rows could not pass:** timed sportsbook prices cover weeks 8-11 only.
- **"Good price" still includes the sportsbooks' house cut**, so it is weaker than beating a fair price.

Kalshi markets in the regular seasons: 10,530; matched to a player 9,050 (1,480 not: team
defenses, "No Touchdown" entries and names not on that game's player list); with a usable price 8,721. 2026's sportsbook prices are the Endzone
archive's (BetMGM, BetOnline, Bovada, DraftKings, FanDuel, Pinnacle); Kalshi's price is taken no later than the earliest of them.

## Are TabFM's yes picks accurate?

Each week's likeliest scorers, TabFM's list against Kalshi's (its middle price).

| Season | Picks a week | TabFM's scored | Kalshi's scored | TabFM minus Kalshi, 95% range |
|---|---|---|---|---|
| 2025 | 5 | 60.0% | 64.7% | -12.9 to +2.4 points |
| 2025 | 10 | 51.8% | 57.6% | -10.0 to -2.4 points |
| 2025 | 25 | 44.5% | 47.3% | -6.1 to +0.2 points |
| 2026 | 5 | 67.1% | 77.1% | -17.1 to -2.9 points |
| 2026 | 10 | 61.4% | 62.1% | -9.3 to +7.1 points |
| 2026 | 25 | 50.9% | 52.0% | -4.9 to +2.3 points |

The yes bets (TabFM's chance, how often they scored, what the price needed):

| Season | Rule | Picks | TabFM said | Scored | Needed |
|---|---|---|---|---|---|
| 2025 | good price, TabFM above the cost | 119 | 25.5% | 19.3% | 22.5% |
| 2025 | good price, TabFM 3%+ above the cost | 96 | 24.2% | 15.6% | 20.5% |
| 2025 | 5%+ above the best sportsbook, TabFM 3%+ | 23 | 24.3% | 13.0% | 19.9% |
| 2025 | TabFM 3%+ above the cost, no price condition | 279 | 24.4% | 19.0% | 20.8% |
| 2026 | good price, TabFM above the cost | 16 | 20.4% | 12.5% | 17.6% |
| 2026 | good price, TabFM 3%+ above the cost | 15 | 21.1% | 13.3% | 18.1% |
| 2026 | 5%+ above the best sportsbook, TabFM 3%+ | 6 | 16.1% | 33.3% | 14.1% |
| 2026 | TabFM 3%+ above the cost, no price condition | 379 | 21.2% | 16.1% | 17.5% |

When a chance is given in a range, how often the player scored:

| Season | Chance | Players, TabFM | TabFM said | Scored | Players, Kalshi | Kalshi said | Scored |
|---|---|---|---|---|---|---|---|
| 2025 | 0-10% | 27 | 9.4% | 11.1% | 65 | 7.7% | 10.8% |
| 2025 | 10-20% | 817 | 15.5% | 20.4% | 496 | 15.4% | 16.3% |
| 2025 | 20-30% | 847 | 24.6% | 30.0% | 686 | 24.5% | 23.5% |
| 2025 | 30-40% | 419 | 34.2% | 40.3% | 564 | 34.5% | 38.3% |
| 2025 | 40-50% | 149 | 44.3% | 43.6% | 282 | 44.4% | 37.2% |
| 2025 | 50-60% | 64 | 54.2% | 57.8% | 173 | 54.2% | 50.3% |
| 2025 | 60-100% | 11 | 63.2% | 45.5% | 68 | 64.1% | 63.2% |
| 2026 | 0-10% | 81 | 8.9% | 8.6% | 104 | 7.4% | 5.8% |
| 2026 | 10-20% | 982 | 15.6% | 18.8% | 647 | 15.6% | 17.3% |
| 2026 | 20-30% | 702 | 24.2% | 31.1% | 692 | 24.7% | 21.8% |
| 2026 | 30-40% | 295 | 34.6% | 37.6% | 399 | 34.5% | 39.6% |
| 2026 | 40-50% | 127 | 44.4% | 52.0% | 209 | 44.6% | 41.6% |
| 2026 | 50-60% | 67 | 54.7% | 64.2% | 146 | 54.6% | 51.4% |
| 2026 | 60-100% | 7 | 62.6% | 100.0% | 64 | 65.6% | 75.0% |

| Season | Player-games | TabFM log loss | Kalshi log loss | TabFM's average chance | Kalshi's | Scored |
|---|---|---|---|---|---|---|
| 2025 | 2,334 | 0.595 | 0.577 | 25.2% | 30.3% | 30.0% |
| 2026 | 2,261 | 0.564 | 0.546 | 23.5% | 28.0% | 28.2% |

Log loss: lower is better.

## The six betting tests

| Season | Rule | Bets | Won | Return | 95% range | p, corrected | Result | Smallest return it could detect |
|---|---|---|---|---|---|---|---|---|
| 2025 | good price, TabFM above the cost | 119 | 23 | -20.7% | -69.4% to +28.1% | 1.00 | NOT SHOWN | 64% |
| 2025 | good price, TabFM 3%+ above the cost | 96 | 15 | -23.8% | too few bets |  | CAN'T TELL | 74% |
| 2025 | 5%+ above the best sportsbook, TabFM 3%+ | 23 | 3 | -24.7% | too few bets |  | CAN'T TELL | 155% |
| 2026 | good price, TabFM above the cost | 16 | 2 | -11.8% | too few bets |  | CAN'T TELL | 199% |
| 2026 | good price, TabFM 3%+ above the cost | 15 | 2 | -5.9% | too few bets |  | CAN'T TELL | 202% |
| 2026 | 5%+ above the best sportsbook, TabFM 3%+ | 6 | 2 | +135.3% | too few bets |  | CAN'T TELL | 343% |

**PASS:** 100+ bets over 10+ weeks, ahead, and it survives the correction for six tests. **NOT SHOWN:** it did not.
**CAN'T TELL:** under 100 bets or 10 weeks.

## Beside them (not tests)

| Season | Rule | Price alone | Price AND TabFM |
|---|---|---|---|
| 2025 | good price, TabFM above the cost | 1,493, -13.9% | 119, -20.7% |
| 2025 | good price, TabFM 3%+ above the cost | 1,493, -13.9% | 96, -23.8% |
| 2025 | 5%+ above the best sportsbook, TabFM 3%+ | 469, -3.6% | 23, -24.7% |
| 2026 | good price, TabFM above the cost | 242, +7.8% | 16, -11.8% |
| 2026 | good price, TabFM 3%+ above the cost | 242, +7.8% | 15, -5.9% |
| 2026 | 5%+ above the best sportsbook, TabFM 3%+ | 57, +56.9% | 6, +135.3% |

TabFM only (3%+ above the cost, no price condition, every week with a price):

| Season | Bets | Return | 95% range |
|---|---|---|---|
| 2025 | 279 | -7.2% | -28.0% to +13.6% |
| 2026 | 379 | -8.9% | -40.9% to +23.2% |

## After the run: a fresh reviewer's checks

A reviewer rebuilt all six bet lists from the raw prices with their own code: the same bets and returns, all six results
confirmed, and no disagreement with Kalshi's own settlement on any bet. The points below were then recomputed. The run
above is unchanged.

**1. The code reads the price rule differently from the words.** The rules say: take the last hourly price before kickoff,
and use it only if ask minus bid is 10 cents or less. The code steps back to the latest earlier hour that meets that. Read
word for word, no result changes:

| Season | Rule | Bets | Won | Return |
|---|---|---|---|---|
| 2025 | good price, TabFM above the cost | 114 | 22 | -20.1% |
| 2025 | good price, TabFM 3%+ above the cost | 91 | 14 | -23.2% |
| 2025 | 5%+ above the best sportsbook, TabFM 3%+ | 20 | 3 | -13.4% |

The 2026 rows are the same either way.

**2. "Price alone" above includes players TabFM never rated.** On TabFM's players only: 2025 889 bets -13.9% (first two
rules) and 196, -8.5% (third); 2026 136, -22.7% and 25, +7.5%.

**3. 2025 rests on thin sportsbook prices.** 35 of the 119 "All" bets and 13 of the 23 third-rule bets compare Kalshi with
a single sportsbook.

**4. Matching.** The 1,480 unmatched markets include real players, mostly ones who did not play, and a few nicknames
(Hollywood Brown). One 2026 bet, on Brown in week 8, was lost this way; it lost, and no result changes.

**5. Small points.** In 2026 the Kalshi price is never newer than the sportsbook capture it is compared with.
The lock file does not fingerprint the shared settlement and name-matching code.
