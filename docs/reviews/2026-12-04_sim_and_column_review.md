# Independent review: touchdown diagnosis and unused-column tests (2026-12-04)

Reviewer thread, branch `claude/project-thread-3pn8mq` (on top of `claude/project-thread-x3edr9` at cd5a422, which is unchanged).
Everything below was recomputed in this thread from nflverse data pulled today (nflreadpy 0.1.5); plan for the extra checks was committed first
(`2026-12-04_sim_and_column_review_plan.md`). Scripts: `scripts/reviews/`; outputs: `data/backtests/review_*.json`. Descriptive review, no new test,
no betting claim, nothing scheduled.

## Bottom line
- **Both results reproduce exactly.** Column eval rerun gives byte-identical `pbp_columns.json` and report; TD diagnosis rerun (100,000 games) gives an identical
  `gamesim_td_diag.json`. The 8 column tests and 7 simulator-rule tests pass.
- **"No column test passes Holm" stands**, even after I fixed a data bug (below). But two of the three kinds of "nothing" are weaker than they read.
- **The average-teams worry does not explain the touchdown gap** (checked, see A0). The gap is real and about 3-4 standard errors.
- **The "half inside the 10, half long plays" story is only partly solid** (see TD section): the long-play half repeats in both samples; the inside-the-10 half moves around.

## A. Touchdown shortfall (sim 4.60 vs real 5.13 per game)
**Verified**
1. Real-side counts agree with an independent source (nflverse team stats, not the play-by-play code the author used): scrimmage TDs 2.982 passing + 1.875 rushing = 4.857
   vs the script's 4.864 (2025); 4.927 vs 4.933 (2026 wk 1-12). Other TD sources 0.103 + 0.099 + 0.070 = 0.272 vs 5.129 - 4.864 = 0.265 plus rounding.
   Points per team from schedules 23.013 / 23.106 match the 23.01 / 23.11 quoted.
2. Rerun reproduces every number in the results table, including the addendum by yard line. Score identity holds: simulated points follow from simulated TDs, field goals, extra points, safeties.
3. **A0, league-average teams vs real teams** (my addition; rule declared before running: "material" if the TD gap moves by 0.15 or more). Simulated the 265 actual non-neutral 2025 games
   (400 runs each) with walk-forward team factors and the frozen home-field factor, full-refit tables and rules. Result with factors centered on the 2025 league: touchdowns 4.63 vs real 5.15 (gap
   0.52, was 0.53), points per team 21.56 vs 23.09 (gap 1.53, was 1.48), possessions 20.77 vs 20.32. **Not material.** Using the frozen 2016-2020 league rates instead gives a bigger gap (0.72), but
   that run is mis-specified: its team factors average +0.18 on the scramble scale and +0.035 on completion, because they are measured against an older league; I report it only so nobody reruns it that way.
4. Run share inside the 3 (81% sim vs 64% real) is not a definition artifact: real data give 64% however sacks, scrambles, penalty plays, kneels and spikes are counted (by down: 70, 65, 60, 50%).
5. Real-side game-level standard errors (new; the pre-registration used none): touchdowns all sources gap +4.2 SE (2025), +3.0 SE (2026); scrimmage +3.6 / +3.2 SE.

**Weaker than stated**
- The addendum's "roughly half inside the 10, half long plays": inside-the-10 gap is 0.26 (2025) and 0.34 (2026), outside 0.22 and 0.21, so the split holds as totals, but by piece: snaps at
  yards 1-3 gap is 1.3 SE (2025) and 2.8 SE (2026); at 4-6 it is 2.8 SE (2025) and 0.1 SE (2026). TDs from 51+ yards: 2.5 SE in both samples (real 0.221 / 0.246 vs sim 0.145). The long-play gap is the most
  repeatable piece; the goal-line snap-count gap is not stable across samples. The 5%-and-0.1-per-game flag rule cannot tell noise from signal at these sizes ("the sample is all of 2025, not a draw" is not right: the real games are one draw of 272).
- "H2 supported only as a location": by the pre-registered 70% rule H2 itself passes (0.46 of 0.53 = 87%); the "70% not met" sentence applies to H1, H3 and H4's mechanisms. Wording only.
- Two pre-registered known-answer checks were replaced, not run as written: the "every snap is a touchdown" planted-pool hand case became an accounting test (possessions = starts, TDs = sum of sources), and the
  one-game hand check against team totals became a season-level score reconstruction (and my team-stats check above). Both substitutes are reasonable but should be noted.
- The addendum was added after a 3,000-game smoke run (disclosed, labeled outside the flag rule). Fine, but the plan's step A builds on it.

**New leads found by reading the engine (not tested; each would need its own pre-registration)**
- `td = ... & (yards >= yl) & ~fum` (engine.py ~line 401): a drawn touchdown can be cancelled by an independent fumble roll (0.6% on completions and runs, 5.7% on sacks). Real touchdown plays in the pools already
  exclude fumbles lost, so this double-counts. Rough size 4.4 TDs x ~0.6% = 0.03 per game, about 5% of the 0.53 gap (arithmetic, not simulated).
