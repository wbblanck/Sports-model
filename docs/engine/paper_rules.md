# Engine paper fills at Novig: rules (frozen 2026-11-18, before any week-11 game)

Will asked for this on 2026-11-18 ("Make the paper fill exception"); CLAUDE.md carries the exception. This is a
**paper record, not a test and not advice**: no order is placed, `engine.LIVE_EXECUTION` stays False, and every page
that shows it says "unvalidated". Nothing here may change because of a result; a change is a new dated section below,
made before the week it first applies to, and the weeks before it are kept as they were.

## What is filled
- Weeks: 2026 regular season, weeks 11-18.
- Engines: A-1.0 and the Engine B version Test M uses (B-1.1 from amendment 2026-11-18 (3) of docs/engine_preregistration.md
  if it passes its Test S, else none), kept as two separate portfolios. No blend. B fills only where it forecasts
  (the Test S eligibility rows).
- Markets: the six Test S markets at Novig (PASSING_ATTEMPTS, PASSING_YARDS, RUSHING_ATTEMPTS, RUSHING_YARDS,
  RECEPTIONS, RECEIVING_YARDS), contracts matched exactly by `engine/contracts.py` (half-point lines, full game).
- Book: per contract, the **last** book recorded in `data/live/novig_books/` before kickoff that `engine/quotes.py`
  accepts (fetched before the start, within 60 minutes of its catalog read, market open, player resolved to one
  player on the game's two rosters). One fill decision per contract per engine.
- Forecast: the engine's distribution for that player-game built exactly as in Test M (`scripts/engine_forecast.py`),
  except that the ESPN injury snapshot used is the latest one stamped **at or before that book's fetch time** (not
  before kickoff), so the forecast knows nothing the book did not. If that snapshot differs from the Test M one, the
  game is forecast again for paper fills; Test M's own forecasts are untouched.

## Which side, what size
- Size: 1,000 contracts ($10 of payout) per fill. The cost of a side is what buying 1,000 contracts takes from the
  other side's resting orders, plus Novig's pregame fee from the market's fee record (`quotes.side_quote`); a side
  that cannot fill all 1,000 is not available.
- Edge of a side = engine P(side) - all-in cost per $1 of payout. P(Over) is the share of the engine's runs above the
  line; P(Under) = 1 - P(Over).
- Fill the side with the larger edge if that edge is **at least 0.03** ($0.03 per $1 of payout). Otherwise no fill.
  0.03 was set here before any engine probability was compared with a Novig price; it was not tuned.

## Grading
- Over wins when the player's stat (nflverse, as in Test M) is above the line. A fill on a player who did not play
  (no stat row and no offensive snap) is void and returns its cost. Novig's own overtime and FMV void rules are still
  unconfirmed (NOVIG_INTEGRATION.md); the record follows these rules and notes any game where Novig graded otherwise
  if that becomes known.
- Profit per fill: $10 - cost if it wins, -cost if it loses, 0 if void.
- Reported weekly per engine: fills, total cost, profit, ROI (profit / cost), mean edge at fill, and per market.
  After week 18 the season ROI is shown with a week-clustered bootstrap 95% interval, as a description. There is no
  pass/fail: this portfolio is not a pre-registered test, and nothing is concluded from it alone.

## Where it lives
`src/nflbet/engine/paper.py` (choice and grading), `scripts/engine_paper.py` (one week), records in
`data/live/engine_paper/`, run by `.github/workflows/engine-test-m.yml` after each week (started by hand since 2026-12-04; no timer), shown on the dashboard's
Engine tab beside the Test M interim numbers.

## Pre-game view (added 2026-11-18 at Will's request, before any week-11 game)
Will asked to see the engines' sides before the games. After each Novig recorder run,
`scripts/engine_preview.py` (`.github/workflows/engine-preview.yml`) applies the rules above to the **latest** book
recorded so far for every game not yet started, with forecasts rebuilt from nflverse fetched at that run and the
latest injury snapshot at or before the book's fetch time. It writes `data/live/engine_paper/2026_wNN/preview.csv`
(the current view; a started game keeps its last pre-game rows) and appends every run to `preview_log.csv`. The
dashboard's Engine tab shows it as **provisional**. It is not graded and changes nothing above: the official fills are
still the last book before kickoff, computed and graded after the week by `scripts/engine_paper.py`. Because the
recorder saves full books only within the hours it was started with (6 by default; 120 for an early look at the weekend, six engine markets only), a game's sides appear only from then. The official fills still use the last book before kickoff.

## Amendment 2026-12-03 (Will: "Fix the novig fee"): pregame fee from 2026-12-01
Applies to books fetched on or after 2026-12-01 05:00 UTC (midnight US Eastern, the earlier reading of Novig's docs;
docs/novig_pregame_fee.md). Before this, `pricing.taker_fee` read only the market's fee record, which has no pregame
field, so fills priced Novig pregame at zero fee after Dec 1 (up to 0.0075 per $1 of payout, a quarter of the 0.03 bar).
Now a WHEN_LIVE market also charges min(record coefficient, 0.03) x P x (1 - P) before the start for books fetched
from that time, taken at the book's fetch time. ALWAYS markets, live pricing and every book fetched before the cutoff
are unchanged, so weeks 11-12 stay as recorded. The 0.03 edge bar, sizes and everything else are unchanged. Made before
any week-13 fill existed; first applies to week 13.

