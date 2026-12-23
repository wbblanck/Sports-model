# Fair-price rerun under Amendment 1, 2026 weeks 10-15

Written by `scripts/fair_price_rerun.py`. Rules: Amendment 1 in [fair_price_preregistration.md](fair_price_preregistration.md). **Exploratory: nothing here is a result.** Ranges are 95%, resampling games. DraftKings and FanDuel prices are timed by `last_update`; every week uses today's Novig fee.

## G1 and G2, every recipe

G1: Novig's move per 1 point of gap; above zero = Novig moves toward the sportsbooks. G2: weight on the fair price; 0 = Novig's own price is enough, 1 = the fair price is enough.

| Recipe | House cut | G1 props | Games | G1 slope [95%] | Sportsbooks' move per 1 of gap | G2 props | Games | G2 weight [95%] | Log loss, fair | Log loss, Novig |
|---|---|---|---|---|---|---|---|---|---|---|
| R1 | prop | 252 | 18 | +0.23 [+0.05, +0.40] | 68: -0.36 (only 8 games) | 351 | 26 | -1.48 [-6.96, +3.75] | 0.68612 | 0.68474 |
| R2 | prop | 338 | 27 | +0.17 [+0.09, +0.26] | 111: -0.24 [-0.39, -0.07] | 613 | 36 | -0.73 [-3.05, +1.44] | 0.68640 | 0.68467 |
| R3 | prop | 142 | 18 | +0.11 [-0.08, +0.30] | 40: -0.47 (only 7 games) | 234 | 26 | -1.20 [-7.10, +4.99] | 0.68606 | 0.68470 |
| R4 | prop | 192 | 12 | +0.23 [-0.01, +0.51] | 68 | 293 | 13 | -3.93 [-9.95, +0.83] | 0.69362 | 0.69101 |
| R5 | power | 252 | 18 | +0.20 [+0.07, +0.32] | 68: -0.35 (only 8 games) | 351 | 26 | -1.05 [-5.90, +3.89] | 0.68591 | 0.68474 |
| R6 | prop | 252 | 18 | +0.23 [+0.05, +0.40] | 68: -0.38 (only 8 games) | 351 | 26 | -1.15 [-6.71, +4.09] | 0.68589 | 0.68474 |
| R7 | additive | 252 | 18 | +0.21 [+0.07, +0.35] | 68: -0.36 (only 8 games) | 351 | 26 | -1.23 [-6.45, +3.94] | 0.68598 | 0.68474 |
| R8 | shin | 252 | 18 | +0.21 [+0.07, +0.35] | 68: -0.36 (only 8 games) | 351 | 26 | -1.23 [-6.45, +3.94] | 0.68598 | 0.68474 |
| R9 | odds_ratio | 252 | 18 | +0.21 [+0.07, +0.35] | 68: -0.36 (only 8 games) | 351 | 26 | -1.21 [-6.39, +3.94] | 0.68597 | 0.68474 |
| R10 | probit | 252 | 18 | +0.21 [+0.07, +0.35] | 68: -0.36 (only 8 games) | 351 | 26 | -1.21 [-6.40, +3.94] | 0.68597 | 0.68474 |


## Added after seeing G1: is it only noise in Novig's first price?

G1 uses Novig's first price twice, in the gap and in the move. If that one price was odd, Novig seems to move toward the sportsbooks when it is only returning to normal. The last column starts the move at Novig's next saved price, so the first price is used once. Both columns use the same props (three or more saved Novig prices). The mirror column and the gap-speed table share the same flaw.

| Recipe | House cut | Props | Games | G1 slope as registered | G1 slope, move from the next price |
|---|---|---|---|---|---|
| R1 | prop | 184 | 15 | +0.17 [-0.05, +0.38] | +0.07 [-0.08, +0.27] |
| R2 | prop | 243 | 18 | +0.15 [+0.06, +0.27] | +0.00 [-0.05, +0.06] |
| R3 | prop | 112 | 15 | +0.01 [-0.19, +0.25] | -0.06 [-0.22, +0.17] |
| R4 | prop | 118 | 10 | +0.21 [-0.08, +0.51] | +0.12 [-0.06, +0.32] |
| R5 | power | 184 | 15 | +0.17 [+0.01, +0.30] | +0.07 [-0.04, +0.21] |
| R6 | prop | 184 | 15 | +0.18 [-0.04, +0.40] | +0.08 [-0.09, +0.28] |
| R7 | additive | 184 | 15 | +0.17 [-0.01, +0.34] | +0.08 [-0.05, +0.24] |
| R8 | shin | 184 | 15 | +0.17 [-0.01, +0.34] | +0.08 [-0.05, +0.24] |
| R9 | odds_ratio | 184 | 15 | +0.17 [-0.01, +0.34] | +0.08 [-0.05, +0.23] |
| R10 | probit | 184 | 15 | +0.17 [-0.01, +0.34] | +0.08 [-0.05, +0.24] |


