# Coverage inside Engine A, the simulators and the props mix (rules, 2026-12-31)

Will, 2026-12-31, after docs/props_coverage.md: "Do the engines and prop mix and simulators rebuilt". Read as: in that test Engine A, the
simulators and the props mix were only nudged from the outside; now coverage goes into their own steps. Engine B-1.1, Engine B-1.2 and Engine B-1.2 +
game forecasts were already refitted there; their rows are repeated in the report, not run again. Committed before anything below is scored.
Research only; nothing live changes. No price is a model input except in the props mix, which has always held DraftKings' price.

**This is not a fresh sample.** 2024-2025 was used in docs/props_coverage.md, where these models were nudged with the same coverage inputs, and in
docs/gamesim_shells.md, whose published tables already show log loss by prop type for the player game simulator and for the game simulator's player layer
(receiving props) with the first piece. Picks (share that win) were not looked at there for these models rebuilt.

## What coverage does, the same in every model
The inputs of docs/props_coverage_preregistration.md (`data/cache/coverage_inputs.parquet`, earlier weeks only) and the settings frozen for the
simulator test. Nothing new is chosen or fitted, full strength:
1. **Who gets the ball.** Each receiver's target share, catch rate and yards per catch are multiplied by his expected change against this defense; the
   team's shares are scaled back to 1 and its completion rate and yards per completion are held.
2. **The offense.** The team's completion rate and yards per completion move by the offense's expected change (receivers and quarterback alike). In the
   game simulator's own plays, sacks and interceptions move too, which changes pass attempts and carries.

## Models (each without and with, same random numbers)
| Model | Where coverage enters | Chances |
|---|---|---|
| Engine A-1.0 | target split, catch rate, yards factor; quarterback yards are his receivers' sum | frozen parameters, 4,000 runs as in its own test |
| Player simulator (S1's) | the player's share, catch rate, yards per catch; the quarterback's completion rate and yards per completion | fitted on the season before, 20,000 draws |
| Game simulator's player layer, older simulator | same, plus team attempts and carries from the simulator rerun with piece 2 | 4,000 games, 20,000 draws |
| Same, next version of the simulator | same | same |
| Player game simulator (players inside the game run) | both pieces, the runs already made for docs/gamesim_shells.md | 2 seeds x 2,000 |
| Props mix (first) | older simulator's layer, blend weights fitted again on 2024 in both arms | 2025 only |
| Props mix v2 | next version's layer, the same | 2025 only |

The next version's league tables are fitted on 2025, which leans both of its arms the same way. Not covered: Engine B-1.0 (its inputs used who played).

## Scores
Lines, outcomes, pushes, resampling and the reported extras (rule F1, the moved-line view, return, log loss) as in docs/props_coverage_preregistration.md.
**Deciding, one row per model and prop type (7 x 3 = 21), never combined:** the share of winning picks at DraftKings' line goes up and the chance it
helps is above 50%. Holm over the 21 as a footnote. A change that does nothing passes about half the time, so the report also gives, for Engine A, the
player simulator and the older player layer, five runs with coverage rows shuffled between player-games of a season (the team volumes then stay as
without coverage).
`count` prints the changed picks and the smallest visible change before any result is read.

## Checks before scoring
Zero coverage gives the same chances exactly; "without" reproduces the saved chances (Engine A exactly; the simulators within draw noise); a
hand case for the split; a planted change moves chances the right way. A fresh reviewer recomputes the deciding rows.

## Amendment 1, 2026-12-31 (before any result was read)
Engine A's chances moved 1.2 points on a typical receiving line, and much of that is run-to-run noise: moving the shares makes the random numbers part ways, so
"same random numbers" does not hold for it. Engine A is therefore run with four seeds instead of one in both arms and averaged (the first is the saved
one). Its five shuffled runs keep one seed, so they are noisier. Only the sizes of moves had been looked at.
