# Can the other passing models forecast starters the page leaves out?

Written 2026-12-31, before any forecast below was made. Will: "Merge and look at that next." The coordinator picked the option
"Show them, and test all models"; whatever passes goes to Will before it goes live.

## Question
The All models page forecasts a quarterback's passing only if he has 2 games on record and averaged 15 passes over his last three.
In 2026 week 17 that leaves out Jameis Winston and Tanner McKee, both expected to start. Three simulators already forecast them.
Do the other models forecast such starters better than a simple guess does?

## Starters tested
The quarterback expected to start (`full_games.expected_qbs` on the pregame list, ranks counted among listed players) who
- is left out by the page's rule,
- passes that rule once games under half the snaps are not counted (rule K6), and
- played in the game.

2022-2025 all weeks from 2, and 2026 weeks 2-13: 12, 14, 8, 15 and 8 starts, **57 in all**. 2026 weeks 14-18 are not used.
Winston and McKee both fit. Pittsburgh's Howard and Allar do not (one game each) and stay off whatever the result.

## Models
43: the 35 quick Market Hawk models (retrained versions, as on the page), A-1.0, B-1.1 (as run live), B-1.2, B-1.2 + game
forecasts, R-props-1, CatBoost, P1 projection and recalibrated projection. Each keeps its own fit, made without these starters.
Only the forecast rows of the tested starters change: short games are left out of their history, in every model.

Not in this test, and staying off for these starters: T-props-1, TabFM, tabpfn_v2, tft_v1, c1, c2, c3, c6, r_tft, r_lgbm_tft. They are
slow to run and are not part of the page's average.

## Props
Passing attempts, completions, passing yards, each on its own. Passing and rushing yards also needs 5 carries a game; only 4 of the
57 starts have that, so it is not tested and stays off.

## Score
Each model gives a chance of going over at every half-point line the page asks about (10.5-59.5, 5.5-44.5, 90.5-459.5). The error is
the squared gap between that chance and what happened, added over the lines (CRPS on those lines; lower is better).
- **Simple guess:** what earlier starters of exactly this kind did, 2013 up to the season before.
- **The 43 together:** their plain average on the log-odds scale, as the page averages.
Ranges and "chance it helps" resample whole weeks 4,000 times.

## Pass rule
A prop passes if the 43 together have a lower error than the simple guess, with a chance above 50% (Will's bar: more likely to help than
hurt). A prop that passes gets those models' rows and an average for these starters. A prop that fails keeps the three simulators only.

Shown beside it, deciding nothing: each of the 43 models on its own; `player_sim` with the fix on the same starts; 2022-2023 and 2024-2026
apart; the 95% range; Holm over the three props.

## What the test can see
Two forecasts of the same start differ in error by about 0.44 to 0.59 of the average error from game to game (`player_sim` against
`game_sim_props`, ordinary starters). With 57 starts one standard error is 6% to 8%. The chance that the estimate lands on the right side:

| True difference | Chance |
|---|---|
| 3% | 65% to 70% |
| 5% | 74% to 80% |
| 10% | 90% to 96% |

## Checks before the run
1. With nothing changed, the code gives back each model's saved forecasts for ordinary starters of the same seasons.
2. Adding the tested starters leaves every ordinary starter's forecast as it was: exactly for the models without random draws, within simulation noise for
   A-1.0, B-1.1, B-1.2 and B-1.2 + game forecasts, whose shared draws shift.
3. The simple guess scored against itself gives zero difference.
4. A planted forecast that knows the result beats the guess; one that is 20 passes too high loses.

A fresh reviewer who did not write the code checks the result before it is called a pass or a fail.

## Already seen
The number of such starts and their average passes by season (2018 to 2026 week 13), and the error of `player_sim` and
`game_sim_props` with and without the fix on 33 to 34 of the 2024-2026 starts. None of the 43 models' forecasts for these starters.
2024-2025 has been used before by these models on ordinary starters; it has never been used on these.

## Notes added 2026-12-31, after checks 1 and 2 and before any result was looked at
- Checks 1 and 2 found three faults in the setup, fixed before scoring: the 34 Market Hawk models other than `xgb_v3_huber_35` need XGBoost 3.4.1 (the first try
  used 3.5.0); `constant_v1` averaged in the tested starters' own games; the two projections set their spread on past misses that included tested starters of earlier seasons.
- After the fixes the saved forecasts come back exactly, except: the P1 projection and the recalibrated projection within 0.008 and 0.004 of a chance (cause not found),
  and B-1.1, B-1.2 and B-1.2 + game forecasts within 0.035, their simulation noise.
- B-1.1 (as run live) does not forecast completions, so completions have 42 models, not 43.
- `player_sim` forecasts 51 of the 57 starts: it needs 3 games on record. It is compared on those 51.
- Holm over the three props uses the one-sided chance that the 43 together are not better.
