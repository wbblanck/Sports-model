# Which tests bet only when the price was good AND a model liked the side? (inventory, 2026-12-23)

Will, 2026-12-23: "review everything you've tested or dismissed to correct that oversight." This is part 1, the list. No result was computed for it: every number is copied from the named report.
Each rule was read in its own file, not inferred from its title. "Not fair" means the idea was dropped, or called a fail, on a test that did not ask the question.

- **BOTH**: the price had to be good against other books, and a model had to like the side.
- **PRICE**: only the price, or a gap between books, decided.
- **MODEL**: only the model decided. It was compared with the one price being bet, never with a second book.
- **NEITHER**: some other rule decided.
- **FORECAST**: no bets. It asked whether a forecast got more accurate.

## The combined test that was written and never run
`docs/props_tabpfn_price_preregistration.md` (2026-12-04) holds rule **TO**: a price 5%+ better than the next book and 3%+ better than the market's fair price, **and** the model also sees 3%+ (the file calls it "Will's idea").
The same file allowed it to run only if TabPFN first beat DraftKings' line on its own, or added to it in a blend. A model can be worse than the line overall and still help choose among good prices, so that gate could shelve the idea without testing it. No result for TO is on file.
Its planned look-back (outlier sides split by what the model said, "outlier cross-tab") is not in the phase 1 report either.

## Player props
| Test | Actual rule | Type | Result on file | Dropped? Was that fair? |
|---|---|---|---|---|
| 2024 exploration: every under; anytime-TD yes | every quote | NEITHER | unders -2.1%; TD yes lost at every price | Dropped. Not fair to a filtered version |
| H1 (2025) | under at the highest line when books differ | PRICE | 3,198 bets, +2.3% (-0.2 to +4.8) | "FAIL". Not fair: no model |
| R1, R2, R3 (2026) | H1 plus 3+ books; under below -120; high line at BetRivers or BetMGM | PRICE | 2025: +4.5%, +7.3%, +7.1%. 2026: 0 bets, source went empty | Dropped for lack of prices. No model |
| Projection by gap to the line (2024-25) | projection x% from DraftKings' line | MODEL | lost at every under cutoff in 2025 | Dropped. No price condition |
| **P1** | DraftKings has the highest line, and it is 10%+ above the projection | **BOTH** | 2025: 453 bets, +5.9% (-2.6 to +15.0) | Stopped in 2026 for lack of prices. Lives on as D1 |
| Prop simulator by gap | simulator 5+ points from DraftKings | MODEL | 2025: overs -6.1%, unders +0.1% | "Nothing to take forward". No price condition |
| Milestone ladders | simulator 5+ points above the price | MODEL | 2025: -32.8% on 13,484 | Dropped. DraftKings is nearly the only book saved, so no second price |
| **S1** | books differ, projection, simulator and DraftKings' own lean all agree | **BOTH** | 2025: 61 bets, +5.2% (-16.3 to +26.9) | Live, few picks |
| S1 variants V2-V13 | subsets of S1's four signals | some BOTH, some MODEL | V7 2025: 403 bets, +2.7% (-10.6 to +17.9) | "fail" on ranges this wide means can't tell |
| **D1** (2026 wk 9-18) | DraftKings' line above FanDuel's, and 10%+ above the projection | **BOTH** | 158 bets, +2.9% (-18.2 to +23.1) | Locked, running |
| D2 | under at the higher line, priced below -120 | PRICE | 47 bets, +13.9% (-8.1 to +36.0) | Locked, running. No model |
| E1 | Kalshi's fair chance 3+ points above DraftKings' | PRICE | 264 bets, +5.4% (+0.2 to +14.0) | Locked, running. No model |
| E2 | same with BettorEdge | PRICE | 228 bets, +4.8% (-5.1 to +18.4) | Locked, running. No model |
| ProphetX version of E1 | same with ProphetX, explored wk 5-8 | PRICE | 250 bets, +2.3% (-15.6 to +18.4) | Dropped. No model |
| Market EV M1, M2 (2025) | best book better than the others' fair price by 0%, 3% | PRICE | 211 bets +4.2% (-10.1 to +16.2); 67 bets +19.6% (-14.1 to +53.2) | "fail". Not fair: no model, wide ranges |
| Props mix 55%+ sides | mix of DraftKings and simulator says 55%+ | MODEL | 2025: 2,122 bets, -0.3%. 2026: 542-359, +0.7% at DraftKings, +3.7% at best price | Live |
| **K** (2026 wk 11-18) | mix 55%+ **and** price beats the other venues' fair price | **BOTH** | wk 11-12: 31 bets, -6.4% | Locked, running |
| Mo | mix 55%+ and mix chance above the best price | MODEL | wk 11-12: 122 bets, +9.7% | Locked, running |
| Engine A-1.0 paper bets | engine 3+ points above Novig's cost | MODEL | wk 11+13, all lines: 2,667-2,975, -1.1% (-9.0 to +7.5) | Running. No second book |
| Engine B-1.1 paper bets | same | MODEL | 1,713-2,055, -1.7% (-11.9 to +9.5) | Running. No second book |
| B-1.2 and T-props-2 paper bets; event-market paper bets | same | MODEL | running | No second book |
| Engines on new markets (Test N side look) | engine 3+ points above DraftKings, 2024-25 | MODEL | anytime TD -12.9%; passing TDs -0.3%; INTs -7.8%; pass+rush -6.0%; rush+rec -7.0% (Engine A) | Dropped as "no positive return". No price condition |
| Test M | engine chance against DraftKings' chance, every prop | FORECAST | interim: both engines worse | Says nothing about chosen bets |
| T-props-1, T-props-2, B-1.2 against the line (phase 1) | same | FORECAST | worse than DraftKings | Used as the gate that kept TO from running. Not fair |
| Anchored test A | does the model add to DraftKings' line | FORECAST | adds nothing measurable | Same gate |
| Rules T1, O1 | model 3%+; outlier price only | MODEL, PRICE | never run | Shelved with TO |
| **TO** | outlier price **and** model 3%+ | **BOTH** | **never run** | Not fair |
| 42 models added to the line | does each add to DraftKings' line, every prop | FORECAST | none shown | Says nothing about chosen bets |
| Its money replay | blend 3%+ above DraftKings' price | MODEL | A-1.0 +3.4%, average of 42 -1.1% | No second book |
| 42 models against simple baselines | accuracy | FORECAST | 469 pass, 17 worse, 175 not shown | Not a betting test |
| Outliers tracker | best price 5%+ over next, 3%+ over Pinnacle | PRICE | running | No model |
| Agreement tracker | records which sources flagged a side | **BOTH** when the outliers flag joins a model | A+B+outlier 13-7, +38.3% on 20; A+outlier -26.0% on 28; B+outlier -52.2% on 13 | Record only. Small samples |
| N1 | Novig's price against DraftKings' | PRICE | judged after 2027 | Locked. No model |
| Fair-price flags (first, rerun, trades) | Novig 3%+ better than the books' fair price | PRICE | 14 flags 5-9; 71 flags 31-40 | I advised against it. Not fair: model step dropped |
| Maker offers | offer on nearly every prop, 2, 3, 5 cents better than fair | PRICE | 2 cents: -2.03 cents (-4.29 to +0.27) | Not fair: no model |
| All Novig makers | every matched bet | NEITHER | +0.71 cents (-0.57 to +1.92) | Not a strategy |
| Polymarket, Novig, ProphetX price comparisons | which venue is cheaper | PRICE | no rule | Facts, not tests |
| PrizePicks, Underdog, Sleeper check; Underdog line-gap plan | app's line better than the books' by 5%+ | PRICE | plan never merged | No model |
| Teammate absence | overs for players whose teammate is out | NEITHER | plan only | No model, no second price |
| ESPN BET openers | projection 5-30% from the opening line | MODEL | 2025: lost at every cutoff | Dropped. No second book |
| RotoBot, Sharp Opportunities board | outside lists | NEITHER | small samples | Not our rule |

