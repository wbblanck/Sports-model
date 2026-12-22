# Special-teams numbers: confirm results (2022-2025 weeks 2-18, run once; 2026-12-17)

Pre-registration `docs/gamesim_special_teams_preregistration.md` (Amendments 1-3) and settings `data/backtests/gamesim_special_teams_settings.json` (sha256 3ef11751cef0c182ce51cb3e49d70a39006e041759838f1c8957754d96c4ad41) were committed before this run. The confirm games were used for earlier simulator tests (repeat look, stated in the pre-registration); the special-teams statistics are new on them. No editorial beyond the pre-registered criteria.

## Verdict (primary family of 5, Holm at 0.05, one-sided cluster-bootstrap p)

| Primary | Result | 95% interval | One-sided p | Holm |
|---|---|---|---|---|
| Part A FG: percent change in loss vs league-only | 0.757% | [0.1600, 1.3417] | 0.99375 | not rejected |
| Part A PUNT: percent change in loss vs league-only | -0.597% | [-0.9719, -0.2086] | 0.00100 | pass |
| Part A KO: percent change in loss vs league-only | -0.152% | [-0.5037, 0.2062] | 0.19450 | not rejected |
| Part B margin MAE, bundle minus base (points) | 0.0201 | [-0.0168, 0.0584] | 0.85375 | not rejected |
| Part B slope b on the change in fair margin | 0.941 | [-0.3192, 2.0994] | 0.07650 | not rejected |

Pre-registered classification (pass = rejected by Holm; inconclusive = not rejected and the interval includes zero; fail = not rejected and the interval lies entirely on the worsening side): FG: fail; PUNT: pass; KO: inconclusive; margin MAE: inconclusive; slope: inconclusive.

## Power stated before the run (explore, 68 confirm season-weeks, 80%, one-sided 0.01)

- Part A smallest detectable improvement: FG 1.017%, PUNT 0.816%, KO 0.454%.
- Part B margin MAE 0.0655 points; slope b 1.610.

## Part A detail (percent change in loss vs league-only; 2022-2025 weeks 2-18)

| Target | Chosen settings (frozen) | Fixed (8, 8, 0.7) | Own side only | Opponent side only | Look-ahead (walk-forward league) | Player level (own) | Team level, same events | Short punts removed |
|---|---|---|---|---|---|---|---|---|
| FG | (2, 16, 0.3): 0.757% | 3.160% [1.72, 4.59] | 0.433% [-0.04, 0.87] | 0.284% [-0.09, 0.66] | 0.444% [-0.15, 1.00] | 0.595% [-0.01, 1.19] | 0.757% [0.16, 1.34] | - |
| PUNT | (4, 16, 0.7): -0.597% | -0.186% [-0.74, 0.41] | -0.571% [-0.86, -0.28] | -0.060% [-0.26, 0.15] | -0.599% [-0.98, -0.22] | -0.726% [-1.09, -0.36] | -0.597% [-0.97, -0.21] | -0.397% [-0.82, 0.04] |
| KO | (4, 16, 0.3): -0.152% | 0.417% [-0.20, 1.08] | -0.131% [-0.32, 0.05] | -0.022% [-0.28, 0.24] | -0.262% [-0.64, 0.11] | - | - | - |

By season (percent change, chosen settings):

| Target | 2022 | 2023 | 2024 | 2025 |
|---|---|---|---|---|
| FG | 1.239% | 1.039% | 0.104% | 0.733% |
| PUNT | -1.213% | -0.172% | -0.571% | -0.397% |
| KO | 0.014% | -0.034% | 0.565% | -0.697% |

## Part B detail (1,000 simulations per game, seed 101, 1,023 games; base = G2 + Part A frozen settings)

The base reproduces row 2 of `docs/gamesim_close_compare.md` exactly (margin MAE 10.2037; every game's fair margin identical).

| Configuration | Margin MAE diff vs base (points) | Slope b | Total MAE diff | Mean sim points per team (base to new; actual) |
|---|---|---|---|---|
| ST bundle (all three) | 0.0201 [-0.0168, 0.0584] | 0.941 [-0.32, 2.10] | -0.0013 | 21.905 to 22.000; 22.464 |
| FG only | 0.0158 [-0.0180, 0.0510] | 0.615 [-0.91, 2.02] | 0.0023 | 21.905 to 21.924; 22.464 |
| PUNT only | 0.0271 [-0.0054, 0.0612] | -0.386 [-1.51, 0.71] | 0.0178 | 21.905 to 21.953; 22.464 |
| KO only | 0.0021 [-0.0353, 0.0424] | 1.051 [-0.45, 2.49] | 0.0109 | 21.905 to 21.941; 22.464 |

Margin MAE: base 10.2037, bundle 10.2238, closing spread 9.5367 (reference only). Change in fair margin from the bundle: SD 0.646, mean absolute 0.520, largest 2.206 points.

Margin-MAE difference (bundle minus base) by season: 2022: 0.0282, 2023: 0.0255, 2024: 0.0503, 2025: -0.0237.

### Step C engine (rows 7-8, descriptive; 2025 is in that engine's table fit)

| Sample | Margin MAE diff (points) | Slope b |
|---|---|---|
| 2022-2025 | 0.0138 [-0.0239, 0.0514] | 0.478 [-0.65, 1.61] |
| 2022-2024 | 0.0271 [-0.0199, 0.0748] | 0.231 [-1.07, 1.58] |
| 2025 | -0.0260 [-0.0844, 0.0345] | 1.336 [-0.99, 3.61] |

## 2026 weeks 2-12 (descriptive, 163 games)

Part A percent change: FG -0.238% [-1.85, 1.24], PUNT 0.086% [-0.60, 0.78], KO -0.629% [-1.16, -0.11]. Part B (base G2 + Part A): margin MAE diff -0.0707 [-0.1522, 0.0070], slope b 2.368 [-0.82, 5.94]. 2026 weeks 14-18 untouched.

## Run notes
- Three of the seven Part B simulations (base, field-goal-only, punt-only) were killed by the sandbox's memory limit before writing any output; they were re-run with the same code and seed. No result had been read from them.
- All primary p-values and the Holm result are in `data/backtests/gamesim_special_teams_b_confirm.json` and `..._confirm.json`.
- Whether any of these numbers enters the engine is Will's decision; this test changes no frozen configuration.