- The pass-rate adjustment by field position uses 5-yard buckets (1-5, 6-10, ...), so yards 1-3 and 4-5 cannot differ; the run-share gap (81% vs 64% at 1-3, 63% vs 50% at 4-6) fits that structure. Untested.
- Yards at 21+ from the goal come from one pool built at the 50 or deeper (`b_pool`), with no cap near the goal; TD per snap from 21-50 is 9% low and from 51-99 is 37% low.
- Simulated snaps from 51-99 yards out are above real (65.3 vs 62.8, -4.2 SE) and from 11-50 below: drives spend longer in their own territory.
- The tables were fit on the same plays (2025 + 2026 wk 1-12), so a 10% TD shortfall is a failure to reproduce its own fit data, which points at structure (how draws are chained) more than at estimation.

## B. Unused play-by-play columns (12 tests, all FAIL)
**Verified**
- Holm: smallest p is 0.0070 (needs 0.05/12 = 0.0042 and the right sign; it has the wrong sign). Next p 0.016 (wrong sign), 0.032, 0.0445, 0.047, 0.059. No reading rejects any of them.
- Commit order: pre-registration + code + tests (6f76df8, 19:27:13) -> down-filter fix (19:27:29) -> 2018 power analysis (19:27:49) -> confirm run (19:28:20). Order is consistent; minutes apart, so
  the stamps are weak evidence. The one post-registration code change (`down.is_in([1,2,3])` on a float column) would have emptied the tempo factor, so it was needed; I checked the final tempo factor is populated (SD 0.31 / 0.48).
- 2024-2026 are not touched (rows 2018-2023 only).

**Problems found**
1. **Data bug in the turf indicator (E group, 3 of 12 tests).** The 2021 schedule labels 93 grass games as `'grass '` (trailing space) and 2022-23 have 6 and 35 games with an empty label. The code counted all of
   these as turf (the registered rule: recorded and not grass; blank = not recorded = 0). Registered run: turf share 49.8%, missing surface 0; correct: 41.3%, 82 not recorded. The 'missing = 0' meta line is why it went unnoticed.
   Sensitivity rerun of only the E tests with the registered definition: p = 1.00 (fit stays 0), 0.167, 0.0875 vs 0.64, 0.032, 0.059. **Verdict unchanged (no pass)**, but the registered E result is not a clean test and a corrected rerun would
   be a second look at the confirm seasons, which is Will's call. Other string columns (`pass_length`, `run_location`, `no_huddle`) and coach names are clean.
2. **The projection over-projects by 4-6%** (sum actual / sum projected 0.986, 0.943, 0.942 for pass, rush, rec yards in 2022-23; 0.974, 0.961, 0.945 in 2019-21), and the registered null "current projection" keeps that bias. Any
   factor with a nonzero average gets credit for undoing it: a plain level shrink fitted on training improves confirm MSE by 14.7, 16.7, 14.5 (pass, rush, rec), more than any tested factor. The three apparent small "helps"
   (E rush -8.4, E rec -5.3, C rec -1.8) turn positive (+2.7, +3.5, +0.6) once the factor is centered on its training mean. Only P:rec_yds (deep-share) stays negative (-4.9 -> -3.1). This does not change the FAIL verdicts; it means
   the "closest" near-misses were bias correction, not information. (This bias also matches the earlier "model over-projects by about 2.5 yards in 2022-23" note.)
3. **Power was overstated.** The registered power analysis planted a known effect and skipped the step where the effect must be picked from a 0.25-step grid on training. With that step included (60 reps, `c2_selection_power.py`):
   tempo effect of 0.1 -> fit stays at zero 88% of the time (power ~0); 0.25 -> power 0.97 (rec) / 0.78 (pass); deep share on receiving yards needs an effect of 0.5 for 58% power (0.25 -> 17%). So "tempo adequate" holds only for effects of
   about 0.25 or more (a team 50% above league tempo would be worth 10%+), and **all three tempo fits landing on exactly zero means "no effect of 0.25 or more", not "no effect"**. The indicator-test powers are inflated by the bias in item 2 and I do not quote them.
4. Minor: the report omits the pre-registered descriptive "signs match the idea" line; the JSON holds the other descriptives.

**Descriptive only, do not act on (a held-out look, Will's rule against adding hypotheses from it):** P:rec_yds had the right sign in train and confirm (unregistered continuous fit: train 0.14, confirm 0.30 per log unit of the defense's deep-pass share faced); it is
underpowered and failed Holm.

## What I did not check
Whether the simulator's yardage pools are cut or coded correctly beyond reading the code; the clock fit; the 2026 held-out plan (step E) beyond noting that the simulation-side leads above would be tested first; the prop engine; any betting use.
