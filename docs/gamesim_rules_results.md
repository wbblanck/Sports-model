# Game simulator: refit and rule additions, in-sample results (2026-12-04)

Pre-registrations: `gamesim_refit_preregistration.md`, `gamesim_rules_preregistration.md`. Fit sample: 2025 weeks 1-18 and 2026 weeks 1-12.
League-average teams, no home field, 100,000 simulated games per season (`scripts/gamesim_rules_eval.py`, output
`data/backtests/gamesim_rules_eval.json`). In-sample, so descriptive only. Held-out 2026 weeks 14-18 are not looked at yet.

Known answers: `tests/test_gamesim_rules.py` (6 hand cases pass). With `ext=None` the engine reproduces the committed engine's
output exactly (same seed, 20,000 games, both scores identical). Refit on 2016-2020 reproduces the committed tables to within 0.0035
(run/pass), 0.0008 (field-position shift), 0.029 (4th down), 0.017 (two-point go), 0 (two-point success); the small differences
are consistent with nflverse data revisions since the original fit (not checked further).

| Per game (2025 / 2026 wk 1-12) | old tables | refit | refit + rules | real |
|---|---|---|---|---|
| Points per team | 23.11 / 23.05 | 23.53 / 23.46 | 24.14 / 24.03 | 23.01 / 23.11 |
| Snaps | 137.3 / 137.3 | 137.2 / 137.2 | 140.6 / 140.5 | 129.6 / 132.5 |
| Punts | 8.98 / 9.02 | 8.10 / 8.12 | 8.12 / 8.15 | 7.11 / 7.64 |
| Field goal attempts | 4.38 / 4.36 | 4.47 / 4.46 | 4.56 / 4.55 | 4.00 / 4.20 |
| Timeouts used | 0 | 0 | 6.62 / 6.64 | 7.44 / 7.43 |
| Spikes | 0 | 0 | 0.21 / 0.21 | 0.29 / 0.36 |
| Kneel-downs | 1.8 | 1.8 | 1.24 / 1.25 | 1.59 / 1.54 |
| Onside tries | 0 | 0 | 0.23 / 0.23 | 0.19 / 0.18 |
| Onside recovered | 0 | 0 | 0.02 / 0.02 | 0.02 / 0.01 |
| Overtime games % | 4.8 / 4.8 | 4.6 / 4.6 | 4.7 / 4.6 | 5.2 / 7.3 |
| Ties % | 0.32 / 0.32 | 0.33 / 0.31 | 0.26 / 0.29 | 0.37 / 0.56 |
| Decided overtime games ending by 7 % | 49 / 49 | 50 / 49 | 15 / 14 | 7.7 / 25 (n = 13 / 12) |

## Read this before using the new engine for totals or spreads
- The refit moved 4th-down behaviour toward 2025-26 (punts -0.9 per game), but the snap count did not move: **the simulator plays
  about 5-8% more snaps than real games** (137 vs 130-132 before the rule additions).
- **The rule additions raise scoring by 0.6 points per team (24.1 vs 23.0 real).** Diagnostic (60,000 games, 2025): timeouts called
  account for +4.5 snaps and +0.9 points of the change; spikes and onside kicks change nothing visible. The timeout stop saves time
  that the original average-seconds table had already averaged in, and the clock has other gaps that are not modeled (a
  kickoff costs 0 seconds in the engine versus 4.6 s measured; a field goal is charged ~7.9 s versus 2.3 s measured; punts 8.97 s
  measured). Not yet recalibrated. **Do not use `ext` for totals or spread backtests until the clock is recalibrated.**
- Overtime touchdown fix works as intended (ending by 7 fell from ~49% to ~15%); the real sample is only 25 decided games.
- Held-out check (2026 weeks 14-18) is still to be run once after week 18 with `scripts/gamesim_rules_eval.py`.

## After clock calibration (docs/gamesim_clock_preregistration.md)
`clock_mult` = 1.08 (bisection on 2025 pools, 40,000 games per step, target 130.73 snaps = games-weighted real mean of 2025 and
2026 weeks 1-12; stored in `data/backtests/gamesim_rules_2025_26.json`, steps in `clock_fit`). Re-run on both seasons, 100,000 games each:

| Per game (2025 / 2026 wk 1-12) | refit + rules, clock calibrated | real |
|---|---|---|
| Snaps | 130.7 / 130.6 | 129.6 / 132.5 |
| Points per team | 22.33 / 22.25 | 23.01 / 23.11 |
| Punts | 7.56 / 7.58 | 7.11 / 7.64 |
| Field goal attempts | 4.23 / 4.23 | 4.00 / 4.20 |
| Timeouts used | 6.29 / 6.29 | 7.44 / 7.43 |
| Spikes | 0.18 / 0.18 | 0.29 / 0.36 |
| Kneel-downs | 1.13 / 1.14 | 1.59 / 1.54 |
| Onside tries | 0.21 / 0.21 | 0.19 / 0.18 |
| Overtime games % | 5.1 / 5.0 | 5.2 / 7.3 |
| Ties % | 0.36 / 0.43 | 0.37 / 0.56 |
| Decided overtime games ending by 7 % | 13.7 / 13.6 | 7.7 / 25.0 (n = 13 / 12) |

- Snaps now match by construction (the one thing tuned). **Points per team are now 0.7-0.9 below real** (22.3 vs 23.0-23.1), so the
  pre-registered "within 0.5 of real" check would fail on this sample. A scalar on the clock cannot fix that: the engine now scores
  about 0.342 points per snap against 0.355 real (2025). Per the pre-registration, the engine is NOT to be used for totals or
  spreads until that gap is closed, and nothing else was tuned to close it.
- Likely source (not tested): the per-play outcome tables (yards, completion, sacks, interceptions, fumbles) are still the
  2016-2020 fits; only the play-calling tables were refit. Refitting those is the obvious next step and needs its own pre-registration.
- Timeouts, spikes and kneels are still about 15-30% under real counts; counts under 1 per game are within the pre-registered
  0.1-0.5 absolute tolerance only for onside tries.

## After the full outcome refit (docs/gamesim_outcomes_preregistration.md)
All tables refit on 2025 + 2026 weeks 1-12 (`data/backtests/gamesim_league_2025_26_full.json`; yard pools per yard line: completions
66 minimum / 121 median plays, runs 127 / 187, scrambles 4 / 14, sacks 2,158, interceptions 645). Clock re-fitted: `clock_mult` 1.0722
(`gamesim_rules_2025_26_full.json`). **Result: scoring got worse, not better.**

| Per game (2025 / 2026 wk 1-12) | refit + rules (clock 1.08) | full refit + rules (clock 1.0722) | real |
|---|---|---|---|
| Points per team | 22.33 / 22.25 | 21.53 / 21.45 | 23.01 / 23.11 |
| Snaps | 130.7 / 130.6 | 130.8 / 130.7 | 129.6 / 132.5 |
| Punts | 7.56 / 7.58 | 7.69 / 7.70 | 7.11 / 7.64 |
| Field goal attempts | 4.23 / 4.23 | 4.27 / 4.25 | 4.00 / 4.20 |
| Overtime games % | 5.1 / 5.0 | 5.3 / 5.0 | 5.2 / 7.3 |

Scoring diagnostic, 2025 league-average games (`scripts/gamesim_scoring_diag.py`, `scripts/gamesim_redzone_diag.py`, 60,000 games):

| Per game | partial refit + rules | full refit + rules | real |
|---|---|---|---|
| Touchdowns | 4.92 | 4.60 | 5.13 |
| Field goals made | 3.42 | 3.62 | 3.42 |
| Interceptions | 1.55 | 1.45 | 1.40 |
| Sacks | 4.50 | 4.84 | 4.73 |
| Fumbles lost | 0.94 | 0.84 | 0.91 |
| Completion % of throws (completions / (completions + incompletions + interceptions)) | 64.1 | 64.6 | 64.6 |
| Third-down conversion % | 40.6 | 40.6 | 40.3 |
| Red-zone entries | 6.70 | 6.55 | 6.40 |
| Touchdown share of red-zone entries | 54.6% | 53.3% | 57.3% |

