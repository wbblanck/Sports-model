# Candidates for a test on new games (edge audit, section G)

Written 2026-12-23 after version 3 of part 1 was read. **Proposal only: nothing here is recorded or bet until Will says yes, because CLAUDE.md allows no new pick record without an exception.**
All four need both conditions. None is a validated edge.

Shared rules, locked as written here:
- **Price edge:** the offered price beats the average no-vig chance of the other books on the same line under all four house-cut methods (proportional, additive, power, Shin). The bet's own book, copies of a book and exchanges'
  fees are handled as in `methodology_v1.md`. Every price of a bet comes from one moment, quotes within 15 minutes of each other. No price without a time counts.
- **Model edge:** the model's chance, fixed before kickoff and saved with its time, is above the break-even chance of the offered price.
- One bet per player, stat and game (per game and bet type for spreads), at the largest price edge. $5 flat. Nothing after kickoff.
- **Judged once**, after the last game. First measure: closing-line value (closing no-vig average of the other books, over the break-even chance, minus 1), week by week, one-sided. Second: return. Holm over the
  candidates taken forward. Interim looks are descriptive.
- **Pass:** Holm p at or below 0.05 on closing-line value AND a return above zero. Fewer than 100 bets or 10 weeks: CAN'T TELL.

| Id | Rule | Model | Why it is here | What argues against it |
|---|---|---|---|---|
| F1 | Any prop side with both edges, two or more other books on the line | average of every model (the part 1 list) | It is Will's rule itself. 2026: 239 bets, +6.4% (-8.2% to +21.0%) | 2024-25: 178 bets, -3.9% (-22.7% to +14.9%) |
| F2 | Unders with both edges | average of every model | 2024-25: 427 bets, +8.6% (-1.1% to +18.4%) | 2026: 295 bets, -0.1% (-13.3% to +13.1%). In 2024-25 good-price unders the model did not like did better |
| F3 | Spreads with both edges, three or more other books | score model: touchdowns and field goals | 2014-2026: 105 bets, +37.1% (+18.6% to +55.6%) | 10 bets since 2022, 66 of the 105 in the seasons its constants were set on, Holm 0.53 over everything tried |
| F4 | TO, Will's own rule: 5%+ over the next book, 3%+ over fair, model 3%+ | T-props-1 | Shelved in the past without being run. 2026: 26 bets, +5.2% (-36.4% to +46.8%); with 2023, 133 bets, +7.4% (-8.8% to +23.5%) | 2024-25: 57 bets, -8.5% (-31.5% to +14.6%). These counts use all 11 stats; the old rule covered passing and rushing attempts only (3 and 5 bets). About 3 bets a week at the 2026 pace, so 100 bets take about two seasons |

**How many bets are needed (80% chance of seeing it, one test at 5%).** Return: about 6,700 bets for a true +3%, 2,400 for +5%, 600 for +10% (from the week-by-week spread of the 2026 rows). Closing-line value: about 370
bets for a true +1% (from the 2026 early rows, 167 bets, range -1.8% to +0.9%). F1 and F2 would make about 22 and 27 bets a week at the 2026 pace; F3 made 105 bets in ten seasons, so it can't reach 100 bets in one season.

**What has to exist first:** prop prices of DraftKings, FanDuel and at least two more venues saved together, once a day or two before kickoff and once about 25 minutes before; game lines of four or more books saved the same way;
and the models' forecasts committed before kickoff. The present collection was built for other tests and gives a timed early price on few props.
