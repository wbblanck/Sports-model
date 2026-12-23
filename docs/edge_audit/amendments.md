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
