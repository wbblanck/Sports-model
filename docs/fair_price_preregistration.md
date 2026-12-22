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
