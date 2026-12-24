# Anytime touchdown for the audit's models at Kalshi's time-stamped prices

Written 2026-12-23, before any result of these models at a Kalshi price. A separate, labeled test: it changes nothing in [anytime_td.md](anytime_td.md), the audit or the paper rules. "Yes" side only. Research only: no orders, no
real bets. Asked for because the finished test's 2023-2025 prices carry no times and its accuracy comparison rested on 15 weeks. Will: "What matters for anytime TD is predicting accurately on the yes's."

## Prices
Those of the TabFM thread's Kalshi test (its rules, 72de698, and price code, 589de19, on branch `claude/project-thread-lnqs0d`), copied so both tests see the same thing: 8,721 player-games with a usable price in both.
- Kalshi's hourly closing "yes" bid and ask, regular seasons 2025 (weeks 1-18) and 2026 (weeks 1-15). The price is the last hour ending at or before kickoff, no more than 3 hours before it, that has a bid and an ask at most 10 cents apart.
- **Cost of a yes:** ask + 0.07 x ask x (1 - ask), Kalshi's fee. Cost = the chance needed to break even. $5 a bet.
- **Good price:** the cost is below the average break-even of the sportsbooks' "yes" prices for the same player. Their house cut is in that average, so this is weaker than beating a fair price.
  2025: DraftKings, FanDuel and BetMGM (Action Network), **which carry no times**; BetMGM's weeks 16-18 are left out as in the finished test and every bet count is also shown with them.
  2026: the Endzone archive (weeks 8-11), timed; there Kalshi's price is taken no later than the books'.

## Models
The finished test's 55 judged models, same forecasts, plus three not judged: player_sim and game_sim_props (no chance for a player who ended without a stat line) and TabFM (it has its own test).
Quick models already had a chance for every player with enough recent carries or targets. The slow ones (T-props-1, TabICLv2, tabpfn_v2, tft_v1, c1, c2, c3, c6, r_tft, r_lgbm_tft) had answered only players two sportsbooks priced, so
the same programs now answer every player Kalshi priced. All 55 models cover
the same 4,921 player-games (2,479 in 2025, 2,442 in 2026). Repeated answers equal the finished test's, except T-props-1's in 2025 (0.7 points apart on average, 3.3 at most; it is not exactly repeatable). T-props-2 gives exactly T-props-1's chance on touchdowns, so it is copied; the two count as two models, the stricter count.

## Judged, on both seasons together
1. **Accuracy of the yes picks (first).** Each week, the model's ten likeliest scorers against the ten likeliest by Kalshi's middle price (halfway between bid and ask, no house cut), among the players both cover. One-sided t over weeks, one test
   a model, Holm over the models. PASS: corrected p 0.05 or less and a gap above zero. Five and 25 a week, chance ranges and log loss are in the result file or the page, not judged.
2. **The betting rules**, all needing a good price AND the model: **All** (chance above cost), **T1** (chance 3%+ above cost), **TO** (Kalshi pays 5%+ more than the best sportsbook, and chance 3%+ above cost). One test per model and rule with 100+ bets
   over 10+ weeks, week-clustered, Holm over all of them. PASS: corrected p 0.05 or less and a return above zero. Fewer: CAN'T TELL. Otherwise NOT SHOWN.

Seasons are pooled because either alone is small; each is shown beside. Also shown, not judged: the price alone, and the model alone at 3%+ above cost.

## Already seen
- These models' results at sportsbook prices, 2025 and 2026 weeks 8-11 included, so **these seasons are not fresh**. The models were not changed after it. A PASS here would be a lead for the paper rule's record, not proof.
- TabFM's Kalshi rules, code and bet counts. Not its result.
- The paper rule ([td_forward_rules.md](../td_forward_rules.md)) stays as it is whatever comes out.

## Checks
Hand cases for the cost, the chosen hour, the edge and the rules (`tests/test_edge_td_kalshi.py`); the run needs its committed lock and refuses a second run; a fresh reviewer recomputes the verdicts.