Typical size of the gap (standard deviation): 1.23 points on G1 props; median time between the two Novig books 3.0 hours.

| R1 split | G1 props | G1 slope [95%] | G2 props | G2 weight [95%] |
|---|---|---|---|---|
| week 10 | 20 | none | 31 | too few games |
| week 11 | 162 | +0.29 [-0.03, +0.49] | 185 | -0.78 [-9.80, +6.61] |
| week 14 | 41 | none | 82 | -12.29 (only 7 games) |
| week 15 | 29 | none | 53 | +4.67 (only 5 games) |
| market pass_att | 5 | none | 6 | -1.49 (only 5 games) |
| market pass_yds | 12 | +0.29 (only 9 games) | 14 | -5.18 [-125.00, +38.99] |
| market rec | 120 | +0.02 [-0.18, +0.20] | 171 | -1.07 [-7.81, +5.80] |
| market rec_yds | 72 | +0.21 [-0.22, +0.44] | 102 | -3.16 [-14.49, +4.04] |
| market rush_yds | 43 | +0.94 [+0.58, +1.75] | 58 | +0.28 [-11.53, +15.06] |


## How fast a gap closes (R1)

Half-life from the exponential fit: 106.3 hours (95% 1.8 to inf, 300 game draws; inf = no closing found); 125 pairs from 10 games, so this cannot be estimated yet. Share of a gap left at once: 0.72.

| Time apart | Pairs | Games | Gap left per 1 of gap [95%] | Novig's move per 1 of gap [95%] | Sportsbooks' move per 1 of gap [95%] |
|---|---|---|---|---|---|
| 0-1 h | 49 | 3 | none | none | none |
| 1-3 h | 26 | 2 | none | none | none |
| 3-6 h | 5 | 3 | none | none | none |
| 6-12 h | 0 | 0 | none | none | none |
| 12-24 h | 0 | 0 | none | none | none |
| over 24 h | 45 | 4 | none | none | none |


## Flags by recipe

| Rule | Flags | Games | Set aside | Outside close | New T1: flags minus similar unflagged sides, % [95%] | CLV against outside close, % | Old T1 (close, CLV %) | T2 sides | T2, points [95%] | Record |
|---|---|---|---|---|---|---|---|---|---|---|
| R1 (prop) | 14 | 12 | 0 | 3 | +7.62 (only 3 games) (n=3 v 10) | +1.33 (only 3 games) | 0: none | 0 | none | 5-9, 0 push, 0 void, -3.30u |
| R2 (prop) | 61 | 27 | 0 | 18 | +2.43 [+0.53, +4.31] (n=18 v 146) | -1.14 [-2.55, +0.89] | 4: +0.60 (only 3 games) | 1 | none | 28-33, 0 push, 0 void, -2.90u |
| R3 (prop) | 14 | 12 | 0 | 3 | +7.45 (only 3 games) (n=3 v 12) | +1.33 (only 3 games) | 0: none | 0 | none | 5-9, 0 push, 0 void, -3.30u |
| R4 (prop) | 4 | 3 | 0 | 0 | none | none | 1: none | 0 | none | 0-4, 0 push, 0 void, -4.00u |
| R5 (power) | 14 | 10 | 0 | 2 | +11.83 (only 2 games) (n=2 v 4) | +3.37 (only 2 games) | 0: none | 0 | none | 7-7, 0 push, 0 void, +0.08u |
| R6 (prop) | 14 | 12 | 0 | 3 | +7.62 (only 3 games) (n=3 v 10) | +1.33 (only 3 games) | 0: none | 0 | none | 5-9, 0 push, 0 void, -3.30u |
| R7 (additive) | 13 | 10 | 0 | 2 | +11.83 (only 2 games) (n=2 v 4) | +3.37 (only 2 games) | 0: none | 0 | none | 6-7, 0 push, 0 void, -0.59u |
| R8 (shin) | 13 | 10 | 0 | 2 | +11.83 (only 2 games) (n=2 v 4) | +3.37 (only 2 games) | 0: none | 0 | none | 6-7, 0 push, 0 void, -0.59u |
| R9 (odds_ratio) | 13 | 10 | 0 | 2 | +11.83 (only 2 games) (n=2 v 4) | +3.37 (only 2 games) | 0: none | 0 | none | 6-7, 0 push, 0 void, -0.59u |
| R10 (probit) | 13 | 10 | 0 | 2 | +11.83 (only 2 games) (n=2 v 4) | +3.37 (only 2 games) | 0: none | 0 | none | 6-7, 0 push, 0 void, -0.59u |
| R11 (worst) | 12 | 10 | 0 | 2 | +11.83 (only 2 games) (n=2 v 4) | +3.37 (only 2 games) | 0: none | 0 | none | 5-7, 0 push, 0 void, -1.30u |


