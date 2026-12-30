# How often is the simulator right about a player prop? Result

Rules: docs/sim_hit_rate_preregistration.md (committed before the run). Code: scripts/sim_hit_rate.py. Every group by
season: data/backtests/sim_hit_rate_cells.csv. Checked groups: data/backtests/sim_hit_rate_verdicts.json.

## Answer
No over/under prop type was right more than 60% of the time in 2024, 2025 and the 2026 check.

17 groups (simulator x prop x confidence) were over 60% in both 2024 and 2025:

| Group | 2024 | 2025 | 2026 check |
|---|---|---|---|
| Anytime TD "does not score", all 5 simulators at 50%+, 60%+, 70%+ (15 groups) | 82-87% | 83-87% | 83-88%, week 4 only |
| Interceptions at 60%+, older simulator with named players | 64.5% of 152 | 65.5% of 145 | 8 of 14, did not hold |
| Interceptions at 60%+, next version with named players | 68.4% of 133 | 65.2% of 138 | 6 of 11, did not hold |

- **Anytime TD "no":** about 82% of these players did not score at all (2024, 2025, 2026), so "no" is right that often
  without any model. DraftKings posts no price for "no", so there is no price or return to report.
- **Interceptions:** DraftKings' favored side was right 65-68% on the same 2024-25 props. In 2026 only week 4 has
  interception lines, so the check is very small.

## Every call, by prop (range across the five simulators, share right)
| Prop | 2024 | 2025 | 2026 wk 4-13 |
|---|---|---|---|
| Receptions | 52%-53% (2522-2684 calls) | 54%-55% (2486-2645 calls) | 55%-57% (1479-1589 calls) |
| Receiving yards | 48%-50% (2774-2946 calls) | 50%-52% (2622-2786 calls) | 53%-55% (1500-1611 calls) |
| Rush attempts | 52%-55% (1018-1076 calls) | 50%-56% (780-823 calls) | 48%-55% (323-351 calls) |
| Rushing yards | 52%-53% (1266-1335 calls) | 51%-53% (1290-1356 calls) | 50%-53% (734-780 calls) |
| Rushing+receiving yards | 49%-49% (1579-1694 calls) | 51%-56% (613-647 calls) | 50%-56% (324-346 calls) |
| Pass attempts | 49%-53% (459-484 calls) | 48%-54% (470-494 calls) | 46%-52% (180-194 calls) |
| Completions | 50%-52% (455-480 calls) | 48%-53% (472-496 calls) | 48%-53% (188-203 calls) |
| Passing yards | 50%-56% (469-495 calls) | 46%-52% (477-501 calls) | 44%-52% (244-262 calls) |
| Passing+rushing yards | 49%-57% (442-467 calls) | 48%-53% (403-424 calls) | 47%-56% (191-207 calls) |
| Passing TDs (2026: week 4) | 52%-55% (388-408 calls) | 54%-55% (421-443 calls) | 46%-58% (25-26 calls) |
| Interceptions (2026: week 4) | 52%-57% (466-493 calls) | 53%-55% (456-480 calls) | 38%-59% (28-29 calls) |
| Anytime TD "scores" (2026: week 4) | 51%-55% (59-246 calls) | 54%-59% (61-211 calls) | 73%-86% (6-15 calls) |

## Confidence does not carry over to being right (over/under props, all five simulators together)
| Simulator said | Right 2024 | Right 2025 | Right 2026 |
|---|---|---|---|
| 50-60% | 50.2% | 51.4% | 51.9% |
| 60-70% | 51.9% | 53.7% | 54.8% |
| 70-80% | 52.9% | 53.5% | 54.2% |
| 80-90% | 53.8% | 54.0% | 57.6% |
| 90%+ | 54.0% | 51.3% | 47.4% |

The same prop appears once per simulator in this table.

## Looked at after the check, so not a finding
- Receptions at 70%+ confidence were right 62-64% in 2026 for all five simulators (204-274 calls each), and 53-59% in
  2024 and 2025. That group did not qualify in advance, so it was not a checked group and is not taken up as one.
- Anytime TD "scores" calls in 2026 are 6-15 per simulator (week 4).

## Not covered
- Longest reception, rush and completion: no saved lines. 2026 weeks 1-3: no saved DraftKings lines. Weeks 14-18: held out.
- Anytime TD props on defensive players: no simulator forecasts them.
- The two named-player versions forecast fewer props than the three team-split ones (2024: 17,179 of 19,057, against
  18,356), so their groups are not on exactly the same props.
- What the simulator was given that it would not have had before kickoff is listed in the rules.
