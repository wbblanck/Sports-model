Excerpt, read 2026-11-25 from https://docs.novig.com/api/concepts/fees.md (section "From December 1, 2026") and
https://docs.novig.com/fees.md. Quoted, not paraphrased.

> Starting December 1, 2026, takers also pay a fee before a game starts. The live fee doesn't change.
>
> | Market | League | Pre-game | Live |
> | Game line | any | `0.03` | `0.06` |
>
> At `0.03`, a fill of 10 000 @ 0.50 costs the taker $0.7500.
> A pre-game fill earns no maker credit.
> Read `fee` from the market. Never work it out from this table.

Fee = c * P * (1 - P) * N * 1 cent, P = execution price, taker only; "We decide whether an event is live at match time."
Taker Rebate Program (also from Dec 1): rebate on taker fees by 30-day volume; Tier 1 needs $100,000. Not modelled.
The API changelog (checked 2026-11-25) says nothing yet about how `market.fee` will show the pregame coefficient. On
2026-11-25 a live NFL SPREAD market's fee record was {"coefficient": "0.06", "makerCredit": "0.25", "charged": "WHEN_LIVE"}.
