# nfeloqb's QB term vs ours inside Elo + QB: results (test 13)

Pre-registration: docs/nfeloqb_term_preregistration.md (with amendment 1). Run once on 2026-12-17. Numbers: data/backtests/nfeloqb_term.json. No nfelo file is committed; only aggregates are reported.

## Run facts
- nfeloqb latest commit 08f810828d, sha256 e10cd1d995250d5a; debut level 29.190; 42 dated copies used; 16 of 480 games of 2025-2026 without a copy within 8 days.
- Fit 2016-2020: ours q 500 (committed 400, log loss there 0.62527), b 0.0867 (committed 0.0868); nfeloqb scale q' 2.5 Elo per value point, b 0.0868; log loss ours 0.62521, nfeloqb 0.62501, no QB term 0.62733.
- Fit-season SD of Z: N-O 0.477, N-E 0.962 points; Elo residual SD 13.084. Detectable slope (80% power, Holm 0.05/6): A 2.87 (n 960), B 5.55 (n 256) for N-O.
- Reproduction of batch 3 on 1023 games 2022-2025 weeks 2-18: plain Elo MAE 9.964 (batch 3: 9.964), ours Elo + QB 9.899 (batch 3: 9.902).

## Registered tests (Holm 0.05, six one-sided tests; slope of the encompassing regression)

| Test | Slope | p | Holm level | Interval at that level | Pass |
|---|---|---|---|---|---|
| E1(A) nfeloqb adds to ours | 0.428 | 0.2550 | 0.0250 | -0.833 to 1.648 | fail |
| E2(A) ours adds to nfeloqb | 0.572 | 0.1800 | 0.0167 | -0.719 to 1.923 | fail |
| E3(A) nfeloqb adds to no QB term | 1.786 | 0.0000 | 0.0083 | 0.413 to 3.130 | PASS |
| E1(B) nfeloqb adds to ours | -1.680 | 0.8090 | 0.0500 | -4.703 to 1.616 | fail |
| E2(B) ours adds to nfeloqb | 2.680 | 0.0875 | 0.0125 | -1.841 to 6.646 | fail |
| E3(B) nfeloqb adds to no QB term | 2.550 | 0.0005 | 0.0100 | 0.652 to 4.553 | PASS |

Cells: sample A (2005-2008) **neither adds**; sample B (2025) **neither adds**. Verdict rule: **neither adds**.

## Descriptive (no verdict; 95% intervals)

| Sample | n | MAE plain Elo | MAE ours | MAE nfeloqb | Win log loss E / O / N | O minus N MAE diff | O minus N squared-error diff | slope E1 | slope E2 | slope E3 |
|---|---|---|---|---|---|---|---|---|---|---|
| A 2005-2008 wk2-17 | 960 | 10.863 | 10.807 | 10.817 | 0.6242 / 0.6198 / 0.6208 | -0.010 [-0.037, 0.017] | -0.038 [-0.683, 0.586] | 0.428 [-0.833, 1.648] | 0.572 [-0.648, 1.833] | 1.786 [0.641, 2.924] |
| B 2025 wk2-18 | 256 | 10.333 | 10.258 | 10.286 | 0.6353 / 0.6273 / 0.6280 | -0.029 [-0.085, 0.035] | -1.118 [-3.072, 0.792] | -1.680 [-5.179, 2.236] | 2.680 [-1.236, 6.179] | 2.550 [1.015, 4.219] |
| F 2026 wk2-14 | 192 | 9.419 | 9.357 | 9.317 | 0.6048 / 0.6022 / 0.5983 | 0.041 [-0.003, 0.091] | 1.726 [-0.229, 4.389] | 3.648 [0.097, 7.805] | -2.648 [-6.805, 0.903] | 1.964 [0.277, 3.680] |
| F1 2026 wk1 | 16 | 12.039 | 11.548 | 11.524 | 0.6641 / 0.6366 / 0.6384 | 0.024 [0.024, 0.024] | -0.087 [-0.087, -0.087] | 0.359 [0.359, 0.359] | 0.641 [0.641, 0.641] | 5.512 [5.512, 5.512] |
| pooled B+F | 448 | 9.941 | 9.872 | 9.871 | 0.6222 / 0.6165 / 0.6153 | 0.001 [-0.040, 0.048] | 0.101 [-1.456, 1.754] | 0.691 [-2.258, 3.891] | 0.309 [-2.891, 3.258] | 2.277 [1.074, 3.532] |
| 2009-2015 wk2-17 | 1680 | 10.943 | 10.944 | 10.960 | 0.6215 / 0.6199 / 0.6209 | -0.016 [-0.039, 0.005] | -0.274 [-0.914, 0.357] | -0.158 [-1.652, 1.368] | 1.158 [-0.368, 2.652] | 0.952 [0.110, 1.733] |
| 2005-2015 wk2-17 | 2640 | 10.914 | 10.894 | 10.908 | 0.6225 / 0.6199 / 0.6209 | -0.014 [-0.031, 0.003] | -0.188 [-0.672, 0.291] | 0.087 [-0.974, 1.171] | 0.913 [-0.171, 1.974] | 1.266 [0.574, 1.923] |
| 2021 wk2-18 | 256 | 11.304 | 11.337 | 11.295 | 0.6593 / 0.6588 / 0.6590 | 0.043 [-0.045, 0.118] | 0.767 [-1.552, 3.167] | 1.260 [-1.176, 3.458] | -0.260 [-2.458, 2.176] | 0.726 [-0.602, 2.134] |
| 2022-2024 wk2-18 | 767 | 9.841 | 9.779 | 9.782 | 0.6348 / 0.6287 / 0.6285 | -0.003 [-0.030, 0.025] | 0.031 [-0.680, 0.740] | 0.572 [-1.245, 2.123] | 0.428 [-1.123, 2.245] | 2.132 [1.143, 3.237] |
| 2022-2025 wk2-18 | 1023 | 9.964 | 9.899 | 9.908 | 0.6349 / 0.6284 / 0.6284 | -0.010 [-0.036, 0.018] | -0.257 [-1.001, 0.484] | -0.071 [-1.793, 1.559] | 1.071 [-0.559, 2.793] | 2.219 [1.363, 3.147] |
| fit 2016-2020 wk2-17 | 1201 | 10.158 | 10.121 | 10.113 | 0.6274 / 0.6247 / 0.6244 | 0.008 [-0.015, 0.031] | 0.150 [-0.461, 0.775] | 0.830 [-0.520, 2.201] | 0.170 [-1.201, 1.520] | 1.268 [0.336, 2.121] |

