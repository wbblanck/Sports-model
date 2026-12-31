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
  (Novig, Kalshi, ProphetX). For F4 "above fair" uses the mean of the four methods, and the next best price can be any venue's. Pinnacle and BettorEdge count toward the fair price; no bet is recorded there. Half-point lines, fair chance 35-65%, house cut -2% to 10%.
- **One moment:** only prices with a time, all within 15 minutes. The bet is recorded at the first moment a side passes, at the largest price edge of that moment. One bet per rule, player, stat and game. $5.
- **Model likes it:** its chance at that exact line is above the break-even chance, in the newest forecast saved before the moment. A forecast is saved with its time and fingerprint, committed before
  kickoff and never rewritten; the judgement leaves out any bet whose forecast was not committed before its game's kickoff.
- **Average of every quick model:** the 46 models of the audit's part 1 (listed by stat in each manifest), averaged on the log-odds scale, 30 or more needed. Five of them read the game's spread and total. Part 2's slow
  models are not in it, as in the audit.
- **Players:** the engines' expected list (last weekly roster and depth chart, minus those ESPN lists as out). A player without an offensive snap is void.
- **Prices:** what the trackers already save (DraftKings, FanDuel, Novig, Kalshi, ProphetX, BettorEdge, Pinnacle when read). No new download, trigger or order.
- **Weeks:** 16-18 of 2026 and 1-18 of 2027. A week without a saved forecast has no bets and is named in the report.

## How it is judged (once, after week 18 of 2027: `python scripts/edge_forward.py judge`)
1. **Closing-line value.** Close = the last quote of the final 60 minutes before kickoff from a venue other than the bet's own, 30+ minutes after the bet, with the quotes of the 15 minutes up to it. Each venue's nearest line
   counts if it is within 1 or 25% of the bet's line, moved to that line by the audit's saved table (`line_shapes.npz`). Closing prices outside the 35-65% screen are left out, which drops the largest moves in both
   directions. Value = that fair chance (mean of the four methods; each is also saved) over the break-even chance, minus 1. One-sided t-test by whole weeks, above zero.
   Reported beside it, not judged: the same with the bet's own venue counted, and against Pinnacle alone.
2. **Pass:** Holm-corrected p (three rules) at or below 0.05 AND a return above zero. Fewer than 100 settled bets with a close, or fewer than 10 weeks: CAN'T TELL. Otherwise FAIL.
3. A game never played (no score three weeks after its date) is void. Weeks without a forecast are named. Voids leave the record; a bet without a close counts toward the return only. Numbers before the judgement are descriptive.

