# Engine B's new markets: explore on 2022-2023

`scripts/engine_b_events_explore.py`. Log loss for anytime touchdown, CRPS for the rest; lower is better. Same rows as
`props_all_models_explore.md`. **Not test results:** the family and tail scales were chosen on these two seasons. B-1.2 is not
used live in week 1, but the shared rows include it (checked for completions: B-1.2 scores 9.60 on the 61 week-1 rows and
3.76 on the other 1,028; B-1.1 4.34 and 3.63).

| Model | pass_cmp | tds | pass_td | pass_int | long_rec | long_rush | long_cmp |
|---|---|---|---|---|---|---|---|
| B-1.0 | 3.6643 (beta-binomial) | 0.5411 (hurdle) | 0.5570 (nb) | 0.4238 (nb) | 6.8257 (quantile+zero) | 5.6564 (quantile+zero) | 8.1348 (quantile) |
| B-1.1 | 3.6732 (beta-binomial) | 0.5413 (hurdle) | 0.5558 (nb) | 0.4237 (nb) | 6.8290 (quantile+zero) | 5.6596 (quantile+zero) | 8.1384 (quantile) |
| B-1.2 | 4.0906 (beta-binomial) | 0.5418 (hurdle) | 0.5605 (nb) | 0.4319 (nb) | 6.8444 (quantile+zero) | 5.6764 (quantile+zero) | 8.3821 (quantile+zero) |
| B-G | 3.6789 (beta-binomial) | 0.5403 (hurdle) | 0.5521 (nb) | 0.4222 (nb) | 6.8280 (quantile+zero) | 5.6595 (quantile+zero) | 8.1440 (quantile) |
| rows | 1,089 | 5,992 | 1,088 | 1,088 | 4,738 | 2,029 | 1,088 |

B-G is from `scripts/engine_bg_events_explore.py` (B-1.1 refitted with the game margin and total).
