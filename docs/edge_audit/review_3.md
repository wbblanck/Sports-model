# Third review of the edge audit (the slow models and the last models, run `v3bp2` at 98048fb)

A fresh reviewer (another Claude, no part in the work). **Verdict: PASS WITH CORRECTIONS.** Every part 2 result it rebuilt with its own code matches, no result needs a rerun, and it found no future-season leak. What was done about each finding is in the last column.

| Rebuilt with its own code | Reviewer | Files |
|---|---|---|
| All props BOTH, tabpfn_v2, 2024-25 / 2026 | 553 bets, 275 wins, +1.12% / 363, 182, +0.73% | same |
| tft_v1 | 558, 272, -0.77% / 354, 175, -0.77% | same |
| T-props-1 | 538, 266, -0.28% / 348, 170, -2.55% | same |
| TO with T-props-1: 2024-25 / with 2023 / 2026 | 57, 25, -8.45% / 133, 68, +7.37% / 26, 13, +5.19% | same |
| T1: 2024-25 / 2026 | 510, 252, -0.28% / 322, 159, -1.49% | same |
| All spreads, every season: mh tft qb / tft_v1 / tabpfn_v2 | 198, 108, +13.65% / 196, 102, +8.79% / 193, 106, +15.04% | same |
| Holm and BH over everything: all seasons / judged | 7,074 rows, 0.5306, 0.427 / 4,416 rows, 0.627, 0.480 | same |

The lock commit (6996721) comes before the results (98048fb), the lock check passes, and every row `v3p2` had matches.
Leakage: the props transformer was refitted in four cases and the game transformer in two (5 seeds each) with the forecast season's results destroyed and later seasons removed; forecasts matched the saved ones. tabpfn_v2's example games come only from earlier seasons.

| # | Finding | Done |
|---|---|---|
| 1 MUST | T1 and TO ran on 11 stats; their old rules cover pass and rush attempts | `edge_own_stats.py`; labels and counts use the two stats; both readings in the report |
| 2 MUST | "Every strategy" still had S57 as partial | Fixed |
| 3 | 65 of 136 model entries use weather recorded at the game | Stated in section C and on the model tab |
| 4 | Every slow game model stops at 2024, not only the transformer | Stated in sections C and I and on the model tab |
| 5 | In its own table the strongest spread row passes Holm (0.049) | Stated in section F |
| 6 | "About 22 bets each" was a mean, beside a median | Now the median, 23 |
| 7 | Slow spread rows labelled Promising look bad since 2022 | Stated on the model tab |
| 8 | Slow models: no alternate lines, not in the averages | Stated in the report and `amendments.md` |
| 9 | Section H out of date | Rewritten |
| 10 | `forward_candidates.md`: Holm 0.43 is now 0.53 | Fixed |
| 11, 12 | Better-number version: 24 more step 2 rows, 98 more negative rows | Stated in sections F and I (the count of 98 only here) |
| 13, 15 | Refit wording in the model list; what the lock does not cover | `amendments.md` |
| 14 | Saved tabpfn_v2 interception forecasts for 2019 and 2024 do not reproduce exactly (up to 0.030) | Stated; cause unknown |

**Not checked:** prices, fair-price columns and merging of books (taken on trust); luck runs, Romano-Wolf and bootstrap (read, not rerun); fits of T-props-1, T-props-2, TabICLv2, bias2 and the game TabPFN; Market Hawk's own feature library.
