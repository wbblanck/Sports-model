# Independent review of the edge audit, version 2 (commit 2d2adef)

**Verdict: PASS WITH CORRECTIONS.** The arithmetic reproduces. One real grading error exists (small effect). The larger risk is wording: several "Promising" labels are weaker than they look, and the strongest spread row does not survive a correction over everything that was tried. No row in the audit supports "a proven edge".

How I worked: own pandas/numpy code in /tmp/review2 (lib.py, r1-r5, g1-g4, m1, m2, l1, s2, x1-x5). Offers rebuilt from the quotes files, results rebuilt from the raw nflverse files. No audit code imported, except in one place: the maker fills come from the audit's own `fills()`; I regraded them. Nothing in the repo or data/cache was changed.

## (a) Reproduced rows

| Row | Published | Mine | Match |
|---|---|---|---|
| Offers: past props / 2026 early / games | 147,954 / 43,180 / 73,254 | same rows, same number of other books | yes (16 of 75,043 past venue-lines hold several ESPN BET prices, so a few tie-breaks differ) |
| Raw prices, 120 random unders bets | - | 120 of 120 found in the raw Action Network / ESPN files | yes |
| All props 2024-25, PRICE ONLY | 934, 429-505, -39.80u, -4.3% (-12.8 to +4.3), p .841, Inconclusive | same | yes |
| NEITHER | 12,152, 6154-5998, -447.65u, -3.7%, Negative | same, -447.72u | yes |
| A-1.0 BOTH / MODEL ONLY | 538, +1.7% / 6,995, -4.1% | same | yes |
| B-1.2 BOTH / MODEL ONLY | 533, +0.9% / 6,789, -3.4% | same / 6,788, -3.5% | yes / one tie |
| Average of every model BOTH / MODEL ONLY | 550, +1.6% / 6,934, -2.8% | same | yes |
| Unders PRICE ONLY | 743, 416-327, +11.7% (+5.1 to +18.3), p .0005 | same | yes |
| Unders BOTH, average | 427, 231-196, +8.6% (-1.1 to +18.4), p .040 | same | yes |
| H1 (+x) BOTH, average | 204, 121-83, +11.9% (-4.6 to +28.4), p .071 | same, using the audit's moved price | yes (my own cruder line-moving shape: 469 bets, +8.9%) |
| 2026 early PRICE ONLY | 457, +6.8%, CLV -0.85% on 355 | same bets; CLV from the exact same line only: -0.64% on 331 | yes |
| 2026 early BOTH, average | 208, +10.0% (-10.0 to +30.1), CLV -0.48% on 167 | same bets; same line only: -0.74% on 158 | yes |
| Spread, 3+ other books, TD/FG model, all seasons | 105, 68-31-6, +37.1% (+18.6 to +55.6) | same; my own Elo and score model give the same chances (largest gap 0.00003) | yes |
| Holm and BH, all 7 universes | - | same within rounding of p | yes |
| Romano-Wolf (games; old; 2026 early) | .011; .156; .160 | .009; .163; .150 (own code) | yes |
| Step 2: 167 rows, smallest Holm .441 | - | same | yes, see finding 9 |
| Headline Holm: 12 rows, smallest .476 | - | same | yes |
| Maker, 2 cents, PRICE ONLY | 1,584, 711 wins, -6.2% | 1,584, 709 wins, -6.5% | two outcomes differ; there the audit is right (finding 1) |
| Maker, 2 cents, A-1.0 BOTH | 581, 261 wins, -5.6% | same | yes |
| Labels, all v2 results files | - | no label breaks the written rules | yes |

No BOTH bet I could read (7 universes, the strategies whose bets are kept) breaks either condition, and none doubles a prop.

## (b) Findings