Reading: completions, sacks, turnovers and third-down conversion are right; **the gap is touchdowns** (4.6 vs 5.1 per game) and the
red-zone touchdown share (53-55% vs 57%), with field goals making up part of the difference. The full refit is not an improvement. Note
the real red-zone numbers use nflverse's drive flags, the simulated ones count first entries per possession, so the red-zone comparison is
approximate. Possible causes, none tested: thin goal-to-go yard pools (scrambles 4 plays at the thinnest yard line), how touchdown
plays are coded in the pools, or how drives are counted. The engine still must not be used for totals or spreads. No betting claim.

## Touchdown-shortfall diagnosis (docs/gamesim_td_diagnosis_preregistration.md; `scripts/gamesim_td_diag.py`, `data/backtests/gamesim_td_diag.json`)
Full-refit engine, league-average teams, 100,000 games, against real regular-season 2025 (272 games) and 2026 weeks 1-12. Descriptive,
in-sample. Real-side counts check: 6 x touchdowns + 3 x field goals + 2 x safeties + extra points + 2 x two-point conversions reproduce the
2025 final scores to 4 points of 12,519. Per game (both teams):

| Measure | Simulated | Real 2025 | Real 2026 wk 1-12 |
|---|---|---|---|
| Touchdowns, all sources | 4.60 | 5.13 | 5.10 |
| of which scrimmage (offense) | 4.41 | 4.86 | 4.93 |
| interception returns / fumble returns | 0.09 / 0.06 | 0.10 / 0.06 | 0.07 / 0.05 |
| kickoff returns / punt returns | 0.002 / 0.040 | 0.026 / 0.062 | 0.022 / 0.022 |
| Possessions (drives with a scrimmage snap, plus kickoff-return touchdowns) | 20.94 | 20.32 | 21.27 |
| All nflverse drives (includes drives with no scrimmage snap) | n/a | 22.08 | n/a |
| Field goals made | 3.62 | 3.42 | 3.55 |

- **H1 (fewer possessions): not supported.** The earlier "20.95 vs 22.08" compared the engine's possessions with all nflverse drives, which
  include drives without a scrimmage snap. Like for like the engine has 20.94 against 20.32 (2025) and 21.27 (2026): above one sample, below the other.
- **H2 (touchdown source): supported as a location.** 0.46 of the 0.53 touchdown gap in 2025 (0.53 of 0.50 in 2026) is scrimmage touchdowns.
  Interception, fumble and return touchdowns are within 0.03 of real (kickoff returns 0.002 vs 0.026, punt returns in 2025 0.040 vs 0.062).
- **H3 (drive start field position): not supported.** Mean start yard lines differ by under 1 yard in both directions (kickoffs 68.7 vs
  69.3 / 69.7, punts 76.6 vs 76.0 / 75.7, turnovers 56.0 vs 55.8 / 55.4); using the real slope (-0.004 touchdowns per yard of start field position) the net is 0.00 touchdowns.
- **H4 (goal-to-go conversion): not supported as a per-snap rate; a snap-count and mix gap appears.** Touchdowns per snap are within 2-4% of real
  (yards 1-3: 0.453 vs 0.462; 4-6: 0.288 vs 0.299; 7-10: 0.181 vs 0.185), worth 0.07 touchdowns. But the engine has fewer snaps at yards 1-3
  (2.79 vs 2.99 in 2025, 3.31 in 2026) and 4-6 in 2025 (2.33 vs 2.67; 2026 matches), and its run share is far above real: 81% vs 64% at yards 1-3 and 63% vs
  50% at 4-6. Fourth down inside the 10: go-for-it 0.56 vs 0.58 per game, field goal 0.75 vs 0.65 (2026: 0.62).
- **Flag rule result** (a gap over 5% of real and at least 0.1 per game in both samples, same sign): scrimmage touchdowns, all touchdowns,
  kickoffs (the consequence of fewer scores), snaps and touchdowns at yards 1-3, run snaps at yards 4-6, 11-20 and 21-50. The pre-registered
  hypotheses H1 and H3 explain none of the gap and H4's per-snap rate explains 13% (0.07 of 0.53): **the 70% criterion is not met; no cause is "supported".**

