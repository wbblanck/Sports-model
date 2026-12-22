# Playing-surface mismatch term: results (explore 2017-2021, confirm 2022-2025 run once on 2026-12-17)

Pre-registration: `docs/surface_mismatch_preregistration.md` (Amendments 1 and 2). Code `src/nflbet/gamesim/surface.py`, `scripts/surface_mismatch.py`, known-answer tests `tests/test_surface_mismatch.py` (8 pass). Data: `data/backtests/surface_mismatch_explore.json`, `surface_mismatch_confirm.json`; Step 0 counts `docs/surface_mismatch_step0.txt`. Fair margins: the existing G2 files from branch x3edr9, not re-simulated. Pinned cache `schedules.parquet` (SHA256 verified). Will delegated the "how to proceed" decision on 2026-12-17; the confirm run followed the committed explore freeze.

## Primary verdict (family of 1, Holm 0.05)
Change in margin MAE, adjusted minus baseline, 2022-2025 weeks 2-18, 1,023 games, 528 with M = 1, explore coefficients frozen:

| Statistic | Estimate | 95% interval (season-week cluster bootstrap, 4,000) | Two-sided p | Verdict by the registered rule |
|---|---|---|---|---|
| MAE(fair + c nn + h HT + a AT + s M) minus MAE(fair + c0 nn + h0 HT + a0 AT) | +0.0204 points | -0.0158 to +0.0560 | 0.283 | interval includes zero: **inconclusive** |

Frozen explore coefficients (points, 1,217 games, 81 season-weeks): full model c = -0.987, h = -0.491, a = -1.311, s = +1.374; baseline c0 = -0.541, h0 = -0.197, a0 = -1.023. Explore s interval (cluster bootstrap) -0.261 to +2.962.

Power from explore (before confirm): smallest MAE change the confirm sample could detect at two-sided 0.05 and 80% power 0.061 points (SE 0.0217); smallest detectable |s| 2.47 points (SE 0.883 with 528 M-games).

## Descriptive (reported whatever they show)
MAE on the same 1,023 games: raw fair 10.0937; baseline 10.0629; full 10.0833; nflverse closing spread 9.5367. Full vs raw fair: -0.0104 [-0.0938, +0.0695].

By confirm season (M-games, mean residual of M games, MAE change full minus baseline): 2022 137, +0.08, -0.017; 2023 125, +0.38, +0.023; 2024 132, -1.74, +0.046; 2025 134, -0.86, +0.029.

Refitted-on-confirm coefficients (reference only, not used for the verdict): c +0.38, h +0.39, a -1.17, s -0.52 (s interval -2.02 to +0.91).

Direction split (each refit on explore, MAE change vs baseline on confirm): home natural / visitor artificial +0.0190 [-0.0125, +0.0503], p 0.253 (explore coefficient +2.38); home artificial / visitor natural +0.0172 [-0.0215, +0.0553], p 0.374 (explore coefficient +2.81).

Windows for "usual": last 4 home games +0.0106 [-0.0172, +0.0382]; last 16 +0.0115 [-0.0194, +0.0418]. nfelohfa-style same-season definition (includes later games; not valid for forecasting): +0.0102 [-0.0160, +0.0358].

Surface pairings in confirm (home usual / visitor usual, games, mean residual): artificial/artificial 198, -0.36; artificial/natural 259, +0.25; natural/artificial 269, -1.31; natural/natural 259, +0.51; neutral 21, +0.34; unknown 17, -2.27. Explore pairings are in the explore JSON.

M together with the Part B venue term B1 (walk-forward over 2017-2025, K = 32, from x3edr9 code): +0.0392 [+0.0006, +0.0771], p 0.046 (interval above zero: the surface term added to the venue term has higher margin error than the venue term alone).

2026 weeks 2-12 (163 games, 24 with M = 1; 108 of the 155 non-neutral games in the schedule check had a blank `surface` or no usual surface, because the 2026 schedule rows carry blank surfaces, so M = 0 there): -0.0060 [-0.1488, +0.1453].

## Disclosures
- The first confirm invocation computed the primary and descriptive numbers and then raised an import error in the optional B1 block before writing its output file or printing any result; no number from it was seen. The import was changed to load the Part B file by path, and the script was run again. No definition, coefficient or statistic changed between the two runs, and the guard file did not exist at the second run.
- The confirm seasons are a repeat look. Cross-test Holm across the 18 nfelo tests, if Will wants it, can use p = 0.283 from this test.
- Nothing here changes the engine, the frozen held-out configuration or any tracker.
