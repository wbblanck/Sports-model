# Game simulator: fixes for the touchdown shortfall (pre-registration, 2026-12-07)

Step B of `docs/gamesim_plan.md`. Committed with the code (`src/nflbet/gamesim/fix.py`, engine switches, `scripts/gamesim_fix_fit.py`,
`scripts/gamesim_fix_eval.py`) and its known-answer tests (`tests/test_gamesim_fix.py`, passing) **before any fix table is fitted and before the
fixed engine is run on real-data tables.** Basis: the localization in `docs/gamesim_rules_results.md` (step A) and the independent review
(`docs/reviews/2026-12-04_sim_and_column_review.md`, branch `claude/project-thread-3pn8mq`).

## What is changed (three independent switches, only inside the rule-extended engine; `ext` without a `Fix` is the engine as committed)
1. **far (target: touchdowns from far out, about 0.08 per game).** The engine draws the yards of a snap from one pool built at the 50-yard line or deeper for
   every snap 21+ yards from the goal. A gain of g yards can only appear in that pool if the snap was at least g yards out, so the share of gains that reach the
   goal from a far spot is too small (engine / real touchdowns per snap: 0.62 at 61-70, 0.29 at 71-80, 0.05 at 81-90). Change: for snaps 21-99 yards out the
   pools come from plays in the snap's own 10-yard bin (21-30, ..., 91-99), for completions, scrambles and runs separately, with offensive touchdowns coded as
   `TD_CODE` and other gains kept below the goal line, as inside the 20 already.
2. **pshift (target: run share inside the 10, engine 88 / 76 / 77 / 66% at yards 1 / 2 / 3 / 4-5 against 75 / 55 / 57 / 48% real in 2025).** The field-position
   adjustment of the pass probability uses 5-yard buckets and was fitted marginally on top of a table that already includes yards to go. Change: inside the 10,
   a per-exact-yard-line residual shift (down 1-3 x yard line 1-10): the log-odds shift that makes the committed pass-probability table reproduce the observed
   pass rate on the fit plays, shrunk by n / (n + 20). Outside the 10 the committed shift stays.
3. **fumble (target: 0.026 touchdowns per game).** A touchdown drawn from the yardage pool is cancelled when an independent fumble draw fires, although
   touchdown plays in the pools never contain a lost fumble. Change: a drawn touchdown stands.

Not changed: the clock table, the penalty rule that can leave the ball at distance 0 (0.018 touchdowns per game, reported only), snaps in the first 40 yards (about
0.35 per game, not localized in step A; no change is pre-registered for it).

## Fit sample and what the numbers mean
Fix tables are fitted on 2025 weeks 1-18 and 2026 weeks 1-12 (`gamesim_fix_2025_26.json`). The same plays are the real reference, so the checks below are **reproduction
checks, not validation**: far pools from a plays' own bin reproduce that bin's touchdown rate almost by construction unless drawing and chaining distort it. The real test is
the held-out 2026 weeks 14-18, judged once after week 18 on or after 2027-01-13 (unchanged), and nothing about 2025 is a confirmation.

## Procedure and decision rules (all declared now)
1. Fit (`gamesim_fix_fit.py`); print pool sizes (a pool with no plays aborts the fit; no smoothing is added) and the shift table.
2. Evaluate cumulatively at the committed clock multiplier (1.0722), league-average teams, 100,000 games, both real samples (2025; 2026 weeks 1-12), in this order:
   baseline, +far, +far+pshift, +far+pshift+fumble. Report points per team, touchdowns, snaps, and the step-A measures for each increment.
3. **Own-check keep rule** (applied by the script, mechanically): far is kept if its increment closes at least 50% of the baseline gap in touchdowns from snaps 61-99 yards
   out in both samples; pshift is kept if the run share at yards 1-3 and at 4-5 are both within 5 percentage points of real in both samples; fumble is kept if the engine's
   cancelled touchdowns are 0. A switch that fails its own check is switched off for the final configuration. No other tuning, no second attempt on the same samples.
4. Re-fit the clock multiplier on the kept configuration by the bisection rule of `docs/gamesim_clock_preregistration.md` (target: real games-weighted snaps per game, 130.73;
   result saved to `gamesim_rules_2025_26_fix.json`), then evaluate the final configuration.
5. **Targets for the final configuration, both samples:** points per team within 0.5 of real (23.01 and 23.11); snaps per game within 3% of real; touchdowns per game within 0.15
   of real (5.13 and 5.10). **All met** = the engine passes the in-sample step and goes to the held-out check; **not met** = reported as not met, tuning stops (plan step C), and
   the held-out check still runs once on whichever configuration this evaluation ends with.

## Prediction (written before the run)
I expect the targets to be missed. The pieces measured in step A total roughly 0.08 + 0.026 + a part of the inside-the-10 gap (0.26-0.34 per game, most of it snap counts
that none of the three changes aims at directly), against a 0.53 touchdown gap that is worth about 1.5 points per team. A result that reaches the points target would surprise me
and would be read as in-sample fit until the held-out weeks say otherwise.

## Known answers first (`tests/test_gamesim_fix.py`, passing before any real fit)
- `solve_shift` reproduces an observed rate exactly and returns 0 when the table is already right.
- Far-bin edges (21 and 30 -> bin 0, 31 -> 1, 85 -> 6, 91 and 99 -> 7) and pool coding on a hand case (touchdown -> `TD_CODE`; non-touchdown gains kept; the incompletion and the play at the
  15 excluded).
- Engine, planted pools: with every far pool a touchdown, far-on scores on (almost) every far snap and far-off does not; with every snap drawing a fumble and no fumble returns,
  fumble-on keeps the touchdowns and fumble-off cancels them; with the residual shift planted at -12 or +12 the run share inside the 10 is above 95% or below 20%.
- All switches off with a `Fix` present, and no `Fix`, give identical results with the same seed.

## Use
Nothing here is a betting claim. The engine stays unusable for totals and spreads until the held-out check passes the same targets; any use then needs its own pre-registration against
closing lines on unseen data.

## Addendum (2026-12-08, written after the run, before this file's results were read into any decision)
- **Mechanical bug:** `gamesim_fix_eval.py` called `load(d, s)` with an integer season where the loader wants a list; the first launch crashed at line 54 before computing anything. Fixed to `load(d, [s])`
  and rerun. No rule changed.
- **Flaw in my own fumble keep check.** The pre-registered check "the engine's cancelled touchdowns are 0" reads the counter `td_fum_cancel`, which counts drawn touchdowns that also drew a fumble **whether or not the
  switch lets the fumble cancel them**; it can never be 0. So the fumble switch failed its check mechanically although it worked (scrimmage touchdowns rose by 0.02 per game when it was on). The rule was applied as written, so
  the final configuration is **far only**; the cumulative table below shows what pshift and fumble would have added, and the verdict (targets not met) is the same either way.
