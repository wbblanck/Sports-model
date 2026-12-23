# Edge audit: changes after the first lock

**Version 2, 2026-12-23.** Version 1 stopped with a division by zero in `old+x`: a rule had so few bets that every bet lost, so the liked-minus-not-liked
comparison had no spread. `core.contrast` now leaves that p-value empty. Nothing else changed: same rules (`methodology_v1.md`), thresholds, models, prices and
chances. Seen before the fix: version 1's results for `old` (past props). Every universe is run again as version 2; version 1's `old` files stay, and the two are compared.

**Alternate lines, 2026-12-23.** `old_wide` and `2026_wide` stopped because no model had enough earlier results there to be blended with the market. `scripts/edge_wide.py`
runs them with the locked version 2 code and no blended models. No rule, price or chance changed. (No row there can reach 100 bets, so every label is CAN'T TELL.)
