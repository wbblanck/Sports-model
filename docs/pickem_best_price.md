# Pick'em apps in the best-price record (added 2026-12-09, Will's choice)

**What:** a display-only `pickem` column in the best-price records (`data/live/s1_bestprice_2026.csv`,
`data/live/mix_bestprice_2026.csv`) and a row each for Underdog and PrizePicks in the dashboard's "Who has the best price?"
table. Record only: it changes no pick, no grade, no recorded best price and no frozen rule (docs/market_ev_preregistration.md
reads `venues` and `best_*`, which this column never touches; same treatment as ProphetX).

**Price used (per pick in a 2-pick entry).** A 2-pick standard entry paying X times needs both picks to win, so each pick
costs 1/sqrt(X) per $1 of payout. Two picks at costs c1 and c2 have positive expected value exactly when p1 x p2 > c1 x c2.
- **Underdog:** X = 3.5 (Underdog help center, "Pick'em Standard & Flex Entry Payouts", read 2026-12-09), times the pick's own
  multiplier m as ParlayAPI reports it: cost = 1 / (sqrt(3.5) x m). On the 2026-12-03 snapshot 1,194 of 1,202 sides had a
  reported decimal within 0.04 of sqrt(3.5) x m; a side off by more is dropped (existing rule in `parlay.pickem_cost`).
- **PrizePicks:** standard lines only, X = 3 (third-party sources only; not read on PrizePicks' own site), cost 0.5774.
  Goblin and demon lines change the entry multiplier and are excluded.
- **Sleeper: not shown.** Sleeper Picks is peer-to-peer and pays entry x "VS Score" (Sleeper support, 2026-12-09), and ParlayAPI
  says its flat-payout American prices are conversions, not quoted odds. The per-pick cost the your-venues record uses for
  Sleeper (docs/your_venues_rules.md) is therefore unverified; that record is unchanged.
- Line must equal the pick's line exactly, like every other venue here. National lines; Florida apps may differ.

**What it is not:** a price you can take alone. An entry needs two picks (from two teams), pushes shrink or refund it, and
Underdog says correlated picks can change the payout. It is the break-even per pick, nothing more.

**Backtest on the committed record (descriptive, 2026-12-09):** 922 mix picks from weeks 9-13, each run matched to the
ParlayAPI snapshot within 2.4 minutes. 815 had an Underdog, PrizePicks or Sleeper quote at DK's line or better; on 31 a pick'em
cost beat the best recorded price (30 Underdog, 1 Sleeper), by 0.9 cents per $1 on average, 2.3 at most (last row per pick).
