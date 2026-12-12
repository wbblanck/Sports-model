# Agreement combos: record, units and ROI by which models agreed (2026-12-12)

**Descriptive, in-sample, unvalidated.** Will asked (2026-12-12) for every combination of the models agreeing on the same prop
side, with record, units and ROI, listing combos with at least 20 picks and ROI above 5%. It sets no bet and changes no tracker.
Code: `scripts/agreement_combos.py`; tables: `docs/evidence/agreement_combos_2026-12-12/` (combos.csv has all 43 rows).

## What was counted
- **Picks:** the 7,823 graded rows in `data/live/agreement/ledger_2026.csv` (weeks 11-13, plus the Thursday game of week 14, MIN at NE).
  One pick = one exact contract side (game, player, stat, line, side). 3,011 rows are not played yet and are left out.
- **Flags:** M props mix, A Engine A-1.0, B Engine B-1.1, T TabPFN side rule, O outliers (the five the ledger holds). Engine B-1.2 and
  T-props-2 are not in the ledger (separate paper fills, one graded game); the mix's K/Mo split is a pill on M picks, not a flag.
- **Grades:** every graded row was regraded from nflverse player stats, with snap counts for a player who played without a stat row.
  5 of 7,823 differ from the ledger: Travis Hunter wk 11 rec Under 0.5 (ledger win, now loss, nflverse shows 1 reception) and four
  Kyle Juszczyk wk 13 Unders (ledger void, now win: 33 snaps, no stat row, so 0). This file uses the regraded results. The ledger
  still carries the old ones (`regrade_differences.csv`).
- **Two readings of a combo:** *exact* = those flags and no others (A+B is rows flagged by A and B only); *at least* = rows
  carrying those flags, others allowed. Both are shown.
- **Pricing (headline):** each flag records its own all-in cost per $1 of payout: A and B = Novig including the fee, M and O = best
  recorded price across venues, T = DK/FD. The headline ROI prices every pick at the cheapest recorded cost among its flags (known
  before kickoff). Profit per 1u: win (1-c)/c, loss -1. ROI = units / (wins + losses). DK-only pricing exists only for M rows and is
  in combos.csv (`roi_dk_M`); there is no DK price for the engine sides.
- **Uncertainty:** 95% interval from resampling whole games, 10,000 times, seed 7. Many picks share a game and a player at several
  lines, so picks are not independent.

## Result
Of 26 multi-flag combos (x 2 readings), 33 have graded picks, 15 have 20+, and **2 clear 5% ROI**:

| Combo | Reading | Picks | Record | Units | ROI | 95% interval | Holm p (15 combos, one-sided) |
|---|---|---|---|---|---|---|---|
| A+B+O | at least | 20 | 13-7 | +7.65 | +38.3% | +10.1% to +75.3% | 0.054 |
| B+T | at least | 34 | 18-16 | +2.22 | +6.5% | -34.6% to +51.9% | 1.000 |

- **A+B+O at least** = the 19 picks of exactly A+B+O (13-6) plus one M+A+B+O pick (a loss). Exactly A+B+O has 19 picks, one short of 20.
  19 of the 20 are week 11 (12-7, before the agreement tracker's sample start, and the Nov 25 hand analysis already reported 19
  graded with 12 wins); the only pick since is MIN at NE week 14, a win. At each flag's own price the ROI is 34.5% (A, B) and 35.8% (O);
  at the dearest flag's price 32.0%. 15 Unders, 5 Overs, 12 games, 18 player-games. It did not clear Holm at the project's one-sided 0.025.
- **B+T at least:** weeks 13-14 only (29 + 5), 24 rush_att and 10 pass_att picks. It exceeds 5% only at the cheapest-of-the-two prices: B's own price +4.4%,
  T's own +2.4%, dearest +0.2%. Interval spans zero widely.
- Combos that exceed 5% but have fewer than 20 picks (not on the list): M+B exact 11-4 (15), M+O exact 7-2 (9), M+O at least 9-3 (12),
  B+T exact 5-3 (8), M+A+O exact 2-0 (2), A+T exact 1-0 (1).
- The big groups: A+B exact 2,408 picks 1,054-1,354, +46.4u, +1.9% (interval -13.3% to +19.5%); A alone 3,380 picks -1.6%; B alone 1,406 picks -1.7%;
  M alone 192 picks +2.9%; O alone 144 picks -0.5%; M+A 61 picks -5.4%; M+A+B 41 picks -8.6%; A+O exact 28 picks -26.0%; B+O exact 13 picks -52.2%.

## How many were looked at, and what it means
43 flag-combination rows were tabulated (5 single flags and 26 multi-flag combos, in both readings, where picks exist), then 5 pricing
bases and 3 week/phase splits for the ones above 5%. The 15 with 20+ picks are the family for the Holm column, which understates the
searching. These are in-sample findings from a search; none was pre-registered, and each would need a pre-registered forward test with
Holm (project standard) before being treated as an edge. A+B+O's prospective sample so far is one pick.

Re-run after games are graded: `python scripts/agreement_combos.py docs/evidence/agreement_combos_2026-12-12` (needs nflreadpy and a fresh ledger build).
