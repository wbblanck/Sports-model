# Game simulator: plan for the remaining work (2026-12-04)

Requested by Will (2026-12-04, "create scheduled plan for the rest"). Every step that reads data is pre-registered and committed first.
Nothing here uses a repo cron or pinger (they stay off). Each dated step is a reminder in the Claude thread, not a scheduled workflow.

| When | Step | Output | Gate to continue |
|---|---|---|---|
| Done 2026-12-05 | **A. Localize the touchdown gap.** Pre-register, then run three descriptive checks: (A0, added 2026-12-04 after a review point) simulate the actual 2025 schedule with team factors and home field and compare mean points and touchdowns with real, since every comparison so far used league-average teams; and (A1) red-zone entries per game, touchdowns per entry, and pass share by yard line inside the 10, real vs engine (the engine's run share is 81% vs 64% real inside the 3); (A2) the long-play tail: share of snaps gaining 20+ and 40+ yards, and touchdowns from 21+ yards out, real vs engine (51-99 yards: 0.145 vs 0.221 per game). | `docs/gamesim_td_localize_preregistration.md`, results section | Report to Will either way |
| Done 2026-12-07 (`docs/gamesim_fix_preregistration.md`, b332d8e) | **B. Pre-register the fix.** Step A (done 2026-12-05, `docs/gamesim_rules_results.md`) points at two targets: the far-out gain hazard (touchdowns per snap from 61+ yards out, engine 0.29-0.62 of real, about 0.08 per game) and the inside-the-10 snap count (6% short, run share too high); plus the fumble draw (0.03 per game). One change per target, each with its own known-answer test. Fit sample 2025 + 2026 weeks 1-12 only; target: points per team within 0.5 of real in both samples, snaps within 3%, touchdowns within 0.15 per game. | Pre-registration, committed before any refit | Will's review of the pre-registration if he wants it |
| Done 2026-12-08 (5c919e2, targets not met, tuning stopped) | **C. Implement and refit.** Change code behind the `ext` switch, re-fit `clock_mult`, rerun `scripts/gamesim_rules_eval.py` and `gamesim_td_diag.py`, known-answer tests first. | Results section; commit | If the target is missed, say so and stop tuning |
| Done 2026-12-04 | **D. Unused-column tests.** Will approved all items, the pre-registration (12 tests including coach changes) was committed with code and tests, power analysis run on 2018, train 2019-2021, confirm once on 2022-2023. | `docs/pbp_columns_report.md`: no test passed Holm | Closed; do not re-test on 2022-2023 |
| On or after 2027-01-13 (the same date as the existing batch-2 reminder; assumes week 18 is finished, to be checked against the schedule file) | **E. Held-out check.** Rerun the evaluation on 2026 weeks 14-18 once, same checks and targets as the fit sample. | Results section, judged once | Pass needs the targets in B on held-out weeks too |
| After E | **F. Use decision.** Only if E passes may the engine feed any totals or spread test, and that test needs its own pre-registration on unseen data against closing lines. No betting claim before then. | Pre-registration if E passes | |

Standing limits: 2025 is in the fit, so no 2025 number is a confirmation. The engine stays unusable for totals and spreads until E passes.
If a step finds nothing, it is reported as nothing and the plan moves on.

## Addendum (2026-12-09, Will: "yes keep working on inside the 10 shortfall")
Step C ended with the targets not met, and Will asked to keep working on the inside-the-10 shortfall. Done: inside-the-10 diagnosis (`docs/gamesim_in10_preregistration.md`, results in `docs/gamesim_rules_results.md`, 3ef7a7c):
the engine's drives reach the 10 about 6-8% less often and end in a field goal more often; neither part alone reaches 70%. Next, if Will agrees: drive progress by yard line (where drives stall), pre-registered first.
The held-out check (step E, on or after 2027-01-13) still runs once on the step-C configuration unless a later pre-registered change is made before then.

## Addendum (2026-12-09, later): drive progress by yard line done
Will said "yes check". Pre-registered (a77d47e) and run the same day; results in `docs/gamesim_rules_results.md`. Not localized to one band (flagged P_70 and P_60 hold 62% / 45%); the 11-40 stretch holds 72% / 68% (prediction consistent); the engine has more drives than real, not fewer (the `poss` counter missed the opening drive). Nothing changed; the held-out check on 2027-01-13 is unchanged. The 2026-12-10 reminder for this check is no longer needed.