## Record note 2026-12-10: week 12 has no fills; week 13 graded
No Novig order book was recorded between 2026-11-24 11:13 UTC (that run saved none) and 2026-12-03 23:25 UTC, so week 12
(Nov 25-30) has no pre-kickoff book for any contract and therefore no fills; it is not backfilled. Week 13 was graded with
the rules above unchanged. Descriptive tally: docs/engine/paper_tally_2026-12-10.md.

## Amendment 2026-12-22 (Will approved): Engine B-1.2 live for passing attempts and passing yards, from week 16
Made before any week-16 game (first kickoff Thursday 2026-12-24, 8:15 PM ET). Weeks 11-15 stay as recorded, on B-1.1.
- **What changes.** In the Engine B portfolio (the pre-game view and the official fills), `pass_att` and `pass_yds` take their probability
  from Engine B-1.2 (`engine_B-1.2_params.pkl.gz`, hash-checked, frozen 2026-12-09) from week 16 through week 18. B-1.2 forecasts only
  players on its projected list, so a contract B-1.1 would have priced can have no Engine B side.
- **What does not.** Every other market of Engine B stays on B-1.1, the combined passing + rushing yards market included. Engine A, the 0.03 edge
  bar, the size, the fee and the grading are unchanged. **Test M stays on B-1.1 in every market**, and its forecasts never carry a B-1.2 row.
- **Why.** B-1.1 was fitted on a quarterback input that live forecasts do not get, which pulls some starters' passing volume too low
  (docs/engine/best_model_by_market.md). B-1.2 corrects it. In its own Test S on 2024-2025, B-1.2 passed on passing yards and **failed on passing
  attempts**; the choice to use it there is Will's, not a test result. The comparison on 2026 weeks 2-13 was already seen when it was made.
- **How it is saved.** The record's engine key stays `B`. B-1.1's own side in those two markets is still written beside it as `B11`, only
  because the Agreement tracker's B flag is frozen on B-1.1. `B11` is in no total, table or tab. The season total for Engine B therefore mixes two
  versions from week 16 in these two markets; the by-week and by-market numbers show where.
- **Overlap.** The separate B-1.2 record (docs/engine/paper_rules_b12_t2.md) goes on unchanged and covers the same contracts, so the two
  records must not be added together.

## Record note 2026-12-22: weeks 12 and 14, the event markets and the ROI interval
- Week 14 is graded, and week 12 now has its empty fills file. The weekly job had stopped at week 12: a week without a book saved a file with
  only a header, and reading it broke the season summary. No fill rule changed.
- `scripts/engine_paper.py` now leaves the eight event and combined markets out of every game that kicked off before their rules reached `main`
  (2026-12-18 01:47 UTC), as docs/engine/paper_rules_events.md requires. The code did not enforce that date before.
- The interval beside the ROI was the range of the average per-fill return, not of the ROI (profit / cost), so it could leave its own ROI
  outside. It is now the week-clustered range of the ROI itself and, as the rules above say, it is shown only after week 18.

## Amendment (2026-12-23): where the weekly job runs
The weekly job (Test M forecasts, counts, interim and paper fills) now runs inside Refresh all, in the first run after a week
ends (`scripts/after_week.py`), the same script with the same pinned versions; `engine-test-m.yml` stays as a by-hand
fallback. It waits until nflverse has stats and snap counts for every game of the week. No rule above changes.

## Amendment 2026-12-23 (Will approved: "Fix the grading only"): results of a player the stats list at another position
nflverse's stats list Travis Hunter as a cornerback while the snap counts list him at receiver. The table results are graded on dropped his stat
row and then added him back with zeros, so every prop of his was graded as if he had no catch. Results now come from `player_week.graded`, which takes
the position from the snap counts in a week he took offensive snaps at QB, RB, WR or TE. The engines' inputs still come from `player_week.build`:
nothing in a frozen engine or its forecasts changes. In 2026 he is the only player whose stats had been replaced by zeros.
*A second mistake of the same kind, found by the reviewer of this fix and corrected with it:* the table had no row for a fullback, so a fullback who played was graded
void, against the rule that only a player without an offensive snap is void. He now counts as a running back in the grading table.
- **What it changed here.** Seven fills of 25,386. Hunter: Engine A, week 11, Hunter receptions under 0.5 (he had 1), from a win (+$6.17) to a loss
  (-$3.83). Fullbacks, all Engine A and all void before: Kyle Juszczyk, week 13, receptions under 0.5 and receiving yards under 2.5, 3.5 and 9.5, four wins (+$17.56);
  week 15 touchdowns, Andrew Beck under 0.5, a win (+$0.63), and Adam Prentice over 0.5, a loss (-$0.47). Engine A's season goes from -$3,088.79 to -$3,081.07.
  Every other fill keeps its result. The same table now grades the B-1.2 and T-props-2 fills (docs/engine/paper_rules_b12_t2.md), where no result changed.