## Variants of R1

| Rule | Flags | Games | Set aside | Outside close | New T1: flags minus similar unflagged sides, % [95%] | CLV against outside close, % | Old T1 (close, CLV %) | T2 sides | T2, points [95%] | Record |
|---|---|---|---|---|---|---|---|---|---|---|
| R1-ladder | 21 | 13 | 0 | 3 | +7.62 (only 3 games) (n=3 v 10) | +1.33 (only 3 games) | 0: none | 0 | none | 7-14, 0 push, 0 void, -6.10u |
| Closing window 60 min | 14 | 12 | 0 | 4 | +4.95 (only 4 games) (n=4 v 16) | +0.47 (only 4 games) | 3: +6.60 (only 3 games) | 2 | -1.53 (only 2 games) | 5-9, 0 push, 0 void, -3.30u |
| Threshold 2% | 28 | 17 | 0 | 3 | +7.62 (only 3 games) (n=3 v 10) | +1.33 (only 3 games) | 0: none | 0 | none | 11-17, 0 push, 0 void, -4.55u |
| Threshold 5% | 5 | 4 | 0 | 1 | +9.72 (only 1 game) (n=1 v 3) | none | 0: none | 0 | none | 1-4, 0 push, 0 void, -2.66u |
| Freshness 5 min | 5 | 3 | 0 | 1 | +9.72 (only 1 game) (n=1 v 3) | none | 0: none | 0 | none | 3-2, 0 push, 0 void, +1.60u |
| Freshness 30 min | 40 | 24 | 1 | 18 | -0.27 [-3.99, +4.91] (n=16 v 49) | -3.43 [-7.00, -0.08] | 4: +0.76 (only 4 games) | 0 | none | 16-24, 0 push, 0 void, -5.54u |
| Fee in force at the time | 29 | 18 | 1 | 7 | +4.66 (only 5 games) (n=7 v 46) | +0.89 (only 5 games) | 3: none | 2 | none | 12-17, 0 push, 0 void, -3.06u |
| With books_2026.csv (price age unknown) | 18 | 13 | 0 | 3 | +7.41 (only 3 games) (n=3 v 11) | +1.33 (only 3 games) | 3: +6.61 (only 3 games) | 1 | none | 6-12, 0 push, 0 void, -4.84u |
| At most 1 flag a game | 12 | 12 | 0 | 3 | +7.62 (only 3 games) (n=3 v 10) | +1.33 (only 3 games) | 0: none | 0 | none | 3-9, 0 push, 0 void, -5.82u |
| At most 3 flags a game | 14 | 12 | 0 | 3 | +7.62 (only 3 games) (n=3 v 10) | +1.33 (only 3 games) | 0: none | 0 | none | 5-9, 0 push, 0 void, -3.30u |
| At most 5 flags a game | 14 | 12 | 0 | 3 | +7.62 (only 3 games) (n=3 v 10) | +1.33 (only 3 games) | 0: none | 0 | none | 5-9, 0 push, 0 void, -3.30u |


## The R1 flags in detail

Sportsbooks' line at the close, flags with no close or a moved line: same line, a venue missing: 2, no read: 11, against the side: 1. Old closes that needed the ladder: 0. Outside closes by venue: pinn: 1, kalshi+prophetx+bettoredge: 1, prophetx: 1.

Public trades 1-5 minutes after the flag: 4 of 14 flags had someone buying that side, 3 at our price or less. No trade does not mean the price was gone.

Injury status changed near the flag (player or a QB, RB, WR or TE teammate): yes 5, no 2, unknown 7.

Engine B-1.1 forecast available for 5 flags: liked 2 (0-2, 0 push, 0 void, -2.00u), not liked 3 (1-2, 0 push, 0 void, -0.99u).

## Fair-price recipes against outcomes

**DraftKings and FanDuel share a line:** 1960 props, 79 games.

| Recipe | House-cut method | Venues | Log loss | Minus R1 [95%] |
|---|---|---|---|---|
| R1 | prop | dk+fd+pinn | 0.68389 |  |
| R2 | prop | dk | 0.68424 | +0.00035 [-0.00023, +0.00092] |
| R3 | prop | dk+fd | 0.68389 | -0.00000 [-0.00009, +0.00008] |
| R5 | power | dk+fd+pinn | 0.68346 | -0.00043 [-0.00081, -0.00005] |
| R6 | prop | dk+fd+pinn | 0.68381 | -0.00008 [-0.00021, +0.00005] |
| R7 | additive | dk+fd+pinn | 0.68360 | -0.00029 [-0.00053, -0.00005] |
| R8 | shin | dk+fd+pinn | 0.68360 | -0.00029 [-0.00053, -0.00005] |
| R9 | odds_ratio | dk+fd+pinn | 0.68358 | -0.00031 [-0.00057, -0.00005] |
| R10 | probit | dk+fd+pinn | 0.68359 | -0.00031 [-0.00057, -0.00005] |

