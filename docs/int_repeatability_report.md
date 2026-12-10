# Attempt-level repeatability of QB interceptions: confirm 2024-2025

Pre-registration: docs/props_repeatability_preregistration.md. Fit 2022-2023: {"m": 1000000000000.0, "mw": 1600.0, "omega": 1.0}. Metric: log loss, challenger minus null (negative = challenger better); QB-season-clustered bootstrap, Holm over 3 at 0.05.

| Test | Claim | Diff (95% interval) | p | Holm | Verdict |
|---|---|---|---|---|---|
| A | past interception rate beats the league rate | -0.000000 (-0.000000 to -0.000000) | 0.0070 | reject | **FAIL** |
| B | adding interception-worthy rate beats interception rate alone | -0.000179 (-0.000303 to -0.000059) | 0.0020 | reject | **PASS** |
| C | interception-worthy rate alone beats interception rate alone | -0.000179 (-0.000303 to -0.000059) | 0.0020 | reject | **PASS** |
