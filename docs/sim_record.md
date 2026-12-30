# The simulator's forecast record

Added 2026-12-30 (Will: one run should drive the forecast and the games to watch, with its own record). It is a log of forecasts,
not a pick list: it names no side and no line, and it is not a registered test.

## One run
The new simulator plays each game of the week 10,000 times (seed 202). That one run gives:

- each game's forecast, saved in `data/live/sim_forecasts_2026.csv`;
- the first 20 simulated games of each matchup, saved whole in `data/live/sim_replays/` and replayed on the Simulator page. None is
  picked for its score. The win chance on the replay screen is the forecast's;
- the team pass attempts and carries that props mix v2 reads (docs/mix_v2_rules.md).

Keeping the 20 games draws no random number, so the run's results are what they would be without it. Week 17's props mix v2
rows, made with and without this change on the same inputs, were identical.

The run knows teams and the quarterback, not who catches or carries. Names are put on the finished plays by each player's recent
share, so a player's line in a replayed game is a story, not a forecast. Before this, a separate 4,000-game run chose the player
inside each play, and its win chances differed from the forecast's.

## What a row holds
One row per game not yet started, at each run: run time, game, kickoff, margin (home minus away) and total (both means), share of
games the home and the away team won (the rest tied), the likely range of each (10th to 90th percentile, so the middle 80% of
simulated games), the quarterbacks used and the phase (docs/sim_starters.md), the model's name and the commit, the number of
games and the seed, when ESPN was read, and the last week of play-by-play and of charting.

## Grading
`data/live/sim_results_2026.csv`: for each finished game, the last row saved before kickoff, the final margin and total,
nflverse's closing spread and total, how far the forecast and the close each missed, whether the score landed in the likely
range, and the win chance's squared error (empty for a tie). The Simulator page shows the average misses beside the closing
line's. The record starts with the first run after this reaches `main`; earlier weeks are not filled in.

## Changing the model
A change that alters results runs as a new version beside this one, with the pass rule written down before any result is seen,
and takes a new name in the record when it replaces this one. Props mix v2 has its own frozen rules; a change to its team
volumes needs a dated amendment there.

## When it runs
`scripts/mix_v2.py run` (Refresh all, live-s1) does the run and saves everything. If it did not run, or what is saved is over 20
hours old, or a quarterback changed, or an inactive list came out, `scripts/sim_replays.py` does the same run and saves the same
two things.
