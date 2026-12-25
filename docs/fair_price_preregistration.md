# Fair-price edge test: pre-registration (2026-12-22)

Approved by Will on 2026-12-22: save these rules, then explore 2026 weeks 10-15. A fair price needs two sources.
Nothing is judged before the 2027 regular season. No pick list: this records nothing going forward. Recording flagged
sides in 2027 needs a new CLAUDE.md exception first. No orders.

Question: when Novig's price on a player prop is out of line with a fair price built from other venues, who turns out
to be right? No model of ours is needed for that. Engine B-1.1 is then tried as a filter.

## What had been looked at when this file was written

- Counts from saved prices for weeks 10-15: matched props by venue, how many had quotes near kickoff, median house cut,
  and how many Novig sides a 3% rule would flag (49 with two sources, 129 with one, from a subset of the quote files).
- The spread of closing-line values in the Outliers records (a different flagging rule), for the power figure.
- A regrade of the Props mix record for a question about void rules.
- Other trackers and tests have seen outcomes from these weeks (Test M, D1/D2, K vs Mo among them). Their rules do
  not change.
- No closing price or outcome had been read for this question.

## Data

- **Explore season:** 2026 weeks 10-15, saved prices only. No Novig prop books were saved in week 12.
- **Markets:** passing yards, rushing yards, receiving yards, receptions, passing attempts, rushing attempts.
- **Kickoff and week:** the nflverse schedule.
- **DraftKings and FanDuel:** `data/live/parlay/` (read time = file stamp, full-game two-sided rows) and
  `data/live/close/books_2026.csv`.
- **Pinnacle:** `data/live/close/pinnacle_runs_2026.csv`, `pinnacle_2026.csv`, `data/pinnacle/radar/tidy/specials.csv.gz`.
- **Novig:** `data/live/novig_books/` (read time = the book's fetch time; matched with `engine.contracts`, fresh by
  `engine.quotes.fresh`, both sides fillable for $10 of payout, fee from the market's own fee record).
- Quotes at or after kickoff are dropped. Quotes with a house cut of 10% or more, or below -2%, are dropped.
  If a venue has several prices for one line at one read time, their fair probabilities are averaged.

## The rule

- **Venue bet:** Novig.
- **A venue's price for a Novig book** is its latest read of that player and market at or before the book's time and no
  more than 15 minutes before it. If that read does not carry the same line, the venue is absent. Lines are never
  converted.
- **Fair price:** the mean of the venues' fair probabilities (house cut removed in proportion), from DraftKings,
  FanDuel and Pinnacle, at least two of them. Novig never helps set it.
- **Edge** = fair probability of the side / Novig all-in cost per $1 of payout - 1.
- **Flag:** edge of 3% or more. One record per game, player, market and side (over or under), at the first time it
  reaches 3%. If that first edge is over 14%, the side is set aside and reported separately, and is not flagged later.

## Measures

- **Close:** for each venue used in the flag, its latest read of that player and market that is 30 minutes or less
  before kickoff and after the flagged Novig book. It must carry the flagged line. A side has a close only if every
  venue used at the flag has one. Novig's close is its latest book for that line in the same window.
- **Closing-line value (CLV):** close fair probability of the side / Novig all-in cost at the flag - 1.
- **T1, price beaten:** mean CLV is above zero.
- **T2, who was right:** reference move = reference fair at the flag - reference fair at the close (positive means it
  moved toward Novig). Novig move = Novig no-vig at the close - Novig no-vig at the flag (positive means it moved toward
  the reference). T2 is mean(Novig move - reference move) above zero. Sides without a Novig close are left out of T2
  and counted.
- **T3, model filter:** a side is "liked" when Engine B-1.1's saved forecast gives it a probability (pushes left out)
  above the Novig all-in cost. T3 is: mean CLV of liked sides minus mean CLV of the rest is above zero. Sides with no
  forecast are left out and counted. The saved forecasts cover weeks 11-14 and were built after the games from inputs
  saved before kickoff.
- **Grading (reported, not judged):** nflverse 2026 player stats. No stat row but offensive snaps = 0. No offensive
  snap = void. Pushes and voids are dropped from units.

## Explore: every fair-price recipe tried

R1 is the default. All recipes below are run and reported, and any recipe added later is logged the same way.

| Recipe | Fair price |
|---|---|
| R1 | mean of DraftKings, FanDuel, Pinnacle; at least two |
| R2 | DraftKings alone (benchmark) |
| R3 | DraftKings and FanDuel only (sportsbooks only) |
| R4 | Pinnacle alone (benchmark) |
| R5 | R1 with the house cut removed by the power method |
| R6 | R1 venues weighted by (1 / house cut, floored at 1%) x 0.5^(quote age in minutes / 10) |

- **How a recipe wins:** log loss against the outcome, on the same props for both recipes. Each player, market and game
  counts once, at the latest moment before kickoff where DraftKings and FanDuel have the same line within 15 minutes
  (for recipes using Pinnacle alone or in the comparison of all three, where all three do). A recipe replaces R1 only
  if the 95% interval (weeks as blocks) of its log loss minus R1's is entirely below zero. R2 and R4 cannot win,
  because a fair price needs two sources.
- **Reported only, they do not change the rule:** freshness windows of 5, 30 and 60 minutes instead of 15; requiring
  each reference probability to be between 35% and 65%; thresholds of 2% and 5%; Novig's own no-vig log loss on the
  same props; how well each recipe predicts the closing fair price; T1, T2 and T3 values on these weeks.
- **Props lagging the game line (reported only):** Novig's main spread and total (the point where the no-vig price is
  50%, interpolated between strikes) give each team's implied points. For consecutive saved times of one game, compare
  the change in a team's implied points from the first to the second time with the change in its players' DraftKings
  passing, rushing and receiving yards and receptions from the first to the second time and from the second to the third.

