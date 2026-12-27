# Edge audit: changes after the first lock

**Version 2, 2026-12-23.** Version 1 stopped with a division by zero in `old+x`: a rule had so few bets that every bet lost, so the liked-minus-not-liked
comparison had no spread. `core.contrast` now leaves that p-value empty. Nothing else changed: same rules (`methodology_v1.md`), thresholds, models, prices and
chances. Seen before the fix: version 1's results for `old` (past props). Every universe is run again as version 2; version 1's `old` files stay, and the two are compared.

**Alternate lines, 2026-12-23.** `old_wide` and `2026_wide` stopped because no model had enough earlier results there to be blended with the market. `scripts/edge_wide.py`
runs them with the locked version 2 code and no blended models. No rule, price or chance changed. (No BOTH row there reaches 100 bets, so every BOTH label is CAN'T TELL. Some MODEL ONLY and NEITHER rows do have enough bets.)

**Version 3, 2026-12-23, after the independent review of version 2 (`review.md`).** Version 2's results had been seen. None of these changes was chosen for its effect on a result.
1. *A grading mistake.* The stats file lists Travis Hunter as a cornerback, so the settlement table dropped his catches and graded him zero: 15 props in 2025 and 12 in 2026. He keeps his real
   stats now. A search of 2023-2026 found no other player with a prop who was affected. The fix is in `scripts/edge_frame.py`; the shared table (`src/nflbet/engine/data/player_week.py`) is used by
   frozen engines and live graders and is left alone here.
2. *Rules missing from the list or not kept as written.* Market EV M1 gets its three-book minimum (a row of its own, "two or more other books"). The signal screener joins (one or more signals, two or
   more signals, and the 3, 5, 10 and 20 strongest a week). Entries S59 to S62 are new; facts in S03, S11, S26 and S29 are corrected. All come from the old documents, not from version 2's results.
3. *Step 2* counts a row without a p-value as p = 1, so Holm runs over every row taken forward.
4. *New tables:* one correction over every universe together (`scripts/edge_all.py`), because version 2 corrected each universe on its own.

Every universe is run again as version 3. Version 2's files stay, and the report says where the two differ.

**Part 2 additions, 2026-12-23, before any part 2 result.** Market Hawk's `bias2` for spreads and totals was on the model list but had no saved forecasts, and part 1 left it out without saying so.
It is rebuilt from ridge_v3's saved forecasts (its own recipe) and runs with part 2.

**After the second review, 2026-12-23 (`review_2.md`, before any part 2 result).** No table was rerun; the report text was corrected.
1. S36, S57 and S61 name slow models and count as partly retested until part 2 is in.
2. *NEITHER for a one-sided rule.* A coin picks the side, so a rule that only takes unders keeps about half its games in that group. For the 8 to 15 knot wind unders the report now gives every
   qualifying game: 596 bets since 2014, +12.0% (+4.4% to +19.6%), instead of the coin's half (288 bets, +10.5%).
3. *Left undone on purpose, from the first review:* books are still merged at 60% identical quotes (at 50% the strongest spread row has 82 bets, +27.7%), Betradar and Fantasy911 still count as books, and the
   season check inside "Promising" does almost nothing with two judged seasons. All three are locked rules, so they are stated beside the results instead of changed.
4. *One more stated difference:* in the screener's "strongest each week" rows, props without a chance from the model are dropped before the weekly ranking.

**Part 2, locked as `lock_v3p2.json` before any of its results.** Same rules, prices and code as version 3; only models are added. Props: T-props-1, T-props-2, TabICLv2, and the strategies that name T-props-1 (T1, and TO, Will's idea).
Spreads and totals: Market Hawk bias2, tabpfn_v2, c1, c2, c3, c6, and TabPFN with "line", "qb" and "both". Not in it, because their forecasts are not finished: tabpfn_v2 on props with its blends c1, c2, c3 and c6, and the transformer (tft_v1)
on props and games with r_tft and r_lgbm_tft. They follow under a lock of their own.
*One stop in part 2.* `games` stopped before writing anything, because part 1 had no spread or total row with enough bets in the judged seasons and so had saved no list of them. An empty list was saved in its place and
`games` was run again. No code, rule or chance changed; the other six tables had already finished.

**The last models, written 2026-12-23 before any of their results (`lock_v3bp2.json`).** The forecasts named above as unfinished are now done: tabpfn_v2 on props with c1, c2, c3 and c6, and the transformer (tft_v1) on props and on
spreads and totals, with r_tft and r_lgbm_tft, plus its "line", "qb" and "both" versions for games. The run is called `v3bp2`. It holds every part 2 model again plus these, so that one correction covers all of them. `lock_v3b.json` is a
copy of `lock_v3.json` under a new name, because the locked code finds part 1 by the run's name; part 1 itself is neither changed nor rerun. The rows `v3p2` already had must come out the same, and that is checked. No rule, price or code changed.
*What had been seen:* all of part 1 and part 2. *What the forecasts do not cover:* the game transformer has forecasts for 2015-2024 only (2025 is Market Hawk's locked holdout and its 2026 inputs are not saved).
*Checked after the run:* every row `v3p2` had came out the same in `v3bp2`. Only the corrections worked out over the longer list moved, and the name of the best market where two were tied. The copies of part 1's files made for the new name are not
kept in the repo (`cp docs/edge_audit/lock_v3.json docs/edge_audit/lock_v3b.json`, and the `v3_*_series.npz` and `v3_*_results.csv` files under the name `v3b_`).

**After the third review, 2026-12-23 (`review_3.md`).** No table of `v3bp2` was rerun.
1. *T1 and TO on their own stats.* The strategy list says "Pass and rush attempts" for S39 and S41, and `methodology_v1.md` lets each old rule keep its stats, but the locked run read both on all 11. `scripts/edge_own_stats.py` reads the
   same bets on the two stats only (`v3bp2_own_stats.csv`): T1 94 bets, +7.9% (2024-25) and 50 bets, -16.2% (2026); TO 3 and 5 bets. Both are CAN'T TELL. The labels of S39 and S41 and the counts now use those rows (10 Inconclusive,
   71 CAN'T TELL); the all-11 numbers stand beside them in the report. The set of example games T-props-1 was frozen with covers four stats; for the other seven the audit applied the same recipe to 2018-2021.
2. *Not run, and not said before:* the slow models on alternate lines. The averages and "two thirds of the models" are built from part 1's models only, and so are F1 and F2.
3. *Corrections to `model_inventory.psv`, which stays as locked:* the game `tabpfn_v2` and `tft_v1` are refitted once a season, not each week, and TabPFN sees the eight seasons before.
4. *One thing that does not reproduce:* some saved `tabpfn_v2` prop forecasts (interceptions 2019 and 2024) differ from a new fit by up to 0.03 interceptions. The cause is unknown.
5. The part 2 lock covers two scripts and the chance files. It does not cover the model code (`allmodels_*.py`, Market Hawk's `tft.py`) or the raw forecasts.

**Anytime touchdowns, 2026-12-23, after Will asked why they were left out.** `methodology_v1.md` says props without a second price cannot be bet on. For anytime touchdowns that is wrong: a "yes" bet needs only the yes price. The audit dropped every
yes-only price, so no model was tested on touchdowns, and the report did not say so. The locked file stays as written. The test has its own rules, lock and page ([anytime_td.md](anytime_td.md), `lock_anytime_td.json`, [anytime_td_results.md](anytime_td_results.md)).
*Seen in its results:* T-props-1 and T-props-2 are the same model on touchdowns (every chance is identical), as they are on completions, passing touchdowns, interceptions and the two combined-yardage stats in the audit: they differ only where a saved set
of example games exists for one of them. So the 55 models are 54 different ones; the correction counts 55, which is the stricter count.

**A wrong DraftKings price block, checked 2026-12-23** ([wrong_price_blocks.md](wrong_price_blocks.md)). It moves no judged result by more than 0.95 points in the main tables, and nothing was Validated before or after. The audit's tables stay as run.

**Kalshi touchdown test, 2026-12-24, after its one run.** Four quotation marks in the report writer of `scripts/edge_td_kalshi.py` were changed, because Python 3.11 (the version GitHub's tests use) could not read them. No rule, price, chance or number
changed, and the changed code writes the same page to the letter. The file therefore no longer matches its fingerprint in `lock_anytime_td_kalshi.json`; the version that ran is in commit 7815694.

**Moneyline test, 2026-12-24.** The lock and the one run went ahead while one of the five hand cases was failing: the command did not stop at the failure, as it should have. The case's own expectation was wrong, not the code: it expected no bet on a game where
the other team was a good price that the model liked, and the code rightly bet it. The case was corrected after the run; no locked file, rule or number changed, and all five pass.

**Spreads and totals in 2026: old Novig prices, found 2026-12-24 while building the moneyline test.** The audit took Novig's last saved look before kickoff, however old, and compared it with the last price ESPN shows for DraftKings. 620 of the 1,309 Novig spread and total quotes that pass the
price screen were saved more than 6 hours before kickoff, some of them days, so DraftKings' price could know news that Novig's did not, and a "good price" could be hindsight. `scripts/edge_games_fresh.py` repeats every spread and total rule for every model without them, after repeating the audit's own 2,968 all-season rows exactly.
- No label changes in the judged seasons (2022-2026), and none of the headline rows change in either set of seasons. In all seasons together, 31 of the 2,968 model-and-rule rows change: 21 to CAN'T TELL (7 of them from Promising), 4 from Promising to Inconclusive, 6 from Inconclusive to Promising.
- 2026 alone moves a lot because it is so few bets: elo_market_start on spreads goes from +20.9% on 35 bets to -5.6% on 15; the average of all models from -9.7% on 25 to -43.3% on 11. Every 2026 spread and total row was too few bets to judge before and still is.
- Props are not affected: their 2026 prices all come from one 15-minute window. The dashboard's 2026 spreads and totals now use the corrected table (`data/backtests/edge_audit/games_fresh_prices.csv.gz`). The audit's own files stay as they were.
