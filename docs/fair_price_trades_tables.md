# Fair-price test with Novig's public trades, 2026 weeks 10-15

Written by `scripts/fair_price_trades.py`. Rules: Amendment 2 in [fair_price_preregistration.md](fair_price_preregistration.md). **Exploratory, a second look at used weeks: nothing here is a result.** Ranges are 95%, resampling games.

Pregame bets matched to a prop: 557,601. Moments with a Novig price (both sides bet within 15 minutes, screen passed): 233,991.

## G1 and G2, every recipe

G1: Novig's move per 1 point of gap; above zero = Novig moves toward the sportsbooks. The last G1 column counts Novig's first price twice and is shown only to size that flaw. G2: weight on the fair price; 0 = Novig's price is enough, 1 = the fair price is enough. Log loss: below zero = the fair price predicts better.

| Recipe | House cut | Venues | G1 props | Games | G1 slope [95%] | Flawed G1 [95%] | G2 props | Games | G2 weight [95%] | Log loss, fair minus Novig [95%] |
|---|---|---|---|---|---|---|---|---|---|---|
| R1 | prop | dk+fd+pinn | 250 | 50 | +0.03 [-0.20, +0.14] | +0.35 [-0.22, +0.70] | 442 | 59 | -1.43 [-4.09, +1.03] | +0.00243 [-0.00065, +0.00587] |
| R2 | prop | dk | 371 | 56 | -0.03 [-0.14, +0.11] | +0.01 [-0.14, +0.18] | 681 | 63 | +0.69 [-1.05, +2.37] | -0.00037 [-0.00374, +0.00296] |
| R3 | prop | dk+fd | 190 | 49 | -0.09 [-0.24, +0.07] | -0.13 [-0.32, +0.08] | 336 | 57 | -1.23 [-4.08, +1.60] | +0.00267 [-0.00169, +0.00721] |
| R4 | prop | pinn | 189 | 18 | +0.14 [-0.06, +0.26] | +0.62 [+0.10, +0.90] | 345 | 19 | -2.94 [-6.95, +0.83] | +0.00262 [-0.00023, +0.00584] |
| R5 | power | dk+fd+pinn | 250 | 50 | +0.03 [-0.19, +0.14] | +0.35 [-0.21, +0.67] | 442 | 59 | -1.54 [-4.19, +0.98] | +0.00258 [-0.00059, +0.00607] |
| R6 | prop | dk+fd+pinn | 250 | 50 | +0.03 [-0.20, +0.14] | +0.37 [-0.22, +0.71] | 442 | 59 | -1.49 [-4.27, +1.13] | +0.00241 [-0.00074, +0.00588] |
| R7 | additive | dk+fd+pinn | 250 | 50 | +0.03 [-0.19, +0.14] | +0.35 [-0.22, +0.68] | 442 | 59 | -1.53 [-4.20, +0.97] | +0.00252 [-0.00057, +0.00597] |
| R8 | shin | dk+fd+pinn | 250 | 50 | +0.03 [-0.19, +0.14] | +0.35 [-0.22, +0.68] | 442 | 59 | -1.53 [-4.20, +0.97] | +0.00252 [-0.00057, +0.00597] |
| R9 | odds_ratio | dk+fd+pinn | 250 | 50 | +0.03 [-0.19, +0.14] | +0.35 [-0.22, +0.68] | 442 | 59 | -1.53 [-4.19, +0.97] | +0.00252 [-0.00058, +0.00598] |
| R10 | probit | dk+fd+pinn | 250 | 50 | +0.03 [-0.19, +0.14] | +0.35 [-0.22, +0.68] | 442 | 59 | -1.53 [-4.19, +0.97] | +0.00252 [-0.00058, +0.00598] |


Gap on G1 props: standard deviation 2.23 points, mean +0.14 (over). Median time from the gap to the last price: 2.1 hours.

