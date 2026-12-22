# Fair-price explore tables, 2026 weeks 10-15

Written by `scripts/fair_price_explore.py`. Rules: [fair_price_preregistration.md](fair_price_preregistration.md). **Exploratory: nothing here is a result.** Intervals treat each week as one block; with this few weeks they are rough. CLV = closing fair chance / Novig cost at the flag - 1. Record is at the Novig cost, 1 unit a side.

**CORRECTION (2026-12-22): do not rely on the tables below.** DraftKings and FanDuel prices were timed by download, but
ParlayAPI can serve a price up to 60 minutes old (each row's `last_update` says how old), and weeks 10-12 predate Novig's
pregame fee of December 1. With both fixed the default rule has 16 flags and 2 closes, not 53 and 22
(`scripts/fair_price_review.py`). The pre-registered rule is unchanged; a dated amendment and a rerun are proposed.

## Choices made in code that the pre-registration did not spell out

- Game lines: the recorder saves no order books for Novig spreads and totals, so their prices are the catalog's best
  bids, with the same 10% width screen. Checked against nflverse closing lines on 44 games read within 3 hours of
  kickoff: mean miss 0.26 points on the spread, 0.29 on the total. The first run read order books, found none and
  left the lag table empty; only that table changed with the fix.
- When DraftKings and FanDuel share more than one line, the log-loss comparison uses the one closest to 50% at the
  first venue.
- Added after the first run and logged here: Novig's log loss using only books at or before the reference read.

## Flags by recipe (all logged)

| Rule | Flags | Set aside (>14%) | With close | T1 mean CLV [95%] | T2 sides | T2 Novig move minus reference move, points [95%] | Record |
|---|---|---|---|---|---|---|---|
| R1 | 53 | 1 | 22 | +1.4% [-7.0%, +3.0%] | 7 | -1.91 [-2.63, -1.37] | 22-31, 0 push, 0 void, -5.23u |
| R2 | 141 | 1 | 50 | +2.2% [-3.0%, +3.4%] | 13 | -1.96 [-3.18, -0.53] | 60-81, 0 push, 0 void, -13.92u |
| R3 | 51 | 1 | 21 | +1.6% [-7.0%, +3.5%] | 6 | -2.61 [-2.63, -2.60] | 22-29, 0 push, 0 void, -3.59u |
| R4 | 20 | 0 | 13 | +2.9% [+2.9%, +2.9%] | 3 | +0.73 [+0.73, +0.73] | 5-15, 0 push, 0 void, -8.69u |
| R5 | 46 | 1 | 16 | +0.1% [-15.0%, +2.8%] | 5 | -2.63 [-3.36, -2.15] | 21-25, 0 push, 0 void, -4.28u |
| R6 | 51 | 1 | 21 | +1.3% [-7.0%, +2.9%] | 7 | -1.87 [-2.51, -1.38] | 22-29, 0 push, 0 void, -3.23u |


## Variants of the default rule (reported only)

| Rule | Flags | Set aside (>14%) | With close | T1 mean CLV [95%] | T2 sides | T2 Novig move minus reference move, points [95%] | Record |
|---|---|---|---|---|---|---|---|
| R1, window 5 min | 29 | 0 | 10 | +3.5% [+3.5%, +3.5%] | 1 | +1.25 [+1.25, +1.25] | 14-15, 0 push, 0 void, +1.82u |
| R1, window 30 min | 75 | 1 | 35 | +1.5% [-2.2%, +3.1%] | 14 | -1.04 [-1.12, -0.90] | 33-42, 0 push, 0 void, -4.23u |
| R1, window 60 min | 130 | 5 | 67 | +2.7% [+0.7%, +4.1%] | 15 | -0.82 [-1.12, -0.35] | 59-71, 0 push, 0 void, -0.29u |
| R1, reference chance 35-65% only | 53 | 1 | 22 | +1.4% [-7.0%, +3.0%] | 7 | -1.91 [-2.63, -1.37] | 22-31, 0 push, 0 void, -5.23u |
| R1, threshold 2% | 94 | 1 | 42 | +1.8% [-7.0%, +2.6%] | 12 | -0.73 [-2.50, -0.14] | 39-55, 0 push, 0 void, -11.32u |
| R1, threshold 5% | 11 | 1 | 4 | +4.3% [+2.8%, +5.9%] | 0 |  | 2-9, 0 push, 0 void, -6.36u |


## The default rule (R1), split

| Rule | Flags | Set aside (>14%) | With close | T1 mean CLV [95%] | T2 sides | T2 Novig move minus reference move, points [95%] | Record |
|---|---|---|---|---|---|---|---|
| week: 10 | 4 | 0 | 0 |  | 0 |  | 2-2, 0 push, 0 void, +0.52u |
| week: 11 | 25 | 0 | 16 | +3.0% [+3.0%, +3.0%] | 4 | -1.37 [-1.37, -1.37] | 12-13, 0 push, 0 void, +0.98u |
| week: 14 | 10 | 0 | 3 | +1.0% [+1.0%, +1.0%] | 3 | -2.63 [-2.63, -2.63] | 3-7, 0 push, 0 void, -3.44u |
| week: 15 | 14 | 0 | 3 | -7.0% [-7.0%, -7.0%] | 0 |  | 5-9, 0 push, 0 void, -3.29u |
| market: pass_yds | 2 | 0 | 2 | +2.4% [+2.4%, +2.4%] | 0 |  | 1-1, 0 push, 0 void, +0.11u |
| market: rec | 38 | 0 | 16 | +0.8% [-7.0%, +3.0%] | 5 | -3.12 [-3.85, -2.63] | 16-22, 0 push, 0 void, -2.54u |
| market: rec_yds | 8 | 0 | 4 | +3.3% [+3.3%, +3.3%] | 2 | +1.11 [+1.11, +1.11] | 3-5, 0 push, 0 void, -1.79u |
| market: rush_yds | 5 | 0 | 0 |  | 0 |  | 2-3, 0 push, 0 void, -1.01u |
| side: over | 39 | 0 | 14 | +3.6% [+2.6%, +6.0%] | 4 | +0.01 [-0.90, +0.91] | 14-25, 0 push, 0 void, -8.46u |
| side: under | 14 | 0 | 8 | -2.6% [-13.5%, +1.7%] | 3 | -4.46 [-6.09, -3.65] | 8-6, 0 push, 0 void, +3.23u |
| sources: dk+fd | 34 | 0 | 11 | -0.8% [-7.0%, +1.9%] | 4 | -4.04 [-8.28, -2.63] | 16-18, 0 push, 0 void, +0.58u |
| sources: dk+fd+pinn | 10 | 0 | 5 | +4.1% [+4.1%, +4.1%] | 1 | +0.58 [+0.58, +0.58] | 3-7, 0 push, 0 void, -3.47u |
| sources: dk+pinn | 1 | 0 | 1 | +3.1% [+3.1%, +3.1%] | 0 |  | 1-0, 0 push, 0 void, +1.06u |
| sources: fd+pinn | 8 | 0 | 5 | +3.1% [+3.1%, +3.1%] | 2 | +1.11 [+1.11, +1.11] | 2-6, 0 push, 0 void, -3.41u |
| time: 3+ hours before | 23 | 0 | 5 | -3.1% [-13.5%, +3.7%] | 0 |  | 7-16, 0 push, 0 void, -8.06u |
| time: under 3 hours | 30 | 0 | 17 | +2.7% [+1.0%, +6.0%] | 7 | -1.91 [-2.63, -1.37] | 15-15, 0 push, 0 void, +2.82u |


Flags with no close, by where the sportsbooks' line was at the close: against the side: 2, no read: 27, same line, a venue missing: 2.


Flags with another Novig book 1 to 10 minutes later: 4; same price or better on 4.


## Model filters on the default rule

| Filter | Flags with a forecast | Liked | No forecast | Liked: mean CLV (sides) | Rest: mean CLV (sides) | Difference [95%] | Liked record | Rest record |
|---|---|---|---|---|---|---|---|---|
| Engine B-1.1 (T3) | 22 | 12 | 31 | +1.7% (8) | +3.4% (4) | -1.7% [-4.7%, -1.7%] | 7-5, 0 push, 0 void, +3.56u | 3-7, 0 push, 0 void, -3.24u |
| Engine A-1.0 | 35 | 14 | 18 | +1.9% (7) | +3.2% (12) | -1.2% [-4.7%, -0.6%] | 7-7, 0 push, 0 void, +1.07u | 8-13, 0 push, 0 void, -3.54u |
| TabPFN | 0 | 0 | 53 | none | none |  | 0-0, 0 push, 0 void, +0.00u | 0-0, 0 push, 0 void, +0.00u |
| Props mix (same side and line recorded) | 53 | 2 | 0 | none | +1.4% (22) |  | 1-1, 0 push, 0 void, -0.10u | 21-30, 0 push, 0 void, -5.13u |


## Fair-price recipes against outcomes

**Props where DraftKings and FanDuel share a line:** 2068 props, weeks [10, 11, 12, 13, 14, 15].

| Recipe | Log loss | Minus R1 [95%] |
|---|---|---|
| R1 | 0.68354 |  |
| R2 | 0.68384 | +0.00029 [-0.00021, +0.00073] |
| R3 | 0.68354 | -0.00001 [-0.00002, +0.00000] |
| R5 | 0.68306 | -0.00048 [-0.00092, -0.00003] |
| R6 | 0.68356 | +0.00001 [-0.00003, +0.00004] |

Novig's own no-vig price on the 386 of these props with a Novig book within 15 minutes either side: log loss 0.67882, R1 on the same props 0.68188, difference -0.00306 [-0.00650, +0.00158].

Novig's own no-vig price on the 150 of these props with a Novig book at or before the reference read: log loss 0.68931, R1 on the same props 0.69355, difference -0.00423 [-0.00976, -0.00240].

**Props where DraftKings, FanDuel and Pinnacle share a line:** 784 props, weeks [11, 12, 13, 14].

| Recipe | Log loss | Minus R1 [95%] |
|---|---|---|
| R1 | 0.68679 |  |
| R2 | 0.68673 | -0.00006 [-0.00156, +0.00092] |
| R3 | 0.68684 | +0.00005 [-0.00020, +0.00021] |
| R4 | 0.68692 | +0.00013 [-0.00021, +0.00064] |
| R5 | 0.68665 | -0.00014 [-0.00122, +0.00093] |
| R6 | 0.68680 | +0.00001 [-0.00001, +0.00002] |

Novig's own no-vig price on the 94 of these props with a Novig book within 15 minutes either side: log loss 0.68689, R1 on the same props 0.68981, difference -0.00292 [-0.00892, -0.00130].

Novig's own no-vig price on the 58 of these props with a Novig book at or before the reference read: log loss 0.69310, R1 on the same props 0.69330, difference -0.00020 [-0.00020, -0.00020].


## Fair-price recipes against the closing price

514 props with all of R1, R2, R3, R5, R6:

| Recipe | Mean miss against the closing DraftKings/FanDuel price, points |
|---|---|
| R1 | 1.871 |
| R2 | 2.195 |
| R3 | 1.870 |
| R5 | 2.038 |
| R6 | 1.888 |

2 props with all of R1, R2, R3, R4, R5, R6:

| Recipe | Mean miss against the closing DraftKings/FanDuel price, points |
|---|---|
| R1 | 1.060 |
| R2 | 1.683 |
| R3 | 0.794 |
| R4 | 1.591 |
| R5 | 1.330 |
| R6 | 1.155 |


## Do props lag a move in the game line?

Median gap between the first and second time 6.6 hours, second to third 4.0 hours.

| Market | Player-times | Weeks | Team points change vs line change, same interval: correlation [95%] | Team points change vs line change, next interval: correlation [95%] | Moves of 1+ point | Line change in that direction, same interval | Next interval |
|---|---|---|---|---|---|---|---|
| pass_yds | 172 | 2 | +0.510 [+0.279, +0.521] | +0.050 [+0.037, +0.052] | 1 | +12.00 | -1.00 |
| rush_yds | 468 | 2 | -0.057 [-0.057, -0.041] | -0.028 [-0.042, -0.017] | 2 | +1.00 | +0.50 |
| rec_yds | 1008 | 2 | +0.137 [-0.043, +0.179] | -0.019 [-0.050, -0.019] | 3 | +1.67 | +0.33 |
| rec | 1004 | 2 | +0.060 [+0.003, +0.071] | +0.015 [-0.009, +0.021] | 3 | +0.00 | +0.00 |


## Spread seen on these weeks, for the power figures

Flags needed to detect a mean of 0.5%, 1% or 2% (points for T2) with the spread seen here.

| Measure | Sides | Standard deviation | 0.5 | 1 | 2 |
|---|---|---|---|---|---|
| T1 closing-line value | 22 | 0.0668 | 1970 | 493 | 124 |
| T2 move difference | 7 | 0.0377 | 629 | 158 | 40 |


## Inputs

Player-market-games read: DraftKings 3128, FanDuel 2655, Pinnacle 1352. Novig player-market-game-lines: 17976. Novig snapshots with game lines: 76.