### Props forecast work (no bets, so never a verdict on betting)
Test S for Engines A-1.0, B-1.0, B-1.1, B-1.2; Test N and N2; TabPFN T-props-1 and T-props-2; TabICLv2; CatBoost; ridge (R-props-1); game forecasts added to Engine B (B-G); QB change, snap trend, Next Gen Stats and wind signals;
injury redistribution; vacated roles; pass-rush pressure; FTN flags; interception repeatability; tuned memory; recalibration (two tests); level calibration; 12 play-by-play columns; opponent matchup; game simulator player layer; starter-only QB list.
Several were dropped for small accuracy gains. None was tried as "good price and this model likes it".

## Spreads, totals and game lines
| Test | Actual rule | Type | Result on file | Dropped? Was that fair? |
|---|---|---|---|---|
| ATS rating at the close (T2) | rating 1.5+ from the close | MODEL | 633 bets, -9.9% (-17.8 to -2.4) | Dropped at the close. No better-than-market price |
| ATS rating at the opener, 2008-15 and 2022-24 | rating 1.5+ from the opener | MODEL | +1.8% (-4.7 to +7.9); +2.0% (-7.2 to +11.0) | "FAIL" on wide ranges means can't tell |
| K1 | rating's side at a soft opener across 3 or 7 | MODEL | 2025: 70 bets, -20.9% | Open until after 2026. The key number is measured from our own fair line |
| Eight opener rules | rating, key numbers, price, dog, favorite | mostly MODEL | -5.9% to +2.2% | Seven dropped |
| ATS hybrid | line moved 1.5+ and the rating agrees, bet at the close | MODEL | 796 bets, -2.5% (-10.0 to +5.2) | Dropped. The good price was already gone |
| **ATS live tracker, "Bet Now"** | rating gap 1+, key number, best number at least as good as the sharp line | **BOTH** | 0 graded bets in the evidence readout | Live |
| Elo at the close; at the opener | Elo 1.5+ from the line | MODEL | close -7.8%; opener 2007-15: 1,324 bets, +3.1% (-2.0 to +8.0) | Opener called fail. Wide range |
| Elo + QB, Kalman, ridge, market-start Elo, blends, score models, key-number model | accuracy | FORECAST | mixed | Not betting tests |
| XGBoost at the close | 1.5+ from the close | MODEL | 608 bets, -9.3% (-15.9 to -2.7) | Dropped. No price condition |
| Game simulator spreads (G2, G3) | 1.5+ from the close; from the opener | MODEL | close -4.7% (-12.8 to +3.7); opener 2026: 129 bets, -5.1% (-23.7 to +15.2) | Dropped. No price condition |
| Game simulator totals | 1.5+ from the close | MODEL | 611 bets, -7.8% (-13.9 to -2.3) | Dropped. No price condition |
| Second closing line | same rule at another close | MODEL | spread -5.7% vs -5.0%; total -6.5% vs -5.0% | A better number helped totals, still no price condition |
| Move predictors A, B (2007-21), and the selective versions | rating's side at the opener | MODEL | 51.7% each | Dropped. No second price |
| Teasers | every leg through 3 and 7 | NEITHER | 76.1% against 73.85% needed | No model |
| Halftime trailer; second-half regression | trailer; regression against the line | NEITHER; MODEL | 49.3%; 51.3% | No second price |
| Wind unders 8-15 knots | wind forecast | NEITHER | 2000-14: 54.5%; live 10-3 | No model, no price condition |
| Wind and/or rain C1 | 15+ mph or 1.0+ mm | NEITHER | running | Same |
| Market Hawk: every model at the close, combinations, blends, top five | model's side of every game | MODEL | 2015-24, rows read: -3.0% to +0.6%; 2026 totals -8.9% to -14.9% for four models listed | No selection by price |
| Market Hawk: opener totals against Pinnacle | model's side at the opener | MODEL | expected return -3.5% | Dropped. No price condition |
| Market Hawk: segment search, repeat signal, absences, backup QB, weather, matchups | patterns or accuracy | NEITHER or FORECAST | nothing survived | No price condition |
| nfelo-family tests (18) | forecast terms for the simulator and Elo | FORECAST | 7 of 70 statistics rejected jointly | One of them (second close) is above |