| R1 split | G1 props | G1 slope [95%] | G2 props | G2 weight [95%] |
|---|---|---|---|---|
| week 10 | 42 | -0.12 [-0.37, +0.12] | 78 | -5.31 [-10.55, -1.26] |
| week 11 | 136 | +0.13 [-0.16, +0.21] | 225 | -1.00 [-4.86, +2.05] |
| week 12 | 1 | none | 2 | none |
| week 13 | 17 | none | 20 | none |
| week 14 | 41 | -0.38 [-0.76, -0.02] | 72 | -0.39 [-8.12, +7.07] |
| week 15 | 13 | -0.08 (only 7 games) | 45 | +0.41 [-6.20, +7.76] |
| market pass_att | 3 | none | 4 | none |
| market pass_yds | 7 | +0.26 (only 6 games) | 18 | +4.73 [-11.70, +33.76] |
| market rec | 156 | +0.03 [-0.24, +0.15] | 254 | -2.48 [-5.76, +0.65] |
| market rec_yds | 49 | -0.37 [-0.72, +0.05] | 101 | +0.07 [-5.55, +5.42] |
| market rush_yds | 35 | +0.33 [-0.34, +1.00] | 65 | +0.59 [-10.56, +7.74] |


## How fast a gap closes (R1)

The first price's noise enters every line here, so part of the closing is only noise fading.

Half-life from the exponential fit: 9.0 hours (95% 4.7 to 122.6, 300 game draws; inf = no closing found); 225 pairs from 28 games, so this cannot be estimated yet. Share of a gap left at once: 0.83.

| Time apart | Pairs | Games | Gap left per 1 of gap [95%] | Novig's move per 1 of gap [95%] | Sportsbooks' move per 1 of gap [95%] |
|---|---|---|---|---|---|
| 0-1 h | 35 | 12 | +0.90 [+0.60, +1.33] | -0.15 [-0.42, +0.02] | -0.25 [-0.42, -0.04] |
| 1-3 h | 99 | 23 | +0.66 [+0.56, +0.81] | +0.12 [-0.16, +0.36] | -0.21 [-0.42, -0.05] |
| 3-6 h | 63 | 13 | +0.69 [+0.52, +0.93] | +0.10 [-0.41, +0.36] | -0.21 [-0.56, -0.05] |
| 6-12 h | 17 | 5 | +0.33 (only 5 games) | +0.31 (only 5 games) | -0.36 (only 5 games) |
| 12-24 h | 3 | 2 | none | none | none |
| over 24 h | 8 | 5 | -0.05 (only 5 games) | +0.93 (only 5 games) | -0.11 (only 5 games) |


## Flags by recipe

