# Why do the named-player simulators barely tell quarterbacks apart? What will be measured

Written 2026-12-30, before the run. Diagnosis only: no live simulator changes, no tracker, no pick list, no price test.

## Seasons
2024 and 2025, both already explored. No 2026 data is used. Anything that looks like a fix is a hypothesis until it is
pre-registered and confirmed once on data not used here.

## Already seen before this was written
From the saved hit-rate forecasts (2024 and 2025): in the two named-player versions the chance of the over falls as the
line rises for passing yards, completions and attempts; in the two team-split versions it does not. The code of
`gamesim/players.py` and `gamesim/engine.py` suggests the cause: the passer's own rates are never read.

## Measurements
Versions: older and next simulator, each with a named player on every play and with team plays split among players.
Props: passing yards, completions, attempts, interceptions. Quarterback-games with a DraftKings line.

1. **Known-answer check.** Change one quarterback's own completion rate and yards per completion by a large amount and
   rerun with the same seed. Also change his receivers' catch rate and yards per catch. Record what moves.
2. **Spread and agreement.** For each version's mean: standard deviation across quarterback-games, average level,
   correlation with the DraftKings line and with the real number, and the average miss. The same for the line. Also the
   completion rate and yards per completion that the means imply.
3. **Swaps, named-player versions only**, same seeds, one change at a time:
   - `own`: the team's passing completion and yards-per-completion numbers replaced by the passer's own (his last
     8 games, shrunk as the team-split version shrinks them);
   - `loose`: the team numbers' pull toward league average removed (k near 0);
   - `noqb`: the starting-quarterback and injury adjustment removed;
   - `int_own` (interceptions): the team's interception number replaced by the passer's own rate.
4. **Interceptions.** How the sim's chance of one or more interceptions relates to DraftKings' chance, which side the
   60%+ calls take, and how many calls change under `int_own`.

Every swap run is reported, including any that changes nothing. No pass rule: this explains a behaviour, it does not
test a betting edge.
