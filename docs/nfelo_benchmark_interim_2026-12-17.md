# nfelo as an outside benchmark: interim run (2026-12-17)

Pre-registration: docs/nfelo_benchmark_preregistration.md, Amendment 1 (committed before this ran). Will asked for a run "on the games so far".
Numbers below come from `data/backtests/nfelo_benchmark_interim.json` (script `scripts/nfelo_benchmark.py`). No per-game nfelo value is committed.

**Status.** Sample A is **INTERIM, descriptive: no verdict**; the one judgment on A stays after week 18. Sample B is its single second-look run (not held out).
**H2 (G3 vs nfelo) was not run**: the gate failed (see below), so each family has 4 tests.

## Inputs
- nflverse schedules loaded 2026-12-17 (sha256 1305baab33ad3340...), results through 2026 week 14. nfelo history head `3d453c263b`.
- Elo recomputed from those schedules matches the committed 2022-2025 per-game Elo exactly (max absolute difference 0.0).
- Games whose ledger row was first committed before kickoff and have a result: 2024 256, 2025 256, 2026 weeks 2-14 192. No game in these seasons was classed after kickoff or absent.

## Gate for G3: not met
Rerunning `scripts/gamesim_confirm.py` on the frozen cache snapshot in a fresh session gave G3 margin MAE **9.980** on 2022-2025; the gate requires 9.983 to three decimals (committed result 9.983). Per-game G3 values differ from the committed ones (mean absolute difference 0.46 points, 1,007 of 1,023 games differ by more than 0.01). The pre-registration says H2 is then not run; it was not run, and G3 is not shown in the tables. The cause of the difference is not established (untested: library versions or random-number handling in this session's environment).

## Sample A: 2026 weeks 2-14, 192 games (INTERIM)
| forecast | MAE | RMSE | slope of margin on forecast | intercept |
|---|---|---|---|---|
| nfelo | 9.466 | 12.032 | 1.183 | -0.786 |
| Elo | 9.419 | 12.231 | 1.088 | -0.559 |
| nflverse close | 9.260 | 11.843 | 1.142 | -0.547 |

| test | result | p (permutation or HC3 normal) | cross-check |
|---|---|---|---|
| H1 MAE, Elo vs nfelo | mean d -0.047 (positive = nfelo closer); nfelo closer in 97, Elo closer in 95; game-level interval -0.398 to +0.309; week-clustered -0.428 to +0.319 | 0.7955 | DM-HLN 0.7956; R 0.795617 |
| H3 encompassing: nfelo adds beyond Elo (lam=0) | lambda 0.842, standard error 0.317 | 0.0079 | |
| H4 encompassing: Elo adds beyond nfelo (lam=1) | lambda 0.842, standard error 0.317 | 0.6188 | |
| H5 Brier, win probability | n 191; Brier Elo 0.2130, nfelo 0.2107; log loss Elo 0.6142, nfelo 0.6094 | 0.7197 | |

Holm within the family (4 tests, shown for reference only, not a verdict): H1 not rejected (level 0.0500), H3 rejected (level 0.0125), H4 not rejected (level 0.0167), H5 not rejected (level 0.0250).
Descriptive: nfelo beyond the close, lambda +0.000 (standard error 0.462); Elo beyond the close, lambda -0.055.
Latest row committed before kickoff instead of the first: nfelo MAE 9.453 against 9.466 for the first row, same 192 games. By ledger version label: 4.4.0 n 58 MAE 9.440, (empty) n 134 MAE 9.478.

## Sample B: 2024-2025, 512 games (second look, own family of 4)
| forecast | MAE | RMSE | slope of margin on forecast | intercept |
|---|---|---|---|---|
| nfelo | 10.288 | 13.079 | 1.095 | -0.425 |
| Elo | 10.202 | 13.073 | 1.077 | +0.395 |
| nflverse close | 9.804 | 12.531 | 1.218 | +0.058 |

| test | result | p (permutation or HC3 normal) | cross-check |
|---|---|---|---|
| H1 MAE, Elo vs nfelo | mean d -0.086 (positive = nfelo closer); nfelo closer in 252, Elo closer in 260; game-level interval -0.301 to +0.134; week-clustered -0.368 to +0.183 | 0.4413 | DM-HLN 0.4427; R 0.442714 |
| H3 encompassing: nfelo adds beyond Elo (lam=0) | lambda 0.473, standard error 0.238 | 0.0471 | |
| H4 encompassing: Elo adds beyond nfelo (lam=1) | lambda 0.473, standard error 0.238 | 0.0268 | |
| H5 Brier, win probability | n 511; Brier Elo 0.2180, nfelo 0.2134; log loss Elo 0.6258, nfelo 0.6149 | 0.1566 | |

Holm within the family (4 tests): H1 not rejected (level 0.0500), H3 not rejected (level 0.0167), H4 not rejected (level 0.0125), H5 not rejected (level 0.0250).
Descriptive: nfelo beyond the close, lambda -0.433 (standard error 0.207); Elo beyond the close, lambda -0.157. Latest-row nfelo MAE 10.262 against 10.288 for the first row.

## Notes
- nfelo's published line includes QB, home-field and market-based terms; our Elo has none. This is an outside benchmark, not a like-for-like comparison.
- Encompassing lambda: 0 means nfelo adds nothing beyond Elo, 1 means Elo adds nothing beyond nfelo. H3 and H4 share one regression.
- R's `forecast::dm.test` and the Python Diebold-Mariano agree on H1 in both samples.
- Not run in this interim: the `lines.csv` second close and `nfelo_home_line_close` rows (their files were not loaded).
- Sample A will be run again once on the full season after week 18; this interim result is disclosed there.