| Rule | Flags | Games | Set aside | Outside close | New T1: flags minus similar unflagged sides, % [95%] | CLV against outside close, % | Old T1 (close, CLV %) | T2 sides | T2, points [95%] | Record | CLV against Novig's own later close, % [95%] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 (prop) | 71 | 39 | 2 | 18 | +0.33 [-2.80, +2.72] (n=17 v 51) | -0.81 [-3.88, +1.57] | 7: +2.22 (only 3 games) | 6 | -0.87 (only 3 games) | 31-40, 0 push, 0 void, -4.20u | 47: -2.79 [-5.04, -0.88] |
| R2 (prop) | 162 | 52 | 1 | 73 | +1.57 [+0.74, +2.59] (n=69 v 252) | -0.81 [-1.55, -0.12] | 10: +3.76 (only 5 games) | 7 | -1.10 (only 5 games) | 79-82, 0 push, 1 void, +6.95u | 95: -1.84 [-3.09, -0.61] |
| R3 (prop) | 59 | 37 | 1 | 23 | +1.65 [-1.30, +4.43] (n=22 v 136) | -0.77 [-3.17, +1.12] | 3: +0.81 (only 3 games) | 3 | -3.72 (only 3 games) | 25-34, 0 push, 0 void, -4.36u | 40: -3.29 [-5.42, -1.49] |
| R4 (prop) | 51 | 15 | 1 | 3 | +3.05 (only 1 game) (n=3 v 2) | none | 31: +2.01 (only 9 games) | 29 | -0.16 (only 9 games) | 22-29, 0 push, 0 void, -5.18u | 32: -0.15 [-1.45, +1.63] |
| R5 (power) | 66 | 35 | 2 | 18 | -0.41 [-4.66, +2.02] (n=17 v 66) | -1.57 [-4.88, +0.97] | 7: +2.09 (only 4 games) | 5 | -1.66 (only 3 games) | 28-38, 0 push, 0 void, -8.38u | 46: -2.89 [-4.93, -1.07] |
| R6 (prop) | 70 | 40 | 1 | 17 | +0.22 [-2.67, +2.76] (n=16 v 53) | -0.74 [-3.67, +1.69] | 6: +2.00 (only 3 games) | 5 | -1.56 (only 3 games) | 30-40, 0 push, 0 void, -5.11u | 46: -3.06 [-5.26, -1.19] |
| R7 (additive) | 70 | 37 | 2 | 20 | -0.11 [-3.38, +2.15] (n=19 v 76) | -1.40 [-4.36, +0.97] | 7: +2.06 (only 4 games) | 5 | -1.62 (only 3 games) | 29-41, 0 push, 0 void, -8.47u | 48: -2.92 [-4.98, -1.10] |
| R8 (shin) | 70 | 37 | 2 | 20 | -0.11 [-3.38, +2.15] (n=19 v 76) | -1.40 [-4.36, +0.97] | 7: +2.06 (only 4 games) | 5 | -1.62 (only 3 games) | 29-41, 0 push, 0 void, -8.47u | 48: -2.92 [-4.98, -1.10] |
| R9 (odds_ratio) | 69 | 37 | 2 | 19 | -0.37 [-4.11, +1.98] (n=18 v 76) | -1.62 [-4.68, +0.89] | 7: +2.07 (only 4 games) | 5 | -1.63 (only 3 games) | 29-40, 0 push, 0 void, -7.47u | 47: -3.00 [-5.03, -1.18] |
| R10 (probit) | 69 | 37 | 2 | 19 | -0.37 [-4.11, +1.98] (n=18 v 76) | -1.62 [-4.68, +0.89] | 7: +2.07 (only 4 games) | 5 | -1.63 (only 3 games) | 29-40, 0 push, 0 void, -7.47u | 47: -3.00 [-5.03, -1.18] |
| R11 (worst) | 60 | 34 | 2 | 16 | +0.06 [-3.47, +2.58] (n=15 v 42) | -0.88 [-4.08, +1.59] | 6: +2.00 (only 3 games) | 5 | -1.47 (only 3 games) | 25-35, 0 push, 0 void, -7.49u | 41: -2.96 [-5.31, -0.96] |


## Variants of R1

| Rule | Flags | Games | Set aside | Outside close | New T1: flags minus similar unflagged sides, % [95%] | CLV against outside close, % | Old T1 (close, CLV %) | T2 sides | T2, points [95%] | Record | CLV against Novig's own later close, % [95%] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Only bets of $5 or more | 64 | 37 | 1 | 16 | +0.05 [-3.67, +2.26] (n=15 v 31) | -0.46 [-3.63, +1.85] | 5: +2.18 (only 2 games) | 4 | -1.35 (only 2 games) | 26-38, 0 push, 0 void, -7.84u | 39: -3.04 [-5.26, -1.22] |
| Closing window 60 min | 71 | 39 | 2 | 30 | +1.45 [-0.44, +3.41] (n=29 v 163) | -0.71 [-2.67, +0.76] | 21: +2.96 [+1.32, +4.27] | 20 | -0.84 [-3.50, +1.16] | 31-40, 0 push, 0 void, -4.20u | 51: -2.89 [-4.99, -1.02] |
| Threshold 2% | 111 | 47 | 2 | 27 | +0.51 [-2.98, +2.17] (n=20 v 78) | -0.97 [-3.27, +0.88] | 8: +2.25 (only 3 games) | 7 | -0.68 (only 3 games) | 44-67, 0 push, 0 void, -17.08u | 76: -2.68 [-4.29, -1.27] |
| Threshold 5% | 29 | 21 | 2 | 6 | +2.11 (only 5 games) (n=5 v 31) | +0.34 (only 6 games) | 2: +1.64 (only 2 games) | 2 | -3.81 (only 2 games) | 9-20, 0 push, 0 void, -8.88u | 21: -2.03 [-5.17, +1.20] |
| Freshness 5 min | 23 | 14 | 0 | 10 | +2.45 (only 7 games) (n=10 v 42) | +0.59 (only 7 games) | 4: +1.43 (only 2 games) | 3 | -2.63 (only 2 games) | 15-8, 0 push, 0 void, +7.79u | 17: -2.72 [-7.43, +0.62] |
| Freshness 30 min | 125 | 48 | 2 | 33 | -0.64 [-2.65, +0.75] (n=31 v 58) | -1.98 [-3.89, -0.34] | 8: +0.45 (only 3 games) | 7 | -2.53 (only 3 games) | 51-74, 0 push, 0 void, -15.79u | 76: -3.33 [-4.68, -2.03] |
| At most 1 flag a game | 39 | 39 | 0 | 9 | -1.36 (only 8 games) (n=8 v 35) | -2.63 (only 9 games) | 3: -0.05 (only 3 games) | 3 | -4.13 (only 3 games) | 18-21, 0 push, 0 void, +0.16u | 22: -4.05 [-7.32, -0.68] |
| At most 3 flags a game | 68 | 39 | 0 | 16 | -0.02 [-2.81, +2.42] (n=15 v 51) | -1.37 [-3.88, +1.04] | 5: +1.49 (only 3 games) | 4 | -2.47 (only 3 games) | 30-38, 0 push, 0 void, -3.27u | 44: -3.17 [-5.29, -1.24] |
| At most 5 flags a game | 71 | 39 | 0 | 18 | +0.33 [-2.80, +2.72] (n=17 v 51) | -0.81 [-3.88, +1.57] | 7: +2.22 (only 3 games) | 6 | -0.87 (only 3 games) | 31-40, 0 push, 0 void, -4.20u | 47: -2.79 [-5.04, -0.88] |


