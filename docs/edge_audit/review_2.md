# Second review of the edge audit (version 3 at 3746f6a, and report doc revision 12)

**Verdict: PASS WITH CORRECTIONS.** The version 3 tables reproduce and the main conclusion holds: nothing is validated. The report needs changes first. One sentence is false (item 1), one row counts half the bets it should (item 2), one main claim is stronger than its evidence (item 3), and several first-review caveats did not reach it (item 4).

## 1. Were the first review's corrections made?

| Item | Status | Evidence |
|---|---|---|
| (a) Travis Hunter | Made | v3 grades match his real stats (2025 week 7: 8 catches, 101 yards). 15 props in 2025, 12 in 2026. In the saved v2 and v3 bets of the two main props sets, no other player's result changed. In 2019-2026 no player-week was added or removed; besides Hunter only two linebackers changed (2019-20, seasons not used). A defender is added only if the snap file lists him at an offensive position with offensive snaps that week. |
| (b) Market EV M1 | Made | Own code: price-only 324 bets, -1.0%, same as v3. Average instead of the old median is stated. The old test was 2025 only. |
| (b) Screener | Partly | Signals and ranking match my rebuild exactly (6,591, 3,785, 180 and 720 rows). But for BOTH and MODEL ONLY, props without a chance from that model are dropped BEFORE the weekly ranking. With the average model only 110 of 180 "top 5" props are the true top 5. This is not among the stated differences. Effect is tiny: 2 bets, or 1 done strictly. |
| (c) Holm and BH over everything | Made | Own code agrees to rounding. All seasons: 5,756 tests, smallest Holm 0.4317, smallest FDR 0.40. Judged seasons: 3,610 tests, smallest Holm 0.5126. No row with enough bets is missing. |
| (d) Step 2 | Made | 168 rows, Holm over all, the 2 empty p-values count as 1. Smallest Holm 0.449, still the row with 2 bets. |
| (e) Lock v3 | Made | The check passes; every fingerprint matches. |
| Finding 1 (MUST) | Made | See (a). |
| Finding 2 (MUST) | Mostly | 0.43 is in section F. The "+x" version of the spread row (119 bets, +27.0%, Holm 1.0) is not mentioned. |
| Finding 3 (MUST) | Partly | "10 bets since 2022" and "not chosen beforehand" are there. Missing: 66 of the 105 bets are in 2016-2020, the seasons the model was set on (only in forward_candidates.md), and the pre-chosen row for this model is -3.0% on 61 bets. |
| Finding 4 (MUST) | Made | Section F. |
| Finding 5 (MUST) | Partly | "36 of 204" and +6.6% are there (I recomputed 168 bets, +6.6%, -9.0% to +22.2%). Missing: 187 of the 204 bets had no other book on the same line, so the "good price" comes from a formula. |
| Finding 6 (SHOULD) | Not made, not stated | Merging similar books takes the spread row to 82 bets, +27.7%. A data company and a fan site count as books. Neither the amendments nor the report says so. |
| Finding 7 (SHOULD) | Made | 221 and 209 recomputed in v3. |
| Finding 8 (SHOULD) | Not made, not stated | The season check does almost nothing; it was to be said beside the label. |
| Finding 9 (SHOULD) | Mostly | Holm fixed. The report does not say that 53 of the 110 "+x" rows have under 100 bets in 2026. |
| Finding 10 (SHOULD) | Made | M1 fixed; E1's $20 rule stated, row marked partial. |
| Finding 11 (SHOULD) | Made | Sentence corrected in amendments.md. |
| Finding 12 (SHOULD) | Made | S03 and S11 say nine stats. |

amendments.md does not list findings 6 and 8 as left undone.

## 2. Report errors

**Must fix**

1. **Section I: "No strategy with both conditions added has clear evidence against it."** False. 71 both-condition rows on 2024-25 props are labelled Negative evidence, plus 2 in 2026. Examples:
   - Overs, average model: 147 bets, -17.0% (-32.9% to -1.2%).
   - Projection 5%+ (S07), its own model: 332 bets, -9.6% (-19.1% to -0.03%).
   - Engine A-1.0's 3-point rule at any venue, 2026: 256 bets, -13.9% (-24.8% to -2.9%).
   Right: "None of the 96 pre-chosen rows is labelled Negative, but 71 other both-condition rows on past props are, mostly overs and projection gaps." The "Negative evidence: 0" count in section A needs the same note.

