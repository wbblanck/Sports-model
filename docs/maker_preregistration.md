# Being the maker on Novig NFL props: rules (2026-12-22)

Written and committed before any maker or taker return was computed. Will asked for this test on 2026-12-22. Research on past
trades only: no orders, no picks, no tracker, `engine.LIVE_EXECUTION` stays False. Everything on 2026 is **exploration**;
nothing here can pass or fail. A rule taken forward is confirmed once on 2027 under its own dated freeze.

## What was looked at before this file
- Novig's public files (`https://data.novig.com/reporting/trade-data/<date>/trades.csv`, documented in
  `docs/evidence/novig_docs/.../public-data_trades.md`): one TAKER row and one MAKER row per counterparty for every trade, with
  outcome, cost and contracts, from 2026-08-03 to 2026-12-21.
- Trade counts only for 2026-11-22, 12-13 and 12-20 (six prop markets: 74,637, 56,864 and 37,869 trades). No price was
  compared with a result or a later price.
- Outside: Becker (2026) reports +1.12% for makers and -1.11% for takers on 43.6M Kalshi sports trades before fees.
- Known from the fair-price review: Novig charges takers 0.03 x P x (1-P) per contract before the game from 2026-12-01; makers
  pay nothing and earn no pregame credit (`fees_from_dec1_20261125.md`).

## Part A: what did makers earn? (run now)
- **Trades:** league NFL, `STRAIGHT`, the six markets (passing, rushing, receiving yards; receptions; passing and rushing
  attempts), 2026 weeks 10-15, executed before the scheduled kickoff. MAKER rows.
- **Matching:** `marketId` and `outcomeId` must be in a Novig catalog this repo saved, matched by `engine.contracts.match_novig`
  (half-point lines only). Unmatched markets are counted and dropped.
- **Result:** nflverse player stats; no stat row but an offensive snap = 0; no snap = dropped (void). The same grading as
  `scripts/fair_price_explore.py`.
- **A1, profit:** payout minus cost. Reported per $1 contract (cents) and per $100 staked, for makers. Before fees the takers'
  profit is the exact opposite; after fees it is lower by the fee.
- **A2, price move:** the pregame closing price of the same outcome minus the maker's price, in cents. The close is the
  contract-weighted average price of trades from 30 minutes before kickoff to kickoff; the trade itself must be earlier than
  that. Needs no result, so it has much less noise than A1.
- **Weighting:** (i) by contracts; (ii) each maker row capped at 10 contracts, about what a $5 bettor could have taken.
- **Splits, all reported:** week; before/from Dec 1; market; side the maker held (Over/Under); maker's price (under 20c, 20-40,
  40-60, 60-80, 80+); time to kickoff (under 1 h, 1-6 h, 6-24 h, over 24 h); trade size (under 10, 10-100, 100+ contracts).
- **Intervals:** 95%, resampling games (10,000 draws). A split is a hypothesis for 2027, never a finding.

## Part B: a rule Will could follow (draft; run only after the fair-price rules are amended)
Part A averages every maker, including professionals who cancel in seconds. Part B asks what a small order left resting would
have got.
- At each saved Novig book with a sportsbook fair price (two sources, real quote ages), offer to buy a side at fair price minus
  an edge of 2, 3 or 5 cents, if that improves on or equals the best resting price. Offer 10 contracts for 30 minutes, 2 hours, or to 10
  minutes before kickoff.
- **Filled** if later trades had makers buying the same outcome strictly below our price for 10+ contracts. Trades at exactly our price are
  reported separately, because our place in line is unknown.
- Score: fill rate; result; price move after the fill; the same offers that never filled (what being picked off costs).
- 9 combinations, all logged, at most one taken to 2027.

## Limits stated in advance
- Published trades name no trader, so a maker cannot be followed or called skilled.
- Weeks with no saved catalog are missing, so matched trades are not a random sample.
- Resting offers that never filled are invisible in Part A.
- Our own order could have changed what others did.
