# The simulator's next version

**Amendment dated 2026-12-24.** It takes effect if Will merges it. No finished test was rerun, and no frozen test, live tracker or
recorded pick changes.

Will, 2026-12-24: "de-emphasize statistical significance and accept changes if they're more likely to help than hurt the result".
He wrote it about another test and has not named these changes. `docs/more_likely_to_help.md` (PR #84) applies it to
finished tests and lists the package and play action. A review of every simulator test, the same day, found that the quarterback
and injury layer had been left out of step C.

## What the next version is
Step C (the configuration in the January check) plus:

| Addition | Result when added alone | Chance it helps (first two rows: as read in that list) |
|---|---|---|
| Four-piece package: close-game pace, opponent adjustment, preseason win totals, punting | spread error -0.071 points (95% -0.146 to +0.005), total points -0.005 (-0.060 to +0.050), 1,280 games, 2007-2011. Registered verdict: can't tell | 97% (total 57%) |
| Play action in yards per completion | 0.4% less squared error in predicting a team's yards per completion, 2024-25. Registered verdict: not passed | 85% |
| Quarterback and injury layer (step 3, `gamesim_confirm.md`) | on step C: margin error -0.077 points (95% -0.158 to +0.002), total -0.079 (-0.138 to -0.022), 1,023 games, 2022-25, better in all four seasons. Descriptive: these seasons had been used before (`gamesim_stepc_qb.json`) | margin 97%, total over 99% |

- Inside the package, taking out win totals raised spread error by 0.053; taking out any of the other three changed it by 0.005
  or less (reported, not judged, `gamesim_five_piece_results.md`).
- **The three have never been tested together**, and play action has no registered test on margin or total error (on
  2025, 272 games, described only: margin 10.330 to 10.277, total 10.804 to 10.746, `ftn_pa_effect.json`).
- The play-action coefficient was fitted beside team numbers without the opponent adjustment, and the quarterback and injury
  coefficients beside the older simulator (2016-2020).
- The quarterback result uses the quarterback who did start, which a forecast would have to know before kickoff.
- **The whole next version has not been compared with the older simulator.** On 2022-25, step C plus the quarterback and injury
  layer missed the final margin by 10.016 points and the total by 10.661; the older simulator plus the same layer by 9.980 and
  10.402 (`gamesim_close_row3.parquet`, `gamesim_stepc_qb.parquet`).
- When building the inputs, set `league_season` to the last finished season.

Code: `nflbet.gamesim.next_version` (`play_action_shift`, `qb_injury_shift`, `simulate`). It uses `package.simulate`, which gained an optional
`shift` input that changes nothing when left out. On 2025, `play_action_shift` gives the same size, mean and range of shifts as
`data/backtests/ftn_pa_effect.json`.

New simulator work starts from this version.

## What keeps the old version
- **The props mix tracker** (the Props mix tab, and the game simulator's share of the other paper rules that read it) calls the
  older simulator through `gamesim/mix_live.py`. That file is untouched.
- **The January check** on 2026 weeks 14-18 keeps step C as primary, with its registered side-by-side versions.
- **The late-game test plan** keeps today's held-out configuration as its "current" version unless amended.

## Needed before it could forecast an upcoming week
- That season's preseason win totals, entered by hand (the file is not committed).
- nflverse FTN charting for play action.
- The starting quarterback in the schedule and the final injury report, plus snap counts for past games.
- Code for upcoming games: like the package, it covers games that already have play-by-play.
