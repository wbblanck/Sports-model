# Edge audit, rules version 1

Written before any betting result of this audit was computed. `lock_v1.json` holds the time, the counts and the SHA-256 of this file, the code, the prices and the model chances. `scripts/edge_run.py run v1` refuses to start if any of them changed. A correction means a version 2 beside this one; version 1's results stay.

## 1. What can be bet

- **Props:** passing attempts, completions, passing yards, passing touchdowns, interceptions, rushing attempts, rushing yards, receptions, receiving yards, passing + rushing yards, rushing + receiving yards. Over or under.
- **Spreads and totals:** full game, regular season.
- **Alternate lines** are further price observations of the same bet, never extra bets. The main test uses lines with a no-vig chance of 35% to 65%. Lines from 10% to 90% outside that range are a separate test ("wide").
- **Where a bet can be placed:** every saved venue except Pinnacle (takes no US bets) and, for props, BettorEdge (its fee is not known to us). Both still count toward a fair price. Kalshi, Novig and ProphetX costs include their fees.
- Prop lines ending in .5 only. Spreads and totals may be whole numbers; a push returns the stake.

## 2. Price edge

- **Fair chance** = the plain average of the no-vig chances of the OTHER venues on the SAME line and side. The venue being bet is never part of it, nor is any model.
- **House cut** removed four ways: proportional, additive, power, Shin. On two-way prices additive and Shin give the same number whenever the two sides add to 1 or more.
- **Price edge** = fair chance minus the break-even chance of the offered price, the **smallest** of the four methods. It must be above 0.
- **Junk screen:** both sides quoted, house cut from -2% up to 10%.
- **Independent books:** at least 1 other venue; the number is saved with each bet. The stricter version needs 2 or more (props) or 3 or more (games). Books that copy each other's prices are merged first (games: 60% or more identical spread quotes, or the same company).
- **Times.** 2026 props: all quotes of a bet come from one moment, the latest before kickoff at which 3 venues (else 2) priced one line within 15 minutes. 2023-2025 props and the saved ESPN game prices carry **no times**, so two books may not have been live together. A price edge there can be a stale quote. ESPN BET prices are the last ones shown, and when Action Network saved its prices is unknown. **So price edges on 2023-2025 props and on saved ESPN game prices may use prices that did not exist when the bet was offered. They are not evidence that the bet was available.** This sentence stands beside every result before 2026.
- **Often one book.** Many fair prices rest on a single other book. The headline rows are therefore repeated with two or more, and three or more, other books, and for 2026 with prices from the last 90 minutes.
- **Better-number version (secondary, "+x"):** each other venue's nearest line is moved to the bet's line first, with a fixed shape fitted on 2019-2022 forecasts (props) or 1999-2013 closing lines (games). Rules that shop for a better line (H1, P1, S1, D1, D2) need it: their line is, by its nature, one the other books do not post. So their headline rows come from "+x"; every other headline row comes from the plain version. Both are shown for all. This was settled on bet counts, before any result.

## 3. Model edge