Addendum (added after a 3,000-game smoke run showed the gap is in scrimmage touchdowns; not part of the flag rule). Scrimmage touchdowns
by snap yard line, per game, gap = real 2025 minus simulated: yards 1-3 0.12, 4-6 0.13,
7-10 0.01 (inside the 10: 0.26 of the gap); 11-20 0.04, 21-50 0.10, 51-99 0.08 (outside the 10: 0.22). Touchdowns per snap outside the 10: 11-20 0.092 vs 0.092,
21-50 0.0218 vs 0.0240 (9% low), 51-99 0.0022 vs 0.0035 (37% low): long touchdown plays are too rare, and the engine has more snaps than real
from 51-99 yards out (65.3 vs 62.8) and fewer from 11-50 (47.5 vs 48.9). Roughly half the gap is thus inside the 10 (fewer snaps, wrong run/pass
mix) and half is long plays. Both are untested as causes of each other; each would need its own pre-registered check before any fix. 2025 and
2026 differ in real punts (7.11 vs 7.64 per game), so single-sample gaps in punts and possessions should not be read as errors.

## Touchdown-gap localization (docs/gamesim_td_localize_preregistration.md, step A of docs/gamesim_plan.md; `scripts/gamesim_td_localize.py`, `data/backtests/gamesim_td_localize.json`, run 2026-12-05)
Full-refit engine, league-average teams, 100,000 games, against real regular-season 2025 (272 games) and 2026 weeks 1-12 (179 games). Real standard errors are game-level.
Descriptive, in-sample. Real scrimmage touchdowns match `gamesim_td_diag.json` (4.864 / 4.933 per game). Three amendments were written before any verdict (counter cap, a bin with
no real touchdown, flag accounting read two ways); the first run also crashed on that zero before finishing.

Scrimmage touchdown gap by distance from the goal (real minus engine, per game; exact split into a snap-count part and a rate part):

| Yards from goal | Snaps real / engine (2025) | TD gap 2025 (snaps / rate) | Snaps real / engine (2026) | TD gap 2026 (snaps / rate) |
|---|---|---|---|---|
| 1-10 | 9.03 / 8.51 | +0.257 (+0.183 / +0.074) | 9.03 / 8.51 | +0.340 (+0.267 / +0.073) |
| 11-40 | 33.87 / 32.38 | +0.112 (+0.075 / +0.037) | 33.57 / 32.38 | +0.083 (+0.066 / +0.017) |
| 41-60 | 32.32 / 32.79 | +0.034 (-0.004 / +0.038) | 32.97 / 32.79 | +0.042 (+0.003 / +0.039) |
| 61-99 | 45.42 / 47.68 | +0.075 (-0.006 / +0.081) | 46.78 / 47.68 | +0.082 (-0.003 / +0.085) |
| Total | | +0.459 (+0.249 / +0.229) | | +0.528 (+0.333 / +0.214) |

