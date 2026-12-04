# Independent review of 2026-12-04 simulator and column tests: checks fixed before the extra runs (2026-12-04)

Reviewer thread, branch `claude/project-thread-3pn8mq` (built on `claude/project-thread-x3edr9` at cd5a422; that branch is not modified).
Already done before this file was committed (all reproductions): column eval rerun (identical numbers, 6 s), unit tests (8 pass), TD diagnosis rerun with
100,000 games (identical JSON), real-side TD and score totals recomputed from nflverse team stats and schedules.

## Extra checks, declared before they are run (all descriptive, no new hypothesis, no betting use)
- **A0 (average teams vs real teams).** Simulate the actual non-neutral 2025 regular-season games with walk-forward team factors and the
  frozen home-field yard factor (0.0452), the full-refit tables and rules, 400 sims per game, and compare with real 2025 on those same games:
  points per team, touchdowns (all and scrimmage), snaps, and touchdowns / snaps / run share at yards 1-3. Rule fixed now: if team-specific
  simulation moves the simulated touchdown gap by 0.15 per game or more (either direction) from the league-average-teams gap of 0.53,
  the average-teams comparison is called material; below 0.15 it is called not material.
- **A1 (definition match).** Recount real run share at yards 1-3 and 4-6 under alternative definitions (with and without sacks, scrambles,
  penalty plays, kneels and spikes) and read the engine's own run/scramble/sack branches in `engine.py`, to see whether 81% vs 64% is a
  real gap or a counting difference.
- **C1 (column tests, level-bias control).** The projection over-projects (sum actual / sum projected 0.94-0.99). Compare each fitted adjustment
  with (i) a plain level shrink fitted on training and (ii) the same factor centered on its training mean. Descriptive only; the registered
  verdicts stand regardless.
- **C2 (selection-aware power).** Re-simulate power including the training grid fit (planted effect, fit on training-sized sample, confirm-sized test).
