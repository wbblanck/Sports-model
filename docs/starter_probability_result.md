# Starter probability: confirm result (2022-2025 weeks 2-18, run once)

Games 1023; in U 553. Frozen constants from 2017-2021. Pass = T1 and T2 rejected under Holm over four.

| Test (on U) | n | mean diff (positive favors P) | lower 95% | p | Holm level | rejected |
|---|---|---|---|---|---|---|
| T1 | 545 | 0.1900 | 0.1393 | 0.0000 | 0.0125 | True |
| T2 | 545 | -0.8995 | -1.6261 | 0.9818 | 0.0250 | False |
| T3 | 545 | -0.0025 | -0.0044 | 0.9837 | 0.0500 | False |
| T4 | 545 | -0.0007 | -0.0023 | 0.7494 | 0.0167 | False |

**Pass: False**

Reported, not in the family:
- Same four on all games: {'T1': (0.1186, 0.0), 'T2': (-0.4864, 0.9805), 'T3': (-0.0014, 0.989), 'T4': (-0.0004, 0.7698)}
- Margin MAE on U {'R': 10.24989682840569, 'E': 10.242696110228103, 'S': 10.246297149615016, 'P': 10.262773897458361, 'n': 545}; all games {'R': 9.916106249037782, 'E': 9.929623037290483, 'S': 9.931556600311042, 'P': 9.937915850025071, 'n': 1015}

- Rolling refit (weights from all seasons since 2017 before each season; U from each model): n 543, {'T1': (0.2018, 0.0), 'T2': (-0.7543, 0.9673), 'T3': (-0.0021, 0.972), 'T4': (-0.0006, 0.7169)}

## Notes
- Run once, 2026-12-17, after Will's "Go". A first attempt stopped at an import error (the script still pointed at the old
  module path after the module moved into the `gamesim` package); it read no data. Only that import line changed.
- Games without an expected-starter pick for both teams (8 in U, 8 overall) are dropped from the paired tests, as registered.
- Verdict by the registered rule: **not shown**. T1 (who-plays cross-entropy) rejects at its Holm level; T2 (margin squared
  error), T3 and T4 do not, with the mixture's differences from the expected starter on the negative side of zero.
- Prospective log (2026 weeks 16-18) and the nfelo comparator are unchanged and still to be graded after week 18.
