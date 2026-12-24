# The simulator's next version

**Amendment dated 2026-12-24.** It takes effect if Will merges it. No finished test was rerun, and no frozen test, live tracker or
recorded pick changes.

Will, 2026-12-24: "de-emphasize statistical significance and accept changes if they're more likely to help than hurt the result".
He wrote it about another test and has not named these two changes. `docs/more_likely_to_help.md` (PR #84) applies it to
finished tests and lists both.

## What the next version is
Step C (the configuration in the January check) plus:

| Addition | Held-out result when tested alone | Chance it helps, as read in that list |
|---|---|---|
| Four-piece package: close-game pace, opponent adjustment, preseason win totals, punting | spread error -0.071 points (95% -0.146 to +0.005), total points -0.005 (-0.060 to +0.050), 1,280 games, 2007-2011. Registered verdict: can't tell | 97% (total 57%) |
| Play action in yards per completion | 0.4% less squared error in predicting a team's yards per completion, 2024-25. Registered verdict: not passed | 85% |

- Inside the package, taking out win totals raised spread error by 0.053; taking out any of the other three changed it by 0.005
  or less (reported, not judged, `gamesim_five_piece_results.md`).
- **The two have never been tested together**, and play action was not tested on margin or total error.
- The play-action coefficient was fitted beside team numbers without the opponent adjustment.

Code: `nflbet.gamesim.next_version` (`play_action_shift`, `simulate`). It uses `package.simulate`, which gained an optional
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
- Code for upcoming games: like the package, it covers games that already have play-by-play.