**DraftKings, FanDuel and Pinnacle share a line:** 679 props, 44 games.

| Recipe | House-cut method | Venues | Log loss | Minus R1 [95%] |
|---|---|---|---|---|
| R1 | prop | dk+fd+pinn | 0.68885 |  |
| R2 | prop | dk | 0.68932 | +0.00047 [-0.00088, +0.00169] |
| R3 | prop | dk+fd | 0.68899 | +0.00014 [-0.00038, +0.00063] |
| R4 | prop | pinn | 0.68881 | -0.00005 [-0.00103, +0.00098] |
| R5 | power | dk+fd+pinn | 0.68891 | +0.00006 [-0.00066, +0.00076] |
| R6 | prop | dk+fd+pinn | 0.68880 | -0.00006 [-0.00029, +0.00019] |
| R7 | additive | dk+fd+pinn | 0.68888 | +0.00003 [-0.00044, +0.00048] |
| R8 | shin | dk+fd+pinn | 0.68888 | +0.00003 [-0.00044, +0.00048] |
| R9 | odds_ratio | dk+fd+pinn | 0.68889 | +0.00003 [-0.00047, +0.00052] |
| R10 | probit | dk+fd+pinn | 0.68889 | +0.00003 [-0.00046, +0.00051] |


## Maker Part B: our own resting offers (R1 fair price)

One 10-contract offer ($10 of payout) per player, market, side and game. A fill needs 10 contracts traded strictly below our price. Prices are rounded down to a price level seen in Novig's saved books, because Novig accepts only set levels (the amendment said a tenth of a cent).

| Offer | Offers | Filled | Fill rate | Filled if trades at our price count | Games with a fill | Profit on fills, c per $1 contract [95%] | Move to close, c [95%] | Move to balanced close, c [95%] | Unfilled offers, profit had they filled, c [95%] |
|---|---|---|---|---|---|---|---|---|---|
| 2c, 30 min | 161 | 21 | 13% | 37 | 13 | +10.64 [-11.80, +32.54] | -0.25 [-1.37, +1.04] | -0.32 [-1.34, +0.67] | -5.18 [-13.14, +2.94] |
| 2c, 2 h | 161 | 59 | 37% | 78 | 23 | -2.99 [-15.54, +12.49] | +0.10 [-0.47, +0.65] | +0.06 [-0.64, +0.66] | -3.17 [-10.83, +4.05] |
| 2c, to 10 min before | 161 | 99 | 61% | 117 | 23 | -4.16 [-14.16, +6.67] | -0.01 [-0.40, +0.37] | -0.15 [-0.76, +0.36] | -1.39 [-12.06, +9.03] |
| 3c, 30 min | 43 | 3 | 7% | 6 | 3 | -8.50 (only 3 games) | -3.40 (only 2 games) | none | -3.56 [-17.43, +9.91] |
| 3c, 2 h | 43 | 9 | 21% | 15 | 8 | -0.22 (only 8 games) | -0.61 (only 5 games) | -0.26 (only 4 games) | -4.88 [-21.70, +9.09] |
| 3c, to 10 min before | 43 | 18 | 42% | 28 | 12 | +4.03 [-20.42, +20.70] | -0.23 (only 8 games) | -0.61 (only 7 games) | -9.62 [-25.63, +5.93] |
| 5c, 30 min | 4 | 1 | 25% | 1 | 1 | none | none | none | -9.33 (only 3 games) |
| 5c, 2 h | 4 | 1 | 25% | 1 | 1 | none | none | none | -9.33 (only 3 games) |
| 5c, to 10 min before | 4 | 2 | 50% | 2 | 2 | -40.25 (only 2 games) | none | none | +8.25 (only 2 games) |


## What a full 2027 season could detect

Assumes every one of 272 games gives as many props as a game did here. 80% power, one-sided 0.05/4 (the strictest Holm step).

| Test | Games here | Standard error here | With 272 games | Smallest effect found 80% of the time |
|---|---|---|---|---|
| G1 slope | 18 | 0.088 | 0.023 | 0.07 |
| G2 weight | 26 | 2.700 | 0.835 | 2.57 |
| T1, % | 3 | too few games to say |  |  |


## Inputs

Player-market-games read: kalshi 2745, prophetx 3080, bettoredge 2423, dk 3125, fd 2652, pinn 1352. Novig lines: 17976; Novig books: 41707.
