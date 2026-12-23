# Edge audit: changes after the first lock

**Version 2, 2026-12-23.** Version 1 stopped with a division by zero in `old+x`: a rule had so few bets that every bet lost, so the liked-minus-not-liked
comparison had no spread. `core.contrast` now leaves that p-value empty. Nothing else changed: same rules (`methodology_v1.md`), thresholds, models, prices and
chances. Seen before the fix: version 1's results for `old` (past props). Every universe is run again as version 2; version 1's `old` files stay, and the two are compared.