## CBS pool work (NFL_ATS)
The pool gives one line and requires a pick on every game, so "skip it unless the price is good" does not apply. The live pick is PRICE: the side the market moved toward since the pool line was set.
The hybrid is PRICE for moves of 1+ point and MODEL otherwise. "v1 where price agrees" is the nearest to BOTH: 157-136 on 2020-24. The rest are FORECAST or pattern tests: four projections, adaptive, pace and penalties, efficiency, players,
turnover luck, patterns, mining (7,814 rules), settings search (1,740), key numbers, tie-break rules, Pinnacle as the market line. A selective version would only matter for choosing real-money bets, which is a separate question.

## What the list shows
1. The rules that did ask for both: P1, S1 and its variants that keep the books-differ signal, D1, K, the ATS "Bet Now" label, and the agreement records where an outlier joins a model.
2. They used only three model families: the projection, the simulator (alone or in the mix) and the spread rating. Engines and TabPFN appear only in the after-the-fact agreement records.
3. No rule tested Engine A-1.0, B-1.1, B-1.2, TabPFN or the 42 models on props whose price was good against other books.
4. Several results with ranges too wide to judge were called "fail" when the honest word was "can't tell".

## What can be retested, before any count of bets
| Data | Good price from | Models with pre-game chances |
|---|---|---|
| Props 2025 (Action Network) | DraftKings, FanDuel, BetRivers, BetMGM: 6,935 of 11,611 DraftKings props also have a second book | 42 saved models and their average, projections, mix, simulators |
| Props 2024 | 572 of 13,268 DraftKings props have a second book, nearly all one week | same, very thin |
| Props 2026 wk 5-15 | DraftKings, FanDuel, Kalshi, BettorEdge, Novig, ProphetX, Pinnacle in places | mix; Engines A and B-1.1 wk 11-14; TabPFN wk 13-15; B-1.2 and T-props-2 wk 14; B-1.2 can be rebuilt |
| Maker offers 2026 | same | same |
| Spreads and totals 2014-2024 | one named book's opener and close, plus a second archive that does not name its book | rating, Elo, simulator, Market Hawk models |
| Spreads and totals 2026 | several books and exchanges saved live | same |

Cannot be retested here: 2008-13 openers (book not named), longest reception, rush and completion for 2024-25 (no saved lines), ladders (one book), 2026 props before week 5 (the saved Action Network file for 2026 has no rows).

## Limits of this list
Thread conversations before the repositories were not all searched. The Market Hawk research branch was not read. Interim numbers from running tests are descriptive, and those tests stay as locked. This list has not had its fresh review yet.
