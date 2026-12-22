# Rule N1, DraftKings price vs Novig: pre-registration (2026-12-22)

Will asked for it on 2026-12-22, beside E1 (DraftKings vs Kalshi) and E2 (DraftKings vs BettorEdge) of `docs/sharp_soft_confirm.md`.
Written and committed before any result of this rule was computed. Code: `scripts/novig_dk_rule.py`, tests `tests/test_novig_dk_rule.py`.
Uses prices already being saved. It records no picks and places no orders.

## Rule
**N1:** when Novig's no-vig chance of a side is at least 3 points above DraftKings' no-vig chance, at the same line, bet that side at
DraftKings' price, 1 unit.

- **Markets:** the seven of E1 and E2: receptions, receiving yards, rushing yards, carries, passing yards, passing attempts, completions. Full game.
- **DraftKings price:** `data/live/parlay/`, timed by DraftKings' own last update as the feed reports it (never later than the download).
- **Novig price:** `data/live/novig_books/`, matched exactly by `engine.contracts`. No-vig chance of the over = cost of the over / (cost of over + cost of
  under), each the average cost of $20 of payout, before fees. Both sides must be fillable for $20, and the two costs together must be from 98% up to (not
  including) 110%.
- **Paired in time:** the two prices are at most 30 minutes apart, and both were saved before kickoff (kickoff from the nflverse schedule).
- **One bet per game, player, market and line:** the last DraftKings price before kickoff that has such a Novig price. If the line changed, each line can
  give one bet, as in E1 and E2.
- **Grading:** as E1 and E2. nflverse player stats by name and team; no stat row but offensive snaps = 0; neither = void. Pushes and voids are dropped.

The 3 points and $20 are E1's numbers, copied, not chosen on any Novig result. The house-cut screen is the repo's standard one. The 30 minutes was chosen from
counts of matched prices only (below).

## What had been seen
- E1 and E2's exploration (2026 weeks 5-8) and their interim through week 15: E1 +5.4%, E2 +4.8%. N1 was asked for after that interim was shown.
- The fair-price test (`docs/fair_price_preregistration.md`, branch claude/project-thread-9k072e) used results of weeks 10-15 for related questions: betting at
  Novig against other venues, and whether other venues' prices add to Novig's. The engine paper fills, the Outliers tracker and the Agreement tracker have also graded
  some of those weeks.
- For this rule: counts only.

## Weeks
- **Look-back, never judged:** 2026 weeks 10-15. Novig prices were first saved in week 10. These weeks cannot decide anything, because the rule was asked for after E1's
  results on the same weeks were known.
- **Test:** 2026 weeks 16-18 and 2027 weeks 1-18, judged once after 2027 week 18. Looks before that are descriptive and change nothing.
- E1, E2, D1 and D2 are untouched and keep their own verdict after 2026 week 18.

## Verdict
Return per unit bet, with weeks as the independent units (week-clustered standard error, t distribution with weeks - 1 degrees of freedom), one-sided 0.025/4 in
each tail: Novig is the fourth venue tried for the same idea, after Kalshi (E1), BettorEdge (E2) and ProphetX (explored, not taken forward). With one test here,
Holm and this simple division are the same. The verdict is written once to `docs/novig_dk_verdict.md`; interim looks go to `docs/novig_dk_report.md`.

- **PASS:** at least 30 bets in at least 5 weeks, and the whole range is above zero.
- **LOSES:** the same minimum, and the whole range is below zero.
- **NOT SHOWN:** the same minimum, and the range includes zero.
- **CANNOT BE JUDGED:** fewer bets or weeks.

## Counts and power (no result read)
| 2026 week | Props with both prices | Sides flagged | of which overs |
|---|---|---|---|
| 10 | 198 | 13 | 4 |
| 11 | 580 | 49 | 12 |
| 12 | 0 | 0 | 0 |
| 13 | 20 | 0 | 0 |
| 14 | 566 | 78 | 5 |
| 15 | 324 | 55 | 4 |

With 15 minutes instead of 30, weeks 10, 11, 14 and 15 give 13, 43, 37 and 24 flags. With 60 minutes, weeks 10, 11, 13, 14 and 15 give 17, 50, 5, 109 and 78.

Smallest true return found with 80% probability at this level, if one bet's result has a standard deviation of 0.93 units (worked out from D1's win rate and return)
bets are independent and they fall in 21 weeks. Bets in one week are not fully independent, so the real figures are larger.

| Bets | 300 | 600 | 1,000 | 1,500 |
|---|---|---|---|---|
| Return | 19.4% | 13.7% | 10.6% | 8.7% |

## Limits
- A bettor could act only once both prices were seen. Of the 195 flagged sides, half had the Novig price read after DraftKings' prices were downloaded; against
  DraftKings' own last update, Novig was read a median of 4.8 minutes later. DraftKings' price may have moved by then.
- 170 of the 195 flagged sides are unders. Over all pairs Novig's chance of the over is 0.67 points below DraftKings' on average.
- Weeks with no price download before the games give no bets. They are absent, never filled in later.
- One saved Novig folder (20261212T100935Z) is cut short and is left out.
- Whole-number Novig lines are not matched (`engine.contracts`).
- The test needs the same price downloads to run in 2027.

## Changes after an independent review (2026-12-22, before any result was read)
A fresh reviewer checked the first saved version (commit cf5efbd), recomputed 30 pairs from the raw files with no mismatch, and found four things, all changed here:
1. The range was a week bootstrap. With no edge planted, its lower end was above zero 2% to 4% of the time instead of 0.8%. It is now the t-based range above; in 4,000
   planted seasons with no edge at 5, 8 and 21 weeks it stays at the stated level (`tests/test_novig_dk_rule.py`).
2. The level counted three venues. ProphetX had been explored too, so it is four.
3. An interim run could have erased the verdict and let it be judged again. The verdict now has its own file, and it is written even with no bets.
4. The note on which price came first was wrong and is corrected.
