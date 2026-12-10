# T-props-2 and B-1.2 against DraftKings' lines (phase 1, descriptive)

Pre-registration: docs/props_tabpfn_b12_price_preregistration.md. Written by `scripts/props_tb12_price.py`. No verdict: phase 1a has no timestamps
and phase 1b rebuilds 2026 forecasts from nflverse with the injury-report stand-in for the list. All six markets; only pass_att passed the accuracy gate.

## Phase 1a: Action Network DK NJ lines, 2024-2025 weeks 2-18

12,483 props over 34 weeks. Dropped (count by reason): prop: fails the price screens 65; prop: player not found among the game's rows 98; prop: player not in the model sample (unlisted, ineligible, or did not play) 4,625; quote: one-sided 8

Log loss (lower is better); differences are model minus DraftKings, 95% week-clustered interval; Holm over six markets within a model.

| Slice | Props | DraftKings | T-props-2 | B-1.2 | T-props-2 minus DK | B-1.2 minus DK | T-props-2 minus B-1.2 |
|---|---|---|---|---|---|---|---|
| ALL | 12,483 | 0.6900 | 0.7281 | 0.7153 | +0.0381 (+0.0314 to +0.0447) | +0.0254 (+0.0202 to +0.0305) | +0.0128 (+0.0091 to +0.0164) |
| pass_att | 900 | 0.6941 | 0.7244 | 0.7487 | +0.0303 (+0.0160 to +0.0441) | +0.0546 (+0.0284 to +0.0835) | -0.0243 (-0.0449 to -0.0067) |
| pass_yds | 915 | 0.6931 | 0.7263 | 0.7212 | +0.0332 (+0.0208 to +0.0453) | +0.0281 (+0.0150 to +0.0414) | +0.0051 (-0.0032 to +0.0133) |
| rush_att | 1,371 | 0.6902 | 0.7237 | 0.7242 | +0.0334 (+0.0140 to +0.0534) | +0.0340 (+0.0122 to +0.0560) | -0.0006 (-0.0104 to +0.0092) |
| rush_yds | 1,663 | 0.6931 | 0.7238 | 0.7164 | +0.0307 (+0.0192 to +0.0428) | +0.0232 (+0.0134 to +0.0333) | +0.0074 (-0.0010 to +0.0160) |
| rec | 3,773 | 0.6834 | 0.7436 | 0.7066 | +0.0602 (+0.0488 to +0.0716) | +0.0233 (+0.0162 to +0.0302) | +0.0370 (+0.0307 to +0.0437) |
| rec_yds | 3,861 | 0.6932 | 0.7177 | 0.7110 | +0.0245 (+0.0180 to +0.0308) | +0.0178 (+0.0120 to +0.0237) | +0.0067 (+0.0041 to +0.0091) |

Calibration, five equal-count bins (mean P(over) -> observed over rate):

| Source | Bin 1 | Bin 2 | Bin 3 | Bin 4 | Bin 5 |
|---|---|---|---|---|---|
| T | 0.26 -> 0.44 | 0.38 -> 0.48 | 0.45 -> 0.49 | 0.51 -> 0.48 | 0.62 -> 0.47 |
| B | 0.30 -> 0.44 | 0.41 -> 0.47 | 0.46 -> 0.48 | 0.51 -> 0.48 | 0.60 -> 0.48 |
| DK | 0.45 -> 0.40 | 0.49 -> 0.48 | 0.50 -> 0.48 | 0.51 -> 0.47 | 0.55 -> 0.52 |

