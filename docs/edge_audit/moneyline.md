# Moneylines for every model that forecasts a margin

Written 2026-12-24, before any result of these models on a moneyline was read, except those under "Already seen". A separate, labeled test: it changes nothing in the audit, its labels or the paper rules. Research only: no orders, no
real bets, no pick list. The audit covered spreads, totals and props and left moneylines out without saying so. Will asked for them on 2026-12-24.

## Prices (seasons 2014-2026, regular season)
- **ESPN's saved prices by sportsbook** (2014-2026) and **the Australian archive's closing prices** (Pinnacle to February 2018, then bet365 to February 2025). **None carries a time**, so two of them may not have been live together, and a good price may not
  have existed when the bet was offered.
- **Novig's order book** (2026): the last look saved before kickoff, at most 6 hours before, $100 or more of payout on both sides, fee included. A look from days earlier is not used, because DraftKings' last price would then know news Novig's did not.
- Books that copy each other count once: the audit's groups (same spread quotes), then any whose moneylines agree in 60% or more of shared games. The audit's screen on the house cut (-2% up to 10%) stays; its 35-65% chance screen does not, because it would drop every clear favorite.
- **A sportsbook price whose no-cut chance is more than 8 points from the middle of the game's sportsbooks is dropped.** It catches rows with the two teams' prices swapped (seen on about 17 games each of Caesars 2017 and SugarHouse 2019, against the game's spread). Results with them left in are shown beside.
- Games with two or more price makers: 251-272 a season in 2014-2024, 2 in 2025, 54 in 2026.
- **A tie returns the stake.** That is how the sportsbook bets are graded here; how Novig settles a tie was not found, and a Novig bet is graded the same way.

## Models
All 106 of the audit's models that forecast a margin, with the audit's own saved forecasts and its own way of turning them into chances (`edge_games.chances` at a line of 0: the chance the home team wins, given no tie). The Market Hawk models have no 2025 forecasts (their locked season). Each model blended with the
market by weights from earlier seasons is shown, not judged, because it contains the price. The audit's named pairs and "two thirds of the models" are left out.

## Rules, one bet a game
Good price: the average no-cut chance of the OTHER price makers is above the price's break-even, by the smallest of the four ways of removing the house cut. Largest price edge first. Pinnacle is a fair price, never a bet.
- **All:** good price AND the model's chance above the break-even.
- **T1:** good price AND the model sees 3% or more value (chance / break-even - 1).
- **TO:** pays 5% or more than the next best price AND the model sees 3% or more value.

## Judged
Two sets of seasons, as in the audit: **2022-2026** (the judged seasons) and **2014-2026** (weaker: settings of several models were chosen on 2016-2021 games, and the models were picked after looking at earlier results). Each has two families with their own Holm correction:
1. **Win chances:** is the model's log loss lower than that of the market's average no-cut chance, over games both cover? One-sided, week-clustered, one test a model with 100+ games over 10+ weeks.
2. **Betting:** return above zero, one-sided, week-clustered, one test per model and rule with 100+ bets over 10+ weeks.

PASS: corrected p 0.05 or less and the right sign. Fewer bets: CAN'T TELL. Otherwise NOT SHOWN. A second correction that allows for models making the same bets (random signs by week) is shown, not judged. Also shown, not judged: favorites, underdogs, home, road, the price alone, the model alone at 3%+ value.

**What it can see** (bet counts, no result): in 2022-2026 only TO reaches 100 bets for any model (39 tests); All and T1 do not, so they will read CAN'T TELL there. In 2014-2026, 262 tests; the average of all models has 389 bets under All and would need a true return of about 31% to be found 80% of the time after the correction.
Every row's figure is in the lock.

## Already seen
- Elo's win chances against the closing moneyline, 2022-2025: worse than the market (docs/elo_report.md, E4).
- Every one of these models' spread and total results, and the final scores of all these games in many earlier tests. **No season here is fresh**; a PASS is a lead for a forward record, not proof.
- The price rules and counts above were set from prices alone.

## Checks
Hand cases, a planted edge that must be found and a guessing model that must not (`tests/test_edge_ml.py`); the run needs its committed lock and refuses a second run; a fresh reviewer recomputes the verdicts.