**1. MUST FIX. One player's stats are graded as zero.** Travis Hunter is listed as CB in nflverse stats and WR in snap counts. The settlement table drops his stat row by position, then adds him back with zeros because he had snaps (src/nflbet/engine/data/player_week.py:29 and :39; scripts/edge_frame.py:26). Example: 2025 week 7, 8 catches and 101 yards, graded 0. It touches 15 props in 2025 and 10 in 2026. My first reproduction copied the same position list and missed it; the maker table, which grades another way, exposed it.
Effect on the rows I corrected: all-props PRICE ONLY 2024-25 -4.26% -> -4.06%; 2026 early +6.81% -> +7.36%; 2026 +0.10% -> +0.41%. The unders rows, H1 and the A-1.0, B-1.2 and average BOTH rows do not move, and no label I checked changed. I did not regrade all rows. It needs a version 3 of the props universes. Anything else that uses that table may have the same error; I did not check.

**2. MUST FIX (wording). The spread row's Holm p of 0.040 covers only its own family of 534 rows.** The seven universes hold 5,441 all-season tests; over those the same p (0.000075) becomes 0.41. With the "+x" fair price the same rule and model give 119 bets, +27.0%, Holm 1.0. Another 2,280 BOTH rows in the games universe had under 100 bets and are outside the count.

**3. MUST FIX (wording). That row is not a pre-chosen row, and its official label is CAN'T TELL.**
- The label seasons (2022-26) hold 10 bets, all from 2022-23. "Promising" is only the all-seasons label.
- The rule "three or more other books" is not in headline_rows.psv. The row chosen beforehand for this model (G26, All spreads) is -3.0% on 61 bets in 2022-26 (+16.7% on 263 over all seasons).
- 66 of the 105 bets fall in 2016-2020, the seasons its constants were fitted on (data/backtests/elo_constants.json, batch3_constants.json).

**4. MUST FIX (wording). The all-seasons spread and total labels do not carry into recent seasons.** 278 of 534 all-season BOTH rows are Promising. In 2022-26 those same 278 rows have a median return of -15.9%, and 16% are ahead (median 24 bets each). Any table of the 278 needs this beside it.

**5. MUST FIX (wording). H1's label leans on the week that suggested the rule.** 36 of the 204 bets, and 13.2 of the 24.3 units, are 2024 week 15. docs/props_confirm_preregistration.md:14-16 says H1 came from that week. Without it: 168 bets, +6.6% (-9.0 to +22.2), p .19, Inconclusive. Also, 187 of the 204 bets have no other book on the same line, so their "good price" comes from the line-moving formula, not from a price anyone posted.

**6. SHOULD FIX. The "independent books" threshold matters for the spread row.** Books are merged at 60% identical quotes (scripts/edge_game_frame.py:32). Several pairs sit just below: DraftKings/SugarHouse 0.60 (rounded; just under the cutoff), Caesars (Colorado)/Westgate 0.56, MGM/Caesars (Colorado) 0.51, Westgate/Wynn 0.50. Merging pairs at 50%+ (and Unibet with DraftKings/SugarHouse, my choice): 82 bets, +27.7%, p .006, under the 100-bet minimum; the price condition alone falls from +8.4% to -6.7%. At 40%+: 60 bets, +29.0%. "Betradar" (a data company) and "Fantasy911.com" are counted as books and as places to bet; dropping both leaves 96 bets, +36.3%.

**7. SHOULD FIX. 2026 early: 221 of 424 rows are Promising, but 209 of the 221 have negative closing-line value** and none has a CLV range above zero. The 221 should never be shown without that. They also share one 11-week sample.

**8. SHOULD FIX. The season check in "Promising" does almost nothing.** With two judged seasons one may lose, and with one season it repeats "return above zero" (src/nflbet/audit/core.py:300). In the props files no row failed on it for the judged seasons. "Without the best market" is skipped for spread-only and total-only rules. Say so beside the label.

**9. SHOULD FIX. Step 2's smallest Holm p rests on 2 bets** (R3 with game_sim_props, 2 wins, p .0027). 53 of the 167 rows have under 100 bets in 2026. The rules say Holm runs over all rows taken forward; two with no p are left out, so it runs over 165 (scripts/edge_step2.py:23). The conclusion is unchanged: nothing passes, and median returns went from +8.3% to +0.7% (58 plain rows) and from +9.9% to -4.2% (109 "+x" rows).

