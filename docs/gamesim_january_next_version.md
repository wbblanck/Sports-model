# January 13 check: two more columns (the next version and the older simulator)

**Dated 2026-12-24.** Will was asked "Should I add both versions to the January 13 check, on games neither has seen?" and answered
"Yes". This adds two columns to the per-game table of `gamesim_bundle_preregistration.md` Amendment 3 (2026 weeks 15-18, defined in
`gamesim_five_piece_preregistration.md`). Nothing already registered changes: step C stays primary, and the four league-wide
metrics, their weeks and every other configuration stay as written.

**What had been read when this was written.** Week 15 had been played; no week 15-18 score or play was read for this. Week 14 is
left out, as in that table, because opponent-adjusted numbers (part of the next version) were scored on it.

## The two columns
Both: 4,000 simulations per game, seed 101; `fair` and `sim_total` per game; data fetched fresh after week 18, checksums recorded.

**Call order, fixed** (the random numbers depend on a game's place in the call): for each column, one call with the weeks 2-12
games and a second call with the weeks 15-18 games, each sorted by week then `game_id`, run.py's default chunk size.

**Seasons of the inputs:** play-by-play as listed below; schedules all seasons through 2026; injuries and snap counts 2015-2026;
the current players file.

1. **Next version** (`docs/gamesim_next_version.md`): `next_version.simulate(games, inp, pa, qb)`, with
   - `inp = package.build(pbp 2015-2026, 2025, zv)`,
   - `pa = next_version.play_action_shift(pbp 2022-2026, FTN charting 2022-2026)`,
   - `qb = next_version.qb_injury_shift(pbp 2015-2026, schedules, injuries, snaps, players)`.
2. **Older simulator with the quarterback and injury layer**: `next_version.older_simulate(games, pbp 2015-2026, qb)`, the same
   `qb` as column 1. It reproduces the saved 2022-25 run exactly (row 3 of `scripts/gamesim_close_compare.py`, checked in
   `scripts/gamesim_next_vs_older.py`).

**Win totals:** `zv = wintotal.z_values(wintotal.load_win_totals(file), "zp")`. The file is `nfelosrs/Manual Data/win_totals.csv`
in greerreNFL/nfelosrs at commit `8f0503703c6d199368352407acab974cf2d66d3b`, SHA-256
`f8806756ab873564398c74b38006ec939d64372e803323c406e1dd5d707fa360` (the path starts with the `nfelosrs/` folder). Never committed.

**Stop, do not score, if** a game of weeks 2-12 or 15-18 lacks a starting quarterback in the schedule, a week of 2026 has no
player listed Out or Doubtful, or FTN charting or snap counts are missing for any game of weeks 1-17. Each of these would switch a
piece off or weaken it without any error.

**Hindsight in both columns:** the quarterback is the one who did start, and injury statuses are the final report.

## Measures
As the same table: S1 (spread error) and S2 (total-points error, after taking away each column's own median total error of 2026
weeks 2-12, with the uncorrected error beside it), and both closing lines. The runner therefore simulates weeks 2-12 for these two
columns as well.

For the two new columns: next version minus older, for S1, S2 and S1 + S2, with a 95% t interval on the four weeks (3 degrees of
freedom) and the chance the next version is better, `P(T3 > mean / standard error)`. No pass rule and no Holm step: it is a second
look and nothing is declared. If one reading is asked for, it is S1 + S2: below zero favours the next version. Nothing switches
without Will's word.

## Power
From the paired per-game differences on 2022-25 (`gamesim_next_vs_older.json`, 1,023 games, 1,000 simulations), for 64 games in 4
weeks and a two-sided 0.05 t interval with 3 degrees of freedom. Games are treated as independent.

| Measure (next minus older) | 2022-25 gap, points | Per-game SD | Smallest gap found 80% of the time (noncentral t) | Chance January points the right way if the gap holds |
|---|---|---|---|---|
| Spread error | -0.100 | 1.40 | 0.74 | 72% |
| Total-points error, level removed | -0.086 | 1.43 | 0.76 | 69% |
| Both added | -0.187 | 2.00 | 1.07 | 77% |

A table of 64 games cannot settle a gap of this size. It is one more look, to be read beside 2022-25.