## R1 split

| Rule | Flags | Games | Set aside | Outside close | New T1: flags minus similar unflagged sides, % [95%] | CLV against outside close, % | Old T1 (close, CLV %) | T2 sides | T2, points [95%] | Record | CLV against Novig's own later close, % [95%] |
|---|---|---|---|---|---|---|---|---|---|---|---|
| week: 10 | 14 | 10 | 0 | 2 | +0.69 (only 1 game) (n=2 v 3) | none | 1: none | 1 | none | 4-10, 0 push, 0 void, -4.14u | 8: -2.95 (only 6 games) |
| week: 11 | 33 | 12 | 0 | 11 | +1.13 (only 7 games) (n=11 v 27) | +0.98 (only 7 games) | 6: +2.41 (only 2 games) | 5 | -0.57 (only 2 games) | 13-20, 0 push, 0 void, -6.06u | 24: -1.08 [-4.57, +1.51] |
| week: 13 | 2 | 1 | 0 | 0 | none | none | 0: none | 0 | none | 2-0, 0 push, 0 void, +2.06u | 2: none |
| week: 14 | 12 | 9 | 0 | 4 | -1.29 (only 2 games) (n=3 v 20) | -4.12 (only 3 games) | 0: none | 0 | none | 7-5, 0 push, 0 void, +3.44u | 9: -7.13 (only 7 games) |
| week: 15 | 10 | 7 | 0 | 1 | -4.32 (only 1 game) (n=1 v 1) | none | 0: none | 0 | none | 5-5, 0 push, 0 void, +0.51u | 4: -4.82 (only 2 games) |
| market: pass_yds | 5 | 5 | 0 | 3 | -2.34 (only 3 games) (n=3 v 1) | -0.28 (only 3 games) | 1: none | 1 | none | 3-2, 0 push, 0 void, +1.22u | 2: -0.62 (only 2 games) |
| market: rec | 48 | 33 | 0 | 12 | +0.48 (only 9 games) (n=11 v 44) | -1.95 [-4.33, +0.98] | 3: +0.28 (only 3 games) | 3 | -3.71 (only 3 games) | 18-30, 0 push, 0 void, -8.27u | 37: -3.16 [-5.59, -0.98] |
| market: rec_yds | 12 | 10 | 0 | 3 | +2.45 (only 1 game) (n=3 v 6) | none | 3: none | 2 | none | 7-5, 0 push, 0 void, +2.57u | 5: +1.38 (only 4 games) |
| market: rush_yds | 6 | 6 | 0 | 0 | none | none | 0: none | 0 | none | 3-3, 0 push, 0 void, +0.28u | 3: -6.69 (only 3 games) |
| side: over | 42 | 28 | 0 | 12 | +2.99 (only 6 games) (n=9 v 23) | +0.48 (only 8 games) | 5: +3.29 (only 2 games) | 4 | +0.99 (only 2 games) | 20-22, 0 push, 0 void, +2.61u | 28: -0.47 [-2.58, +1.49] |
| side: under | 29 | 21 | 0 | 6 | -2.22 (only 6 games) (n=6 v 20) | -3.40 (only 6 games) | 2: -0.45 (only 2 games) | 2 | -4.58 (only 2 games) | 11-18, 0 push, 0 void, -6.81u | 19: -6.21 [-9.50, -3.29] |
| time: 3+ hours before | 14 | 8 | 0 | 4 | +1.21 (only 2 games) (n=4 v 26) | +0.93 (only 2 games) | 3: none | 2 | none | 5-9, 0 push, 0 void, -3.48u | 9: -0.31 (only 5 games) |
| time: under 3 hours | 57 | 38 | 0 | 14 | +0.06 [-2.85, +3.08] (n=13 v 51) | -1.31 [-3.82, +1.48] | 4: +1.35 (only 3 games) | 4 | -2.25 (only 3 games) | 26-31, 0 push, 0 void, -0.72u | 38: -3.38 [-5.57, -1.58] |


