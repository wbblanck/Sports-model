# TabFM against real prop lines

Written 2026-12-23, before any TabFM bet or return was computed. Will asked for the test ("Yes test it against real
lines") and said it is research only: no real bets. TabFM's weights are licensed for non-commercial use.

The question is Will's: when the price is good AND TabFM likes the same side, do those bets make money?

## Method: the edge audit's, unchanged
TabFM is added to the edge audit (`docs/edge_audit/methodology_v1.md`, locked by its own authors) as one more model.
Prices, fair price, "price edge", "model edge", which bet is taken, grading, labels and intervals are the audit's code and
rules (`scripts/edge_run.py`, `src/nflbet/audit/core.py`). The audit's files, locks and results are not changed.
`scripts/props_tabfm_price.py` runs that code on TabFM with its own output folder and its own lock.

- **Good price:** the venue's price is better than the average no-vig price of the other venues on the same line, by the
  smallest of four ways of removing the house cut.
- **TabFM likes it:** TabFM's chance of the side is above the chance the price needs to break even.
- **TabFM's chances:** the version frozen per market on 2022-2023 (`data/backtests/props_tabfm_freeze.json`), same context
  rows (2018-2021), same inputs. 2023 comes from the exploration forecasts, 2024-2025 from the confirm forecasts, 2026
  weeks 2-15 are forecast now. The chance of going over a line is one minus the forecast's chance of at most that many.

## Coverage
- **Markets (11):** pass attempts, completions, passing yards, passing TDs, interceptions, rush attempts, rushing yards,
  receptions, receiving yards, pass + rush yards, rush + receiving yards.
- **Left out (4):** anytime TD and longest reception, rush and completion. Only 2026 has any of them priced by two venues
  on one line (49, 23, 5 and 4 props), under the audit's 100-bet minimum, and 2024-2025 have none.
- **Seasons:** past props 2023-2025 (judged on 2024-2025) and 2026. Alternate lines far from even money are not run.
  TabFM has no week 1 forecast (its inputs start in week 2).

## What is tested
Three rules that each need both a good price and TabFM, in two sets of games (2024-2025; 2026), so six tests:

| Rule | Bet only when |
|---|---|
| All props | the price is good and TabFM likes the side |
| T1 | the price is good and TabFM's chance is 3%+ above the price's break-even |
| TO (Will's idea) | the price is 5%+ better than the next venue, 3%+ better than fair, and TabFM's chance is 3%+ above break-even |

- **One bet per player, stat and game, $5 flat.** Voids leave the count.
- **A test passes** if it has 100+ bets over 10+ weeks, returns above zero, and its one-sided p (week-clustered) survives
  Holm over the six at 0.05. Otherwise it is **not shown**, or **can't tell** under 100 bets or 10 weeks.
- **Power:** bet counts are taken before any result is read. With n bets near even money the smallest return detectable
  with 80% power at the first Holm step is about 3.24 / sqrt(n) (32% at 100 bets, 10% at 1,000). The counts and these
  figures go into the lock.
- **A pass is not proof.** These are past games that others have examined. Only new games can validate a rule.

## Also reported, not tested
- Every other rule of the audit with TabFM, with the audit's correction over all its earlier tests plus TabFM's, and its
  luck check.
- Among good-priced bets, the return where TabFM likes the side minus where it does not.
- The better-number fair price ("+x"), and for 2026 the earliest-price version with closing-line value.
- The same three rules for TabPFN T-props-2 and for price alone, from the same code.

## Already seen
The audit's results for its other models (props with both conditions: +1.6% on 550 bets in 2024-2025, -0.4% on 370 in
2026; nothing validated), and TabFM's accuracy on 2022-2025. No TabFM bet or return.

## Checks before any TabFM return is read
1. The same code, given TabPFN T-props-2's saved chances, must give the audit's recorded T-props-2 rows.
2. The saved prices and the other models' chances must match the fingerprints in the audit's locks.
3. The 2026 inputs are compared with the audit's separate build of the same rows, and TabFM's chances are compared with the
   market's in every season (no result read).
4. A fresh reviewer checks the verdicts before they are reported. The run refuses to start without its committed lock and
   refuses a second run.

## Amendment 1 (2026-12-23, after the run; no number or verdict changes)
The result page was given more context: price alone beside the earliest-price and Promising rows, 2023 alone, coverage,
and a plain meaning of "Promising". A blank range for a rule with one closing price no longer prints as "nan". `report`
therefore compares every locked file except this one and the script; the bets and results are the run's own.

## Amendment 2 (2026-12-23, after the fresh review; no number or verdict of the six tests changes)
The reviewer rebuilt the six rows exactly. The result page was corrected: it named the wrong "best" test in the
all-rules correction (every corrected p was 1.00, so it took the first); it left out the audit's sentence on prices
without times; price alone is now also shown on only the props TabFM covers, and for all three rules as promised; and
the closing-line value, log loss against the market, coverage, and the unders row's 2026 result are stated.