**10. SHOULD FIX. Rules said to be kept as written but were not** (methodology_v1.md:50 does not list these):
- E1 needs $20 or more fillable at Kalshi (docs/sharp_soft_confirm.md); the code has no such test (scripts/edge_run.py:96) and the inventory omits it.
- M1 needs three books on the line; its headline row S29 is "All props" with one other book.

**11. SHOULD FIX. False sentence in amendments.md:8:** "No row there can reach 100 bets, so every label is CAN'T TELL." True for BOTH rows only. old_wide has 13 Promising, 114 Inconclusive and 1 Negative; 2026_wide has 1, 684 and 98.

**12. SHOULD FIX. Inventory facts.** S11 says seven stats; the rule used nine (src/nflbet/props/screener.py:19). S03 says 11 prop stats; H1 excluded passing TDs and interceptions. The code uses the right nine.

**13. NOTE. The luck check is sound, but its yardstick must be named.** "Luck" there means every price is exactly fair, so bets return zero on average, not that they lose the house cut. The methodology says so. My small version (287 past-props rows, 60 runs, 53 really Promising):

| Make-believe world | Mean Promising rows by luck | 95% point |
|---|---|---|
| Zero expected return (the audit's) | 17.9 | 85 |
| Each bet loses its own book's cut | 1.3 | 3 |
| Other books' fair price is the truth | 89.6 | 247 |

So "no more than luck" is right only against the zero-return world. The spread is very wide because one draw moves all of a player's bets, so the mean alone misleads (median here 2.5).

**14. NOTE. Two "Promising" headline rows of 105, both unders, Holm .476 and .783.** Three headline rows are missing because they wait for part 2, among them S41 (TO, Will's own combined rule, with T-props-1). Do not report TO with that model as tested.

**15. NOTE. The maker table is negative at every size and is labelled CAN'T TELL only because it spans 6 weeks.** 2 cents: -6.2% (-12.2 to -0.3); 3 cents: -8.9% (-15.7 to -2.0). Fills need 10 contracts traded strictly below our price, which is a reasonable, cautious rule. Limits: tiny size, one offer never repriced until 10 minutes before kickoff, and the price edge holds when the offer is placed, not when it fills.

**16. NOTE. ESPN BET props cannot be shown to be pregame by time.** 96% of the main-stat rows were last updated after kickoff, typically 6 hours. I found no sign of in-game prices: on 8,818 shared lines ESPN BET and DraftKings are equally accurate (log loss .6887 and .6890).

**17. NOTE.** Version 1 and 2 past-props results differ only in 3 cells of `best_market` (ties). All 34 fingerprints match the lock; only core.py differs between the locks. No Market Hawk forecast touches 2025. No 2026 quote is after kickoff.

### Why the unders do well (2024-25)
- **Mostly direction.** Every under at the best price of its most-posted line returned +0.3% (12,152); every over -10.2%. Overs with a good price lost 13.2% (717).
- **Books disagreeing marks these props.** Where DraftKings and ESPN BET differ by 3+ points at the same line, overs hit about 44-45% whichever book is higher, against 48% where they agree.
- **Price then adds.** The same 743 bets at a worse book returned +2.6%. Good-price unders beat the rest by 11.9 points (standard error 3.4).
- **But a bigger edge is not better:** 0-1 point +11.3%, 1-2 points +21.9%, 2-3 points +15.0%, over 3 points -4.2% (114 bets).
- **The model does not add.** Good-price unders the average model liked: +8.6%; those it did not: +17.5%. 3 of 53 models show liked above not liked.
- **No single part carries it.** 2024 +9.6%, 2025 +13.0%; dropping any stat, venue or season leaves +9.6% or more. One bet per player-game +10.0%; one per game +7.0% (-5.1 to +19.0). Players without a stat row: 5 bets; without them +11.1%. No voids. 508 of 743 rest on one other book (+10.7%).
- **It did not repeat in 2026:** PRICE ONLY 546 bets, +2.1% (-9.4 to +13.6); BOTH 295 bets, -0.1%.

### Leak check on the spread row
- Ratings use only earlier weeks: my own Elo matches on 7,500 games.
- Side and sign are right: 79 of 105 lines equal the schedule's closing spread, 22 are half a point off, 4 are 1 to 2 points off. 9 are better than the close, 17 worse, so it is not a better-number effect.
- 100 of 105 prices found in the raw ESPN file; the other 5 are bet365 from the second archive.
- By season: 2014-15 22 bets, +53%; 2016-20 66, +33%; 2021 7, +46%; 2022-23 10, +22%; none after 2023. Without the best season by units (2014): +34.2% on 89. Without any one venue: +31% or more.
- Good prices with 1 or 2 other books, same model: +2.5% on 159. The model alone, 3+ books: -3.2% on 1,506.
- All 63 models with 30+ bets are ahead on this rule (median +22.8%) because they bet much the same 179 games; the price condition alone made +8.4% (p .13). They are not 63 confirmations.

## (c) Not checked, and why
- Training windows and fits of the prop models and Market Hawk models: I took the saved chances as given. Only the Elo and TD/FG model was rebuilt.
- 2026 saved prices against their raw files (I started from quotes.parquet), and the book-merging step itself.
- Whether any untimed price was really on offer: the data cannot show it.
- Maker fills with my own code, and maker rows other than the 2-cent ones.
- Contrast, grid, weights, calibration and strict files, beyond the rows quoted here.
- Part 2 (slow models): no results exist yet.
- Repos outside this one (Market Hawk, NFL_ATS): their inventory lines were not compared with the originals.

## (d) Inventory
Missing strategies:
1. **Signal screener** (docs/screener_explore.txt, scripts/screener_explore.py): bet every DraftKings prop with 1, 2, 3 or 4 signals agreeing, or the top 3, 5, 10, 20 a week. S12 covers three signals only. Class: MODEL ONLY.
2. **T-props-2 and B-1.2 against DraftKings by size of model edge** (docs/props_tabpfn_b12_price_phase1.md): 0-3%, 3-6%, 6%+. MODEL ONLY; the T1 rows cover it in part.
3. **S1 on ParlayAPI and S1 "your venues"** (data/live/s1pa_*, s1_yv_*): live versions of S1 not named. G07 names only the spread version.

No missing model found among the names I searched.

Classifications checked against this repo's docs: S03 H1, S26 E1, S29 M1, S32 K, S12 V2, G06 Bet Now, G17 C1, S41 TO: all 8 agree. K and the props mix contain DraftKings' own price, so K is BOTH on paper but not with an independent model; the audit says this.

## (e) What may be said

**Sentences that would mislead**
- "Betting unders at a good price made 11.7%" without: past data, untimed prices, 2026 at +2.1% and -0.1%, and the model not helping.
- "A 68-31 spread system that survives correction for many tests."
- "278 spread and total rows are promising" or "221 of 424 early-2026 rows are promising".
- "Both conditions together beat either alone." On all past props BOTH is +1.6% against -4.3% (PRICE ONLY), but its range includes zero; on unders, BOTH is worse than price alone.
- "Will's combined rule was tested and failed": its named model is still to come.

**Unders row.** May say: on 2024-25 saved prices, unders priced better than the other books' average returned +11.7%, and no single season, stat or book explains it. May not say: that the model condition helped, that the bets could really have been placed, or that it held up in 2026.

**Strongest spread row.** May say: no leak or sign error was found; it is a small sample from 2014-2023, mostly from the seasons the model was fitted on. May not say: that it passes correction for everything tried, that it is supported in 2022-26 (10 bets), or that it is a current edge.

**Overall.** Nothing is validated. No past-props row taken forward passed the 2026 reading. That is a fair result, provided the MUST FIX items are corrected and the rows above carry their caveats.