## Our own maker offers on the larger set (R1 fair price)

One 10-contract offer ($10 of payout) per player, market, side and game, placed at the first sportsbook read with a fair price. A fill needs 10 contracts traded strictly below our price.

| Offer | Offers | Filled | Fill rate | Filled if trades at our price count | Games with a fill | Profit on fills, c per $1 contract [95%] | Move to close, c [95%] | Move to balanced close, c [95%] | Unfilled offers, profit had they filled, c [95%] |
|---|---|---|---|---|---|---|---|---|---|
| 2c, 30 min | 4421 | 51 | 1% | 74 | 31 | -3.42 [-22.48, +11.76] | -0.51 [-1.69, +0.57] | -0.23 [-1.70, +1.13] | +2.32 [+2.11, +2.52] |
| 2c, 2 h | 4421 | 158 | 4% | 217 | 53 | +2.43 [-8.72, +12.00] | -0.40 [-1.23, +0.30] | -0.01 [-1.06, +0.87] | +2.25 [+1.83, +2.60] |
| 2c, to 10 min before | 4421 | 1840 | 42% | 2117 | 77 | -2.03 [-4.29, +0.27] | -0.31 [-0.52, -0.11] | -0.23 [-0.50, +0.03] | +5.34 [+3.68, +6.98] |
| 3c, 30 min | 4439 | 20 | 0% | 39 | 17 | -12.45 [-37.29, +12.60] | +0.43 [-1.67, +2.69] | +1.92 (only 5 games) | +3.32 [+3.17, +3.45] |
| 3c, 2 h | 4439 | 76 | 2% | 115 | 40 | -2.93 [-15.13, +7.74] | -0.50 [-1.98, +0.91] | -0.01 [-1.89, +1.71] | +3.35 [+3.14, +3.57] |
| 3c, to 10 min before | 4439 | 1274 | 29% | 1551 | 77 | -3.45 [-6.42, -0.52] | -0.34 [-0.62, -0.08] | -0.30 [-0.64, +0.03] | +5.96 [+4.75, +7.22] |
| 5c, 30 min | 4446 | 3 | 0% | 4 | 2 | +21.83 (only 2 games) | none | none | +5.20 [+5.14, +5.26] |
| 5c, 2 h | 4446 | 19 | 0% | 30 | 15 | +2.42 [-18.60, +23.72] | +0.79 [-2.23, +3.52] | -0.77 (only 8 games) | +5.22 [+5.12, +5.33] |
| 5c, to 10 min before | 4446 | 648 | 15% | 776 | 77 | -3.90 [-8.21, +0.33] | -0.25 [-0.67, +0.15] | -0.32 [-0.88, +0.22] | +6.77 [+6.03, +7.59] |


## What a full 2027 season could detect

Assumes each of 272 games gives as many props as a game did here. 80% power, one-sided 0.05/4.

| Test | Games here | Standard error here | With 272 games | Smallest effect found 80% of the time |
|---|---|---|---|---|
| G1 slope | 50 | 0.090 | 0.039 | 0.12 |
| G2 weight | 59 | 1.301 | 0.606 | 1.87 |
| T1, % | 11 | 1.401 | 0.282 | 0.87 |
| T2, points | 3 | too few games to say |  |  |

