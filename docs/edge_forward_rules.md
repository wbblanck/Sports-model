# Paper record of the edge audit's prop rules F1, F2 and F4

Will, 2026-12-23: "Record the three prop rules" (paper record, no stakes, judged once after the 2027 season). Eleventh exception in CLAUDE.md. **Unvalidated.** Past games gave no rule here a proven edge
([forward_candidates.md](edge_audit/forward_candidates.md)). Locked before the first game that counts: HOU at PHI, 2026-12-24. Changes only by dated amendment below.

## What is recorded
A bet needs BOTH: a price better than the other books' fair price, and a model that likes that side at that price.

| Rule | Sides | Other books on the same line | Model that must like it | Extra |
|---|---|---|---|---|
| F1 | overs and unders | 2 or more | average of every quick model | |
| F2 | unders | 1 or more | average of every quick model | |
| F4 | overs and unders | 2 or more | T-props-1 (TabPFN) | pays 5%+ more than the next best price; 3%+ above fair; T-props-1 sees 3%+ |

- **Stats (all three rules):** passing attempts, completions, yards, touchdowns and interceptions; rushing attempts and yards; receptions and receiving yards; passing + rushing yards; rushing + receiving yards. F4 is
  recorded on all 11, as the audit tested it; its bets on passing and rushing attempts, the only two stats of the older rule, are also counted apart, not judged.
- **Good price:** the other venues' chance on the same line, with the house cut removed, is above the offered price's break-even chance under all four methods (proportional, additive, power, Shin). Fees are in the price
  (Novig, Kalshi, ProphetX). Pinnacle and BettorEdge count toward the fair price; no bet is recorded there. Half-point lines, fair chance 35-65%, house cut -2% to 10%.
- **One moment:** only prices with a time, all within 15 minutes. The bet is recorded at the first moment a side passes, at the largest price edge of that moment. One bet per rule, player, stat and game. $5.
- **Model likes it:** its chance at that exact line is above the break-even chance, in the newest forecast saved before the moment. A forecast is saved with its time and fingerprint before kickoff, never rewritten.
- **Average of every quick model:** the 46 models of the audit's part 1 (listed by stat in each manifest), averaged on the log-odds scale, 30 or more needed. Five of them read the game's spread and total. Part 2's slow
  models are not in it, as in the audit.
- **Players:** the engines' expected list (last weekly roster and depth chart, minus those ESPN lists as out). A player without an offensive snap is void.
- **Prices:** what the trackers already save (DraftKings, FanDuel, Novig, Kalshi, ProphetX, BettorEdge, Pinnacle when read). No new download, trigger or order.
- **Weeks:** 16-18 of 2026 and 1-18 of 2027. A week without a saved forecast has no bets and is named in the report.

## How it is judged (once, after week 18 of 2027: `python scripts/edge_forward.py judge`)
1. **Closing-line value.** Close = the last prices of the other venues in the final 60 minutes before kickoff, 30+ minutes after the bet, each venue's nearest line moved to the bet's line by the audit's saved table
   (`line_shapes.npz`). Value = that fair chance (mean of the four methods; each is also saved) over the break-even chance, minus 1. One-sided t-test by whole weeks, above zero.
2. **Pass:** Holm-corrected p (three rules) at or below 0.05 AND a return above zero. Fewer than 100 settled bets with a close, or fewer than 10 weeks: CAN'T TELL. Otherwise FAIL.
3. Voids leave the record; a bet without a close counts toward the return only. Numbers before the judgement are descriptive.

**Chance of seeing an edge** (recorder run on the saved prices of 2026 weeks 5-15 with the audit's chances; bet counts and spread only, no result or average was read): F1 680 bets, 366 with a close; F2 870 and 464; F4 78
and 40. At that pace 21 weeks give about 770, 970 and 76 bets with a close. 80% chance of a pass on closing value if the true value is about +0.6% (F1) and +0.6% (F2). **F4 would stay under 100 bets with a close and end as
CAN'T TELL** unless prices are saved more than once before games. Return is far harder: about 6,700 bets for a true +3%.

## Known limits
- One price run per game window: most games of a window have a single moment, so their bets have no close. Bets with a close are mostly on later games of the same day or on earlier runs of the week.
- The forecast is made from the numbers through the week before and the injury file of that hour. News after it is not in it.
- Replay check (`edge_week.py check 2026 15 --replay`): week 15, treated as a coming week, gives the audit's own chances: 41 of the 46 models to 14 decimals, the two projections within 0.2 points, and the three simulators
  (random draws) within 4 points. The average moves by 0.04 points on average and 1.2 at most. XGBoost 3.4.1 is needed for the XGBoost models (3.5.0 for `xgb_v3_huber_35`); the program refuses another version.
- F1 and F2 share many unders; Holm allows for that.

## 2027
Before week 1 of 2027, by amendment and before any 2027 price is read: season 2026 joins the fit of the models that are refitted each season (as the audit did for every season); the simulators use 2026 as their fit season;
Engines A-1.0, B-1.1, B-1.2 and T-props-1 stay frozen. Nothing else changes.

## How it runs
`python scripts/edge_week.py prepare / all / stage .. tprops1 / save` once a week, when nflverse has the week before, about 20 minutes on four cores; it needs the audit's local caches, so it is run by hand in a project
session and committed. `python scripts/edge_forward.py record 2026` is an after-week job of Refresh all: it rebuilds [the record](edge_forward.md) from saved files and stops if an earlier bet would change.
