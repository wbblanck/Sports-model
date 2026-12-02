# Novig pregame taker fee from 2026-12-01

Source: docs/evidence/novig_docs/fees_from_dec1_20261125.md. From Thursday 2026-12-01 a Novig taker pays
0.03 x P x (1 - P) per $1 of payout on game markets before the game starts (live stays 0.06). Before that, pregame was free.

## What changed in code
`nflbet.sources.venues.nv_fee(m, p, now=None)` adds min(record coefficient, 0.03) x p x (1 - p) to a pregame quote
on a `WHEN_LIVE` market once `now` is on or after `NV_PREGAME_FROM` (2026-12-01 00:00 US Eastern; the docs give no time
or zone, so the earlier reading is used and a quote is never too cheap). Every Novig price in the repo goes through
`nv_fee`: the per-pick best venue (`props/bestprice.py`), the "Who has the best price?" venue table and venue rows
(`props/your_venues.py`, `dashboard.py`), spread quotes, and sharp-lag. The rebate is ignored (Will's stakes are far
below Tier 1's $100,000).

The rule is dated in code because the market's own fee record has no pregame field today. **Re-check the record on
2026-12-01**: if Novig starts to show the pregame fee in the record, the code could charge it twice or the wrong rate.

## Other exchanges (report only, nothing changed)
- Polymarket US: all-in price includes 0.0695 x p x (1 - p) (or the market's own `feeCoefficient`); evidence file
  docs/evidence/polymarket_us/fee_schedule_20261014.md. Not re-checked against the live schedule today.
- Kalshi: ask plus M x 0.07 x p x (1 - p), M from the series' fee record; an unknown fee type is never priced as best.
  Per-fill rounding up to the cent is not modelled (also true of Polymarket).

## Frozen rules
- **K / Mo (docs/ev_rules_2026_preregistration.md)** use "the cheapest all-in cost per $1 of payout". All-in already
  means fees as charged, so counting the real Novig fee applies that definition; the rules, sample and pass criteria are
  untouched. Weeks 11-12 are before Dec 1 and keep their recorded prices; weeks 13-18 (about 6 of 8 weeks) get the fee.
  The records and the data files are not rewritten.
- **Engine paper fills (docs/engine/paper_rules.md)** take Novig's fee from the market's fee record
  (`engine/pricing.taker_fee`, saved with the quote), which engine code is not allowed to change. If the record still
  says `WHEN_LIVE` after Dec 1, paper fills would be priced without the fee, understating cost by at most 0.75 cents
  against the 3-cent edge threshold. Not changed: needs Will's decision (see the PR).

## What the fee would have done (descriptive, weeks 11-12 data, `scripts/novig_fee_counterfactual.py`)
Only week 11 is graded so far. Same picks, Novig prices raised by the fee:

| | As recorded | With 0.03 Novig fee |
| --- | --- | --- |
| K (market EV > 0) | 22 bets, 11-11, -1.82u | 5 bets, 2-3, -1.34u |
| Mo (model EV > 0) | 84 bets, 50-34, +5.07u | 77 bets, 45-32, +2.54u |

Novig was the best price on 110 of 133 graded picks; with the fee another venue is best on 24. The best cost on
those rose by 0.73 cents (median), 0.75 cents at most. This is a what-if on a week already used elsewhere, not a test.
K's pass bar is 30 bets in 5 weeks: if the fee cuts K by this much, that bar may be hard to reach.
