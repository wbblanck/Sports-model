# Simulator: seven coverage types (pre-registration, 2026-12-30)

Will sent two @fball_insights tables (Fantasy Points Data Suite) of how often each defense plays seven coverage types in
2026, weeks 1-8 and 9-16, and asked: "Does this information improve the simulator? Test it". This file is committed before
the play-level coverage types are downloaded for this test.

Man against zone was already tested and was not better (`docs/gamesim_coverage.md`, 2024-25). The seven types have not been
put in the simulator.

## Data
- History: nflverse participation `defense_coverage_type`, 2022-2025, joined to play-by-play dropbacks without penalties.
  Seven types: COVER_0, COVER_1, 2_MAN, COVER_2, COVER_3, COVER_4, COVER_6. Plays with any other label are left out and
  their share is reported.
- Will's tables, transcribed to `data/external/shells_fantasypoints_2026.csv` (every value checked against the rank printed
  under it). There are no free 2026 play labels.

## The layer (no engine change; frozen simulator settings stay frozen)
Only games before the one simulated count. Weights as the simulator's: half-life 8 games, x0.7 per season back.
1. **Defense mix** m(s): each defense's share of each type, with an 8-game prior at the league mix (earlier seasons; in 2022,
   2022 to date). The league mix for a week is the mean of all defenses' pre-game mixes.
2. **Offense splits** d(s): the offense's completion, interception and sack log-odds and log yards per completion against
   type s, shrunk with k pseudo-dropbacks to its own overall rate, minus that overall rate.
3. **Shift** added to the offense's inputs for that game: sum over s of (m(s) - league m(s)) x d(s). A league-average
   defense gives zero.
4. **Receivers** (player engine only): each receiver's target share and yards per catch against each type over his previous
   16 games, shrunk with k_rec pseudo-targets to his overall value. His multiplier is sum m(s) x ratio(s) divided by sum
   league m(s) x ratio(s).

## Settings, chosen on 2022-2023 only
- k in {100, 200, 400, 800, 1600}: lowest log loss of completion on 2022-23 attempts, predicted from the offense's
  pre-game rate, the defense's pre-game rate and the shift.
- k_rec in {20, 40, 80, 160, 320}: lowest log loss of which receiver was targeted, using the defense's pre-game mix.
- The best value goes forward even if it does not beat no layer. Any other variant tried is logged in the report.
- Then, before 2024-25 is scored: a freeze file records k, k_rec, the number of simulations and seeds, and the smallest
  difference the test can detect 80% of the time (from the 2022-23 per-game spread).

## Test on 2024-2025 (k and k_rec frozen)
The same games with and without the layer, same seeds.
- **A, game scores, current simulator** (`next_version`, the one behind the Simulator page): per game, absolute margin error
  plus absolute total-points error.
- **B, player numbers, player engine** (`players.py`, c = 10; the only version that picks players inside plays): log loss on
  the DraftKings props of `docs/gamesim_players.md`.
- Also reported, not judged: margin and total separately, the older simulator with its quarterback and injury layer, each
  prop market, each season.

**Reading.** Will's standard (2026-12-24): a change is accepted if it is more likely to help than hurt. For A and for B
separately: the difference, the chance it helps (share of week-clustered bootstrap resamples below zero), the 95% range
and the sample. A two-sided p with Holm over A and B is a footnote. If the chance is within what a change of simulation
seed moves it, the report says the simulation cannot tell. Nothing is switched on without Will's word.

**Already used.** 2024-25 was the confirm seasons for man/zone and was used to build parts of the current simulator. This
layer's effect on them has never been computed.

## Will's own tables, 2026 weeks 9-13 (described only, no verdict)
- Defense mix from the **weeks 1-8** table (known before week 9); league mix is the table's 32-team mean; offense splits from
  2022-2025. Games: A with and without. Props: the lines the Props mix tracker saved (last run before kickoff), player engine
  with and without.
- Weeks 14-18 are not read (they belong to the January simulator check). The weeks 9-16 table is never used to forecast; it is
  compared with the weeks 1-8 table to show how much each defense's mix holds.
- Unknown: how Fantasy Points' labels compare with nflverse's. Only differences from the same source's league mean are used.

## Known answers first
Planted splits come back with the right sign and size; shuffled labels give about zero; a league-average defense gives a zero
shift and multipliers of 1; a planted favorite receiver against one type gets a larger multiplier against a defense heavy in it;
a positive completion shift raises the simulated completion rate.

## Not covered
Engine A, Engine B, TabPFN, the ridge models, the Market Hawk game models (its own coverage matchup test on 2019-2024 found no
gain), and the simulator's in-between versions (step C, the package alone).
