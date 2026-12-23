# Rule N1, DraftKings price vs Novig: pre-registration (2026-12-22)

Will asked for it on 2026-12-22, beside E1 (DraftKings vs Kalshi) and E2 (DraftKings vs BettorEdge) of `docs/sharp_soft_confirm.md`.
Written and committed before any result of this rule was computed. Code: `scripts/novig_dk_rule.py`, tests `tests/test_novig_dk_rule.py`.
**Amendment 2, near the end, is the current rule. It replaces the verdict and the bets of Amendment 1 and of the text below; prices, stats, weeks and grading stay.
Amendment 3 adds a second folder of DraftKings downloads and changes nothing else.**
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

## Amendment 1 (2026-12-22)
Will asked "What about the 4 different devigging methods?" and "What else did you miss?" No bet of the test weeks exists yet. **Seen before this amendment:** the
look-back of the first version (proportional, seven stats, weeks 10-15: 195 bets, -2.2%). The other three methods' results had not been computed.

1. **All four house-cut methods are judged:** proportional, additive, power and Shin, each used for both DraftKings' and Novig's price. Each method makes its own list of
   bets. Holm over the four at one-sided 0.025/4, so the strictest step is 0.025/16; each method gets its own PASS, LOSES, NOT SHOWN or CANNOT BE JUDGED. When the two
   sides cost 100% or more together, additive and Shin give the same number; Novig's may cost 98-100%, where Shin divides like proportional.
2. **Two stats added:** passing + rushing yards and rushing + receiving yards. Both venues' saved prices have them; copying E1's seven had left them out.
   Anytime touchdown, passing touchdowns, interceptions and the three longest stats stay out: our DraftKings download does not ask for them.
3. **Reported beside the verdict, not judged:** (a) the bets whose Novig price was read before DraftKings' prices were downloaded, which a bettor could have
   acted on; (b) closing-line value against DraftKings' last saved price on the same line, from its last
   download before kickoff. If that download only has another line, the bet has no closing-line value and is counted as moved the bet's way or against it. If there was
   no later download, it is left out. So this number covers only part of the bets, and not a random part.

**Counts, weeks 10-15, nine stats (no result read).** Sides flagged: proportional 197, additive 220, power 225, Shin 220. For the first version's 195: the largest
gap is 8.6 points, and one is above 8; the price was downloaded a median of 107 minutes before kickoff, 20 of them more than a day before; 97 had Novig read after
DraftKings' download.

**Smallest return found with 80% probability, at the strictest Holm step** (same assumptions as above):

| Bets | 300 | 600 | 1,000 | 1,500 |
|---|---|---|---|---|
| Return | 22.7% | 16.0% | 12.4% | 10.1% |

**Fresh review of this amendment, before the look-back was rerun.** The formulas, the Holm steps, the combined stats and the counts were recomputed and matched. Changed
because of it: a gap of exactly 3 points now counts under every method (rounding noise had dropped four Shin bets, 216 before, 220 now), and closing-line value no longer
falls back to an earlier price after the line moved. Not checked: DraftKings' and Novig's own rules for combined stats, overtime and voids.

## Amendment 2 (2026-12-22): judge the price, not the bets
Will asked how an expert statistician and betting researcher would review the rules, and said yes to the changes. No game of the test weeks has been played with both
prices saved. **Seen before this amendment:** the look-back of Amendment 1 (returns of -2.2% to -5.7% over the four methods). **Not computed before it:** the judged
number below, on any week. A fresh reviewer checked this amendment and its code before that number was computed.

**Why.** If Novig's fair chance is exactly right, the flagged bets of weeks 10-15 return about 2% on average. A test on returns needs about 27,000 bets to see that at
the strictest step; the test weeks give about 1,000.

1. **Judged: does Novig's price add to DraftKings'?** One logistic regression over every prop both have at the same line: log-odds(over) = intercept per stat + b x
   log-odds(DraftKings) + **c** x (log-odds(Novig) - log-odds(DraftKings)). c is Novig's weight: 0 means its difference from DraftKings says nothing about results, 1 means
   it is right in full. The test is one-sided for c above zero: the week-clustered t statistic of the score at c = 0, t with weeks - 1 degrees of freedom
   (`src/nflbet/quant/line_test.py`). Stats with under 50 props share the intercept of the smallest stat that has 50.
2. **Only prices a bettor could have seen.** Novig must have been read before DraftKings was downloaded, and at most 30 minutes from DraftKings' own update time. Before,
   Novig could be read later, with later news. Each prop counts once in the judged test, at its last such look before kickoff.
3. **Four house-cut methods, one verdict.** The largest of the four p-values must be at or below 0.025/4 (fourth venue tried). Needing all four takes no further correction.
   - **NOVIG ADDS TO DRAFTKINGS' PRICE:** at least 1,000 props in at least 5 weeks, and that p-value.
   - **NOT SHOWN:** the same minimum, without it. **CANNOT BE JUDGED:** fewer props or weeks.
4. **Reported, not judged: the bets.** The 3-point rule at DraftKings' price, now taken at the **first** gap a bettor could have seen, not the last price. Beside each return:
   the return of betting the under on the same props whatever Novig says, the average return if Novig were exactly right, and closing-line value as in Amendment 1. A
   verdict that Novig adds is not a verdict that these bets make money.

**Counts, weeks 10-15 (no result read).** 1,075 props: 206, 589, 0, 0, 260 and 20 by week. Sides flagged: proportional 133, additive 158, power 160, Shin 158; for
proportional, 112 of 133 are unders. If Novig were exactly right they would return 1.8% to 2.0% on average.

**Power** (results made up on the saved prices, 21 weeks, 200 runs each; `power(sims=200)` in
`scripts/novig_dk_rule.py`). With few props, NOT SHOWN says little: at 3,000 the test would miss a fully right Novig 85% of the time.

| Props | c = 0 | c = 0.5 | c = 1 |
|---|---|---|---|
| 3,000 | 0% | 6% | 15% |
| 5,000 | 0% | 6% | 39% |
| 7,000 | 0% | 10% | 56% |

**What it needs.** The "Refresh all" run saves DraftKings first and Novig after it, so one run alone gives no prop a bettor could have seen in time; week 15 has 20 props for
that reason. Unless DraftKings is also downloaded after Novig, the test weeks may end as CANNOT BE JUDGED.

## Amendment 3 (2026-12-23): DraftKings is also downloaded after Novig

Written before any week 16 game was played and before the first such download was made.

- "Refresh all" now downloads DraftKings a second time, right after the Novig books are read (`scripts/fetch/dk_after_novig.py`), into
  `data/live/parlay_after_novig/`. N1 reads both folders, and each file is one DraftKings download. Pairing, the 30-minute limit, the judged test, the bets, the
  closing-line value and the pass mark are those of Amendment 2.
- The new files are stamped to the second, just before the request. The files in `data/live/parlay/` are stamped to the minute.
- It is a separate folder because D1, D2, Engine Test M, the T-props price test and the Agreement tab's TabPFN sides take the last file in `data/live/parlay/` before
  kickoff. Their prices do not change.
- The folder starts with week 16, so the look-back over weeks 10-15 is unchanged.
- No download is made when the run read no Novig books, or when the trackers last recorded fewer than 200 of the month's free calls left.
