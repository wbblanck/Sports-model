# Paper record of anytime touchdown "yes" bets

Will, 2026-12-23: "Add it as its own fourth rule" (paper record, beside F1, F2 and F4, which stay as they are). Twelfth exception in CLAUDE.md. Paper only: no stakes, no orders. **Unvalidated.**
Locked before the first price it can count: the first Refresh all run from Thursday 2026-12-24, midnight Eastern (HOU at PHI). Changes only by dated amendment below.

**What past games showed** ([anytime_td_results.md](edge_audit/anytime_td_results.md)): 55 models by three rules, 2024-2025. No model's ten likeliest scorers a week beat the books' own ten by more than luck, and no rule showed a profit beyond luck
(1 of the 165 results was above zero: "B-1.2 + game forecasts" by rule TO, +2.3% on 237 bets, 95% range -28.3% to +32.8%).
The version recorded here lost 16.3% on 563 bets (95% range -30.2% to -2.3%): 16.5% scored, the prices needed 20.3%, the model said 24.6%. Those prices carry no times. It was chosen by the procedure written before that test
([anytime_td.md](edge_audit/anytime_td.md), part 3): no cell passed, so it is F1's idea, the average of every quick model.

## The rule
A bet needs BOTH, on the "yes" side only, at one moment (one saved download):
1. **Good price.** The price pays more than the other books pay for the same player: its break-even chance is below the average break-even of the other books, at least one other. Most books post no "no" price, so the house cut cannot be
   removed; this is not a fair price. A quote under half the others' average is dropped as an error. (`edge_td_test.price_edges`, the test's own code.)
2. **The model likes it.** The average of every quick model gives a chance above the price's break-even chance. The models are listed in each forecast's manifest; 30 or more are needed.

- One bet per player and game: the first download where both hold, at the largest price edge. $5 on paper.
- **Books:** DraftKings, FanDuel, BetMGM, BetRivers, Bovada, Hard Rock, Novig (with its fee) and ProphetX (with its 2% commission), as saved in `data/live/parlay_td/`. Any of them can be the bet; the record shows bets by book, because Will may not have
  an account at each. A price the book last updated more than 60 minutes before the download, or without a time, is not used. A book with two different prices for a player is left out for him.
- **Forecast:** the newest one saved before the download (`data/live/td_forward/`), with its time and fingerprint, never rewritten. The judgement leaves out any bet whose forecast was not committed before kickoff.
- **Players:** those on the engines' expected list with enough recent carries or targets for a model chance.
- **Result:** rushing, receiving, special teams and fumble recovery touchdowns, not passing. No offensive snap and no stat line: void.
- **Weeks:** 16-18 of 2026 and 1-18 of 2027. Weeks without a forecast have no bets.

## How it is judged (once, after week 18 of 2027: `python scripts/td_forward.py judge`)
Will: "What matters for anytime TD is predicting accurately on the yes's." So the test is on accuracy: did the picks score more often than their prices needed?
- **PASS:** the share that scored minus the average break-even is above zero with a one-sided p of 0.05 or less (whole weeks as the unit), AND the return is above zero. Fewer than 100 settled bets or 10 weeks: CAN'T TELL. Otherwise FAIL.
- It is one test on its own. F1, F2 and F4 keep their own correction over three; a reader who takes all four together should compare this p with 0.0125.
- Reported beside, never judged: the same for bets where the model is 3%+ above break-even (T1), and where the price also pays 5%+ more than the next book (TO); bets by book; the other books' average in the last hour before kickoff.
- Interim numbers are descriptive.

**Chance of seeing an edge.** At the pace of the past test (563 bets in 16 weeks) 21 weeks give about 740 bets. The test would then find, 80% of the time, picks that truly score 3.7 points more often than their prices need, or a true return of about
+21%. Smaller edges would mostly end as FAIL. The pace with eight timed books is unknown, and the figure treats bets as independent, so the real chance may be a little lower.

## Known limits
- One or a few downloads per game window, so most bets have no later price.
- News after the forecast is not in it. Rain or snow is not known when a week is forecast.
- The average leaves out TabPFN and the other slow models, as in F1. In 2026 it includes the two player simulators, which the past test's average had for 2025 only.
- ParlayAPI's terms forbid republishing its prices and keeping them past 90 days without written consent (read 2026-12-23). If Will decides to stop saving them, this record stops with them.

## 2027
By dated amendment before any 2027 price is read: the models that are refitted each season add 2026, as for F1 and F2; the recorder refuses 2027 until then.

## How it runs
After `edge_week.py`'s inputs, prepare, frame and volumes for the week: `python scripts/td_week.py all <season> <week>`, `check` on a replay when the code changed, `save`, commit before the first kickoff. By hand in a project session.
`python scripts/td_forward.py record 2026` is an after-week job of Refresh all; it rebuilds the record from saved files and stops if an earlier bet would change.

## Amendment 2026-12-30 (Will approved): a short name alone no longer matches a player
Prices are still matched to players by full name, else last name and first initial, but the second now also needs the first names to be able to be one
person's (`nflbet.sources.ids.same_first`), so one player's price can no longer be recorded as another's.

## Amendment 2026-12-31 (Will: "yes at every refresh"): the record is rebuilt at every Refresh all
`td_forward.py record 2026` moves from the after-week jobs to the agreement stage, so bets, closes and grades show after each run instead of once a week. No rule changes: the bets are still worked out from
saved files only, and the run still stops if an earlier bet would change. Checked by rebuilding the record as of each of the 12 full runs from 2026-12-24 15:32 to 2026-12-31 05:05 UTC: no bet of one run was missing or different in the next.
A bet can now show before its game starts. A sportsbook's price that first arrives in a later run with an earlier time of its own could still move a bet; that stops the job, as before.
