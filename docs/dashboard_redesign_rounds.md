# Dashboard redesign, round by round

Each round is one commit. A round replaces the best version only if it wins on these five questions, asked of the
screenshots at 1440 and 390 px in both themes, and loses on none of them.

1. Can you tell in five seconds what is open, at what price, and how well it has done?
2. Is the most important thing the largest thing?
3. Would you recognise the page with the name covered?
4. Can it be read on a phone, one-handed?
5. Is every number labelled, dated and no stronger than its evidence?

| Round | What changed | Kept? |
|---|---|---|
| 0 | The page as it was (`classic.html`) | Baseline |
| 1 | Every tab rebuilt on one vertical line; "This week" page; side rail, phone switcher, drawer, search | Yes, beats the original on 1 to 4 and ties on 5 |
| 2 | Plain figures, labels moved clear of markers, spread record measured from the line, shorter phone header | Yes |
| 3 | Record panel on a dark ground; key-number tags moved under the bar; thin samples shown by outline, not fading; a range bound near zero keeps its decimal | Yes, stronger on 2 and 3 |
| 4 | "This week" opens with every open prop as a dot, placed by its weaker check | Yes, stronger on 1, 2 and 3 |
| 5 | Tests for every tab, link and label; repeated ids and "@" matchups fixed | Yes |
| 6 | The 20-point check: five reviewers, about 40 defects, one pass of fixes (list below) | Yes |
| 7 | On a phone the first bet starts on the first screen: shorter intro, and the key moves under the list | Yes, stronger on 1 and 4 |

