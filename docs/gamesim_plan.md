# Game simulator: plan for the remaining work (2026-12-04)

Requested by Will (2026-12-04, "create scheduled plan for the rest"). Every step that reads data is pre-registered and committed first.
Nothing here uses a repo cron or pinger (they stay off). Each dated step is a reminder in the Claude thread, not a scheduled workflow.

| When | Step | Output | Gate to continue |
|---|---|---|---|
| Sat 2026-12-05 | **A. Localize the touchdown gap.** Pre-register, then run three descriptive checks: (A0, added 2026-12-04 after a review point) simulate the actual 2025 schedule with team factors and home field and compare mean points and touchdowns with real, since every comparison so far used league-average teams; and (A1) red-zone entries per game, touchdowns per entry, and pass share by yard line inside the 10, real vs engine (the engine's run share is 81% vs 64% real inside the 3); (A2) the long-play tail: share of snaps gaining 20+ and 40+ yards, and touchdowns from 21+ yards out, real vs engine (51-99 yards: 0.145 vs 0.221 per game). | `docs/gamesim_td_localize_preregistration.md`, results section | Report to Will either way |
| Mon 2026-12-07 | **B. Pre-register the fix.** One change per supported cause (for example exact-yard-line pass probability inside the 10; a heavier tail for long gains). Fit sample 2025 + 2026 weeks 1-12 only; target: points per team within 0.5 of real in both samples, snaps within 3%, touchdowns within 0.15 per game. | Pre-registration, committed before any refit | Will's review of the pre-registration if he wants it |
| Tue-Wed 2026-12-08 to 12-09 | **C. Implement and refit.** Change code behind the `ext` switch, re-fit `clock_mult`, rerun `scripts/gamesim_rules_eval.py` and `gamesim_td_diag.py`, known-answer tests first. | Results section; commit | If the target is missed, say so and stop tuning |
| Done 2026-12-04 | **D. Unused-column tests.** Will approved all items, the pre-registration (12 tests including coach changes) was committed with code and tests, power analysis run on 2018, train 2019-2021, confirm once on 2022-2023. | `docs/pbp_columns_report.md`: no test passed Holm | Closed; do not re-test on 2022-2023 |
| On or after 2027-01-13 (the same date as the existing batch-2 reminder; assumes week 18 is finished, to be checked against the schedule file) | **E. Held-out check.** Rerun the evaluation on 2026 weeks 14-18 once, same checks and targets as the fit sample. | Results section, judged once | Pass needs the targets in B on held-out weeks too |
| After E | **F. Use decision.** Only if E passes may the engine feed any totals or spread test, and that test needs its own pre-registration on unseen data against closing lines. No betting claim before then. | Pre-registration if E passes | |

Standing limits: 2025 is in the fit, so no 2025 number is a confirmation. The engine stays unusable for totals and spreads until E passes.
If a step finds nothing, it is reported as nothing and the plan moves on.
