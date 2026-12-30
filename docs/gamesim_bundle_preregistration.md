# Combined calibration of the game simulator: pre-registration (2026-12-10, DRAFT for Will's review)

Will, 2026-12-10: small gains in different areas add up, so stop hunting for one big cause; and look back for small gains I dropped (`docs/small_gains_audit.md`).
**No engine code is changed and no data is read for this until Will approves.** Anything in the fit sample is descriptive; the only verdict is the held-out one.

## What the bundle contains (one configuration, "bundle")
1. **far pools** (already on in step C): own yard pools for snaps 21+ yards out.
2. **pshift**: the exact-yard-line pass-rate shift inside the 10 (`fix.py`, dropped in step C).
3. **fumble**: a lost fumble no longer cancels a drawn touchdown (`fix.py`, dropped in step C).
4. **cell calibration (new):** a yard-scale multiplier for each snap situation, fitted so the engine's mean yards per snap in that situation matches real play.
5. Clock multiplier refit after 1-4 (the same procedure as steps before: snaps per game match real).
Not in the bundle: the play-action input (input-side, stays a separate switch reported alongside), the FTN blitz and catchable terms (sign flipped), the screen split (not tested).

## Cell calibration
- **Cells:** down (1, 2, 3, 4) x yards-to-go (3 or fewer; 4-7; 8+) x yards from the goal (1-10; 11-30; 31-60; 61-99) = 48 cells, scrimmage snaps without penalties, sacks excluded from the target (a sack is its own draw).
- **Target per cell:** real mean yards per snap (gain, capped at the goal line), from 2025 plus 2026 weeks 1-12 play-by-play, with a cell count. Cells with fewer than 300 real snaps get multiplier 1 (merged to no change).
- **Fit:** the engine's mean yards per snap in each cell (100,000 league-average games, 2025 conditions) is compared with real. Update log multiplier by `w x ln(real / engine)` with `w = n / (n + 400)` (n = real snaps in the cell), repeat 3 times, each time with a fresh simulation. The multiplier scales the yards of every non-sack snap in that cell. 
- **Overfit guards:** 48 parameters against several tens of thousands of snaps; shrinkage `w`; the multiplier is clipped to 0.8-1.25; a split-sample check **before** any final fit: fit on 2025 only, then compare engine and real in 2026 weeks 1-12 (descriptive). If the split-sample check shows the calibration does not generalize (|gap| in points per team on the 2026 sample no better than step C), the cell part is dropped before the held-out run and that is reported.

## Fit and held-out samples
- **Fit:** 2025 and 2026 weeks 1-12 (the same sample as every step so far; in-sample results are descriptive).
- **Held-out, judged once:** 2026 weeks 14-18, on or after 2027-01-13 and after confirming week 18 is complete (week 13 is in neither the fit nor the held-out sample).

