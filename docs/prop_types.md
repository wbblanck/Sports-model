# Prop types tab (display only)

Will asked (2026-12-09) for a way to see how each tracker performs on each kind of prop, for example good on receiving props but
not rushing props. The dashboard's **Prop types** tab (`src/nflbet/ui/proptypes.py`) shows it. It is **descriptive**: it reads
the records the trackers already saved, adds no pick, changes no rule and writes no record. Any decision to add or drop a prop
for a tracker would be a new rule with its own pre-registration; a per-prop cut seen here is a hypothesis at most.

## What it shows
- A matrix: one row per tracker (props mix, S1 on ParlayAPI, S1 on Action Network, Engine A and B paper fills, the TabPFN rule,
  outliers props only), one column per prop and per group (receiving, rushing, passing), each cell the ROI with its bet count.
- A detail table per tracker: bets, games, W-L, profit, ROI, a 95% range for ROI, closing-line value (with its bet count), and
  for the engines the Test M log loss minus DraftKings' per prop.
- Sources: each tracker's own record (`mix_record`, `s1_record`, `s1pa_record`, engine `fills.csv`); the TabPFN rule and outliers
  from the Agreement ledger (props only; includes weeks 11-12, which the Agreement tab treats as descriptive). Closing-line value
  is against Pinnacle's close wherever one was saved (the mix's own CLV file for the mix, the ledger for the rest).

## Method
- ROI = profit / money staked, at the price each tracker recorded. Pushes, voids and open bets take nothing.
- Range: game-clustered bootstrap (4,000 resamples of whole games, fixed seed 11), because props in one game are correlated.
  No range from under 5 games. A cell is "too few to read" under 30 bets (the S1 breakdown's bar).
- Colour only marks a cell when its whole 95% range is on one side of zero; the symbol (▲ ▼) says so as well.
- Multiplicity: with about 10 props and 7 trackers, a few cells will exclude zero by chance; none is corrected for here, which
  is why this is descriptive only.

## Checks run
Totals reproduce the dashboard's own numbers (mix 336-244, -18.55 units; Engine A 2,745 fills +$116.04 and Engine B 1,741 fills
-$39.58 against `engine_paper/summary.json`; S1 24 graded, +0.88 units). Planted signal found, noise not: on fair coins the
range excludes zero in about 8 of 200 draws. Tests: `tests/test_proptypes.py`.

## Not here
TabPFN forecasts have no price, so no W-L or ROI; their per-prop accuracy is graded once after week 18
(`docs/props_tracking_rules.md`). Shown on the public site only after a manual Pages run.
