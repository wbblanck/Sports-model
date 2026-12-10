# FTN inputs vs the simulator's team numbers: results (2026-12-10)

Pre-registration: `docs/ftn_sim_preregistration.md` (9b00e94; code and tests committed before any 2024-25 row was read). Script `scripts/ftn_sim_test.py`, outputs `data/backtests/ftn_sim_test_dry.json` and `ftn_sim_test_confirm.json`.
Fit 2022-23, confirm once on 2024-25 (1,088 team-games). Each test adds one pre-game FTN rate to a baseline of the simulator's own offense and opposing-defense number. Bonferroni interval: two-sided 0.05 / 4, season-week clusters, 4,000 resamples.

| Test | FTN term | FTN coefficient: fit 2022-23 / refit 2024-25 | Improvement per trial (interval) | Baseline scale | Pass |
|---|---|---|---|---|---|
| T1 sacks per dropback | opposing defense blitz rate | -0.72 / +1.29 (sign flips) | -0.000121 (-0.000255 to +0.000014) | log-likelihood per dropback -0.2405 | no |
| T2 completions per attempt | opposing defense blitz rate | +0.07 / -0.09 (sign flips) | -0.000004 (-0.000030 to +0.000020) | -0.6363 | no |
| T3 yards per completion | offense play-action rate | +5.45 / +6.48 (same sign) | +0.0217 squared yards (-0.0270 to +0.0764) | weighted squared error 5.31 (RMSE 2.31 yards) | no |
| T4 completions per attempt | offense catchable-ball rate | +1.52 / -0.62 (sign flips) | -0.000148 (-0.000380 to +0.000096) | -0.6363 | no |

**Verdict: nothing passes.** In three of four tests the FTN term makes the out-of-sample prediction slightly worse and its coefficient changes sign between samples, which is what noise looks like. The simulator's existing numbers already carry the same information, or FTN's team rates add nothing detectable on top.
- T3 (play action and yards per completion) is the only positive and consistent one: a 0.4% cut in squared error (0.0217 of 5.31). Its interval runs from -0.5% to +1.4% of the baseline error, so it is **underpowered for anything smaller than about 1%** and cannot be called either way. This was the one candidate the scan flagged as most promising for the simulator's least stable yardage number.
- The dry run (fit 2022, evaluate 2023; descriptive) agreed: no test positive with an interval above 0 (T3 +0.0214, interval -0.0066 to +0.0515).
- Context only, not a new test: scale numbers were printed by `ftn_sim_test.py context` after the verdict (baseline errors above).

## What it means for the simulator
Do not add FTN team rates to the engine on this evidence. The screen split (league-wide, structural) and box counts were not tested here; the scan found them descriptively large, but they are engine changes with their own pre-registration. FTN's team blitz, play-action and catchable rates are stable but do not predict outcomes better than the simulator's own recency-weighted numbers.
Held-out check of the engine (2027-01-13) is unchanged. No betting claim.
