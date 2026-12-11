# Anchored test A (descriptive; fit before score)

Pre-registration: docs/props_anchored_preregistration.md with its amendment. Written by `scripts/props_anchor.py`. Log loss gaps, lower is better; intervals are 95% week-clustered (the decision uses the wider level 0.05 / 2 = 97.5% interval).

## Step 1: fit on 2024, scored on 2025 (Action Network DraftKings, weeks 2-18)

6,329 props to fit, 6,154 to score. DraftKings log loss 0.6905. Market only (c = 0: DraftKings re-scaled; a = -0.075, b = 1.197) minus DraftKings: -0.0020 (-0.0029 to -0.0012).

| Arm | a / b / c | Raw model minus DK | Anchored minus DK | Anchored minus market-only |
|---|---|---|---|---|
| T-props-2 | -0.074 / 1.196 / 0.002 (b 0.98 to 1.43; c -0.13 to 0.13) | +0.0409 (+0.0318 to +0.0488) | -0.0020 (-0.0029 to -0.0012) | +0.0000 (-0.0000 to +0.0000) |
| B-1.2 | -0.071 / 1.180 / 0.023 (b 0.99 to 1.38; c -0.11 to 0.14) | +0.0259 (+0.0190 to +0.0324) | -0.0020 (-0.0029 to -0.0012) | +0.0000 (-0.0001 to +0.0001) |

Per market, anchored minus DraftKings (mean log loss gap):

| Market | Props | T-props-2 | B-1.2 |
|---|---|---|---|
| pass_att | 448 | -0.0013 | -0.0012 |
| pass_yds | 454 | +0.0012 | +0.0016 |
| rush_att | 651 | -0.0035 | -0.0042 |
| rush_yds | 854 | -0.0005 | -0.0008 |
| rec | 1,861 | -0.0029 | -0.0028 |
| rec_yds | 1,886 | -0.0023 | -0.0021 |

## Step 2: fit on 2024-2025, scored on 2026 weeks 5-13 (ParlayAPI DraftKings)

12,483 props to fit, 2,538 to score. DraftKings log loss 0.6888. Market only (c = 0: DraftKings re-scaled; a = -0.110, b = 1.144) minus DraftKings: -0.0028 (-0.0051 to -0.0004).

| Arm | a / b / c | Raw model minus DK | Anchored minus DK | Anchored minus market-only |
|---|---|---|---|---|
| T-props-2 | -0.113 / 1.156 / -0.012 | +0.0306 (+0.0155 to +0.0421) | -0.0027 (-0.0051 to -0.0003) | +0.0001 (-0.0000 to +0.0003) |
| B-1.2 | -0.108 / 1.134 / 0.012 | +0.0249 (+0.0100 to +0.0381) | -0.0028 (-0.0051 to -0.0005) | -0.0000 (-0.0002 to +0.0002) |

Per market, anchored minus DraftKings (mean log loss gap):

| Market | Props | T-props-2 | B-1.2 |
|---|---|---|---|
| pass_att | 111 | +0.0004 | +0.0007 |
| pass_yds | 203 | +0.0079 | +0.0077 |
| rush_att | 188 | -0.0038 | -0.0032 |
| rush_yds | 393 | -0.0044 | -0.0039 |
| rec | 891 | -0.0041 | -0.0047 |
| rec_yds | 752 | -0.0031 | -0.0033 |

## Decision (pre-registered)

An arm is carried when, at level 0.05 / 2, anchored minus DraftKings and anchored minus market-only are both entirely below 0 on step 1, and the step-2 mean of anchored minus market-only is below 0.

- T-props-2: step 1 anchored-DK upper bound -0.0011, anchored-M upper bound +0.0000; step 2 anchored-M mean +0.0001 -> **not carried**.
- B-1.2: step 1 anchored-DK upper bound -0.0011, anchored-M upper bound +0.0002; step 2 anchored-M mean -0.0000 -> **not carried**.

Frozen weights (2024-2025 fit) saved in `data/backtests/props_anchor_weights_2024_25.json`.