2. **Section E: "8 to 15 knot wind unders... 288 bets since 2014, +10.5% (-0.2% to +21.1%)" and "A good price existed for only 19 of them".** 288 is not the rule's bet count. It is the NEITHER group, where a coin picks the side, so about half the qualifying games drop out. Every qualifying game: **596 bets, +12.0% (+4.4% to +19.6%)**; since 2022, 151 bets, +16.0% (-0.3% to +32.2%). The 19 good prices are out of 596; only 7 are inside the 288. Missing caveats: this uses wind recorded afterwards, not a forecast; most of these seasons were already looked at; the rule's own 2000-2014 test failed. The column says "Result, both conditions", but this row has neither. The same halving affects NEITHER for every one-sided rule (C1's stand-in: 127 shown, 252 real).

3. **Section D: "the rule removes the loss"; section I: "Asking for both removes the usual loss on props".** Too strong. The gap over neither is +5.3 points in 2024-25 (range -4.2 to +14.8, p 0.27) and +3.7 in 2026 (-9.1 to +16.5, p 0.53). Right: "came out 5 and 4 points better, but gaps this size can be chance." Also say that in 2026 price alone (+0.4%) did as well as both (-0.4%).

4. **Section H: "Caveats now stand beside them in sections D, E and F".** Not fully true: see findings 3, 5, 6, 8 and 9 above.

**Should fix**

5. **Section F: "Their middle return fell from +8.4% to +0.7%".** The first number is **+8.3%** (0.0835).
6. **Section F: "The two rows that beat luck have a problem each."** Early 2026 did not clearly beat luck: 6% of lucky runs had as many, and 95 of 100 stay below 275 against 221 seen. Only the spreads and totals row (2%) did.
7. **Sections A and E: "neither repeated in 2026".** Reads as a failure. H1 has 76 bets in 2026, which is CAN'T TELL by the audit's own rule. The S01 range (-13.3% to +13.1%) still contains the past +8.6%. Right: "2026 neither confirms nor rules them out."
8. **Section A: "Fully retested 60".** S36, S57 and S61 are counted as full although each names slow models with no results. By the report's own rule they are partial: 57 full, 24 partial.
9. **Section A: "Now tested with both conditions 80"; section I: "enforced on 80 strategies instead of 18".** The strategy tab shows a both-conditions result for **79** (S10 and G14 have none). They rest on about 70 different rows: S31, S32 and S33 show the same 85 bets, and S56, S57, S58 and P01 the same 553.
10. **Section A: "CAN'T TELL 71" beside "Waiting 2".** The 71 includes the 2 waiting ones; the tab shows 69 plus 2. Say so.
11. **Section F: "Across all 5,756 rows".** The table's four lines add to 2,292. The better-number versions and the every-season past-props rows make up the rest. Say so, or a reader will think the numbers clash.
12. **Section H: "its 8 required fixes went in before the rules were locked".** I found no record of that first check in the repo. Unsupported there; link it or drop the number.
13. **Section I: "Engine A-1.0 treats Travis Hunter as a player who never catches a pass".** Nearly never: it gave him about a 19% to 21% chance of one catch or more. The rest is right: 37 bets, +$126.55, one graded wrong (week 11, under 0.5 catches, he caught 1). Graded right it is +$116.55.
14. **Section I: "Overs picked on a good price alone: -12.9%".** Right for 2024-25, but 2026 is -3.6% on 411 bets, Inconclusive. Add it.
15. **Section G.** Say that the four candidates were picked after seeing these results, that the bet counts assume an 80% chance of seeing the edge, and that no season since 2023 has the four books F3 needs.
16. **Section E, models.** "Three were Promising in 2024-25... Inconclusive in 2026" is right. Add that one other model (mkt) was Promising only in 2026 (+6.8%).
17. **Section D, early prices.** Show the returns too: both +10.0% on 208 bets, price only +7.4% on 457 (labelled Promising). Closing prices existed for 167 and 355 of them.

**Unclear words:** "Promising", "Inconclusive" and "Negative evidence" are never defined, and Promising is a low bar (p 0.10 or less before correction). Also unexplained: corrected p-value, Holm, Romano-Wolf, bootstrap, Shin, closing-line value. "Attached result files": nothing is attached to the doc; they are in the repo.

**Checked and right:** every chart number; all 96 rows of the strategy tab; class counts (18, 19, 35, 24); model counts (136; 63/71/1/1; 109/1/20/6; 35 and 27 versions); 40 and 47 of 53; 52 models, +1.0%, +0.8%, 21 ahead in both; engine returns; the luck table; 5-best, rushing-attempts and 2024 checks; calibration (52 of 53; 13% to 23%); closing-line numbers; Novig offers; sample sizes and weekly pace. No label changed between v2 and v3 in any table.

## 3. Asked for in the spec, missing from the report

- **Part 7:** no statement of which seasons are development, already examined, extra validation and unseen. This matters most.
- **Part 6:** no label definitions.
- **Part 4:** no dollar totals at $5 a bet (2024-25: +$42.81 on $2,750; 2026: -$7.65 on $1,850). No results by season or by stat. Nothing on the other thresholds that were run, or on alternate lines.
- **Part 1:** the tab has 7 columns, not the 10 facts; original rules and reasons are only in the repo file.
- **The audit's own rule** (methodology section 2) that the "prices may not have existed" warning stands beside every pre-2026 result. It appears once, in section A.

## 4. Verdict

**Pass with corrections.** Items 1 to 4 before anyone relies on the report; the rest are wording and completeness. No table needs a rerun, except that the wind row should be replaced by the all-games count.

## 5. Not checked

- How the models were trained, and whether their saved chances are free of leaks.
- 2026 prices against raw files, the merging of books, and whether any untimed price could really be bet.
- Luck runs, Romano-Wolf and bootstrap ranges: read, not rerun. First-review facts (187 of 204, 82 bets, 120 of 120) are quoted, not redone.
- Holm inside each table on its own; I redid the one over everything and step 2.
- The slow models: no results yet.
- Will's full specification: I used the short version in spec.md.
- Whether the dismissal reasons in the inventory match the old documents, beyond M1 and the screener.
