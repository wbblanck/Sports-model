# Starting value for first-time starting quarterbacks: Report (2026-12-17)

Pre-registration: `docs/rookie_qb_preregistration.md` (amendments 1 and 2). Fit on first starts 2000-2015, held out 2016-2025
scored once with the committed constants (`data/backtests/rookie_qb_frozen.json`). Numbers: `data/backtests/rookie_qb.json`.
Quarterback outcomes only; no spread or price data was read.

## Result
**Nothing passes.** All four registered tests fail the Holm family (smallest p-value 0.068 against 0.0125, so the chain stops
at the first step). Held-out sample: 92 first-time starters (above the 30 minimum), 114 first-time starters in 2016-2025 in all.

Weighted mean paired difference in squared error on the held-out sample (positive favours the second-named arm), sign-flip p,
and the bootstrap interval at each test's own Holm level:

| Test | difference | p | interval | pass |
|---|---|---|---|---|
| H1 D beats R | +0.00039 | 0.108 | -0.00028 to +0.00102 | no |
| H2 T beats R | -0.00073 | 0.691 | -0.00305 to +0.00165 | no |
| H3 DT beats T | +0.00123 | 0.068 | -0.00060 to +0.00305 | no |
| H4 DT beats D | +0.00012 | 0.466 | -0.00276 to +0.00308 | no |
| D vs T (descriptive) | +0.00111 | 0.240 | not computed | no rule |

Descriptive error on the held-out sample (weighted RMSE / MAE / weighted Spearman): R 0.1995 / 0.1524 / 0.034; D 0.1985 / 0.1519 /
0.146; T 0.2013 / 0.1548 / 0.004; DT 0.1982 / 0.1527 / 0.079. Rookie-season starters only (draft season = first-start season):
R 0.2020, D 0.2013, T 0.2062, DT 0.2039 RMSE. At 300 starter dropbacks (n 72) no test passes either (smallest p 0.471).

## Size of what could be detected (from the fit sample, as registered)
Smallest paired difference reliably detected (Holm level 0.0125, 80% power, held-out effective sample size) and the observed difference:

| Pair | detectable | observed |
|---|---|---|
| R vs D | 0.0013 | 0.00039 |
| R vs T | 0.0050 | -0.00073 |
| T vs DT | 0.0028 | 0.00123 |
| D vs DT | 0.0056 | 0.00012 |

Noise ceiling on the fit sample: within-quarterback sd of centred EPA per dropback 1.36; sampling noise is 63% of the variance of
the first-100-dropback outcome (mean sampling variance 0.0197 of 0.0312). A fail here means no evidence at this size, not no effect.

## Fit sample (2000-2015) facts
123 drafted first-time starters in the primary fit (171 first-time starters; 4 under 20 dropbacks; 25 with fewer than 100 starter
dropbacks; 1 expansion team given team level 0). Correlation of ln(pick) with team level 0.23. Frozen coefficients: R -0.1046;
D -0.0892 + -0.0043·ln(pick); T -0.0887 + 0.405·t; DT -0.0433 - 0.0122·ln(pick) + 0.450·t.

## Flags and deviations
- **Partial coverage (registered rule):** 44 of 171 fit-sample first-time starters (25.7%) had no draft row, above the 25% line; the
  held-out sample had 19 of 114 (16.7%). Some are quarterbacks drafted in 1998 or earlier whose first start came after 1999. The
  verdict therefore carries the label "partial coverage".
- Starter cross-check: the schedule starter differs from the quarterback of the team's first dropback in 0.8% of team-games (below the 5% line).
- The two outside references could not be read in full (publisher restriction and paywall); see amendment 2.
- Registered descriptive items **not produced** by the script: undrafted-starter R and T row, the frozen -0.0665 row, starters with a year or
  more on a roster, the n < 100 versus n = 100 comparison, the per-quarterback disagreement list, and the synthetic power curve at smaller slopes.
  They can be added without touching any registered test.
- A loader bug (hash-file key parsing) was fixed before stage 1 ran; no definition changed.

## Not done and not tested
College production, opponent-adjusted outcomes (test 16), and any in-season update. 2026 first-time starters are reserved for the
single descriptive forward check after week 18.
