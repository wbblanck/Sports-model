# Best model per prop market, 2024-2026 (descriptive, written 2026-12-09)

Sources: Test S for A-1.0, B-1.1 and B-1.2 (2024-25, CRPS, lower is better); the T-props-1 confirm (docs/props_tabpfn_confirm.md) and the
I-props-1 rec_yds check (2024-25); the 2026 comparison (docs/engine/b12_vs_b11_2026.md, models_by_market_2026.md). No single table puts every model
on the same rows, so the 2024-25 columns come from each model's own registered run.

## 2024-25 accuracy, CRPS (baseline in brackets)
| Market | A-1.0 | B-1.1 | TabPFN | B-1.2 (live-style rows) |
|---|---|---|---|---|
| pass_att | 5.367 (6.285) | 5.201 (6.285) | **4.844** (6.285) | 5.702 (6.311); without 2025 wk1 about 5.43 |
| pass_yds | 45.100 (54.448) | 41.849 | 41.526 (not different from B-1.1) | 45.036 (54.731) |
| rush_att | 2.720 (2.929) | 2.649 | **2.601** | 2.711 (2.930) |
| rush_yds | 16.661 (17.800) | 16.452 | 16.335 (not different from B-1.1) | 16.694 (17.849) |
| rec | 1.190 (1.206) | **1.164** | not run | 1.177 (1.213) |
| rec_yds | 16.200 (16.990) | 15.912 | I-props-1 (TabICLv2) 15.895, tie | 16.016 (17.075) |

Caveat that matters: B-1.1 and TabPFN were scored on rows built with the list share computed after dropping non-players (the train/serve skew).
Live they do not get that input. On live-style rows B-1.1 scored pass_att 7.010 and pass_yds 52.55 against B-1.2's 5.702 and 45.04; rush and
receiving were unchanged. So the 2024-25 passing numbers for B-1.1 and TabPFN overstate how they run live.

## 2026 (not a clean test for B-1.2)
- CRPS weeks 2-13 (live-style rows): B-1.2 better than B-1.1 live in pass_att (5.50 vs 6.53; baseline 6.26), pass_yds (43.8 vs 48.7), rush_att; tie elsewhere.
- DraftKings props log loss, weeks 11 and 13 (612 props; DraftKings 0.690): A-1.0 0.755, B-1.1 live 0.753, B-1.2 0.734. By market B-1.2 / B-1.1 / A-1.0:
  pass_att 0.791 / 0.976 / 0.752; pass_yds 0.685 / 0.734 / 0.740; rush_att 0.813 / 0.827 / 0.867; rush_yds 0.808 / 0.800 / 0.830;
  rec 0.695 / 0.695 / 0.712; rec_yds 0.710 / 0.716 / 0.730. Every model is behind DraftKings in every market except B-1.2 pass_yds (0.685 vs 0.693, 45 props).
- TabPFN's saved week-13 forecast (20 pass_att and 37 rush_att rows, live input with the skew): CRPS 7.19 vs B-1.2 5.69 (pass_att), 3.50 vs 3.39 (rush_att).

## Reading
Per market: pass_att, pass_yds: B-1.2 (verified on live input). rush_att, rush_yds, rec, rec_yds: B-1.1 and B-1.2 are tied on live input (B-1.2 is the
one with the fix and it matches B-1.1 within noise). TabPFN led 2024-25 in pass_att and rush_att but only on the skewed input; it is untested on the
fixed input until it is refitted. A-1.0 is behind B in every market except 2026 pass_att log loss on 25-45 props.
