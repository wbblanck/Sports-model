# Brief appearances in player averages: pre-registration (2026-12-27, before any candidate was scored)

Will, 2026-12-27: "Fix that flaw". A new version only. The frozen paper records keep their current versions through week 18.

## The flaw
Every player window (last 3, 5 and 8 games, season to date, last season) counts any game with an offensive snap as one full
game (`engine/features/build.py`). Spencer Rattler entering 2026 week 15 averaged 17.5 passes over his last 8 such games,
three of them with 0 or 1 pass.

## Candidates (`engine/features/full_games.py`)
| Rule | A past game does not count when | Applies to |
|---|---|---|
| K0 | never (today) | |
| K1 | the player took under 10% of the offense's snaps | every position |
| K2 | under 25% | every position |
| K3 | under half his usual share (median of his previous 8 games) | every position |
| K4 | under 50% | rows of a quarterback listed first on the depth chart |
| K5 | under 50% | every quarterback row |

Only the player's own sums and game counts change. Eligibility, the listed players' share of team volume and the baselines
read the original windows, so every rule is scored on the same rows. A row with no earlier qualifying game keeps its
original values.

## Exploration: 2022-2023 only
Engine B as `B-1.1` and as `B-1.2` (refitted per rule on 2018-2021, tails on 2022-2023), the six Test S markets, CRPS,
4,000 runs with the same draws for every rule. A rule's score is the mean over 12 numbers (6 markets x 2 recipes) of its
CRPS divided by K0's. The lowest score below 1 is frozen; a tie within 0.0001 goes to the rule that changes fewer rows.
If no rule is below 1 there is nothing to confirm. Every run is logged. A rule added after this file (for example one
rule for quarterbacks joined to another for the other positions) is logged as added, and competes on the same score.

## Confirm: 2024 and 2025, once, the frozen rule against K0
Every model that reads these windows: Engine B-1.1 and B-1.2, Engine A, TabPFN T-props-1 and T-props-2, the quick and slow
all-model versions, the baselines, the weighted projection `props/player_proj.py` (P1, D1) and the props-mix player shares
(`props/sim.py`). Any that is not run is named to Will with the reason.

Per model: the paired difference in score (CRPS, or log loss where the model has only a chance), week-clustered bootstrap,
the estimate, the chance the rule helps, the 95% range, all rows and changed rows, each market and quarterbacks, running
backs, receivers and tight ends apart. Decision by Will's rule of 2026-12-24: a model takes the rule if its estimate over
all rows favors it. Holm over the models is reported last. Secondary, descriptive: the same on rows with a posted
DraftKings line.

## Disclosure
Read before this file: the Rattler games and week-16 saved forecasts; how many 2022-2023 and 2026 eligible rows each rule
changes; Rattler's week-15 average under each rule (K1 24.6, K2 29.4, K3 31.0, K4 17.5, K5 31.0). No forecast under any
rule has been scored. 2024-2025 outcomes were seen for other questions, never for this one.

## Added after K1-K5 were scored (2026-12-27, exploration only)
K1-K5 all scored worse than K0 on 2022-2023. Those sets mix backups who are still backups with players who have become
starters, so three rules that act only on a player whose role is a starter's now were added: K6 (the quarterback expected to
start: games under 50% of snaps do not count), K7 and K8 (players at 50% or more of snaps over their last 3 games: games
under 25% or under 10% do not count). Same score, same seasons, same choice rule. No rule is added after these three.

## Amendment: the depth chart does not move up when the starter is ruled out (2026-12-27, before any 2024-2025 forecast)
Found by taking Rattler's week-15 forecast apart. The nflverse depth chart still lists Tyler Shough first while the injury
report has him Out, and the list drops Shough but keeps Rattler's rank of 2, so the model reads Rattler as a listed backup.
Frozen `B-1.1` on his week-15 row: 21.3 passes as built, 26.5 with rank 1, 26.7 with K6, 31.3 with both. This replaces "no
rule is added after these three" for this one fault. Rules D (rank among the listed quarterbacks), D4 (D then K4) and D6 (D then
K6) compete on the same score, seasons and choice rule.

## Amendment: the quick models choose for themselves (2026-12-27, before any of them was scored under a rule)
The retrained quick models are the ones that read Rattler lowest, and Engine B's choice need not carry to them. They are
refitted on 2022-2023 under K0, D, D6, K1, K5, K6 and K8 (`scripts/full_games_quick.py`; 2019-2021 forecasts under the same
rule set each spread). Changed before any rule was scored, for computing time: forecasts run from 2021 only (2021 sets the
2022 spread, 2021-2022 the 2023 one). Their score is the mean over every model and prop type of score divided by K0's; the lowest below 1
is frozen for them. K2, K3, K4, K7 and D4 are not run on them. Also: each prop's own history (`h_` windows) is filtered on
the same games and rows as the usage windows.

## The props simulator chooses for itself too (2026-12-27, before it was scored under a rule)
Its passer's attempts are his share of team attempts over his last 8 games with a stat row, so it has the fault too and reads
no depth chart. K0, K1, K5, K6 and K8 on 2022-2023, the rows Engine B was scored on, CRPS of 4,000 draws, the mean of the six
markets' ratios to K0 (`scripts/full_games_sim.py`). The weighted projection (P1) is scored the same way by squared error.

## Frozen for the confirm (2026-12-27, before any 2024-2025 forecast under any rule)
2022-2023 scores against K0 (below 1 is better):

| Chooser | Rules tried | Scores | Frozen |
|---|---|---|---|
| Engine B (B-1.1 and B-1.2) | K1-K8, D, D4, D6 | D 0.9991, K6 1.0000, D6 1.0003, K8 1.0005, D4 1.0012, K4 1.0016, K5 1.0023, K1 1.0024, K7 1.0025, K3 1.0070, K2 1.0097 | D |
| Quick models (35 x 15) | D, K6, D6 | D 0.9953, D6 0.9954, K6 0.9991 | D |
| Props simulator | K1, K5, K6, K8 | K6 0.9858, K5 0.9924, K8 0.9946, K1 0.9956 | K6 |
| Weighted projection (P1) | K1, K5, K6, K8 | K6 0.9904, K8 1.0016, K1 1.0067, K5 1.0286 | K6 |

K1, K5 and K8 were not run on the quick models, for computing time. Engine A and TabPFN take Engine B's pick, D. `game_sim_props`
and `player_sim` use the simulator's shares and take K6. Because D changes a column the sim and P1 do not read, and K6 is the
rule that fixes their averages, the two picks are different fixes for different faults.

## Correction: rule D read one thing that is not known before kickoff (2026-12-27, after the first confirm)
A fresh review found it. D counted the ranks only over quarterbacks who also had a row in the model's own table. In
B-1.1's table (also read by Engine A, the quick models and T-props-1) a starter who was inactive on game day has no row, so
the backup was moved to number 1 using that. B-1.2's table has the whole pregame list, so B-1.2, T-props-2, R-props-1 and
CatBoost were not affected. D now counts over the pregame list only (72 quarterback rows of 2024-2025 in B-1.1's table get
a different rank than in the first run). The choice on 2022-2023 is run again for Engine B-1.1 (D, D4, D6) and the quick
models (D, D6), same score and seasons, and the affected confirm runs (Engine B-1.1, Engine A, the quick models,
T-props-1) are run again under the same rule. This is a second look at 2024-2025 for those four. The first run's numbers
are kept and reported beside the corrected ones. K6 (the props simulator and P1) does not use this count.
