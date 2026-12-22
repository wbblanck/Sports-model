# Opening-line test: data audit (no outcome column read)

- lines file sha256 `139db62ffd0aacac9eb4f49129408269144106f1b5cf2a8fae0d256a09c50855`, size 1257197 bytes (never committed)
- schedule games in the registered samples: 675; joined to a lines row: 675

- games with no lines row or no values: 0

- sign check: home_spread_last equals nflverse spread_line exactly on 0.004 of 675 games; equals its negative on 0.794

| sample | eligible schedule games | open spread | open timestamp | open total | close spread | close total |
|---|---|---|---|---|---|---|
| 2024 | 256 | 243 | 243 | 243 | 256 | 256 |
| 2025 | 256 | 256 | 256 | 256 | 256 | 256 |
| 2026a | 163 | 163 | 163 | 163 | 163 | 163 |

Open source counts (eligible games): [[null, 13], ["action-hq-consensus", 178], ["draftkings", 470], ["fanduel", 14]]
Close source counts: [["action-hq-consensus", 569], ["draftkings", 105], ["fanduel", 1]]
Open timestamp weekday counts (1=Mon): [[2, 662]]
