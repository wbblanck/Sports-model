# nfelo as an outside benchmark: judgment on 2026 weeks 2-14 (2026-12-17)

Rules, models, tests and Holm family as registered in docs/nfelo_benchmark_preregistration.md; the window was moved from "after week 18" to "weeks already played" by Amendment 2 (Will, "Test weeks 1-14 not 14-18. Go for all."),
committed before this judgment run. Data: `data/backtests/nfelo_benchmark_judgment.json` (same inputs as the interim run: schedule sha256 1718501e9c5837ea..., nfelo head `3d453c263b`).

**Disclosure.** The 192 games (weeks 2-14) were all read in the interim run before Amendment 2 was written, not only weeks 2-12: this verdict is the interim statistics under the registered Holm rule and is not independent of that look.
H2 (G3 vs nfelo) was not run: the G3 gate was not met (9.980 against 9.983) and is not relaxed here.

## Sample A: 2026 weeks 2-14, 192 games, family of 4, Holm 0.05
| test | p | Holm level | verdict | p, sample B (2024-25, 512 games) | p, week 1 added (descriptive, 208 games) |
|---|---|---|---|---|---|
| H1 MAE Elo vs nfelo | 0.7955 | 0.0500 | not rejected | 0.4413 | 0.9442 |
| H3 encompassing: nfelo adds beyond Elo (lam=0) | 0.0079 | 0.0125 | rejected | 0.0471 | 0.0041 |
| H4 encompassing: Elo adds beyond nfelo (lam=1) | 0.6188 | 0.0167 | not rejected | 0.0268 | 0.7564 |
| H5 Brier win prob Elo vs nfelo | 0.7197 | 0.0250 | not rejected | 0.1566 | 0.5364 |

- **H3: rejected.** nfelo adds information beyond Elo (encompassing weight 0.842, standard error 0.317).
- **H1, H4, H5: no difference shown.** MAE: nfelo 9.466, Elo 9.419, nflverse close 9.260; mean d -0.047 (R's Diebold-Mariano p 0.7956, Python 0.7956).
- Sample B (second look, own family of 4, Holm 0.05): no test rejected.
- Week 1 added: the point-in-time rule holds for week 1 (208 games qualify); the conclusion column is descriptive. Details: `data/backtests/nfelo_benchmark_week1_sensitivity.json`.
- Power: with 192 games the smallest MAE difference detected with 80% power at the first Holm level (0.0125) is about 0.7 points (planning SD 3.06), so "no difference shown" on H1 is not evidence of equality. No power figure exists for H3-H5.