## Verdict (held-out, one evaluation, both configurations on the same weeks)
Compare **bundle** against **step C** (far only, the existing frozen configuration). Four metrics: points per team, touchdowns per game, snaps per game, drives reaching the 10 per game (real vs engine, in the held-out weeks, league-average teams, 100,000 games).
- **Pass:** the bundle's absolute points-per-team gap is **smaller than step C's** and **within 0.5** of real, and the bundle is not worse than step C by more than one standard error on touchdowns, snaps or drives reaching the 10 (standard errors from the real games' per-game variation).
- **Partial / fail:** reported as such. Held-out weeks are about 80 games, so a points gap has a standard error of roughly 0.4-0.5; if the bundle's gap is inside that noise of step C's, the result is called "indistinguishable", not a pass. 
- Descriptive only, in the same report: all in-sample metrics, the cell multipliers (largest and smallest), and per-piece contributions (each of 1-4 off in turn).
- The engine stays unusable for totals and spreads until a pass, and even then a totals or spread test needs its own pre-registration against closing lines. No betting claim.

## Known answers first (tests written before any fit)
- Cell assignment hand cases (a 3rd and 6 at the 45 lands in one cell; boundaries).
- Planted signal: an engine with one cell's yards scaled by 1.15 and the others untouched is recovered by the fit (multiplier near 0.87 for the compensating cell, others near 1); with identical engine and "real" tables all multipliers stay within 0.02 of 1.
- With the cell switch off the engine is bit-identical to the current one (same seed).

## Disclosures
- This is a bundle of choices made after seeing the diagnoses; the in-sample fit will match by construction. That is why the verdict is on weeks nobody fitted.
- Items 2 and 3 failed their own earlier keep rules; they are included here by Will's decision to judge the bundle, not because they were found to be significant.
- The held-out weeks are 14-18 and about 80 games; the verdict may well be "indistinguishable".

## Amendment 1 (2026-12-10, written after a 5,000-game smoke run of the script (disclosed in item 4) and before any full fit; Will approved the pre-registration above)
Two points where the literal text was not precise enough to code; both are fixed here before a fit result exists.
1. **Fit rule.** "Update by `w x ln(real/engine)`" is implemented as a shrunk target plus damped steps: the target mean for a cell is the engine's own starting mean moved toward the real mean by `w = n/(n+400)` in log space (`cell.targets`); then 3 iterations, each a fresh simulation, move the multiplier by `ln(target) - ln(engine mean now)` and clip it to 0.8-1.25 (`cell.update`). Cells with under 300 real snaps are not calibrated (multiplier 1). 23 of 48 cells have 300 or more real 2025 snaps.
2. **Where it acts.** The multiplier scales the yards of non-sack snaps whose drawn yards are not a coded touchdown (a coded touchdown already goes to the goal line). Real and engine yards are both capped at the goal line.
3. **Split-sample check.** Fit on 2025 only (cells, and the clock to 2025 real snaps per game), evaluate on 2026 weeks 1-12. Because step C's frozen clock (1.0722) was fit on 2025 + 2026, I also report step C with its clock refit to the same 2025-only target, so the comparison is like for like. The cell part is kept only if the bundle's absolute points-per-team gap on the 2026 sample is smaller than that of step C refit the same way.
4. **Real references** for points, snaps and touchdowns come from `gamesim_fix_eval.json["ref"]`; drives reaching the 10 from `gamesim_in10_diag.json` (real entries per game 4.224 / 4.330). Smoke run at 5,000 games (not a result, only a check that the script runs) was made before this amendment was committed; it showed the bundle lower on points than step C, which is why the fairness row in item 3 is added.

## Amendment 2 (2026-12-10, Will said "Yes put part A"; before any 2026 weeks 14-18 data exist)
The team-factor settings confirmed once in `docs/gamesim_inputs_confirm.md` (Part A, per-target half-life, prior weight and offseason carry) are now available as a switch: `nflbet.gamesim.teams.factors_by_target(gs, lg, part_a_settings())`, settings frozen in `data/backtests/gamesim_partA_settings.json` (sha256 of the settings recorded in the file). The default `teams.factors` is unchanged and every earlier script and frozen result is unaffected. Reproduction check: through this function the 2022-2025 mean loss change is -0.3721% (interval -0.6296 to -0.0932), identical to the confirm run.
For the held-out check on 2026 weeks 14-18 (on or after 2027-01-13, once) the configurations reported side by side are: step C (primary, unchanged), the bundle, and each of those two with the Part A factors. Same four metrics, same weeks, same rules. No change to which configuration is primary.

## Amendment 3 (2026-12-23; Will said "Go" to writing the plan; no 2026 week 15-18 score or play has been read for it; in force only if Will approves and merges it)
The January run also produces one extra table, defined in `docs/gamesim_five_piece_preregistration.md`: spread error and total-points error per real game in 2026 weeks 15-18 (64 games), step C against step C plus that plan's five pieces. It is descriptive and has no pass rule. Every configuration, metric, week and rule above is unchanged, and step C stays primary. "Bundle" in this document keeps its meaning; the five pieces are called "the package".

## Amendment 4 (2026-12-24; Will answered "Yes" to adding both versions to this check; no 2026 week 15-18 score or play has been read for it; in force only if Will merges it)
The per-game table of Amendment 3 gains two columns, the simulator's next version and the older simulator with the quarterback and injury layer, defined in `docs/gamesim_january_next_version.md`. Descriptive, no pass rule. Every configuration, metric, week and rule above is unchanged.
