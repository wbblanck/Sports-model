# Five-piece simulator package: main test result (2026-12-23)

Plan: `docs/gamesim_five_piece_preregistration.md` (Amendment 1 dropped the timeout piece, so four pieces ran). 1,280 regular-season games, 2007-2011, 85 season-weeks, 4,000 simulations per game. Run once. Numbers: `data/backtests/gamesim_five_piece_main.json`; per-game files `gamesim_five_piece_main_<version>.parquet`.

**Kind of test:** accuracy only. It required neither a good price nor a model's pick, so it says nothing about whether any bet makes money.

## Verdict: can't tell
Neither of the two judged statistics passes Holm at 0.05.

| Error, package minus base (negative = package closer) | Base | Package | Difference | 95% t interval | p | Holm |
|---|---|---|---|---|---|---|
| S1, spread | 11.179 | 11.108 | **-0.071** | -0.146 to +0.005 | 0.066 | not rejected |
| S2, total points, level removed | 10.623 | 10.618 | **-0.005** | -0.060 to +0.050 | 0.854 | not rejected |

Bootstrap intervals over season-weeks (4,000 draws): S1 -0.142 to +0.003, S2 -0.058 to +0.049. Total error without removing the level: -0.009 (-0.065 to +0.047).

Smallest difference this test could find 80% of the time at the first Holm step: 0.106 (S1) and 0.085 (S2) points as estimated before the test, 0.119 and 0.087 with the spread measured in it. The interval for S1 includes both no change and a gain of up to 0.146 points. "Can't tell" does not mean the package does not work.

## Reported, not judged
None of this changes the verdict, and the p-values are not corrected for the number of looks.

**Each piece, package minus package-without-it (negative = the piece helped):**

| Piece | Spread error | 95% interval | Total error, level removed | 95% interval |
|---|---|---|---|---|
| Close-game pace | +0.005 | -0.011 to +0.020 | -0.006 | -0.052 to +0.039 |
| Opponent adjustment | +0.001 | -0.033 to +0.036 | -0.003 | -0.035 to +0.029 |
| Preseason win totals | -0.053 | -0.117 to +0.010 | -0.009 | -0.038 to +0.020 |
| Punting | -0.001 | -0.020 to +0.018 | -0.021 | -0.038 to -0.005 |

**Other ways to score the same games, package minus base:**

| Score | Spread | 95% interval | Total | 95% interval |
|---|---|---|---|---|
| Median simulated score, absolute error | -0.050 | -0.137 to +0.038 | +0.001 | -0.064 to +0.066 |
| Squared error | -2.880 | -4.960 to -0.800 | +0.105 | -1.338 to +1.549 |
| Whole range of simulated scores (CRPS) | -0.058 | -0.102 to -0.014 | +0.007 | -0.025 to +0.039 |

Two of these point a different way from the verdict: on the spread, squared error (p 0.007) and CRPS (p 0.010) both favor the package, with intervals that exclude zero. They were named in advance as reported only, they are uncorrected, and the verdict does not use them.

**By season (S1, S2):** 2007 -0.127, -0.012; 2008 +0.069, +0.057; 2009 -0.095, -0.109; 2010 -0.131, -0.012; 2011 -0.069, +0.050. **Weeks 1-6:** -0.061, -0.038. **Later weeks:** -0.076, +0.013.

**Levels:** snaps per game 129.6 base, 129.7 package. Mean total 42.8 base, 42.6 package, 43.8 real. Mean home margin 2.2 base, 2.1 package, 2.6 real.

**Closing line, same games (nflverse):** spread error 10.883, total error 10.482. The package's are 11.108 and 10.618, so the closing line was closer on both.

## Notes
- A fresh reviewer recomputed both statistics from the per-game files with separate code, confirmed the verdict, and found no use of later information in the inputs. It also found lines missing from the first version of this page (bootstrap intervals, uncorrected total error, the squared-error and CRPS sentence), which are now in.
- Two of 2,560 team-games had no close-game snaps and took a pace of 0.
- A machine restart stopped the run after the base and package versions were complete. The four without-one-piece versions were started again from the beginning with the same seeds. Nothing had been scored before the restart, and scoring ran once.
- This test is spent. The package stays off by default. The 2026 weeks 15-18 table on or after January 13, 2027 is descriptive.
