# How often is the simulator right about a player prop? Result

Rules: docs/sim_hit_rate_preregistration.md (committed before the run). Code: scripts/sim_hit_rate.py. Every group by
season: data/backtests/sim_hit_rate_cells.csv. Checked groups: data/backtests/sim_hit_rate_verdicts.json.

## Answer
- Taking every call, no over/under prop type was right more than 60% of the time in any of 2024, 2025 or 2026, on any of
  the five simulators.
- Looking only at confident calls (50%+, 60%+ and 70%+ were the levels set in advance), no over/under group chosen on
  2024 and 2025 stayed above 60% in the 2026 check.
- The one over/under group that was chosen is interceptions at 60%+ confidence (two simulators). Its 2026 check has only
  11 and 14 calls, so it says little either way.

## The 17 groups over 60% in both 2024 and 2025
| Group | 2024 | 2025 | 2026 check | Verdict |
|---|---|---|---|---|
| Anytime TD "does not score", all 5 simulators at 50%+, 60%+, 70%+ (15 groups) | 82%-87% | 83%-87% | 83%-88%, week 4 only | held, more than luck (all 15) |
| Interceptions at 60%+, older game simulator, named players | 64.5% of 152 | 65.5% of 145 | 8 of 14 | did not hold |
| Interceptions at 60%+, next version, named players | 68.4% of 133 | 65.2% of 138 | 6 of 11 | did not hold |

- **Anytime TD "no":** about 82% of these players did not score at all (2024, 2025, 2026), so "no" is right that often
  without any model. DraftKings posts no price for "no", so there is no price or return to report.

**Interceptions 60%+, beside DraftKings and the price:**

| Simulator, season | Right | DraftKings' favored side | Always under | Return at DraftKings' price |
|---|---|---|---|---|
| Older game simulator, named players, 2024 | 64.5% (152) | 68.3% | 49.3% | +11.5% |
| Older game simulator, named players, 2025 | 65.5% (145) | 64.8% | 48.3% | +11.1% |
| Older game simulator, named players, 2026 | 57.1% (14) | 69.2% | 50.0% | +2.9% |
| Next version, named players, 2024 | 68.4% (133) | 66.9% | 53.4% | +19.3% |
| Next version, named players, 2025 | 65.2% (138) | 65.2% | 51.4% | +10.7% |
| Next version, named players, 2026 | 54.5% (11) | 70.0% | 54.5% | -5.2% |

All three seasons together (looked at after the check): 201 of 311 and 187 of 282, both above 60%. DraftKings' favored side on the same props was
66.7% and 66.2%. Almost all of this is 2024 and 2025, which is where the group was chosen.

## Every call, by prop (lowest to highest of the five simulators)
| Prop | 2024 | 2025 | 2026 wk 4-13 |
|---|---|---|---|
| Receptions | 52%-53% (2521-2683 calls) | 54%-55% (2486-2645 calls) | 55%-57% (1479-1589 calls) |
| Receiving yards | 48%-50% (2773-2945 calls) | 50%-52% (2622-2786 calls) | 53%-55% (1500-1611 calls) |
| Rush attempts | 52%-55% (1017-1075 calls) | 50%-56% (780-823 calls) | 48%-55% (323-351 calls) |
| Rushing yards | 52%-53% (1265-1334 calls) | 51%-53% (1289-1355 calls) | 50%-53% (733-779 calls) |
| Rushing+receiving yards | 49%-49% (1578-1693 calls) | 51%-56% (613-647 calls) | 50%-56% (324-346 calls) |
| Pass attempts | 49%-53% (459-484 calls) | 48%-54% (470-494 calls) | 46%-52% (180-194 calls) |
| Completions | 50%-52% (455-480 calls) | 48%-53% (472-496 calls) | 48%-53% (188-203 calls) |
| Passing yards | 50%-56% (469-495 calls) | 46%-52% (477-501 calls) | 44%-52% (244-262 calls) |
| Passing+rushing yards | 49%-57% (442-467 calls) | 48%-53% (403-424 calls) | 47%-56% (191-207 calls) |
| Passing TDs (2026: week 4) | 52%-55% (388-408 calls) | 54%-55% (421-443 calls) | 46%-58% (25-26 calls) |
| Interceptions (2026: week 4) | 52%-57% (466-493 calls) | 53%-55% (456-480 calls) | 38%-59% (28-29 calls) |
| Anytime TD "scores" (2026: week 4) | 51%-55% (59-245 calls) | 54%-58% (60-210 calls) | 73%-86% (6-15 calls) |

## Confidence does not carry over to being right (over/under props, all five simulators together)
| Simulator said | Right 2024 | Right 2025 | Right 2026 |
|---|---|---|---|
| 50-60% | 50.1% | 51.4% | 51.9% |
| 60-70% | 51.9% | 53.7% | 54.8% |
| 70-80% | 52.9% | 53.5% | 54.2% |
| 80-90% | 53.8% | 53.9% | 57.6% |
| 90%+ | 54.0% | 51.0% | 46.9% |

The same prop appears once per simulator in this table.

## Looked at after the check, so not a finding
- Receptions at 70%+ confidence were right 62%-64% in 2026 for all five simulators (204-274 calls each), and 53%-59% in
  2024 and 2025. That group did not qualify in advance, so it was not a checked group and is not taken up as one.
- Other confidence cut-offs were not part of the rules. A reviewer found some where named-player interception calls are
  above 60% in all three seasons, on only 10 to 13 calls in 2026.

## Corrected after the first scoring
The repo's name matching (`props/core.join`, last name and first initial) had given some props another player's stats and
forecast, for example Connor Heyward's props to Cameron Heyward. Those rows are now left out of the scoring (list in the
script). The 17 groups and every verdict are unchanged. The shared matching code is not changed here.

## Noticed about the named-player versions
For passing yards, their chance of the over falls sharply as the line rises (correlation -0.68 older, -0.63 next version),
which the team-split versions do not do (0.18 and 0.21). Their passing numbers move much less from one quarterback to
another than the lines do. Why has not been looked at.

## Props with no forecast
| Season | Over/under props | Team-split and standalone | Named-player | Anytime TD props | Team-split and standalone | Named-player |
|---|---|---|---|---|---|---|
| 2024 | 12,894 | 331 | 1,049 | 6,163 | 370 | 829 |
| 2025 | 11,400 | 305 | 906 | 6,962 | 1,047 | 1,541 |
| 2026 | 5,699 | 101 | 479 | 392 | 55 | 81 |

Reasons include fewer than 3 earlier games, a defensive player (anytime TD), and, in the named-player versions, a
quarterback who was not the team's main passer. So the named-player groups are not on exactly the same props.

## Not covered
- Longest reception, rush and completion: no saved lines. 2026 weeks 1-3: no saved DraftKings lines.
- 2026 weeks 14-18: no lines, play-by-play or forecasts from them were read. The player history loader reads the season's
  stat file whole and uses only earlier games.
- A call of exactly 50% is no call (43 rows).
- What the simulator was given that it would not have had before kickoff is listed in the rules.
