# Dashboard design rules

Everything on the dashboard follows this file. It describes the look Will approved on 2026-12-23 ("Looks good. Build it. keep photos and logos
included."): a trading screen for player props. All fourteen pages are in it: "This week", "Player props" and "Spreads" are drawn by a script from one set of
data, and the eleven pages under More are plain HTML that a script sorts, filters and adds charts to.

## Where things live (`src/nflbet/site/`)
| File | Holds |
|---|---|
| `trade.py` | the data the three drawn pages use (`payload`), one dictionary written into the page as `trade-data` |
| `market.py` | saved prices over time and Novig's resting orders, read from `data/` |
| `more.py` | the eleven pages under More: Props mix, Outliers, Weather totals, Engine, TabPFN, All models, Simulator, Prop types, Agreement, Backtests, Trends |
| `ui.py` | the pieces those pages are built from: titled parts, player rows, range bars, sortable tables, heat map, filters, notes |
| `tabs.py` | This week, Player props and Spreads as plain HTML, and the details panel of each pick. For the three drawn pages this is the table shown without scripts, plus the rules and records under "How to read this page" |
| `assets/base.css` | color and type variables, the menu, More |
| `assets/trade.js`, `assets/trade.css` | the three drawn pages; the styles are shared with the other ten under `.ui` |
| `assets/more.js`, `assets/more.css` | sorting, filters and charts of the eleven pages |
| `assets/site.js`, `assets/site.css` | links, search, the details panel and the plain tables, everything under `.old` |
| `assets/bowl.js`, `assets/bowl.css` | the stadium at the top of This week, and the scoreboard face |
| `assets/charts.css` | every chart that sits in a row, and the colors of the drawn ones (`ground`, `mark`, `cross`, `trace` in more.js) |
| `models.js` (built) | every model's forecast for All models, read only when that page opens. Made by `scripts/model_forecasts.py`, once a week after `edge_week.py save` |
| `assets/sift.js` | the drag chart on Trends: picks by edge, and by week once chosen |
| `assets/glass.css` | Liquid Glass; loaded last |
| `assets/logos.css` | team and sportsbook marks, run through svgo (one decimal) |
| `assets/photos/` | player photos from ESPN and `players.json` (nflverse player id to ESPN id) |

If the drawn pages cannot be made or fail to start, the plain tables show instead. A test checks this.

## What each view answers
- **Stadium:** has the Props mix beaten its prices, week by week? One block of seats a week, one seat a graded prop: a fan won, an empty seat lost, an outline is still to play. The yellow rail is the wins the prices needed. It is hidden while a pick is open from a link.
- **Board:** which sides are open, at what price, how the price moved, and how far the model is above or below what the price needs.
- **Heat map:** the same sides, one tile each. A bigger tile is a bigger gap; green moved toward the pick, red away.
- **All prices:** one side across every sportsbook, best price marked.
- **One pick:** price history against the model's chance, the last five games against the line, Novig's resting orders, news.
- **One game:** its sides, both teams' records and injuries.
- **Player props:** record, profit chart beside what the model expected, open picks, finished weeks.
- **Spreads:** each game's label, the gap from our number to the best line with 3 and 7 marked, and results by week.
- **The eleven pages under More** open with their one main figure, then its range, then the rows it comes from.
- **Week replay:** a finished week's props moving play by play on the clock times nflverse records. A prop is drawn only when its plays add up to exactly the graded result.

## Rules
- **Color means something.** Green is a price below the model's chance or a win, red is the opposite, yellow is the model's price and the prop's line, white is the price now.
  Never the only signal: signs, words or marks say it too. Team colors appear only in the player header, a photo's backing and team marks.
- **Glass** is for what floats above the page: the menu, search, notes and drag handles. Never behind figures or tables. It turns solid for readers who ask for less transparency.
- **Gradients** are for chart fills and the player header. No glow, pulsing dot or decorative icon.
- **Charts** use straight lines and square marks. An axis states its unit. A line ends at the price printed beside it.
- **A side is folded away** only when its price is too high for the model. Player props picks and spreads never fold.
- **Unknown stays blank.** No photo: the team mark. No saved price: no line. Nothing is estimated to fill a gap.
- **TabPFN forecasts are not picks,** so its page has no break-even line. A test checks this.
- **"Unvalidated" is on every page.** Rules, caveats and sources may move into a tooltip or "How to read this page", never away.

- **A chart answers one question, on a plain ground, in words anyone can read.** Will found charts drawn as football fields harder to understand (2026-12-24), so the theme stays in the stadium, the lettering and the logos, never in a chart.
- **Colors.** Yellow is always the line to beat. Green is past it and red short of it. Grey is the market or a mixed result. Blue and orange only tell two lines apart. A forecast has nothing to beat, so it is blue with no yellow, green or red.
- **A record is a square with its 95% range as a band,** cut at break-even into a red and a green part and strongest at the return. "Loses money" and "Makes money" stand over the two sides. All share one scale in a list. Under 30 bets or 5 games it is faded.
- **Model against price** in a row: a bar from what the price needs to the model's chance, with both figures written out.
- **Two figures against each other:** each corner says what it means and how many are in it.
- **What every model says** about a player: one square per model, piled up where they agree, on the player's own scale with the lowest and highest written at its ends. No boxes on boxes (Will, 2026-12-24).
- **Lines** carry their name and last figure at their end, or their names on top on a phone. More than three lines become small charts on one scale. Wins and losses are bars, wins up and losses down.
- **Tables** of three or more rows sort by any column; text left, figures right. Long ones show their first rows and a button for the rest.

## Words
Plain words, full sentences, one term per idea. Buttons name the action. No small labels above headings, no all caps, no dots or bars joining words.
An empty list says why it is empty.

## Type and shape
A panel lays out its rows by its own width (container queries), so the same row is one line in a wide panel and two in a narrow one or on a phone.
Will chose the stadium on 2026-12-24, and its type and night-blue colors run through every page. Hanken Grotesk (OFL) for everything, with figures of equal width. "Field Numerals" (a cut-down Graduate, OFL), the lettering of a scoreboard, is only for the paint on the stadium's field and a page's one main figure. Nothing under 12 px. Few borders, never one box inside another. Only menus and panels float.

## Controls
Rows that open something are buttons. Tabs, filters, the order of Spreads, an open pick and an open week are all in the address, so Back and shared links work. One filled button at most: "Replay week" on Player props, "Play" in a replay.
Controls are 40 px tall or more, 44 on a phone. "/" opens search; the up and down arrows step through picks on a laptop.

## Motion
A photo moves from its row into the pick, rows slide when the list is sorted or filtered, lines draw once, numbers roll once. Nothing loops except a replay the reader started.
The system's reduced-motion setting and "Calm" in Settings turn it off.

## Images
Player photos belong to ESPN, sportsbook marks to the sportsbooks, team marks to the teams. Will asked for them to be included in this public repository after being told that.
A player who is not in `players.json` is fetched from ESPN while the page is built, at most 80 a build; if that fails the team mark shows.
