# Props mix live tracker, 2026

Rules: docs/mix_live_rules.md. **Unvalidated.** A pick is a side the M1 mix gives 55% or more, at DraftKings' price.
Updated 2026-12-03 23:03 UTC.

**Picks: 284-197, -5.90 units, ROI -1.2%** (103 pending, 3 void).

At the best price recorded for each pick (DraftKings, FanDuel, Kalshi, Novig, Polymarket US, all-in; record only): +10.78 units, ROI +2.2%.

Log loss on 1347 official props from final games: mix 0.6902, DraftKings 0.6907 (lower is better; judged after week 18 on weeks 10-18).

## Who has the best price (season to date, record only)

Each pick at its last run before kickoff, fees included; exchanges need $10+ behind the price. Cents vs DK: the venue's average price minus DraftKings' on the picks it quoted (positive = cheaper).

Venue | picks quoted | cheapest or tied | cents vs DK
---|---|---|---
Novig | 515 | 335 | +0.53
DraftKings | 575 | 157 | +0.00
FanDuel | 399 | 40 | -0.46
Kalshi | 399 | 37 | +0.62
Polymarket US | 234 | 8 | -0.43


## ProphetX in the venue table (2026-11-25, descriptive)

ProphetX is added to the dashboard's "Who has the best price?" table, priced from the newest archived OpenMarkets
snapshot (`data/live/openmarkets/`, written by the S1 run, so a few times a day and never live; a snapshot more than 8 hours
older than the run is not used). Fee: ProphetX's schedule for straight contracts (v1.0, 2026-11-05) charges NFL events 2% of
net gains per market, counted here as the expected cost 0.02 x c x (1 - c) per $1 of payout at price c (the per-contract
maker/taker fee applies to NHL only). The quote is stored in its own `prophetx` column of `mix_bestprice_2026.csv` and
`s1_bestprice_2026.csv`; `venues`, `best_*` and the market-EV consensus are unchanged, so the frozen rules (K, Mo) are judged
exactly as before. Direct reads from ProphetX's own feed need an affiliate key from ProphetX and are not used.
