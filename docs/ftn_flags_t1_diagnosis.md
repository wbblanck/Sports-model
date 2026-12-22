# Why T1 passed with the wrong sign: diagnosis (2026-12-10)

Asked by Will (2026-12-10): "Can we figure out why? Maybe there's a leak." **Exploratory, 2022-2023 only** (the training seasons; no 2024-2026 outcome or flag was loaded).
Everything below is a hypothesis until confirmed on a season not yet seen. Code: `scripts/ftn_flags_t1_diagnosis.py`, whose printed output matches the numbers here.
No registered rule changes; the 2024-2025 verdicts stand as reported.

## 1. Leak audit
- **No look-ahead in the game-level history.** Perturbing a game's own flag count leaves that game's factor unchanged for all 35 sampled 2023 games. The 2023 and later factors use only strictly earlier games and the previous season's league rate. The 2024-2025 confirm factors are built the same way.
- **One look-ahead, by design, in 2022 only.** The registered rule gives 2022 (burn-in) its *own* season's league rate, which includes the whole season. All 25 sampled 2022 factors move when the game's own count changes. It is a single constant per season (one league rate for every QB), and one game is about 1/600 of the pool. Fitting the IW coefficient on 2023 alone (clean) gives the same c = -0.25, so this does not drive the result. 2022 gives -0.50.
- Same-play check: 88.6% of actual interceptions are also flagged interception-worthy, and 44.3% of flagged throws are interceptions. So the IW rate is mostly "interceptions plus near misses", which the projection already sees through past interceptions.

## 2. What is going on: the projection over-reacts to recent interceptions
- The `pass_int` projection has **no skill beyond a constant** on these rows. Slope of actual on projection: -0.05 (1.0 would be calibrated). By tercile of projection: lowest 0.41 projected vs 0.72 actual; middle 0.67 vs 0.71; highest 0.98 vs 0.65. The projection spreads out (sd 0.27) in a direction the data do not follow.
- Replacing the projection with a constant (the training mean) lowers squared error from 0.8029 to 0.7230 (-0.080, cross-validated across the two seasons the same, -0.080). The best shrink weight on the mean is 1.00.
- A factor built from past interceptions alone, with no FTN data, gains -0.058 cross-validated (coefficient -1.25). The registered IW factor gains -0.002 cross-validated (it fits at -0.25, and fitting on 2022 and testing on 2023 is slightly worse, +0.0005).
- IW is correlated 0.54 with the past-interception factor. Its negative relation to the residual (-0.102) is a thin slice of the much stronger -0.277 for past interceptions. "Near-miss" throws (flagged, not intercepted) have no signal alone (+0.00004 cross-validated; correlation 0.02 with the residual).
- Once the projection is shrunk to the mean, IW adds nothing: fitted c = 0.00, change 0.00000.

## What it means
- The T1 pass is best read as a **side effect of a miscalibrated baseline**, not as the flags holding process information. Any factor that is lower when recent interceptions are high improves a projection that over-trusts recent interceptions; IW does so a little because it tracks interceptions.
- This also explains the wrong sign without any leak: more interceptions in recent games means fewer than projected next game (regression to the mean).
- Not shown: whether the miscalibration holds in 2024-2026 (not looked at), or in other markets (not looked at). Interceptions are close to pure chance per game, which is why a constant is hard to beat; other markets may differ.

## Suggested next steps (not done)
1. Add a second, pre-registered arm to the 2026 replication, before week 18 and before any 2026 data are read: frozen training-mean constant vs the projection, and IW on top of the constant. This tests the miscalibration and the "flags add nothing" reading on an unseen season.
2. Check whether anything that uses `player_proj` for `pass_int` inherits the over-reaction. Not checked here.

## Update (2026-12-10): confirmed and refined on 2024-2025
Registered tests (docs/props_recalibration_preregistration.md, docs/props_repeatability_preregistration.md) confirmed the over-reaction for `pass_int` (recalibration PASS, beta 0.09, 6.8% lower squared error; tuned memory PASS, half-life 32) and for `rec` and `rec_yds`.
They also found a small repeatable signal in the interception-worthy rate at the attempt level (log loss -0.000179 per attempt against the league rate, with interception history alone giving none). So the flag is not useless; the game-level T1 pass was still driven mostly by the baseline, as described above.
