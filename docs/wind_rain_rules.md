# Live Wind-and/or-Rain Unders Tracker C1: Rules (committed 2026-12-06, before any C1 game)

Requested by Will on 2026-12-06 ("wind and/or rain"), after market-hawk's weather guard and its under-rule look
(`docs/results/experiments/weather_under_rule.md` in wbblanck/market-hawk). **Unvalidated.** Every page that shows it
says so. This is the eighth pick-list exception in CLAUDE.md. It does not change the 8-15 knot wind tracker
(docs/wind_live_rules.md), which stays frozen and is reported separately.

## Where the rule comes from (a hypothesis, not a result)
market-hawk flags an outdoor game when the stadium forecast has wind of 15 mph or more, or rain/snow of 1.0 mm or
more over kickoff to kickoff+3 h (Open-Meteo). Its 2018-2024 look: flagged games went under 129-82-1 (61.1%, 212 bets);
rain/snow alone 85-52-1 on 138 (62.0%); wind alone 55-37-0 on 92 (59.8%). Its file says the under idea came from
looking at 2019-2024 results, so it is exploratory. The thresholds were fixed before any forward use and are copied
here unchanged; nothing is tuned.

## The rule (frozen)
- **Games:** 2026 regular season and 2027 regular season, `location != "Neutral"`, nflverse `roof` in {`outdoors`,
  `open`} as listed at run time (same screen as the wind tracker). Only games kicking off at or after
  2026-12-08T00:00Z count (`START_KICKOFF_UTC`).
- **Forecast:** Open-Meteo forecast (`api.open-meteo.com/v1/forecast`, best-match model), hourly 10 m wind in mph and
  precipitation in mm at the home stadium (`data/weather/stadiums.csv`). Wind = mean, rain = sum, over the kickoff hour
  (UTC, rounded down) and the next three. Any of the four hours missing = no forecast.
- **Flag:** wind >= 15.0 mph, or rain/snow >= 1.0 mm. Trigger recorded as wind, rain or both.
- **Pick:** under at DraftKings' total and price from ESPN's odds feed (else the first book listed, named); no line
  recorded: nflverse `total_line` at -110, flagged. 1 unit.
- **Official row:** the last row recorded before kickoff that has a forecast (a failed fetch counts only when no run
  before kickoff got one). Rows at or after kickoff never count. A game with no recorded row has no pick and is never
  backfilled. The recorder is started by hand before each window (no schedule).
- **Grading:** final score vs the official line; push returns the stake; void if not played or nflverse's final roof is
  not outdoors/open.

## Second source (descriptive only)
NFLWeather.com's NWS forecast (wind, rain chance by quarter) is saved as the raw page for each game around each run
(`data/live/windrain/nflweather/`), fetched by hand with a web scrape because the recorder runs in Actions without
that tool. It never changes a pick, adds one or removes one; it has no archive, so a rule on it would be untested.
After the season it is parsed and reported: how often it agrees with Open-Meteo's flag, and how picks did when the two
agreed or disagreed.

## Verdict (one look)
After the 2027 regular season, on all official picks from the start through 2027 week 18 (pushes and voids dropped):
**PASS** if the one-sided exact binomial test of under rate > 0.5238 gives p < 0.05. Otherwise FAIL. One rule, so no
Holm adjustment. Weekly numbers before then are descriptive. No 2025 confirm (Will, 2026-12-06): it would have about 30
to 40 flagged games, and its chance of a pass at a true 61% rate is only about 21-25%.

**Power (computed 2026-12-06, normal approximation, 80% power, one-sided 0.05):** true rate 61.1% needs about 200
games, 58% about 484, 55% about 2,241. market-hawk's flagged games ran about 30 a season, so the forward sample is
about 8 games by the end of 2026 and about 30 more in 2027. **Expect "inconclusive" unless the true rate is far above
break-even.** A pass at that size would say little about the size of an edge.

## Overlap with the wind tracker
Wind of 13.03-15 knots (15-17.3 mph) is in both rules, 8-13 knots only in the wind tracker, and 15+ knots and all rain
only here. The report lists which C1 picks are also wind tracker picks. They are not independent evidence and are not
added together.

## Checks
`tests/test_wind_rain.py`: 14.9 mph not flagged, 15.0 flagged; 0.99 mm not flagged, 1.0 mm flagged; trigger labels;
the four-hour mean and sum; a missing hour gives no forecast; the start cut-off; official-row and grading rules reuse
the wind tracker's tested code; a planted 70% under rate is found and a 50% rate is not.
