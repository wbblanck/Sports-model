# TabFM against real anytime touchdown prices

Written 2026-12-23, before any TabFM anytime TD bet or return was computed. The first price test
(`docs/props_tabfm_price_preregistration.md`) left anytime TD out. That was Claude's mistake: the harness it reused drops
quotes that have a "yes" price only, and Claude did not check. Will asked why. Research only: no real bets.

## What "good price" means here
Most books post only "yes", so the house cut cannot be removed and no fair price exists. So the rule is weaker than in
the first test, and is named plainly: **a price is good when it pays more than the other books pay for the same player.**

- For each player and game, each book's price gives a break-even chance (1 / decimal odds).
- **Price edge** = the average break-even chance of the OTHER books, minus this book's. Good price: above 0.
- At least one other book. A quote whose break-even chance is under half the others' average is dropped as an error.
- "Yes" side only. One bet per player and game: the largest price edge. $5 flat.
- Pinnacle counts as another book but is not bet (it takes no US bets).

## TabFM
The frozen anytime TD version (`data/backtests/props_tabfm_freeze.json`), P(1+ touchdowns). 2023 forecasts are the
exploration's, 2024-2025 the confirm's; 2026 is forecast now the same way. **TabFM likes it** when its chance is above the
price's break-even.

## Prices
- 2023: DraftKings, FanDuel and bet365 from the saved archive, no times. **Reported beside the tests, not judged**, because
  TabFM's version was picked using 2022-2023 results.
- 2024-2025: DraftKings, FanDuel and BetMGM (and BetRivers where saved) from the Action Network files; ESPN BET's last
  price. No times, so two books may not have been live together: **not evidence that a bet was available.**
- 2026: every saved price with a time: the Endzone archive (weeks 8-11), and Novig and Pinnacle from the edge audit's
  quotes, each prop taken at one moment (the latest with 2+ books within 15 minutes). The week 4 Action Network lines
  have no times and are left out.

## Who gets a TabFM chance
Only players with enough recent carries or targets (the sample TabFM's accuracy test used), from week 2, who played. Among
priced players who played in 2025 weeks 2+, that is 1,643 of 3,644 player-games; the other 2,001 are mostly long shots
(books' average chance 9.7%; they scored 6.9% of the time, against 25.7% for the covered ones). They are in "price alone,
all players" but cannot be in any TabFM bet. 2024 has almost no prices at two books after week 1 (29 covered player-games),
so 2024-2025 is in effect 2025. In 2023, 2,971 of 16,618 archive prices carry no player id and are left out.

## Six tests
| Rule | Bet only when |
|---|---|
| All | the price is good and TabFM likes it |
| T1 | the price is good and TabFM's chance is 3%+ above break-even (chance / break-even - 1) |
| TO | the price pays 5%+ more than the next book and TabFM's chance is 3%+ above break-even |

each on 2024-2025 and on 2026. **Pass:** 100+ bets over 10+ weeks, returns above zero, and the one-sided p
(week-clustered) survives Holm over the six at 0.05. Under 100 bets or 10 weeks: **can't tell**. Otherwise **not shown**.
2026 has fewer than 10 weeks of prices, so its rows cannot pass; they are reported anyway.

**Power:** before any result, the smallest return detectable with 80% probability at the first Holm step is computed from
the bet counts and prices alone (the spread of a return if each bet won exactly as often as its price implies), and put
in the lock.

## Accuracy on the yes picks (Will, 2026-12-23: "What matters for anytime TD is predicting accurately on the yes's")
Added before the lock. Only "yes" is bet. Reported first, without pass/fail:
- Each week's 5, 10 and 25 likeliest scorers by TabFM against the same count by the books' average price, among players two or
  more books priced: the share that scored, and a 95% range for the difference (weeks resampled).
- When TabFM (and when the books) give a chance in a 10-point range, how often the player scored.
- For each rule's picks: TabFM's average chance, the share that scored, and the share the price needed.

## Also reported, not tested
Price alone (on all players, and on the players TabFM covers), TabFM alone at the best price, and TabFM's log loss on
these player-games against the books' average break-even (which includes the house cut).

## Already seen
TabFM's anytime TD accuracy on 2022-2025 (2024-2025: not shown against the simple baseline); the first price test; and
Test N's look at Engine A on DraftKings anytime TD (-12.9% on 2024-2025), and, from checking who has a TabFM chance, the
scoring rates in the section above. No TabFM anytime TD bet, return or accuracy figure on priced players.

## Checks before any return is read
1. Hand cases for the price edge, the screen, the pick and the settlement.
2. Grading against the model rows' own touchdown outcomes for the same player-games.
3. The run refuses to start without its committed lock and refuses a second run. A fresh reviewer checks the verdicts.

## Amendment 1 (2026-12-23, before any result was written or shown)
The first run stopped with an error and wrote and printed nothing: 2023 touchdown results were not being loaded, so 2023 had
no graded players. One line fixed (`results()` now loads 2023) and the lock made again; bet counts, rules and prices are
unchanged. The grading check before the lock had shown this (2,782 rows ungraded, all of 2023) and Claude missed it.