A positive MAE or squared-error difference means nfeloqb's arm has the lower error.

## Reading the registered tests
- E3 (nfeloqb's term vs no quarterback term): both samples pass Holm, so its term carries information about the margin
  beyond plain Elo on 2005-2008 and on 2025. The scored slopes are above 1 (1.79 and 2.55) with wide intervals.
- E1 and E2 (head-to-head): all four fail, so the verdict is "neither adds" in both samples, the same cell, hence
  "neither adds" overall. The pre-registered power note applies: the two arms' fair margins differ by only 0.477 points
  (SD, fit seasons), so the smallest slope this design reliably detects is 2.87 (A) and 5.55 (B), well above the 0-to-1
  scale. A fail here means "no evidence at this size", not "no difference".
- Descriptive: on 2005-2015 and 2022-2025 the two arms' MAE and log loss are within 0.02 points and 0.001 of each other
  (table above). 2026 weeks 2-14 (F) and pooled 2025 + 2026 (B+F) are descriptive, no verdict.

## Run history and deviations
- Order: fit-only run (printed fit constants and power, no confirm sample scored), then a smoke run of the whole pipeline
  with the "confirm" samples replaced by fit seasons 2016-2018 and 2019-2020 (only the fit-season tests and the batch 3
  reproduction line were read), then this single scored run.
- Ours was re-checked on its grid with c fixed at 1/2 and returned q 500, not the committed 400 (log loss 0.62521 at 500,
  0.62527 at 400); per the pre-registration the refit q 500 and b 0.0867 are used. The batch 3 reproduction is close
  (ours 9.899 vs 9.902) and plain Elo matches (9.964).
- Play-by-play: 2015-2025 from the 2026-12-10 snapshot, 1999-2014 and 2026 fetched 2026-12-17 via nflreadpy. nflverse
  announced rebuilt play-by-play models on 2026-12-16; whether the 2026-12-17 fetch differs from the older builds was not checked.
- 2025 week 1 (16 games) had no dated copy within 8 days and is outside week 2-18 anyway; no week 2-18 game was dropped.
- Item 6 of the known answers was built as the clarified null in amendment 1.

## Disclosures
- Recorded starters are hindsight in every arm; nfeloqb's parameters were last committed 2024-12-29 and rating code is unchanged since, so 2025-2026 are outside its parameters; 2005-2024 may be inside.
- The full published nfeloqb forecast (`qbelo_prob1`) and the expected-starter variant were not produced (amendment 1, item 4).
- Power is stated in the pre-registration; the detectable slopes with the real spread are in the run facts above.
