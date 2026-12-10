# Where small gains were dropped (audit, 2026-12-10)

Asked by Will: "look back in the history and find where you overlooked small gains." Simulator rows are checked against the committed result files; rows marked "project notes" come from earlier threads' notes and were not recomputed here.

## The pattern
My pre-registered rules asked, for every candidate: does it pass **by itself**, and does **one cause** explain at least 70% of the gap? Both rules throw away effects that are small, real and additive. Simulator history shows it twice, and the diagnoses kept ending in "spread over many small gaps".

## Simulator work (checked)
| # | Where | The small effect | What I did | Cost |
|---|---|---|---|---|
| 1 | Step C, run/pass shift inside the 10 (`gamesim_fix_eval.json`) | +0.058 points per team (2025), +0.039 (2026 wk 1-12). It also fixed the inside-the-3 run share: 0.816 down to 0.661, real 0.641 / 0.661 | Dropped: failed its own keep check | Engine's goal-line mix stays wrong |
| 2 | Step C, fumble no longer cancels a drawn touchdown | +0.057 (2025), +0.110 (2026) points per team | Dropped: the keep check I wrote was flawed (its counter can never be 0) | Left a known coding bug in |
| 3 | Together, 1 and 2 | +0.116 (2025) and +0.150 (2026) points per team on top of "far" (21.831 to 21.947; 21.748 to 21.897) | Final = far only | The gap stayed 1.07 / 1.21 instead of 1.18 / 1.36 |
| 4 | Step A | About 0.35 touchdowns per game spread over snaps from the 1 to the 40 yard line | Never addressed: it did not localize | Largest unexplained piece of the 0.53 gap |
| 5 | Inside-the-10 check | 6-8% fewer entries (3.96 vs 4.22 / 4.33 per game) and a field-goal share 3 points higher (24.1% vs 21%) | No change: no part reached 70% | Both are real, flagged in both samples |
| 6 | Drive-progress check | The engine's drives lose ground in nearly every 10-yard band from the 80 to the 20; the 11-40 stretch holds about 70% of the gap | No change: no band reached 70% | The gap is the sum of these |
| 7 | FTN play action (T3) | -0.4% squared error, interval -0.5% to +1.4%, same sign both samples | Called not-a-pass; added only after Will asked | Fine, but I would have shelved it |

Net on scoring: of the 1.18 / 1.36 points the "far" version still misses, items 1-3 alone recover 0.12 / 0.15 and the rest is items 4-6, which were never tackled because no single one passed.

## Props work (checked: the 12 column tests, `docs/pbp_columns_report.md`)
Several rec_yds tests were small, right-direction improvements that missed Holm: P:rec_yds -4.9 squared error (-0.43%, p 0.0445), E:rec_yds -5.3 (-0.47%, p 0.059), C:rec_yds -1.8 (-0.16%, p 0.047). Caution: the independent review found a 4-6% over-projection that gives fake credit to any factor with a non-zero mean, and a turf-label bug, so these may not be gains at all. This row is a "could not tell", not a missed win.

## Other threads (project notes, not recomputed)
- Injury redistribution, rushing carries: alpha 0.5, -0.24 MAE on 137 confirm rows, interval spanned 0; kept as "hypothesis only".
- Snap-share trend: noted as the one small real signal; never turned into a rule.
- Engine B-1.2 pass attempts: failed Test S because of one bad week (2025 week 1); without it the interval passes, verdict stayed FAIL (post-hoc).
- ATS simulator at the opener: CLV +0.84 but ROI -0.8%, called a fail.

## What changes
1. **Judge bundles on held-out data.** Individual pieces are reported descriptively; the bundle gets one pre-registered verdict.
2. **Do not require one cause to explain 70%.** When a gap is diffuse, calibrate the observable directly (see `docs/gamesim_bundle_preregistration.md`).
3. **Keep the guard against stacking noise:** the bundle's verdict is on weeks nobody fitted, and effects whose sign flips between samples (such as the FTN blitz and catchable terms) stay out.
