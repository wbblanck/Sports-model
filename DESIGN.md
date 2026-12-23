# Dashboard design rules

Everything on the dashboard follows this file. It describes the look Will approved on 2026-12-23 ("Looks good. Build it. keep photos and logos
included."): a trading screen for player props. "This week" and "Player props" are fully in it. The other nine pages share its colors, type and
menu but keep their earlier charts until each is rebuilt.

## Where things live (`src/nflbet/site/`)
| File | Holds |
|---|---|
| `trade.py` | the data the two drawn pages use (`payload`), one dictionary written into the page as `trade-data` |
| `market.py` | saved prices over time and Novig's resting orders, read from `data/` |
| `tabs.py` | every page as plain HTML. For the two drawn pages this is the table shown without scripts, plus the rules and records under "How to read this page" |
| `assets/base.css` | color and type variables, the menu, More |
| `assets/trade.js`, `assets/trade.css` | the two drawn pages, everything under `#app` |
| `assets/site.js`, `assets/site.css` | links, search, the details panel and the nine other pages, everything under `.old` |
| `assets/logos.css` | team and sportsbook marks |
| `assets/photos/` | player photos from ESPN and `players.json` (nflverse player id to ESPN id) |

If the drawn pages cannot be made or fail to start, the plain tables show instead. A test checks this.

## What each view answers
- **Board:** which sides are open, at what price, how the price moved, and how far the model is above or below what the price needs.
- **Heat map:** the same sides, one tile each. A bigger tile is a bigger gap; green moved toward the pick, red away.
- **All prices:** one side across every sportsbook, best price marked.
- **One pick:** price history against the model's chance, the last five games against the line, Novig's resting orders, news.
- **One game:** its sides, both teams' records and injuries.
- **Player props:** record, profit chart beside what the model expected, open picks, finished weeks.
- **Week replay:** a finished week's props moving play by play on the clock times nflverse records. A prop is drawn only when its plays add up to exactly the graded result.

## Rules
- **Color means something.** Green is a price below the model's chance or a win, red is the opposite, yellow is the model's price and the prop's line, white is the price now.
  Never the only signal: signs, words or marks say it too. Team colors appear only in the player header, a photo's backing and team marks.
- **Gradients** are for chart fills and the player header. No glow, pulsing dot or decorative icon.
- **Charts** use straight lines and square marks. An axis states its unit. A line ends at the price printed beside it.
- **A side is folded away** only when its price is too high for the model. Player props picks and spreads never fold.
- **Unknown stays blank.** No photo: the team mark. No saved price: no line. Nothing is estimated to fill a gap.
- **TabPFN forecasts are not picks,** so its page has no break-even line. A test checks this.
- **"Unvalidated" is on every page.** Rules, caveats and sources may move into a tooltip or "How to read this page", never away.

## Words
Plain words, full sentences, one term per idea. Buttons name the action. No small labels above headings, no all caps, no dots or bars joining words.
An empty list says why it is empty.

## Type and shape
One family, Mona Sans (embedded as "Line Sans", OFL), with figures of equal width. Nothing under 12 px. Few borders, never one box inside another. Only menus and panels float.

## Controls
Rows are buttons. Tabs, the filter, an open pick and an open week are all in the address, so Back and shared links work. One filled button at most: "Replay week" on Player props, "Play" in a replay.
Controls are 40 px tall or more, 44 on a phone. "/" opens search; the up and down arrows step through picks on a laptop.

## Motion
A photo moves from its row into the pick, rows slide when the list is sorted or filtered, lines draw once, numbers roll once. Nothing loops except a replay the reader started.
The system's reduced-motion setting and "Calm" in Settings turn it off.

## Images
Player photos belong to ESPN, sportsbook marks to the sportsbooks, team marks to the teams. Will asked for them to be included in this public repository after being told that.
A player who is not in `players.json` is fetched from ESPN while the page is built, at most 80 a build; if that fails the team mark shows.
