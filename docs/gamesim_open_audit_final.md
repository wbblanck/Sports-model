# Opening-line test: data audit (no outcome column read)

- lines file sha256 `1a5c85c902287d3b411aa30b74d529f24923dc00218da93ff8738364be0daeae`, size 1257194 bytes (never committed)
- schedule games in the registered samples: 192; joined to a lines row: 192

- games with no lines row or no values: 0

- sign check: home_spread_last equals nflverse spread_line exactly on 0.021 of 192 games; equals its negative on 0.818

| sample | eligible schedule games | open spread | open timestamp | open total | close spread | close total |
|---|---|---|---|---|---|---|
| 2026h | 192 | 192 | 192 | 192 | 192 | 192 |

Open source counts (eligible games): [["action-hq-consensus", 67], ["draftkings", 120], ["fanduel", 5]]
Close source counts: [["action-hq-consensus", 149], ["draftkings", 42], ["fanduel", 1]]
Open timestamp weekday counts (1=Mon): [[2, 192]]