**Chance of seeing an edge** (recorder run on the saved prices of 2026 weeks 5-15 with the audit's chances; only bet counts and spread were read for this): F1 680 bets, 366 with a close; F2 870 and 464; F4 78 and 40.
At that pace 21 weeks give about 699, 886 and 76 bets with a close, and closing value would test above zero 80% of the time if the true value were about +0.6% (F1 and F2). Week 11, with many more price runs than a normal
week, made 167 of F1's 366; without it the pace is about 418 and 596 bets, and the values +0.9% and +0.8%. A pass also needs a return above zero, which a small true edge gives only a little more often than a coin flip, so a
full pass is less likely than 80%. **F4 would stay under 100 bets with a close and end as CAN'T TELL** unless prices are saved more often. Return alone: about 6,700 bets for a true +3%.

## Known limits
- One price run per game window: most games of a window have a single moment, so their bets have no close. Bets with a close are mostly on later games of the same day or on earlier runs of the week.
- **Closing value above zero is not proof by itself.** The same other venues set the price edge and the close, so a lasting disagreement between one venue and the rest scores as value even if the one venue is right. The
  reviewer's simulation: lasting one-point venue errors showed +0.88% measured where the true value was -0.45%. The two extra closes and the return are there to catch it.
- **F1 and F2 are nearly one test.** In a trial run on week 15 F1 made 53 unders and 12 overs, because the average of the models sits below the posted lines.
- Rain or snow is not known when a week is forecast: outdoor games are entered as dry. The program stops if any other game column that is almost never empty in training is empty.
- DraftKings and FanDuel closing snapshots (`books_2026.csv`) carry the time of the download, not the book's own.
- The forecast is made from the numbers through the week before and the injury file of that hour. News after it is not in it.
- The game simulator (one of the up to 46 models averaged) takes each team's starting quarterback from nflverse's schedule. In week 16 one of the 32, Philadelphia's Joe Milton III, was listed Doubtful by ESPN; he is on no
  player list, but that one model still rated Philadelphia's offense with him. Market Hawk's two quarterback columns come from its own depth-chart reading; whether they rate him too was not checked. `edge_week.py volumes` prints such cases.
- Week 17 (checked 2026-12-30, 9:06 AM ET, just before the forecast): the schedule and ESPN name different starting quarterbacks for four of the 32 teams. New York Giants: J.J. McCarthy on the schedule, Out on ESPN, Jameis Winston next. Arizona:
  Kedon Slovis, ESPN lists Carson Beck first. Philadelphia: Joe Milton III, ESPN lists Tanner McKee first. Pittsburgh: Will Howard, ESPN lists Drew Allar first. The forecast kept the schedule's names, as in week 16; nothing was changed by hand.
- Replay check (`edge_week.py check 2026 15 --replay`): week 15, treated as a coming week, gives the audit's own chances, so the stand-in zeros reach no forecast: 41 of the 46 models to 14 decimals, the two projections within 0.2 points, and the three simulators
  (random draws) within 4 points. The average moves by 0.04 points on average and 1.2 at most. XGBoost 3.4.1 is needed for the XGBoost models (3.5.0 for `xgb_v3_huber_35`); the program refuses another version. It does not show that a live week equals the audit: a live week has the expected players
  (600 in week 16) where the replay had those who played (401), and Engine A-1.0 spreads a team's volume over its list, so it sits lower on receptions and receiving yards than in the audit.

## 2027
Before week 1 of 2027, by amendment and before any 2027 price is read: season 2026 joins the fit of the models that are refitted each season (as the audit did for every season); the simulators use 2026 as their fit season;
Engines A-1.0, B-1.1, B-1.2 and T-props-1 stay frozen. Needed in code: the price reader (`edge_quotes.live`) reads 2026 only, and the recorder refuses
2027 until that is done. The rules above do not change.

## How it runs
`python scripts/edge_week.py prepare / all / stage .. tprops1 / save` once a week, when nflverse has the week before, about 20 minutes on four cores; it needs the audit's local caches, so it is run by hand in a project
session and committed. `python scripts/edge_forward.py record 2026` is an after-week job of Refresh all: it rebuilds [the record](edge_forward.md) from saved files and stops if an earlier bet would change.

## Amendment 2026-12-30 (Will approved): a short name alone no longer matches a player
Prices are still matched to players by full name, else last name and first initial, but the second now also needs the first names to be able to be one
person's (`nflbet.sources.ids.same_first`), so one player's price can no longer be recorded as another's.

## Amendment 2026-12-31 (Will: "yes at every refresh"): the record is rebuilt at every Refresh all
`edge_forward.py record 2026` moves from the after-week jobs to the agreement stage, so bets, closes and grades show after each run instead of once a week. No rule changes: the bets are still worked out from
saved files only, and the run still stops if an earlier bet would change. Checked by rebuilding the record as of each of the 12 full runs from 2026-12-24 15:32 to 2026-12-31 05:05 UTC: no bet of one run was missing or different in the next.
A bet can now show before its game starts. A sportsbook's price that first arrives in a later run with an earlier time of its own could still move a bet; that stops the job, as before.

Same day, a repair: when one venue had two lines equally near the bet's line (or two prices of one line) at the same minute, which one counted as its close depended on the order the rows happened to come in, so the closing-line value
of a few bets could differ from one rebuild to the next. Prices are now put in one fixed order first: the higher line counts, then the higher over price. This was fixed without looking at which choice gives better values.
