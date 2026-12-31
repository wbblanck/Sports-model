# Does coverage information improve the simulator? (result, 2026-12-31)

**No, not in this form.** Neither piece passed both steps on 2024-2025, so neither goes into the next simulator version. Rules:
docs/gamesim_shells_preregistration.md (Amendment 1); settings and run sizes frozen first in docs/gamesim_shells_freeze.md. A fresh reviewer
recomputed every judged number from the raw runs with separate code and got the same verdict.

A minus sign means the coverage information made the forecast better. "Chance it helps" comes from resampling weeks.

## The two pieces, 2024-2025
| Piece | Step | Sample | Difference | Chance it helps | 95% range |
|---|---|---|---|---|---|
| P: who gets the ball | 1. predicts the plays | 31,495 targets | -0.000064 | 75% | -0.00025 to +0.00013 |
| | 2. simulator, DraftKings props | 17,295 props | +0.000155 | 25% | -0.00029 to +0.00060 |
| T: team nudge | 1. predicts the plays | 39,850 dropbacks | +0.000005 | 34% | -0.00002 to +0.00003 |
| | 2. simulator, game scores (margin + total error) | 512 games | -0.0004 points | 52% | -0.0172 to +0.0173 |

- P is turned down by step 2, T by step 1. T's step 2 changes sign with the seed (-0.001, -0.014, -0.004, +0.016): the simulator cannot tell.
- A change that does nothing passes one step about half the time.
- Inside step 1 for P the parts went different ways: who was targeted -0.000149 (95%), caught or not +0.000085 (under 1%, worse), squared
  yards error per catch +0.0019 (24%).
- Game scores for T by part: margin +0.0086 points (11%), total -0.0089 points (94%).
- Footnote: with Holm over the two judged step-2 numbers, p = 0.99 for both.

## Piece P by prop type, 2024-2025 (log loss against DraftKings lines)
| Prop type | Props | Without | With | Difference | Chance it helps | 2024 | 2025 | Movement repeats between seeds |
|---|---|---|---|---|---|---|---|---|
| Receptions | 4,899 | 0.71499 | 0.71489 | -0.00010 | 61% | -0.00034 | +0.00015 | 0.18 |
| Receiving yards | 5,246 | 0.72309 | 0.72306 | -0.00003 | 53% | +0.00013 | -0.00020 | 0.14 |
| Passing yards | 947 | 0.73955 | 0.73891 | -0.00064 | 78% | -0.00066 | -0.00062 | 0.03 |
| Completions | 927 | 0.75983 | 0.75991 | +0.00008 | 46% | -0.00072 | +0.00085 | 0.00 |
| Pass attempts | 929 | 0.76233 | 0.76299 | +0.00066 | 22% | -0.00046 | +0.00175 | -0.01 |
| Rush attempts | 1,797 | 0.76080 | 0.76134 | +0.00054 | 12% | +0.00102 | -0.00009 | -0.03 |
| Rushing yards | 2,550 | 0.75741 | 0.75830 | +0.00089 | 2% | +0.00102 | +0.00076 | -0.01 |

- The last column is how far the change in a prop's chance agrees between two seeds: near 0 means the change is simulation noise. The piece
  holds team passing fixed and leaves the carry shares alone, so passing and rushing move by noise. Receiving moves are mostly noise too.
- The rushing loss is therefore not something the coverage information does by design; chance is the likely reason, but that is not shown.
  Seven types were looked at. Without the two rushing types the difference is -0.00004 (56%), a cut made after seeing the result, and it
  changes sign between seeds.

## Reported, not judged
| | Prop type | Props | Difference | Chance it helps |
|---|---|---|---|---|
| Piece P in the layer behind the Props mix tracker | Receptions | 4,899 | -0.00032 | 91% |
| | Receiving yards | 5,246 | +0.00009 | 38% |
| Both pieces in the player engine | Receptions | 4,899 | -0.00020 | 70% |
| | Receiving yards | 5,246 | +0.00047 | 12% |
| | Passing yards | 947 | +0.00140 | 2% |
| | Completions | 927 | +0.00053 | 30% |
| | Pass attempts | 929 | +0.00144 | 7% |
| | Rush attempts | 1,797 | +0.00057 | 12% |
| | Rushing yards | 2,550 | +0.00084 | 5% |

Both pieces on all props: +0.00045, 2%. Piece T in the older simulator with the quarterback/injury layer: -0.017 points, 84%, range -0.052 to
+0.016 (margin -0.019, total +0.002).

## Will's weeks 1-8 table on 2026 weeks 9-13 (description only, 5 weeks)
- Game scores, 72 games: -0.003 points, 56%, range -0.035 to +0.023; the two seeds disagree in sign (+0.004, -0.006).
- Piece P by prop type: receptions -0.0006 (64%, 607 props), receiving yards -0.0014 (91%, 623), passing yards -0.0009 (74%, 101),
  completions +0.0010 (26%, 93), pass attempts +0.00001 (48%, 93), rush attempts +0.0018 (3%, 170), rushing yards +0.0024 (under 1%, 287).
- The table's mix holds up from weeks 1-8 to weeks 9-16 across the 32 defenses: correlation 0.73 for man, 0.75 Cover 1, 0.62 Cover 3, 0.56
  Cover 2, 0.66 Cover 4, 0.78 Cover 6, 0.48 2-man, 0.36 Cover 0. What a defense plays is knowable; what it does to a given offense is what
  did not help the forecast.

## Not covered
Engine A, Engine B, the TabPFN models, the ridge models and Market Hawk's game models. The table's EPA-per-dropback column was not used.
The test's limits are listed in the freeze file. Player results split by coverage bought from a charting service were not tested.

## Files
`data/backtests/gamesim_shells.json` (all numbers), `gamesim_shells_games.parquet`, `gamesim_shells_props.parquet`,
`gamesim_shells_plays_receivers.parquet`, `gamesim_shells_plays_team.parquet` (rows), `gamesim_shells_table.json` (2026),
`gamesim_shells_k.json` (every setting tried). Code: `src/nflbet/gamesim/shells.py`, `scripts/gamesim_shells.py`,
`scripts/gamesim_shells_report.py`.
