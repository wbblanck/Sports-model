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