Nothing found while exploring is a result. It is a candidate for the confirmation below.

## Confirmation (planned; frozen by a dated amendment before 2027 week 1)

- **Sample:** 2027 regular season, weeks 1-18, judged once. Weeks 16-18 of 2026 are a practice run of collection and
  are not judged.
- **Tests:** T1, T2, T3 as above, one-sided, one Holm correction at 0.05 over the three. p-values come from 10,000
  bootstrap resamples of whole weeks (seed 0).
- **Verdict:** an edge only if T1 and T2 both pass. T3 is a separate claim.
- **Minimum:** 200 flagged sides from at least 10 weeks. If more than a third of flagged sides have no close, the
  verdict is "cannot be judged".
- **Power (planning figure):** at 80% power and a one-sided 0.05/3, about 200 flags detect a mean CLV of +1%, 800
  detect +0.5% and 50 detect +2%. This borrows the spread of CLV (standard deviation 0.0425, design effect 1.25) from
  151 Outliers records, a different flagging rule. T2 and T3 have no power figure yet; the explore step gives their
  spread.
- **Reported, not judged:** wins, losses and units; flags 3 or more hours before kickoff against later ones; whether
  the price was still there a few minutes later; Engine A-1.0, TabPFN and Props mix as filters; flags with no close,
  split by which way the reference line moved.
- **Needed before 2027:** a fresh reviewer for the frozen rules and code, a CLAUDE.md exception for recording, and an
  early and a late price read for each game window.


---

# Amendment 1 (2026-12-22): rule changes and a rerun of the explore step

Approved by Will on 2026-12-22 ("Make all changes"), after the expert review and his house-cut list (proportional, additive,
power, Shin). Committed before the rerun. The text above is kept as it was; where the two differ, this amendment applies.

**What had been seen:** every table of the first explore run (its numbers are withdrawn), the review's checks
(`scripts/fair_price_review.py`), the ladder counts, the house-cut comparison on prices, and Part A of the maker test.
Weeks 10-15 are therefore well used. Everything below stays exploratory. Weeks 16-18 of 2026 are added as explore weeks when
they are complete. Only 2027 can confirm anything.

## Prices
1. **Real price age.** A ParlayAPI price (DraftKings, FanDuel) is timed by its own `last_update`, not by our download. The
   15-minute rule and the closing window use that time. `books_2026.csv` saved no such time, so its rows are left out, and put back in
   one sensitivity row.
2. **One fee.** Every week uses Novig's pregame fee in force since December 1: 0.03 x P x (1-P) per $1 contract, on the average
   fill price. Variant: the fee in force at the time.
3. **Novig's line ladder.** Novig prices several lines per player. When a sportsbook has a different line, its fair chance can be
   moved to our line with the ladder: logit fair(L) = logit fair(L0) + logit Novig(L) - logit Novig(L0), both from the same Novig
   snapshot (book times within 15 minutes of each other), and only up to a 10-point shift in chance. Used for (a) closing prices after the
   line moved, in the default, and (b) a variant fair price, R1-ladder, where the sources may sit on different lines. It uses the shape of
   Novig's prices, so it is reported apart from same-line results.

