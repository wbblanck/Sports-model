# Dashboard design rules

Everything on the dashboard follows this file. The values live once, as CSS variables at the top of `src/nflbet/site/assets/site.css`; the pieces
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

## Color
| Role | Light | Dark | Used for |
|---|---|---|---|
| ground / sheet | `#e9edf2` / `#ffffff` | `#090e18` / `#111827` | page, and anything holding data |
| ink / soft | `#0b1324` / `#4d586c` | `#eef2f8` / `#9ba8bd` | text, the line, the pressed state |
| model | `#1f3fff` | `#7b93ff` | the model's view, a result right of the line, and a model or tracker in a week-by-week chart |
| ring | `#68758a` | `#8d9bb2` | the market |
| win / loss | `#0f7254` / `#bb3326` | `#4fc79a` / `#ff8474` | graded results, always with ✓ or ✗ |
| warn | `#7a4d00` on `#ffe7ae` | `#ffd27a` on `#3d2f0c` | "Unvalidated", news against a pick |

The record panel is ink with light text in both themes (`#0b1324`, or `#17223b` on dark) and carries its own set of the colors above. It is the one
heavy block on a page, so it opens the page and holds its most important number, the rows it comes from and what qualifies it (`parts.finding`, `parts.evidence`).

Color always means something and is never the only signal. No gradients, no team colors, no color per tracker.

## Type
One family, Mona Sans (embedded as "Line Sans", OFL), using its width as the second voice: wide for names of pages and sections, normal for reading,
narrow for large figures. Main sizes: 92 record, 52 page, 26 section, 19 lead and prices, 16 reading, 14 to 15 supporting, 12 to 13 axis and labels.
On a phone the first three drop to 84, 36 and 24. Nothing under 12. No all-caps, no letter-spaced labels, no monospaced type.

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
Sportsbook styling, cream paper with serif headings, glass, stacked shadows, cards inside cards (a dashed frame around a separate record is not a card), donuts, gauges, emoji, a looping ticker, or pick styling on a forecast.
