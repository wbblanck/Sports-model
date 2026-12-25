# The edge audit: what was asked

Will's specification "Comprehensive NFL Betting Edge Audit, Retesting & Validation" (2026-12-23, thread "Plan a combined fair-price edge test") in short. The full text is in that thread.

**Goal.** Find every NFL betting strategy where two things hold independently: the price is better than the no-vig consensus of other books (price edge), and an independent pre-game model gives the side a better chance than the price needs (model edge). A strategy is a legitimate candidate only with both.

| Part | Asked | Where it is |
|---|---|---|
| 1 | Inventory of every strategy, 10 facts each, exactly one class (both, price only, model only, neither), original rules kept | `strategy_inventory.psv` |
| 2 | Retest everything that did not need both, with every model and saved version; say what cannot be retested and why | `model_inventory.psv`, `methodology_v1.md` section 8 |
| 3 | Lock the rules before results: markets, thresholds, calibration, samples, timestamps, consensus, four house-cut methods, missing data, duplicates, significance, periods, fingerprint | `methodology_v1.md`, `lock_v1.json` |
| 4 | Four groups, full accounting at $5 a bet, by season, market, model and edge range, together and one by one | `data/backtests/edge_audit/` |
| 5 | Raw and corrected statistics, intervals, stability, calibration, outliers, subgroups | same |
| 6 | Labels: promising, inconclusive, negative evidence, validated candidate, unusable; "CAN'T TELL — INSUFFICIENT EVIDENCE" for thin samples | `methodology_v1.md` section 6 |
| 7 | Separate development, examined, extra-validation and unseen data; forward test with locked rules | `methodology_v1.md` section 5 |
| 8 | A separate reviewer who reproduces a sample | `review.md` |
| 9 | Report in order A to I | the report |
| 10 | No silent cuts, no invented data, no changed rules, tell Will before any reduction | all |