| 8 | Engine, Agreement, Prop types, Trends and TabPFN open with their main finding on the dark panel, caveats inside it. TabPFN says which week it covers | Yes, stronger on 1, 2 and 3 |
| 9 | Phone tables stack into a name and labelled figures. Only the by-prop heat map still scrolls sideways | Yes, stronger on 4 |
| 10 | Long lists show their first rows and a button for the rest; Props mix can be filtered to one game. Props mix on a phone went from 15,852 to about 9,000 px, Outliers from 5,058 to about 3,200 | Yes, stronger on 1 and 4 |
| 11 | Marks grow as they scroll into view, not only at the top. Changing page slides the menu marker and carries the dark panel over | Yes, stronger on 3 |
| 12 | Four or more lines become one small chart each on a shared scale. Venues are grey in every chart, as the market is elsewhere. Dot labels avoid other dots | Yes, stronger on 1 and 5 |
| 13 | New direction after Will compared it with his Bonsai ATS dashboard, which shows the football itself. Night field, yellow first-down line on turf, team tiles, scoreboard type. "This week" opens with the next kickoff and its countdown; "Player props" has a wall of every pick, each stat climbing to its line play by play, and a replay of the week | On "This week" and "Player props" only, Will: "needs to look way better". The other nine tabs take the colors and type |
| 14 | A trading screen, drawn outside the repo first (designs 1 to 5) and approved by Will on 2026-12-23. "This week" is a board of open sides with price, move and edge, a heat map, every sportsbook's price, a page per game and a page per pick with price history and Novig's resting orders. "Player props" is the record against what the model expected, results by week and the replay. Player photos and sportsbook marks at Will's request | Yes, chosen by Will. The other nine pages share its colors, type and menu until each is rebuilt |
| 15 | Spreads (round 1 of the nine pages): the trading look, the open game beside the list, units by label | Yes |
| 16 | Spreads: every row draws the gap from our number to the best line, with 3 and 7 marked. Four ways to sort | Yes |
| 17 | Spreads: results week by week; the list keeps its place when it changes | Yes |
| 18 | The other eight pages rebuilt from one set of pieces: a main figure, bars with their 95% range, player rows with photo and sportsbook mark, tables that sort, filters kept in the address, charts with square marks | Yes |
| 18a | First try of round 18: every row on one line at any width. Names were cut to six letters at 1,180 px | No, replaced by rows that follow their panel's width |
| 18b | Chart names written on the lines | No, they ran into the lines; a legend above instead |
| 19 | Pick details in the same colors with the player's photo; a whole record row opens its page; every page readable without scripts; 34 more player photos; a third of the old styles removed | Yes |
| 20 | Outliers says what each number counts and can show only sides with a closing price; Engine shows one engine at a time; a tracker's name in the Prop types map opens its props; the order of Spreads is in the address; dashed yellow lines darker in the day theme | Yes |
| 21 | After an independent review (all nine pages scored above the original, six faults to fix): chart legends match their lines, an arrowhead where a range runs past the scale, the Prop types map fits a 1,440 px screen and says when it scrolls, names and quarterback news no longer cut off, the market's line named on a spread, a visible key and knots on Weather totals. Spreads shows its season beside the open game | Yes |
| 22 | After a second review (the six faults confirmed fixed, two new ones found): the Spreads season chart is drawn again when another game opens, the Props mix filters are wide enough for every choice, bars name whose they are, wide tables fade at the edge | Yes |
| 23 | After a third review by hand (two more faults): chart notes put each line on its own row, Trends charts follow the week range in a shared link, Back closes an open pick, the order of Spreads stays in the address with a game open, team marks in Results sit under their week | Yes |
| 24 | Fault found in round 23 by the reviewer: closing a pick jumped the list to the top. The list now stays where it was | Yes |
| 25 | The bar in a pick's details shows on phones too (it was hidden there in the original as well), names on This week are no longer cut off on a laptop, Back closes details on This week, Player props and Spreads | Yes |
| 26 | New page, Backtests: the 2026 backtests beside 2024-25 and the four paper rules, listed by name and not sortable. Search button on the nine pages under More on phones. Team marks run through svgo, so the page is 351 KB zipped instead of 393 | Yes |
| 27 | Trends: "Do bigger edges win more?", asked for by Will. Every graded pick of the props mix and of Spreads is a square on a histogram of its edge; a dragged range moves to the weeks and the record counts only that range | Yes |
| 28 | Liquid Glass, asked for by Will, on what floats above the page: the menu, search, notes and the handles of the drag chart. Solid for readers who ask for less transparency | Yes |
| 29 | Backtests by bet type, asked for by Will: ten prop types, spreads, totals and moneylines, each with the average of every model on its row and every model inside. Listed by name, never by result | Yes |
| 30 | The stadium, picked by Will from three heroes (a football, a stadium, a call sheet), on top of This week: every graded Props mix pick is a seat. Its lettering, night blue and yellow replace the old type and grey on every page. The page is about 30 KB lighter | Yes |
| 31 | The charts in the rows, asked for by Will: every record, price gap and forecast range is a strip of field. The yellow line is the line to beat, the ball is where it stands, the first-down chain is the 95% range. A TabPFN forecast is 20 balls, each 1 of 20 equally likely results | No, replaced by round 34 |
| 32 | The big charts, asked for by Will: the 65 models as X, O and triangle with the average as the ball, and the season lines as routes. White, orange and blue on dark grass, the same in day and night | No, replaced by round 34 |
| 33 | New page, All models, asked for by Will: every model that forecast week 16's player props, 35 of 47 from Market Hawk, with each one's own number for each player. Forecasts only: no price, no side | Yes |
| 34 | Will: the field charts are "more hard to understand". Every one redrawn on a plain ground around the one question it answers: bands split at break-even, price against model in figures, the shape of a forecast, corners that say what they mean, lines named at their end, wins up and losses down | Yes, stronger on 1, 4 and 5 |
| 35 | Will: the boxes on All models are "hard to understand" and "smushed". Each model is now one square, piled up where models agree, on the player's own scale | Yes, stronger on 1 and 4 |
| 36 | Will: "Don't I have more models? How is this every combination?" The Agreement list is now named for the five trackers it covers, and the audit's groups of models that must all like a side sit under it | Yes, stronger on 5 |
| 37 | Will: "Yes" to tracking live how many of the 47 models agree. Agreement shows that paper record by group once games are graded, and the count beside each side the trackers already share | Yes, stronger on 5 |
| 38 | Will: "D1 and D2, player props, prop mix should be added to the agreement". Rule S1, D1 and D2 join the five trackers on the page (never in the locked test), rows show only the trackers that flagged them, and a new panel splits each of the three into with company and alone | Yes, stronger on 5 |
| 39 | Will: "Yeah lets have its own tab" for the simulator, then "Yes I want a v2". A Simulator page under More: how far it has missed beside the closing line, this week's forecast from both versions, Props mix version 2's picks and the check run before it. No betting line is shown beside a forecast | Waiting on him |
| 40 | This week rebuilt from the mockup Will chose ("1 Games", 2026-12-24): one block a game with the line and ours, the chosen game and its sides beside it, one pick in the same place. The list "Board" went; All prices now carries its move and its sort by move. The stadium moved to Props mix. Every page: six text sizes, spacing in steps, one set of colors, yellow only for what has to be beaten. Text contrast measured on 26 pages and states, dark and light, 1440 and 390 wide | Merged 2026-12-24 (#90) |
| 41 | Will: "I want the simulator to look like an old school retro football game. I click play and it runs a short simulation of the game". A pixel football game at the top of Simulator replays one of 20 whole games the simulator played for each matchup, scoring plays in full and the rest at speed, then a final by quarter. Sound is off until asked for; reduced motion shows stills | Waiting on him |
| 42 | Will: "I want to see the end game score box with all the player stats on the simulator". The games were simulated again with the simulator's player layer on, so every throw and run belongs to a player. When a game ends, both teams' passing, rushing, receiving and kicking lines open under the screen, and the play captions name the players | Waiting on him |

Tried and dropped along the way: section headings above the round 8 panels (they pushed the finding off a phone's first screen), one label above every
figure in long phone tables (twice as long to scroll), and a cross-fade between pages (two pages of text overlapped for a moment).

## What the 20-point check changed
- **Words.** Caveats that the first rounds had dropped are back: "none is a recommendation" on every page, "descriptive, no verdict yet" on weather, the
  in-sample warning on Agreement, and what model EV and market EV are not. "Good to" became "both hold to", and the axis says "above what the price needs".
- **Numbers.** Test M shows the engine minus DraftKings again, as the old page did. The interim week range for S1 was not repeatable because the weeks
  were drawn in no fixed order (`dashboard.week_ci`); they are now sorted.
- **Phone.** Badges, filters and the opening panel wrap instead of overlapping when text is enlarged. Wide tables say that they scroll.
- **Behaviour.** Back closes an open pick. Search finds team codes and names typed without punctuation. A dead pick link says so. Chart dots work with Space
  and can be linked. A reversed week range corrects itself. Filters that match nothing offer "Clear filters".
- **Contrast.** Ranges, unlit progress segments and heat-map notes are darker.
