# Dashboard design rules

Everything on the dashboard follows this file. The color values are CSS variables at the top of `src/nflbet/site/assets/field.css`, which loads after `site.css`; the pieces
are functions in `src/nflbet/site/parts.py`.

## The idea: one line
Every bet, tracker and test on this site asks the same question: is it better or worse than break-even? So one vertical line sits at the same place
on every page, 40% across the track. It is always the point where losing turns into winning: what the price needs, the closing number, our own number
for a game, zero return. Right of the line is better, left is worse, and both sides use the same scale.
- **Filled blue bar, right of the line:** the model has the side above what the price needs.
- **Hollow bar, left of the line:** below it.
- **Hollow ring:** the market's chance with the vig removed.
- **Dot with a range:** a return and its 95% range. Grey range = it still touches the line. Blue = all of it is right of the line. Red = all of it is left.
- **TabPFN has no line.** It makes forecasts, not bets, so its page draws ranges only. A test checks this.

## The look: a field at night
From round 13 the page takes its look from football. The bet's number is the **yellow first-down line on a strip of turf**, the lit turf is the side that wins
the bet, and balls mark where games ended. "This week" and "Player props" are built this way (`field.py`, `assets/field.css`). The other nine tabs share its
colors and type but still use the vertical-line charts above.
- **Strip of turf** (`field.strip`): an open side. Zero on the left, the prop's line in yellow, the last five games as balls. A dull ball is a game that would have lost.
- **Climb** (`field.climb`): a finished side. The stat after every play that moved it. It is drawn only when the plays add up to exactly the graded result.
- **Replay**: runs all of a week's climbs on the clock times nflverse records. Yards can go back down, so a yardage prop is settled at the end of its game, a count when it passes its line.
- **Wall** (`field.wall_of`): every graded pick as its team's tile. Lit won; grey with a stroke through it lost.
- A team tile says which team, nothing else. If the team is not on record it is left blank, never guessed.

## Color
| Role | Night (default) | Day | Used for |
|---|---|---|---|
| ground / sheet | `#090c0a` / `#121713` | `#eceee8` / `#ffffff` | page, and anything holding data |
| ink / soft | `#f3f1e6` / `#a3ada4` | `#10150f` / `#4e584f` | text, the pressed state |
| line | `#ffd60a` | `#ffd60a` on turf, `#c99700` elsewhere | the number to beat, the countdown, the main button |
| turf | `#1c5a35`, dark `#0f2a1b` | same | the side that wins, the side that loses |
| model | `#7f9bff` | `#1746e0` | the model's view in the vertical-line charts |
| ring | `#909b93` | `#66706a` | the market |
| loss | `#ff8474` | `#bb3326` | a lost pick, always with ✗ or a stroke |
| warn | `#ffd27a` on `#3d2f0c` | `#7a4d00` on `#ffe7ae` | "Unvalidated", news against a pick |

Color always means something and is never the only signal. Team colors appear only inside team tiles. No color per tracker.

## Type
Two families, both embedded and under the OFL. **Saira Extra Condensed** ExtraBold for names, records and any number meant to be read from across a room.
**Mona Sans** (embedded as "Line Sans") for everything that is read as a sentence. Main sizes: 210 season record, 72 page, 42 section, 27 to 30 names and prices,
16 reading, 14 to 15 supporting. Nothing under 12. No all-caps, no letter-spaced labels, no monospaced type.

## Space and shape
Main steps are 4, 8, 12, 16, 24, 32 and 56; a control may sit 2 px off a step to line up its text. Data sheets have 8 to 10 px corners, controls 6. Hairlines separate rows; only a menu floats, so only a menu has a shadow.

## Tables, lists and lines
On a phone a table row stacks into its name and labelled figures (`parts.table`); a few short columns that are read down stay a table (`tight`). A list over about
30 rows shows the first ones and a "Show all" button (`data-cap`), and a filter shows every match up to that number. Up to three lines share a chart; four or
more get one small chart each on the same scale. Venues are always grey.

## Controls
Buttons and selects are 40 px or taller, 44 on a phone. Every one has hover, pressed, focus and (where it can be off) disabled states.
One solid button per page: "Refresh now". A whole pick row is a button and opens the same details panel everywhere.

## Motion
Marks grow out of the line when they come into view, a filter changes or a pick is opened (0.5 to 0.9 s, once). Going to another page slides the menu
marker and carries the dark panel across (0.4 s); old text is gone before new text appears, so two pages never overlap. Panels slide in (0.28 s). Nothing loops and no graded number counts up.
"Calm" in Settings and the system's reduced-motion setting turn all of it off.

## Words
Say what a number is, in full words. Caveats sit under the title of the thing they qualify, never at the foot of the page. "Unvalidated" is on every page.
An empty list says why it is empty and what fills it.

## Do not
Copying a sportsbook's layout, cream paper with serif headings, glass, stacked shadows, cards inside cards (a dashed frame around a separate record is not a card), donuts, gauges, emoji, a looping ticker, or pick styling on a forecast.
