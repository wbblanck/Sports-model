# TabFM on Kalshi's time-stamped anytime touchdown prices

Written 2026-12-23, before the prices were downloaded and before any TabFM result at Kalshi prices. A new test, separate
from `docs/props_tabfm_td_preregistration.md`. Research only: no orders, no real bets. Asked for by the project's
coordinator after Claude found that Kalshi's own API keeps past prices; Will's points stand: "yes" only, and how often the
yes picks score is reported first.

## Prices
- Kalshi's public API: 2025 series `KXNFLANYTD`; 2026 series `KXNFLTD`, the "1+" strike. Regular season only. Hourly
  candles with the closing "yes" bid and ask. Downloaded once to the project files (never committed) and hashed.
- **Kickoff price:** the last candle ending at or before kickoff, no earlier than 3 hours before it. **2026 with a timed
  sportsbook price:** the last candle ending at or before that price's capture time.
- Used only when there is an ask and a bid and the ask is at most 10 cents above the bid.
- **Cost of a yes** = ask + 0.07 x ask x (1 - ask) (Kalshi's taker fee; both series list multiplier 1). Break-even = cost.
  Rounding of fees to the cent is ignored. $5 per bet.

## What "good price" means
Kalshi's cost is below the average break-even of the sportsbooks' "yes" prices for the same player (their house cut is in
it, so this is weaker than beating a fair price).
- 2025: DraftKings, FanDuel and BetMGM from the Action Network files. **They carry no times.** If they were saved after
  Kalshi's kickoff price, the rule sees later information and looks better than it was.
- 2026: the Endzone archive (weeks 8-11), which is timed. Kalshi's price is taken no later than the book's.
- A book under half the other books' average break-even is dropped, as before.

## TabFM
The frozen anytime TD version and the chances already made (weeks 2-18, players with enough recent carries or targets).

## Grading and matching
Rushing, receiving and return touchdowns; no offensive snap and no stat row is void (Kalshi settles an inactive player at
its last fair price, close to a refund). Players matched as the edge audit matches them; unmatched ones are counted.

## Six tests (all need a good price AND TabFM)
| Rule | Bet only when |
|---|---|
| All | good price, and TabFM's chance above Kalshi's cost |
| T1 | good price, and TabFM's chance 3%+ above the cost (chance / cost - 1) |
| TO | Kalshi pays 5%+ more than the best sportsbook (best book break-even / cost - 1), and TabFM 3%+ above the cost |

each on 2025 and on 2026. One bet per player and game. **Pass:** 100+ bets over 10+ weeks, returns above zero, and the
one-sided p (week-clustered) survives Holm over the six at 0.05. Under 100 bets or 10 weeks: **can't tell**. Otherwise
**not shown**. 2026's timed book prices cover under 10 weeks, so its rows cannot pass.

**Power:** before any result, the smallest return detectable with 80% probability at the first Holm step is computed from
bet counts and costs alone and put in the lock.

## Reported first: are the yes picks accurate?
- Each week's 5, 10 and 25 likeliest scorers by TabFM against the same count by Kalshi's middle price (halfway between bid
  and ask): share that scored, with a 95% range for the difference.
- Chance bands and log loss, TabFM against Kalshi's middle price (which has no house cut).
- For each rule's picks: TabFM's chance, share that scored, share needed.

## Reported beside, not judged
- **TabFM only** (no price condition beyond its chance being 3%+ above Kalshi's cost): all weeks of both seasons, at timed
  prices. It answers a different question from the six tests and is labelled that way.
- **Price only** (no TabFM).

## Already seen
TabFM's anytime TD results at sportsbook prices for these seasons (2025 is most of that 2024-2025 test), so **2025 is not a
fresh season**. From Kalshi: market counts, the field names, and one sample candle per series. No TabFM result at a Kalshi
price.

## Checks
Hand cases for the cost, the snapshot choice and the rules; the run refuses to start without its committed lock and refuses
a second run; a fresh reviewer checks the verdicts.