- **L1 inside the 10.** The engine runs far too often there: run share at yards 1, 2, 3, 4-5 is 88 / 76 / 77 / 66% against 75 / 55 / 57 / 48% real in 2025 (z 5.3, 5.6, 5.7, 8.0) and
  against 74 / 58 / 59 / 58% in 2026 (z 5.1, 4.8, 4.0, 2.8); at yards 6-10 the shares match (48% vs 48% / 46%). By down the engine runs 81-87% on first and second down at yards 1-3
  where real runs 55-78%. But touchdowns per snap are within 1-8% of real in every inside-10 bin (no bin flagged), so the run share is not what costs touchdowns directly. What costs them is
  **snaps**: the engine has 6% fewer snaps inside the 10 (8.51 vs 9.03 per game; z -3.1 at the 4-5 bin in 2025 and at the 1-yard bin in 2026, not flagged in both). The 5-yard bucket structure
  fits the run-share pattern (yards 1-3 and 4-5 cannot differ in the engine's field-position term except through yards to go) but why snaps are short there is not found.
- **L2 long-play hazard: prediction consistent.** Engine / real touchdowns per snap by 10-yard bin: 51-60 0.98 (2025) and 0.82 (2026); 61-70 0.62 / 0.50; 71-80 0.29 / 0.32; 81-90 0.05 / 0.06; 91-99 0.01 /
  undefined (no real touchdown). The ratio collapses beyond the 60, as the pooled-censoring lead predicts: a deep-pool gain of g yards can only come from a snap at least g yards out,
  so the pooled share of gains reaching the goal is too small for far spots. Real touchdowns from 61+ yards out are 0.132 / 0.140 per game against 0.058 in the engine, worth **0.08 (2025) and 0.085
  (2026) per game**, about 17% / 16% of the gap. Individually the bins are 1.6-2.2 z and not flagged in both samples. 40+ yard gains: real 1.125 / 1.307 per game, engine 1.195 (after the counter fix).
- **L3 fumble cancellation:** 0.026 touchdowns per game are drawn and then cancelled by the independent fumble draw (real offensive touchdowns with a lost fumble: 0.004 / 0.000). About 5% of the gap.
- **L4 snaps by field position:** the engine has fewer snaps from 11-40 yards out (32.4 vs 33.9 / 33.6) and more from 61-99 (47.7 vs 45.4 / 46.8): drives spend more time deep in their own half and less in
  scoring territory. Individual bins are z -2.2 to +3.5 in 2025 and weaker in 2026.
- **Side observation:** the engine's half-the-distance penalty can leave the ball at distance 0, which scores on the next snap: 0.033 snaps and 0.018 touchdowns per game come from a yard line
  outside 1-99. That inflates the engine's touchdowns slightly, so the real gap is 0.018 per game larger than shown.

**Pre-registered verdict.** Flagged in both samples (|z| >= 2, same sign): run share at yards 1, 2, 3, 4-5, 21-30, 81-90, 91-99 and 20+ yard gains at 91-99; **no bin is flagged on snaps or touchdowns per snap**.
Literal reading (a bin flagged on any measure contributes both parts of its touchdown gap): 0.315 of 0.459 (69%) in 2025 and 0.388 of 0.528 (73%) in 2026; adding the fumble counter, 74% and 78%, which
meets the 70% rule in both samples. **Part-specific reading: 0.000 in both samples.** The literal result is carried by bins picked out by the run-share flag, whose own touchdown rates match, so I do not call
the gap explained. What the table supports: (1) the touchdown shortfall is real in every distance band and largest inside the 10 (0.26 / 0.34 per game), mostly in the number of snaps there, not in the conversion rate;
(2) the long-play hazard from far out is clearly too low and the mechanism fits (0.08 per game); (3) the fumble draw costs 0.03; (4) the rest (about 0.35 per game) is spread over snap counts in the first 40
yards and is not localized. No cause is proven. Nothing was changed; step B (a fix pre-registration) has two candidate targets with evidence: the far-out gain hazard and the inside-the-10 snap count.

## Touchdown-shortfall fix: fit and evaluation (docs/gamesim_fix_preregistration.md, step C; `scripts/gamesim_fix_fit.py`, `scripts/gamesim_fix_eval.py`, `data/backtests/gamesim_fix_eval.json`, run 2026-12-08)
Fit on 2025 + 2026 weeks 1-12, evaluated in the same samples (reproduction, not validation), league-average teams, 100,000 games per cell, committed clock multiplier 1.0722 for the increments.
Far pools hold 22 to 3,428 plays per bin and kind (thinnest: scrambles and the 91-99 completions, 22 and 368 plays; no pool empty). Cumulative increments (per game, 2025 / 2026 weeks 1-12):

| Configuration | Points per team | Touchdowns, all | TD from 61-99 yds out | TD from 1-10 yds out | Snaps inside the 10 | Run share yds 1-3 / 4-5 |
|---|---|---|---|---|---|---|
| Baseline (full refit + rules) | 21.53 / 21.45 | 4.59 / 4.58 | 0.056 / 0.056 | 2.54 / 2.54 | 8.49 / 8.48 | 81% / 66% |
| + far | 21.83 / 21.75 | 4.69 / 4.68 | 0.139 / 0.138 | 2.48 / 2.47 | 8.16 / 8.14 | 82% / 66% |
| + far + pshift | 21.89 / 21.79 | 4.70 / 4.68 | 0.142 / 0.140 | 2.48 / 2.47 | 8.07 / 8.05 | 66% / 52% |
| + far + pshift + fumble | 21.95 / 21.90 | 4.72 / 4.71 | 0.140 / 0.142 | 2.49 / 2.48 | 8.07 / 8.05 | 66% / 52% |
| Real | 23.01 / 23.11 | 5.13 / 5.10 | 0.132 / 0.140 | 2.81 / 2.89 | 9.03 / 9.03 | 64% / 48% (2025), 66% / 58% (2026) |

- **far worked as designed** (touchdowns from 61+ yards out 0.056 to 0.139 against 0.132 / 0.140 real): +0.10 touchdowns and +0.30 points per team. It also lowered snaps inside the 10 (8.49 to 8.16), because fewer drives
  reach the red zone, so the inside-10 gap grew slightly.
- **pshift did what it was fitted to do** on the call mix (run share at yards 1-3 from 81% to 66%, real 64% / 66%; at 4-5 from 66% to 52%, real 48% / 58%) but added only +0.06 points: the run/pass mix inside the 10 was not what costs touchdowns, as step A's per-snap rates suggested.
- **fumble** adds +0.02 touchdowns per game.
- **Keep rule as pre-registered:** far kept; pshift **not kept** (run share at yards 4-5 is 6.4 points from the 2026 real value, over the 5-point limit; the other three comparisons pass); fumble **not kept** because the check I wrote cannot pass (counter defect, addendum in the pre-registration). **Final configuration: far only.**
- Clock re-fit on that configuration: 1.0722 (unchanged to 4 digits; snaps 130.86 / 130.85 against 129.57 / 132.49 real).

**Targets for the final configuration: NOT MET.** Points per team 21.83 / 21.75 against 23.01 / 23.11 (gaps -1.18 / -1.36; target within 0.5); touchdowns 4.69 / 4.68 against 5.13 / 5.10 (gaps -0.44 / -0.42; target within 0.15); snaps within 1.0% / 1.2% (target 3%, met).
With all three switches on, the gaps would still be -1.07 / -1.21 points and -0.41 / -0.39 touchdowns, so the verdict does not depend on the two mechanical keep-rule outcomes. As predicted before running, the targets are missed.

What remains: about 0.4 touchdowns per game, most of it inside the 10 (real 2.81 / 2.89 against 2.48 touchdowns, with snaps there 8.1 against 9.0) and in snap counts over the first 40 yards, which none of the three changes addressed. Per the plan, tuning stops here (step C); nothing further is changed.
The engine is still not usable for totals or spreads. The held-out check (2026 weeks 14-18, once, on or after 2027-01-13) runs on this final configuration (`gamesim_league_2025_26_full.json` + `gamesim_rules_2025_26_fix.json` + far pools in `gamesim_fix_2025_26.json`, far on, pshift and fumble off).

## Inside-the-10 snap shortfall (docs/gamesim_in10_preregistration.md; `scripts/gamesim_in10_diag.py`, `data/backtests/gamesim_in10_diag.json`, run 2026-12-09)
Engine as step C left it (full-refit tables, clock 1.0722, far pools on), league-average teams, 100,000 games, against real regular-season 2025 (272 games) and 2026 weeks 1-12 (179 games). Descriptive, in-sample.
Zone = ball 1-10 yards out; an entry is a drive's first zone state. Real zone snaps equal step A's (9.026 / 9.028 per game); engine 8.146.
**Amendment 1 (written after the first run, disclosed in the pre-registration):** the first run counted engine outcomes only when the ending event happened at a zone state, while the real outcome is for the whole drive, so
the engine showed 8.7% "other" outcomes against 0.7% real (`gamesim_in10_diag_run1_state_level.json`); that was a counting mismatch. Outcomes are now counted for any drive that entered the zone; snap-side results did not change.

| Per game or per entry (2025 / 2026 weeks 1-12) | Real | Engine | z (2025 / 2026) |
|---|---|---|---|
| Zone entries per game | 4.22 / 4.33 | 3.96 | -2.5 / -2.6 |
| Zone snaps per entry | 2.14 / 2.09 | 2.06 | -2.4 / -0.7 |
| Zone states per entry | 2.46 / 2.46 | 2.42 | -1.1 / -1.1 |
| Field-goal tries per entry (from inside the 10) | 0.159 / 0.159 | 0.201 | +3.8 / +3.7 |
| Penalty steps per entry | 0.165 / 0.221 | 0.159 | -0.4 / -3.7 |
| Entries ending in a touchdown | 68.2% / 68.7% | 64.6% | -2.5 / -2.5 |
| Entries ending in a field goal | 21.1% / 21.2% | 24.1% | +2.5 / +2.2 |
| Turnover / downs / other | 3.5 / 6.0 / 0.7% (2026: 3.6 / 5.3 / 0.7%) | 3.3 / 6.2 / 0.9% | within 1.4 |
| Entries starting at yards 4-6 | 1.10 / 1.17 | 0.94 | -2.7 / -3.0 |
| Entries starting at yards 1-3 / 7-10 | 0.75 / 0.88 and 2.37 / 2.28 | 0.77 and 2.26 | within 1.5 |

Exact decomposition of the gap (real minus engine, per game):

| | 2025 | 2026 weeks 1-12 |
|---|---|---|
| Snaps inside the 10: gap | 0.879 | 0.882 |
| from fewer entries | 0.558 (63%) | 0.764 (87%) |
| from fewer snaps per entry | 0.321 (37%) | 0.117 (13%) |
| Touchdowns from zone drives: gap (drive level) | 0.320 | 0.414 |
| from fewer entries | 0.178 (56%) | 0.252 (61%) |
| from a lower touchdown share per entry | 0.142 (44%) | 0.162 (39%) |

- **Pre-registered verdict: not localized to one part.** Flagged in both samples: entries per game, entries starting at 4-6, field-goal tries per entry, touchdown share, field-goal share. On the cautious reading no part
  reaches 70% of the gap in both samples (entries part: 63% of the snap gap in 2025, 87% in 2026; 56% and 61% of the touchdown gap). **My prediction (the length part is the larger snap part) was wrong** in both samples:
  the larger part is getting to the 10.
- Reading: the engine's drives reach the 10 about 6-8% less often (3.96 against 4.22 / 4.33 per game), mostly at yards 4-6; and once there it ends in a field goal about 3 percentage points more often (24.1% against 21%) instead of scoring a touchdown
  (64.6% against 68%), with 0.20 field-goal tries per entry against 0.16. Step A saw the same on fourth down inside the 10: 1.31 states against 1.23 / 1.12, field goal 0.75 against 0.65 / 0.63 per game, go-for-it about equal.
  The first of these (fewer drives reaching the 10) fits step A's finding that the engine spends more snaps deep in its own half and fewer from 11-40 yards out; this check does not show why.
- Not found: the 4th-down table's own go / field-goal split inside the 10 is not clearly off (go-for-it about equal, field goals more because of more fourth-down states); penalties per entry differ only in 2026.
- Nothing was changed. Candidate for the next check (not yet pre-registered): drive progress by yard line, i.e. the share of drives that reach each 10-yard band from the band before, real against engine, to find where in the field the engine's drives stall.
  The held-out check (2026 weeks 14-18, once, on or after 2027-01-13) is unchanged.

## Drive progress by yard line (2026-12-09, pre-registered in `docs/gamesim_progress_preregistration.md`, a77d47e; results `data/backtests/gamesim_progress_diag.json`)

Descriptive, in-sample (fit sample 2025 and 2026 weeks 1-12, 100,000 engine games with league-average teams, step-C configuration). R_L = drives per game that get to within L yards of the goal line (a drive counts if
one of its states, pass / run / field-goal / punt / penalty step, has the ball L yards out or closer); P_L = R_(L-10) / R_L. The log gap ln(real/engine) at the 10 splits exactly into R_100 and P_100 ... P_20. Flag rule: |z| >= 2 in both samples with the same sign.

| Line | R real 2025 / 2026 | R engine | P real 2025 / 2026 | P engine | z for P (2025 / 2026) |
|---|---|---|---|---|---|
| 100 (drives with a state) | 20.31 / 21.26 | 21.70 | 0.989 / 0.988 | 0.988 | -0.3 / 0.2 |
| 90 | 20.08 / 21.01 | 21.44 | 0.962 / 0.959 | 0.959 | -1.3 / 0.1 |
| 80 | 19.31 / 20.13 | 20.56 | 0.911 / 0.898 | 0.896 | -3.7 / -0.4 |
| 70 | 17.59 / 18.08 | 18.42 | 0.842 / 0.842 | 0.825 | -3.3 / -2.6 |
| 60 | 14.80 / 15.22 | 15.18 | 0.838 / 0.838 | 0.823 | -2.7 / -2.3 |
| 50 | 12.41 / 12.76 | 12.49 | 0.846 / 0.831 | 0.826 | -3.6 / -0.6 |
| 40 | 10.50 / 10.60 | 10.31 | 0.814 / 0.815 | 0.803 | -1.5 / -1.2 |
| 30 | 8.55 / 8.64 | 8.28 | 0.770 / 0.754 | 0.757 | -1.4 / 0.2 |
| 20 | 6.58 / 6.51 | 6.26 | 0.642 / 0.665 | 0.633 | -0.9 / -2.2 |
| 10 (zone entries) | 4.224 / 4.330 | 3.963 | | | |

Check passed: real R_10 equals the real zone entries (4.2243 / 4.3296) and the engine's equals its entries counter (3.963). Log gap at the 10: 0.064 (2025), 0.089 (2026).

- **Pre-registered verdict: does not localize.** Flagged in both samples: P_70 and P_60 (the stretch from 50 to 70 yards out). They hold 62% (2025) and 45% (2026) of the log gap, short of the 70% rule in both. Flagged in neither sample alone: the rest.
- **Written prediction (the 11-40 yard stretch holds more than half of the log gap in both samples): consistent.** P_40, P_30, P_20 together hold 72% and 68%; the opening 50 yards (R_100 and P_100 to P_50) hold 28% and 32%. This stretch was a pre-registered report item, not the flag rule, so it is a pointer and not a "localized" finding.
- Reading: the engine's drives lose a little more ground at every 10-yard band from the 80 to the 20 (each engine P is below the real one in nearly every band in both samples, by 0.001 to 0.03). No single band carries the gap; the sum of small shortfalls does. At the same time the engine has more drives with a state than real (21.70 against 20.31 and 21.26; z = 7.9 in 2025, 1.8 in 2026), so fewer drives are lost at the start than gained there, which makes the entries shortfall larger than the progress factors alone suggest (R_100 share is negative in 2025).
- **Disclosure (counter definition):** the engine's `poss` counter omits the opening drive (no `kickoff()` call), so the earlier engine possession count was one per game too low (the counter reads 21.13 here; the drives-with-a-state count above, 21.70, includes the opening drive). The earlier idea that the engine has fewer possessions than real was already ruled out as a definition artifact; with this correction the engine has more drives than real, not fewer. This changes no verdict anywhere (H1 stays "not supported").
- Not found: a single yard band where drives stall. Consistent with step A (more snaps deep in the engine's own half, fewer from 11 to 40 yards out), but this check does not say why the engine's per-band conversion is slightly low everywhere (candidates untested: yards per play by field position, the 3rd/4th-down tables in the middle of the field, punt and field-goal decisions, field-position-dependent turnover rates).
- Nothing was changed. The held-out check (2026 weeks 14-18, once, on or after 2027-01-13, step-C configuration) is unchanged. The engine is still unusable for totals and spreads.