Disagreement buckets, T-props-2 (both sides of every prop at DraftKings' price; backtest table, not bets). Slope of ROI on bucket +0.006 (-0.007 to +0.020):

| Model EV | Bets | Win rate | Implied | ROI (1 unit) |
|---|---|---|---|---|
| <0 | 14,998 | 49.4% | 53.2% | -7.1% |
| 0-3% | 1,186 | 54.1% | 53.5% | +1.3% |
| 3-6% | 1,117 | 50.6% | 53.6% | -5.5% |
| 6%+ | 7,665 | 50.4% | 53.0% | -5.1% |

Disagreement buckets, B-1.2 (both sides of every prop at DraftKings' price; backtest table, not bets). Slope of ROI on bucket +0.014 (+0.001 to +0.027):

| Model EV | Bets | Win rate | Implied | ROI (1 unit) |
|---|---|---|---|---|
| <0 | 15,351 | 49.4% | 53.4% | -7.5% |
| 0-3% | 1,427 | 51.2% | 53.4% | -4.2% |
| 3-6% | 1,308 | 49.7% | 53.4% | -6.8% |
| 6%+ | 6,880 | 51.1% | 52.7% | -3.0% |

## Phase 1b: ParlayAPI DraftKings, 2026 weeks 5-13

2,538 props over 9 weeks. Dropped (count by reason): game: no DraftKings snapshot before kickoff 13; prop: fails the price screens 31; prop: player not found among the game's rows 28; prop: player not in the model sample (unlisted, ineligible, or did not play) 1,089

Log loss (lower is better); differences are model minus DraftKings, 95% week-clustered interval; Holm over six markets within a model.

| Slice | Props | DraftKings | T-props-2 | B-1.2 | T-props-2 minus DK | B-1.2 minus DK | T-props-2 minus B-1.2 |
|---|---|---|---|---|---|---|---|
| ALL | 2,538 | 0.6888 | 0.7194 | 0.7137 | +0.0306 (+0.0149 to +0.0423) | +0.0249 (+0.0096 to +0.0381) | +0.0057 (-0.0021 to +0.0134) |
| pass_att | 111 | 0.6964 | 0.7378 | 0.7447 | +0.0414 (-0.0104 to +0.0922) | +0.0483 (-0.0085 to +0.1237) | -0.0069 (-0.0511 to +0.0311) |
| pass_yds | 203 | 0.6929 | 0.7140 | 0.7299 | +0.0210 (+0.0002 to +0.0465) | +0.0370 (+0.0117 to +0.0637) | -0.0160 (-0.0293 to -0.0024) |
| rush_att | 188 | 0.6904 | 0.7721 | 0.7875 | +0.0817 (+0.0280 to +0.1177) | +0.0971 (+0.0383 to +0.1311) | -0.0154 (-0.0318 to +0.0047) |
| rush_yds | 393 | 0.6933 | 0.7561 | 0.7489 | +0.0629 (+0.0330 to +0.0927) | +0.0556 (+0.0296 to +0.0847) | +0.0072 (-0.0017 to +0.0152) |
| rec | 891 | 0.6807 | 0.7064 | 0.6878 | +0.0257 (+0.0053 to +0.0428) | +0.0071 (-0.0042 to +0.0172) | +0.0187 (+0.0018 to +0.0340) |
| rec_yds | 752 | 0.6934 | 0.7012 | 0.6986 | +0.0077 (-0.0104 to +0.0248) | +0.0052 (-0.0128 to +0.0207) | +0.0026 (-0.0022 to +0.0074) |

Calibration, five equal-count bins (mean P(over) -> observed over rate):

| Source | Bin 1 | Bin 2 | Bin 3 | Bin 4 | Bin 5 |
|---|---|---|---|---|---|
| T | 0.25 -> 0.43 | 0.38 -> 0.44 | 0.45 -> 0.43 | 0.52 -> 0.50 | 0.64 -> 0.49 |
| B | 0.30 -> 0.44 | 0.40 -> 0.45 | 0.46 -> 0.48 | 0.52 -> 0.43 | 0.62 -> 0.49 |
| DK | 0.44 -> 0.40 | 0.49 -> 0.46 | 0.50 -> 0.47 | 0.50 -> 0.46 | 0.54 -> 0.50 |

Disagreement buckets, T-props-2 (both sides of every prop at DraftKings' price; backtest table, not bets). Slope of ROI on bucket +0.032 (+0.008 to +0.062):

| Model EV | Bets | Win rate | Implied | ROI (1 unit) |
|---|---|---|---|---|
| <0 | 2,975 | 47.9% | 52.8% | -9.6% |
| 0-3% | 237 | 52.3% | 53.0% | -1.7% |
| 3-6% | 209 | 56.0% | 53.2% | +4.6% |
| 6%+ | 1,655 | 52.7% | 53.0% | -0.4% |

Disagreement buckets, B-1.2 (both sides of every prop at DraftKings' price; backtest table, not bets). Slope of ROI on bucket +0.017 (-0.009 to +0.049):

| Model EV | Bets | Win rate | Implied | ROI (1 unit) |
|---|---|---|---|---|
| <0 | 3,059 | 48.9% | 53.0% | -8.0% |
| 0-3% | 272 | 55.5% | 53.4% | +3.7% |
| 3-6% | 258 | 50.4% | 53.1% | -5.4% |
| 6%+ | 1,487 | 51.2% | 52.6% | -2.7% |

Wall time 18.9 min.