## House-cut methods
R1 (proportional) and R5 (power) stay. Added, each with the R1 venues: **R7** additive, **R8** Shin, **R9** odds ratio, **R10** probit.
**R11** worst case takes, for each side, the lowest of the six fair chances; it can set flags but has no single fair price, so it has no log
loss. On two-way prices R7 and R8 are the same number; both are listed because both were asked for. How a recipe wins is unchanged,
except that games, not weeks, are resampled (six weeks are too few blocks).

## Tests
- **G1, main:** does the gap predict Novig's next move? For each player, market and game: the first Novig book with a fair price and the last
  later pregame Novig book on the same line, at least 10 minutes later. Gap = fair - Novig no-vig, in chance of the over. G1 is the slope of Novig's move on the gap;
  above zero means Novig moves toward the sportsbooks. The mirror slope (the sportsbooks' move on the gap, where they still have a price) is reported beside it. If
  several lines qualify, the one closest to 50% at the first book is used.
- **G2, second:** does the fair price add to Novig's own price in predicting results? One row per player, market and game, at the last Novig book
  with a fair price (line closest to 50%). Logistic regression of the over on logit(fair) - logit(Novig) with logit(Novig) as a fixed offset, no intercept. The
  coefficient is the weight on the fair price: 0 = Novig is enough, 1 = the fair price is enough. Pushes and voids are left out.
- **T1, changed:** the close is taken from venues that did not create the flag: Kalshi, ProphetX, BettorEdge (`data/live/openmarkets/`, house cut removed in
  proportion, same screen), and any of DraftKings, FanDuel and Pinnacle not used in the flag. Latest read in the last 30 minutes before kickoff and after the flag; at
  least one. T1 is the mean closing-line value of flags minus that of comparable unflagged sides (same week and market, Novig price in the same 10-cent band, at the
  same rule but with an edge below 3%). The old T1 is still reported.
- **T2** unchanged. **T3** is judged only if T1 and T2 both pass.
- **Judging in 2027 (to be frozen with the power figures):** Holm over G1, G2, T1, T2 at 0.05, using one-sided t-tests on weekly totals for T1 and T2 and game-resampled
  p-values for G1 and G2.

## Also reported
- **Speed of the gap closing:** for all pairs of matched times of one line, the slope of the later gap on the earlier gap by time apart (under 1 h, 1-3, 3-6, 6-12, 12-24, over 24 h) and the half-life
  from an exponential fit, with how much each side moved.
- **Flags per game:** T1, T2 and the record with at most 1, 3 or 5 flags a game, first in time.
- **Line gone at the close:** how far the sportsbooks' line moved, toward or away from the flagged side.
- **Was the bet there?** From Novig's public trades: within 1-5 minutes after the flag, did anyone buy that side at our price or less?
- **Injury news:** a flag is tagged when ESPN's saved injury status of the player, or of a teammate at QB, RB, WR or TE, differs between the last snapshot more than 6 hours before
  the flag (or the latest one before it) and the first snapshot after it.

## Fee changes during a season
G1 and G2 use prices without fees, so a fee change does not touch them. Flags use the fee in the market's own record at that moment, and T1 is also reported
at the fee in force in week 1. A fee change never restarts or re-tunes the test.

## Maker Part B, settled details (docs/maker_preregistration.md)
- Fair price: R1 with real price ages. One offer per player, market, side and game for each edge: at the first Novig book that qualifies, on the line closest to 50%.
- The offer is the fair chance minus 2, 3 or 5 cents, rounded down to a tenth of a cent, and must be at least the best bid already resting on that side.
- It rests for 30 minutes, 2 hours, or until 10 minutes before kickoff. It fills only if makers bought the same outcome strictly below our price, for 10+ contracts in total,
  after the book was read and before it expires. No fee to the maker.
- Reported for each of the 9 combinations: offers, fills, profit per contract, the move to the closing trades (both closes used in Part A), and the profit the unfilled offers would have had.

## Still needed before 2027
Price time saved with each closing price, a second Novig price 1-5 minutes after a flag, an early and a late run per window, a fresh reviewer, and Will's exception to record 2027 flags. These change live
collection, so they are not part of this rerun.


## Note after the rerun (2026-12-22)

Tables: [fair_price_rerun_tables.md](fair_price_rerun_tables.md). Logged departures and additions, all made after the rules above were saved:
- **G1 has a flaw and changes before 2027.** It uses Novig's first price in both the gap and the move, so an odd first price looks like Novig coming back
  to the sportsbooks. As registered, R1's slope is +0.23 (0.05 to 0.40). On props with three saved Novig prices it is +0.17 (-0.05 to +0.38), and +0.07 (-0.08 to +0.27) when the move
  starts at the next Novig price. The version frozen for 2027 will start the move at the next price. The mirror slope and the gap-speed table share the flaw.
- Ranges are shown only for 10 or more games (5 or more for the slopes to be computed at all).
- When several lines are read in one saved round (15 minutes), the line closest to 50% is used, for G2, the unflagged sides and the maker offers.
- Maker offers are rounded down to a price level seen in Novig's saved books, not to a tenth of a cent, because Novig accepts only set levels.
- **Recipe rule applied:** R5 (power) has a log loss below R1's with the whole range below zero on props where DraftKings and FanDuel share a line, so it stays the candidate fair price. On props where Pinnacle
  has the line too, no recipe separates from R1. Nine recipes were compared, so this is a hypothesis for 2027.
- **Sample:** week 13 gave no matched price, because no DraftKings, FanDuel or Pinnacle price was within 15 minutes of any of its Novig books. Week 12 has no Novig books.

---

# Amendment 2 (2026-12-22): Novig's price from its public trades

Will said "Go" on 2026-12-22. Committed before any fair price was compared with a trade price. The reason: our saved Novig books and sportsbook prices are often more than 15
minutes apart (week 13 gave no matched price), which left 14 flags. Novig's public trade files give its price at any time someone bet.

**Already seen:** every table of the Amendment 1 rerun and Part A of the maker test, on the same weeks. So this is a second look at used weeks, exploratory, and cannot confirm
anything. Weeks 5-9 have saved sportsbook prices but no saved Novig catalog, and the public files carry no player names, so they stay out.

## Novig's price at a moment
- A TAKER row is a bet someone placed at a posted price. At the time of each such trade (straight bets, six markets, before kickoff, matched to our catalogs as in the maker test):
  over price = the latest over bet's price, under price = the latest under bet's price, both from the last 15 minutes. Both are needed. Their no-vig chance is Novig's
  price. Same screen as before (the two add up to between 98% and 110%).
- Only a side that was actually bet at that moment can be flagged, at the price paid plus today's fee. The other side's older price only helps set Novig's no-vig chance.
- Everything else is as in Amendment 1: real sportsbook price ages, 15 minutes, two sources, same lines, all recipes R1-R11, 3% edge, 14% cap.

## Tests
- **G1, corrected form:** gap at the first moment with a fair price; the move runs from the next Novig price whose 15-minute window does not overlap (15+ minutes later) to the
  last one (15+ minutes after that). No trade is used twice.
- **G2, T1, T2:** as in Amendment 1. Novig's close for T2 is the last trade price in the closing window. Also reported: closing-line value against that Novig close, which uses none of
  the trades that made the flag if it is 15+ minutes later.
- **Variants of R1 reported:** thresholds 2% and 5%, freshness 5 and 30 minutes, closing window 60 minutes, at most 1, 3 or 5 flags a game, and only trades of $5 or more staked.
- **Speed of the gap closing:** as before, only for pairs 15+ minutes apart, with the first price's noise flagged.
- **Splits of R1:** week, market, side, and 3+ hours before kickoff or later.

## Maker offers on the larger set
- One offer per player, market, side, game and edge (2, 3, 5 cents): at the first moment before kickoff when a sportsbook read gives a fair price on a line Novig listed (line closest to 50%).
- Skipped if the last bet on that side in the previous 15 minutes was at our price or lower, because our offer would have matched at once instead of resting. The best resting price is unknown here,
  so the "at least the best bid" rule is dropped.
- Same three lifetimes, fill rule (10 contracts traded strictly below our price), allowed price levels and measures as Amendment 1.

## Limits
- A trade shows a price someone got. The amount left at that price is unknown.
- Moments without bets on both sides are missing, so busy props are over-represented.
- The same games feed many rows; ranges resample games.

## Note after the Amendment 2 run (2026-12-22)

Tables: [fair_price_trades_tables.md](fair_price_trades_tables.md). The R1 flags (71, and 2 set aside) were recounted from the raw trades with separate code and match. Of the closing-line gap against Novig's later
close, today's fee is 1.6% of cost and half the spread 0.4% on average. Two features of the maker test to keep in mind: an offer left "to 10 minutes before kickoff" can rest for days on an old fair price, and because
both sides of a prop are offered, all offers together return about the chosen edge by construction. What matters is the filled ones.
