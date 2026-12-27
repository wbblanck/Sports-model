# How simulated games end, compared with real games: results (2026-12-23)

Declared in `docs/gamesim_endings_declaration.md` before computing. Code: `src/nflbet/gamesim/endings.py`,
`scripts/gamesim_endings.py`, tests `tests/test_gamesim_endings.py`. Numbers: `data/backtests/gamesim_endings.json`.
A description, not a test: nothing was chosen or changed, and no price is involved.

400 simulations of each of 1,266 games (current held-out configuration). Real values have a 95% interval from resampling
games. `*` = the simulated value is outside that interval.

## 2022-2025 (1,087 games)
| Measure | Real (95% interval) | Simulated | |
|---|---|---|---|
| Decided by 3 | 14.8% (12.7 to 16.8) | 11.3% | * |
| Decided by 7 | 8.0% (6.4 to 9.6) | 7.1% | |
| Decided by 6 | 6.9% (5.4 to 8.4) | 7.0% | |
| Decided by 10 | 4.5% (3.2 to 5.7) | 5.9% | * |
| Decided by 14 | 4.5% (3.3 to 5.8) | 4.3% | |
| Tied | 0.3% (0.0 to 0.6) | 0.4% | |
| Went to overtime | 5.8% (4.4 to 7.2) | 4.9% | |
| Overtime games decided by 3 (63 real) | 55.6% (42.9 to 67.6) | 38.7% | * |
| Overtime games decided by 6 | 33.3% (22.7 to 45.3) | 46.8% | * |
| Overtime games tied | 4.8% (0.0 to 10.3) | 8.1% | |
| Last possession: clock ran out | 81.6% (79.4 to 83.9) | 92.5% | * |
| Last possession: field goal | 8.2% (6.6 to 9.8) | 2.1% | * |
| Last possession: touchdown | 3.7% (2.6 to 4.9) | 3.0% | |
| Last possession: gave the ball away | 6.5% (5.2 to 8.0) | 2.4% | * |
| 3-point games (161 real): clock ran out | 49.1% (41.1 to 56.8) | 78.4% | * |
| 3-point games: field goal | 36.0% (28.4 to 43.2) | 13.2% | * |
| 3-point games: touchdown | 2.5% (0.6 to 5.3) | 2.5% | |
| 3-point games: gave the ball away | 12.4% (7.5 to 17.9) | 5.9% | * |
| Seconds per snap, ahead 9+ | 26.9 (26.1 to 27.8) | 18.2 | * |
| Seconds per snap, ahead 1-8 | 20.2 (19.6 to 20.8) | 17.9 | * |
| Seconds per snap, behind 1-8 | 15.2 (14.7 to 15.6) | 15.6 | |
| Seconds per snap, behind 9+ | 16.4 (15.9 to 16.9) | 15.6 | * |

## 2025 plus 2026 weeks 1-12 (451 games, the seasons the league tables were fitted on)
Decided by 3: 16.0% real, 11.5% simulated *. Last possession clock ran out: 80.0% against 92.4% *; field goal 10.2% against
2.2% *. Seconds per snap ahead 9+: 26.7 against 18.2 *; ahead 1-8: 19.6 against 17.9 *. Overtime games decided by 3 (27 real):
48.1% against 40.1%; by 6: 11.1% against 31.4% *. Behind 1-8: 14.9 against 15.6 *; behind 9+: 16.7 against 15.6 *.

## Checks on the measuring
- Hand-built cases, identical simulator scores with the record-only switch on and off, and the simulator tests (116) pass.
- The real side was read a second way with nflverse's own drive labels (dropping its "END GAME" rows): clock ran out 81.1%,
  made field goal 7.7%, against 81.6% and 8.2% here.

## A look after the fact (not declared, so a lead, not a finding)
In games decided by 3 with a made field goal in the last 2:00 of the fourth quarter, the median time left at that kick was
5 seconds in real games (73 games, 2022-2025) and 19 seconds in the simulator (20,000 games between two average teams, 2025
rules). The engine kicks as soon as 20 seconds or fewer remain in the half (`engine.py`, `half_sec <= 20`), which leaves time
for another snap.

## Found along the way and fixed
The simulator's player-level output credited each interception, and the target on the intercepted pass, to the other team
(`engine.py`: `p` is an alias of `pos`, which flips on the interception). The player layer's quarterback pass attempts are
the sum of targets, so they were affected too. Game scores, completions, yards, receptions, carries and the team attempt
counts used by the edge audit were not. Saved results computed with the fault, none rerun: the `pass_att` and `pass_int`
rows for "game simulator (player by player)" in `docs/props_all_models_test.md`, and the `pass_att` row in
`docs/gamesim_players.md`. Each now carries a dated note.
