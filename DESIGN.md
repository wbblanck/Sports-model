# Dashboard design rules

Everything on the dashboard follows this file. It describes the look Will approved on 2026-12-23 ("Looks good. Build it. keep photos and logos
included."): a trading screen for player props. All fourteen pages are in it: "This week", "Player props" and "Spreads" are drawn by a script from one set of
data, and the eleven pages under More are plain HTML that a script sorts, filters and adds charts to.

Read "The system" before changing any page. It was drawn on 2026-12-24 from ten live sites in this field, listed under "References", and from Will's
own rules, which win where the two differ. The pages were built to it the same day, from the mockup Will chose ("1 Games").

## The system

### Layout
- **The first screen is data.** The page's one main figure or its rows start at the top. No welcome line, no banner, nothing for sale.
- **A row reads left to right as who, which side, prices, our number.** Logo or photo first, then the name, then figures in fixed columns, with the model's number last and set apart by a filled cell.
- **One heading over a column, not a label in every row.** If a figure needs a caption to make sense, move it under a heading that already says it.
- **Two sides of one game sit in two rows of one block,** so their figures line up and can be compared without reading.
- **A list on the left, the chosen item on the right** on a laptop. On a phone the item opens over the list.
- **A game says its own day and time,** so the blocks fill the page without gaps between days.
- **One level of box.** A block on the page, rows inside it. No box inside a row except the one filled cell that holds the number to look at.

### Type
| Use | Size and weight |
|---|---|
| The page's one main figure | 44 px, "Field Numerals" |
| Page title | 22 px, 650 |
| Heading of a part | 16 px, 650 |
| Names and the figure to read in a row | 15 px, 600 |
| Everything else in a row, notes, axis figures | 14 px, 450 |
| Smallest allowed: a price under its line, a chart's scale | 13 px, 450 |

Hanken Grotesk everywhere else, figures of equal width. Weight and brightness make the order of reading, not more sizes. The stadium's field and scoreboard keep their own larger lettering.

### Color
One set of values for every screen size. On a phone a page is one block edge to edge (`--bg`), except This week, whose blocks lie on `--page`.

| Name in `base.css` | Dark | Light | Means |
|---|---|---|---|
| `--page` | #070a10 | #e6eaef | the page |
| `--bg` | #0e1520 | #ffffff | a block on it |
| `--band` | #151f2e | #f2f4f7 | a row under the pointer, a table's heading |
| `--on` | #1e2b3f | #e4eaf1 | chosen, or the one filled cell |
| `--ink` | #f3f6fa | #12161b | what to read first |
| `--soft` | #98a4b4 | #525b65 | what to read second |
| `--up` | #21c07a | #086b3f | a win, or a price below the model's chance |
| `--dn` | #ff5d5d | #b92a2a | the opposite |
| `--upbg` | #12382f | #d8f0e4 | the filled cell when the model likes the side |
| `--line`, `--lt` as text | #ffd23f | #ffcc00, #6d5000 as text | the line to beat |

Most of a page is dark blue and white text. Color is spent on the figure that matters. A team's color stays beside its logo.

### Spacing
- Steps of 4, 8, 12, 16, 24 and 40 px, nothing between them. 8 inside a row, 16 between blocks and at a block's edge, 24 between parts, 40 before the end of a page.
- Rows are 48 px tall with one line and 56 px with two. A price cell is 40 px tall, 44 on a phone.
- Corners: 4 px on cells and controls, 10 px on blocks and menus.

### Contrast
- Text is 4.5:1 or more against what is behind it, 3:1 when it is 24 px or larger, or 18.7 px and bold. A mark that carries meaning is 3:1.
- Measure it on every changed page, in dark and light, before any polish or motion. Report the ratio, and name the pages and states not measured.
- Two tests hold this: `test_text_colors_can_be_read_on_every_ground` works out every pair below, and `test_text_keeps_to_the_sizes_in_design_md` keeps the sizes.
- Worked out from the color values above, on the page, a block, a band and a chosen row:

| Text | Dark, lowest | Light, lowest |
|---|---|---|
| `--ink` | 13.16 | 14.99 |
| `--soft` | 5.64 | 5.70 |
| `--up` | 6.03 | 5.44 |
| `--up` on `--upbg` | 5.44 | 5.50 |
| `--dn` | 4.74 | 5.06 |
| `--lt` | 9.88 | 6.20 |
| `--ax`, `--mid` | 3.18 and 2.52 | 2.54 for both: never for text |

- Text on a colored fill (an edge chip, a heat map tile, a bar's figure) is white, `--ink` or the chip's own dark green, and the fill stops short of the strength where that drops under 4.5:1.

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
| `assets/bowl.js`, `assets/bowl.css` | the stadium at the top of Props mix (put there by `more.js`), and the scoreboard face |
| `assets/charts.css` | every chart that sits in a row, and the colors of the drawn ones (`ground`, `mark`, `cross`, `trace` in more.js) |
| `picks-<week>.js` (built) | one earlier week's Props mix picks, a closed block a game, read only when that week is chosen on Props mix. A game's record and units are counted from its rows by `more.js` |
| `models.js` (built) | every model's forecast for All models, read only when that page opens. Made by `scripts/model_forecasts.py`, once a week after `edge_week.py save`. Where `scripts/mh_training_week.py` saved the week too, the retrained Market Hawk models take the place of the first versions. Where `scripts/newinputs_week.py` saved the week, TabFM is one more model (outside the average) and an Inputs switch shows the models with 22 more inputs |
| `grid.js` (built) | every model on every prop, the second chart on Prop types, read only when that page opens. Made by `grid.py` at build time from the saved tests under `data/backtests/` (price results for 2024-25 and 2026 weeks 5 to 15, forecast accuracy on 2024-25). It runs no test. "2026 so far" adds those weeks and the later ones up, with the same week-clustered range, from sums over weeks (`data/backtests/model_bets/2026_totals.parquet` for weeks 5 to 15, `scripts/grid_bets.py`; no week by itself, which could give away a price). Weeks after week 15 come from `data/live/model_grid/2026_w<N>.json`, which "Refresh all" makes after each week (`scripts/grid_week.py`, job `model_grid` in `after_week.py`); a week needs the forecasts saved before its games. A model whose forecasts for a week were made after its games (week 16's ten slow models, and the row where T-props-2 must agree with A-1.0 and B-1.1) says "rebuilt" under its name and in the pop-up |
| `bets-<games>.js` (built) | the bets behind each square of that chart (player, week, line, over or under, won or lost; no price or book), read when a square is tapped and listed in the pick pop-up. Made by `grid.py` from `data/backtests/model_bets/` (`scripts/grid_bets.py`, the audit's weeks) and `data/live/model_grid/bets/` (`scripts/grid_week.py`, later weeks). Accuracy squares hold no bets and only show their note. |
| `assets/retro.js` | the retro game at the top of Simulator. The build writes it to `retro.js` with the saved games, read only when that page opens. Games come from the forecast run itself (`docs/sim_record.md`), saved in Refresh all by `scripts/mix_v2.py` or else `scripts/sim_replays.py` |
| `assets/sift.js` | the drag chart on Trends: picks by edge, and by week once chosen |
| `assets/glass.css` | Liquid Glass; loaded last |
| `assets/logos.css` | team and sportsbook marks, run through svgo (one decimal). Written beside the page, not in it: the marks do not change, so a browser keeps them when the page is rebuilt |
| `assets/photos/` | player photos from ESPN and `players.json` (nflverse player id to ESPN id) |

If the drawn pages cannot be made or fail to start, the plain tables show instead. A test checks this.

## What each view answers
- **Games** (This week opens on it): which games does our rating or a model see differently from the market? One block a game: each team with the market's line and ours, the
  filled cell green where the best line beats ours and the game is marked Bet Now, Wait or Monitor, then a face for each player with a price below the model's chance.
- **The chosen game,** beside the blocks on a laptop, its own page on a phone: where the line and ours fall, its spread and props with the best price, what is folded away, injuries. A side opens in the same place.
- **Props mix season:** units a week, under the chosen game. It opens Props mix.
- **Stadium,** on Props mix: has the Props mix beaten its prices, week by week? One block of seats a week, one seat a graded prop: a fan won, an empty seat lost, an outline is still to play. The yellow rail is the wins the prices needed. Tapping a week switches the picks list below to it, and the yellow button goes there.
- **An earlier week's picks,** on Props mix: how did each game do? One block a game with its record and units, closed until tapped, narrowed by prop type. Chosen from the stadium or the Week menu, not a popup or a hover.
- **Retro game,** on Simulator: press Play and one whole simulated game runs in about a minute, in square pixels with its own lettering. Every play, gain, clock and score is the simulator's; names are put on the plays afterwards, and where the players run is drawn. The caption names the passer, runner or receiver. When the game ends, each team's box score opens under the screen in the page's own table style, counted from the plays just shown. It shows how often each team wins, never a line or a side. Its pixels, team shirts and grass stay inside that screen.
- **Heat map:** the same sides, one tile each. A bigger tile is a bigger gap; green moved toward the pick, red away.
- **All prices:** every side across every sportsbook, best price marked, with its move and edge. It sorts by kickoff, edge or move.
- **One pick:** price history against the model's chance, the last five games against the line, Novig's resting orders, news.
- **One game:** its sides, both teams' records and injuries.
- **Player props:** record, profit chart beside what the model expected, open picks, finished weeks.
- **Spreads:** each game's label, the gap from our number to the best line with 3 and 7 marked, and results by week.
- **The eleven pages under More** open with their one main figure, then its range, then the rows it comes from.
- **Week replay:** a finished week's props moving play by play on the clock times nflverse records. A prop is drawn only when its plays add up to exactly the graded result.

## Rules
- **Color means something.** Green is a price below the model's chance or a win, red is the opposite, yellow is what has to be beaten: the market's line, the chance a price needs, a prop's line. Our own number is white, or green when it wins.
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
- **A return chart by prop** (Agreement, and the tracker chart on Prop types) is separate tinted tiles, the look Will asked to have back on 2026-12-30: stronger up to 30%, ringed with an arrow when the whole range clears break-even, dashed when too few to read, with a color scale under it. On Agreement each of the five judged trackers has its own color and the three shown beside them are grey.
- **Which models agree** (Agreement, "Best model pairs by prop type"): one small return chart a prop type, exact model names, 2026 beside 2024 and 2025, and every good price in that prop as the last row. Never a column or total that mixes prop types (Will, 2026-12-31: "The whole chart is about specific prop types"). No rings, since the pairs were picked for their return. Made by `scripts/model_pairs.py`. The pairs are numbered, and under each chart are the coming week's props that match one, with the pairs' numbers, the best price and when prices were read (`scripts/pairs_week.py`). Tapping a square opens that pair's picks for those years in the side sheet, and tapping its name opens 2026; a switch in the sheet changes between 2026 and 2024 and 2025. Newest week first, each week closed under its record and units. 2026 has two totals that are never added together: the weeks the pair was chosen on, and the weeks since. 2024 and 2025 say that their prices carry no times. A model with no forecasts for a week, or forecasts rebuilt after the games, is named there.
- **Model against price** in a row: a bar from what the price needs to the model's chance, with both figures written out.
- **Two figures against each other:** each corner says what it means and how many are in it.
- **What every model says** about a player: one square per model, piled up where they agree, on the player's own scale with the lowest and highest written at its ends. No boxes on boxes (Will, 2026-12-24).
- **Lines** carry their name and last figure at their end, or their names on top on a phone. More than three lines become small charts on one scale. Wins and losses are bars, wins up and losses down.
- **Tables** of three or more rows sort by any column; text left, figures right. Long ones show their first rows and a button for the rest.
- **By prop** (Agreement): a heading orders the combinations by that column's return, then the reverse. Squares with enough bets come first, then dashed ones, then empty ones. The three totals stay on top, and "Flagged by" brings back the first order.

## Words
"Cut taglines, helper text and secondary labels. If a screen needs them to make sense, fix the layout." (Will, 2026-12-24)
Column headings, an axis's unit and a chart's names are not secondary labels. "Unvalidated", rules, caveats and sources are not helper text: they stay, shortened or in a tooltip.
Plain words, full sentences, one term per idea. Buttons name the action. No small labels above headings, no all caps, no dots or bars joining words.
An empty list says why it is empty.

## Type and shape
A panel lays out its rows by its own width (container queries), so the same row is one line in a wide panel and two in a narrow one or on a phone.
Will chose the stadium on 2026-12-24, and its type and night-blue colors run through every page. Hanken Grotesk (OFL) for everything, with figures of equal width. "Field Numerals" (a cut-down Graduate, OFL), the lettering of a scoreboard, is only for the paint on the stadium's field and a page's one main figure. Nothing under 13 px. Few borders, never one box inside another. Only menus and panels float.

## Controls
Rows that open something are buttons. Tabs, filters, the order of Spreads, an open pick and an open week are all in the address, so Back and shared links work. One filled button at most: "Replay week" on Player props, "Play" in a replay.
Controls are 40 px tall or more, 44 on a phone. "/" opens search; the up and down arrows step through picks on a laptop.

## Motion
A photo moves from its row into the pick, rows slide when the list is sorted or filtered, lines draw once, numbers roll once. Nothing loops except a replay the reader started.
The system's reduced-motion setting and "Calm" in Settings turn it off.

## Images
Player photos belong to ESPN, sportsbook marks to the sportsbooks, team marks to the teams. Will asked for them to be included in this public repository after being told that.
A player who is not in `players.json` is fetched from ESPN while the page is built, at most 80 a build; if that fails the team mark shows.

## References
Ten live sites, opened 2026-12-24 at 1440 by 900. Only the first screen of one page each was seen. Colors come from the page's own styles or the picture, sizes in px are read off the picture, and typefaces are what the page declares.
The pictures are other companies' work, so they are kept out of this public repository.

| Site | Layout | Type | Colors | Spacing | We take |
|---|---|---|---|---|---|
| [Novig](https://novig.com/) | Games strip on top, menu left, one big game in the middle, order slip right | One plain sans; white names, blue chances. Typeface not readable | Three near-blacks (#050505, #121212, #1c1c1c) and one blue, #179be7 (5.58:1 in the order book) | Order book rows about 36, menu rows about 46 | Order book bars drawn behind the figures. One accent for every number you could act on |
| [nfelo](https://www.nfeloapp.com/games/) | One column a day, one block a game, two rows a team pair | System sans; line large, price small under it | #151515 and #1a1a1a; color only on a side the model likes, plus logos | Columns about 300 wide, 16 apart | Open, current and model in fixed columns, with only the model's cell filled |
| [Polymarket](https://polymarket.com/sports/nfl) | Games left, trade panel right; headings once a day | Inter; one 60 px title, all else about 16 and under | White, #23272d text, blue #2e5cff; each team's color fills only its win price (8.7:1 on Houston's) | Price buttons about 140 by 40, 8 apart | Every price the same size and place, so the eye runs straight down |
| [Kalshi](https://kalshi.com/category/sports/football) | Menu left, games in the middle, ticket right | Its own sans, a narrow cut for titles and big numbers | White with one green; the 51% is 2.63:1, too faint | About 64 by 36 around each chance | The team-colored bar under each name, as long as its chance |
| [Linemate](https://linemate.io/nfl) | Nine games in a three by three grid, then lists | Inter, 14 to 17, two weights | Near-white; each card carries a faint wash of its two teams' colors | Cards about 327 by 124, 16 apart | Two large logos and a time are a whole game card. No sentence needed |
| [Action Network](https://www.actionnetwork.com/nfl/odds) | One wide grid: a game per block, a sportsbook per column | Poppins title, Mona Sans; line bold, price tiny | #f7f8fd and #ebecf5 cells; the price is about 2.03:1, too faint | Cells about 80 by 40, 6 apart | Sportsbook logos as column headings, and the best price in its own first column |
| [Outlier](https://www.outlier.bet/) | Centered title, then the product itself | Inter, 72 px title | #020202 with one teal to orange gradient, used on the title and the button | Large empty space around one message | One gradient, saved for the one thing that matters |
| [Props.Cash](https://props.cash/) | Player list left, title right | Diatype, with a narrow cut at 128 px | #0f0f0f and one green, #27da8e | Player rows of equal height: photo, name, count | A narrow, heavy face for the single big figure; round photos that make a list quick to scan |
| [Pikkit](https://pikkit.com/) | One centered column, one phone | SF Pro Display, 48 px title, 17 px text | #0e0e0e across about four fifths of the screen, pale blue #8bb9fe | Wide gaps, one idea a screen | Sportsbooks told apart by logo and price alone |
| [SumerSports](https://sumersports.com/) | Title, then a wall of blocks of different widths on one grid | Elza, 44 px title | Near-black, white, a little gold | Even gaps between blocks | A wide table beside small charts and player photos, all sharing edges |

**What the best of them share:** one near-black or white ground, one accent, logos before words, figures in fixed columns, and hierarchy from weight and brightness.

**What we leave behind:** adverts and sign-up offers, glows around blocks (Outlier, Pikkit, SumerSports), all-capital labels (Kalshi, nfelo, Action Network), a box around every number (Action Network), pale small text, and any word that tells the reader to bet.

Also opened and left out: Unabated (its first screen is a slogan over a dimmed odds grid), Dimers (a slogan and rows of links) and Rithmm (one large slogan).