- **Model edge** = the model's chance minus the break-even chance of the price actually offered. It must be above 0.
- Point forecasts become chances as `model_inventory.psv` says: the spread of outcomes comes only from the model's misses in earlier seasons. No projection is used as a chance.
- Every model is fitted on seasons before the one it is asked about. The flags in the inventory (recorded weather, closing line as an input, the actual starting quarterback, the game-day active list) are repeated beside the results.
- **Independence.** The props mix and every "+ market" blend contain the price itself, so their BOTH rows do not meet Will's second condition in full. The P1 projection and the player simulator use the game's closing spread and total, though not the prop's price. The results carry this note, and headline rows that rest on these models have a second row with the average of the 42 models, which use neither.
- **Small leaks kept as they are, and named.** The P1 projection scales a player's opponent and his team's expected points by averages over all seasons loaded, later games included. Recorded weather stands in for a forecast in several Market Hawk models. Engine A-1.0 is told which players were active, which is known about 90 minutes before kickoff; its bets are split by time to kickoff. XGBoost margin is asked only about 2022 on, after its training seasons. The props mix is asked only about 2025 on, after the season its weights were fitted on.
- **Calibration** is reported for every model (slope, hit rate by range, log loss beside the market's). It is not a gate, because Will asked for every model. A second version of each model, blended with the market using weights from earlier seasons only, is the calibrated version; it exists from the second season on.
- **Engines and prices:** CLAUDE.md allows engine prices to be tested only on new games, with one exception. Will's specification asks for the engines on past prices, so they are tested here, labeled as past data; nothing learned is carried into an engine.
- **Combining models:** the plain average of the 42 quick models and of every model (log-odds), "two thirds of the models see an edge", and named pairs that must both see one. No other mixes are tried.
- **Two parts, one set of rules.** Part 1 tests the models with chances on file at the lock. The slow ones (props: T-props-1, T-props-2, TabICLv2, tabpfn_v2, tft_v1 and the blends c1, c2, c3, c6, r_tft, r_lgbm_tft; games: tabpfn_v2, tft_v1, their "line", "qb" and "both" versions, and the blends that use them) take hours to compute. Part 2 runs them under this same file and part 1's lock as soon as their chances exist, whatever part 1 shows; `lock_v1p2.json` adds the fingerprints of their code and chances. The corrections for many tests are then worked out again over both parts together. The averages and "two thirds of the models" stay as built in part 1. Headline rows that name a slow model are filled by part 2.
- A model without a chance for a prop has no BOTH or MODEL ONLY bet there. It is counted, not filled in.

## 4. The four groups

Inside the offers each old rule allows, one bet per player, stat and game (per game and market for spreads and totals):

| Group | Offers allowed | If several |
|---|---|---|
| BOTH | price edge above 0 and model edge above 0 | largest price edge |
| PRICE ONLY | price edge above 0, no model asked | largest price edge |
| MODEL ONLY | model edge above 0, price edge not asked | largest model edge |
| NEITHER | nothing asked | a side picked by a coin (a hash of the game and player), at the line most venues post |

The groups overlap on purpose: PRICE ONLY and MODEL ONLY do not exclude the bets that also qualify for BOTH, because neither old way of betting looked at the other condition. "Does the model add anything" (section 6) compares bets that do not overlap.

The old rule is kept as it was: the books its "books differ" was written on (DraftKings, FanDuel, BetRivers, BetMGM; bet365 in 2023, where two of those are missing), its stats, its largest allowed gap between lines (15% for H1; 30% for R1 to R3, P1, D1, D2), DraftKings' own price for S1, P1 and D1, and the quarterback exclusion of the teammate rule. The two conditions are added to it, never written back into it. **Known differences:** where an old rule judged a price against the median of two or more other books, this audit uses the average, as Will's specification says (M2, O1 and TO still need two; K takes one). S1, P1 and D1 also have a version that may take any venue posting DraftKings' line. 2023 props come from three books only. E1 asks for $20 on offer at Kalshi; the saved table only guarantees $5 on both sides, so its rows are a slightly looser rule. The screener ranks only props another book also priced. (Last two sentences: version 3.)
 Ties go to more venues, then line, venue and side in order. Every bet is $5 (one unit). Voids (no snap and no stat line) return the stake and leave the counts; pushes stay in the count.

**The same strategy at other thresholds** (fixed grid, reported, never used to pick): price edge above 0, 1, 2, 3 points by model edge above 0, 2, 3, 5 points.

## 5. Which games

| Data | Role |
|---|---|
| Props 2023 | Development: engines and several models were tuned on 2022-2023 |
| Props 2024-2025 | Already examined many times |
| Props 2026 weeks 5-15 | Extra validation. Partly examined: D1, D2, E1, E2, K, Mo and the paper records are running on it |
| Spreads and totals 2014-2021 | Development for the Sports-model ratings (settings from 2016-2021), walking forward for Market Hawk |
| Spreads and totals 2022-2024 | Already examined |
| Spreads and totals 2025-2026 | 7 to 85 games a season with two priced books on file |
| Props and games from 2026 week 16, and 2027 | Unseen. Only these can validate |

**What the label is based on.** The main numbers and the label use only seasons the models were not built on: 2024-2025 for past props, 2022-2026 for spreads and totals. Every result also shows all its seasons, with the label they would give, in columns starting `all_`. The later label is weaker evidence, because models and rules were chosen while looking at some of those years. 2022-2026 has few good-priced spreads and totals, so the main label there will often be CAN'T TELL; the all-seasons one is then the most the data can say.

Market Hawk's game models are not asked about 2025, their locked season. No running locked test (D1, D2, E1, E2, K, Mo, N1, Test M) is changed or judged by this audit.

## 6. Statistics and labels

- Return on money staked, with a 95% interval from week-clustered errors and another from resampling weeks (10,000 draws).
- **Many tests:** every BOTH row with enough bets in a universe is one family. Raw p, Holm, false discovery rate and Romano-Wolf (sign-flipped weeks) are all shown, for the judged seasons and for all seasons. The rows of `headline_rows.psv` are a second, much smaller family with their own Holm correction.
- **Luck check:** 200 make-believe seasons in which every price is exactly fair, with the overlap between strategies kept, show how many rows would be called promising by luck. That number is printed beside the count of promising rows. One draw per player and game moves all his stats together.
- **Does the model add anything?** Among good-priced bets, the return where the model likes the side minus the return where it does not.
- **Stability:** by season, market, side, venue, edge range; without the five biggest wins, the best market, the best season, the best player.
- **Closing-line value:** 2026 props only. A separate version bets at the first moment two venues price a line and compares with the average fair price at the last moment, 30 minutes or more later. Not possible for 2023-2025 props or saved game prices (no times).

Labels, for any set of bets:

| Label | Rule |
|---|---|
| CAN'T TELL — INSUFFICIENT EVIDENCE | under 100 bets or under 10 weeks |
| Negative evidence | the whole 95% interval is below zero |
| Promising | return above zero, one-sided p 0.10 or less before correction, and still ahead without the five biggest wins, without the best market, and in all but one season of 30+ bets |
| Inconclusive | everything else |
| Validated candidate | cannot be given by this audit's past data; only by a locked forward test |
| Unusable | the data to judge it does not exist (reason in the inventory) |

One row per strategy speaks for it, chosen before results in `headline_rows.psv`: the model its rule named, or the average of every model if it named none. All its other models are shown too.

The label comes from the "old" props or the games universe, except for rules that need a venue saved only in 2026 (their rows say 2026).

**Step 2.** Rows that are Promising on past props (judged seasons) are read once on 2026 weeks 5-15 with the same rule, Holm across the rows taken forward. Passing there is support, not validation.

**What the sample can see.** `counts_*.csv` gives the number of bets of every row. With one-unit bets near even money, the standard error of the return is about 1 / square root of the number of bets, so 100 bets can show only a return of about 16% (one-sided 5%), 1,000 bets about 5%, 5,000 bets about 2.3%.

## 7. Settlement

Props settle on nflverse official statistics as the repo's trackers do: a player with an offensive snap and no stat line gets 0; no snap means void. Spreads and totals settle on the final score with overtime.

## 8. What cannot be tested, and what is only partly tested

- **No second price:** opening-line rules (G02, S52), 2024-25 ladders (S10), anytime touchdown and longest plays (S02, part of S37), teasers (G14: price half), pool picks (C01 to C04), pick'em apps (S50), halftime (G15).
- **Partly:** C1 (rain from the game report and recorded wind stand in for the forecast), K1 (closing instead of opening number), line-shopping at seven venues (G20, G21: the 2026 books' prices are encrypted outside this repo), Market Hawk's rebuilt models in 2026 (the archived day-ahead weather is not in the repo), the props mix (only at DraftKings' line).
- **Missing evidence:** a 15-book prop file with times for 2023-2025 that Will approved for private use; its page is gone.
- **Player simulators** give no chance to a player who played without a stat line, a small bias against unders.

## 9. Reproduce

`scripts/edge_quotes.py`, `edge_chances.py`, `edge_game_ridge.py`, `edge_slow.py`, `edge_sims.py`, `edge_frame.py`, `edge_game_quotes.py`, `edge_game_frame.py`, `edge_game_models.py`, `edge_games.py`, then `edge_run.py count | lock | run`. Collected prices, bets and per-line chances stay out of the public repo (terms of the sources); totals are committed in `data/backtests/edge_audit/`. Known-answer tests: `tests/test_edge_audit.py`.
