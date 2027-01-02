# nfl-betting-model: NFL player-prop research

Owner: Will. Analysis only: ROI, CLV and log loss in backtests are fine; no pick lists or "bet this", with one
exception Will asked for (2026-10-02): the S1 live tracker (docs/s1_live_rules.md) records rule S1's picks before
kickoff and grades them, labeled as unvalidated. Second exception (Will, 2026-10-09): an NFL against-the-spread
tracker (docs/ats_declaration.md) may label games Bet Now / Wait / Monitor / No Value, labeled unvalidated and graded
on closing-line value and ATS result. It goes live only after its pre-registered backtest. Third exception (Will, 2026-11-05): a live wind-unders
tracker (docs/wind_live_rules.md) records 8-15 knot forecast-wind unders before kickoff, labeled unvalidated (its
2000-2014 test failed). Fourth exception (Will, 2026-11-05): the props-mix tracker (docs/mix_live_rules.md)
records the M1 mix's 55%+ sides on the dashboard, labeled unvalidated, graded weekly, judged on log loss after week 18.
Fifth exception (Will, 2026-11-18): engine paper fills at Novig (docs/engine/paper_rules.md) record the frozen engines'
sides with a 0.03 edge against the recorded books, weeks 11-18 of 2026, labeled unvalidated, paper only (no orders),
graded weekly and shown on the dashboard's Engine tab. Sixth exception (Will, 2026-11-20): the outliers tracker
(docs/outliers_live_rules.md) records prop and game-line sides whose best price beats the next best by 5%+ with a 3%+ edge
against Pinnacle no-vig, labeled unvalidated, graded on closing-line value, shown on the dashboard's Outliers tab. Seventh
exception (Will, 2026-12-04): the agreement tracker (docs/agreement_rules.md) records which of the props mix, Engine A-1.0,
Engine B-1.1, the outliers tracker and the TabPFN side rule flagged the same prop side, and grades each group on closing-line
value, labeled unvalidated, record only (no orders, no stakes), for games from 2026-12-06 through week 18, shown on the
dashboard's Agreement tab and judged once after week 18. It adds no pick of its own except the TabPFN side rule frozen in that
file; every other side is already in another tracker's record. Will, 2026-12-24: rule S1 and rules D1 and D2 are shown beside those five from their own records (that file's amendment); they never enter its one judgement. Eighth exception (Will, 2026-12-06): the wind-and/or-rain
tracker C1 (docs/wind_rain_rules.md) records unders on outdoor games whose forecast wind is 15+ mph or rain/snow 1.0+ mm,
labeled unvalidated (market-hawk's exploratory look, no confirm), from games kicking off 2026-12-08 on, graded on final
scores, judged once after the 2027 regular season; the 8-15 knot wind tracker stays frozen and separate. Ninth exception (Will, 2026-12-11): separate paper fills at Novig for Engine B-1.2 and T-props-2 (TabPFN on B-1.2 inputs), all six markets, rules frozen in docs/engine/paper_rules_b12_t2.md, same paper rules as the fifth exception, games from MIN at NE (2026-12-10) through week 18, labeled unvalidated, descriptive only, shown beside the B-1.1 table on the Prop types tab. Tenth exception (Will, 2026-12-17): engine paper fills at Novig for eight more markets, rules frozen in docs/engine/paper_rules_events.md: anytime TD and TD counts, passing TDs, interceptions thrown, longest reception, longest rush and longest completion from Engine A's event layer (frozen events-0.1), and passing+rushing and rushing+receiving yards from Engine A and B-1.1; same paper rules as the fifth exception, games from the first kickoff after that file reaches main through week 18, labeled unvalidated, descriptive only; those six event markets stay `shadow: true` in the registry and never feed a test. Eleventh exception (Will, 2026-12-23): the edge audit's prop rules F1, F2 and F4 (docs/edge_forward_rules.md) are recorded on paper from the first kickoff of 2026 week 16 (HOU at PHI, 2026-12-24) through week 18 of 2027: a side needs a price better than the other books' fair price AND a model that likes it (F1 any side and F2 unders: average of every quick model; F4: outlier price and T-props-1), labeled unvalidated, record only (no orders, no stakes), graded on closing-line value and return, judged once after the 2027 regular season. Twelfth exception (Will, 2026-12-23): one anytime touchdown "yes" rule (docs/td_forward_rules.md) is recorded on paper beside F1, F2 and F4 from the first Refresh all run on or after 2026-12-24 through week 18 of 2027: a price better than the other books' average AND the average of every quick model above its break-even; labeled unvalidated, record only (no orders, no stakes), judged once after the 2027 regular season on whether the picks scored more often than their prices needed. Thirteenth exception (Will, 2026-12-24): how many of the 47 models agree on each prop side (docs/crowd_forward_rules.md) is recorded on paper from HOU at PHI (2026-12-24) through week 18 of 2027, beside F1 at the same prices: one list of good prices with the share of models that like the side (judged), one of every priced prop on the side most models like (reported only); labeled unvalidated, record only (no orders, no stakes), graded on closing-line value and return, judged once after the 2027 regular season. Fourteenth exception (Will, 2026-12-24): props mix v2 (docs/mix_v2_rules.md), the first props mix with each team's pass attempts and carries taken from the simulator's next version, records its 55%+ sides beside the first one from the first run after it reaches main, labeled unvalidated, record only (no orders, no stakes), shown on the dashboard's Simulator page, judged once on log loss after the 2027 regular season. Fifteenth exception (Will, 2026-12-31: "For the active nfl week I want to see all the props that fall into these agreements"): the Agreement page lists, under "Best model pairs by prop type", the coming week's props with a good price that both models of a charted pair like (scripts/pairs_week.py), labeled unvalidated, a list to look at only: overwritten at every Refresh all, no orders, no stakes. Changed (Will, 2026-12-31: "I want to be able to see each 2026 pick for each week and their result", then "Yes" to the plan): tapping a pair opens its 2026 picks by week with results (scripts/pairs_graded.py); after each finished week of 2026 the pairs' picks are graded and added, unvalidated and never judged, with the weeks the pairs were chosen on (5 to 15) kept apart from the weeks since. Added (Will, 2027-01-01: "I want to click on the the year and see what prop hit and didn't hit and the odds"): each square of the chart opens that pair's picks for its years, 2024 and 2025 included (data/backtests/model_pairs_picks_2024_25.json, backtest bets at prices that carry no times). Sixteenth exception (Will, 2026-12-30): the interception paper record
(docs/int_forward_rules.md) records the two named-player game simulators' 60%+ interception calls, both sides, before kickoff
at the best price read, from 2026 week 17 through week 18 of 2028, labeled unvalidated, record only (no orders, no stakes),
not on the dashboard, judged once after the 2028 regular season. Amendment 1 of that file (2026-12-31, after Will's "use it for those two for player props", in effect once Will merges it) records the same calls beside them from both simulators with the starter's own numbers, never judged. No other pick list.

## Standing rules
- Never state a number that was not computed or looked up in the same session; recompute from committed files.
- Pre-register every test (rules, sample, pass criteria) and commit it before the data it runs on is fetched or
  read. Exploration only on a season declared in advance; anything found there is a hypothesis until confirmed
  once on a held-out season, with Bonferroni over the rules taken forward. "Nothing survives" is a valid result.
- Never add a hypothesis because a held-out result looked interesting. Interim looks are descriptive.
- Validate new analysis code on known answers first (hand cases; planted signal found, noise not).
- Season roles so far: 2024 and 2025 explored; 2026 is the test season for R1-R3 and P1 (README). ATS power rating:
  2016-2021 explored, 2022-2025 confirm (docs/ats_declaration.md).

## Design and decisions (Will, 2026-12-24, his words)
- Cut taglines, helper text and secondary labels. If a screen needs them to make sense, fix the layout.
- Make the best decision that will elevate all three: the user experience (UX), developer experience (DX), and agent experience (AX) always, without breaking anything.

Before changing any page, read `DESIGN.md`. It says which words must stay.

## Data traps (each already caused a bug)
- **Partial-game props:** from 2025 week 13 Action Network files first-half/quarter props under the same market
  type. The fetch keeps `period == "event"` only, and `props.load_lines` refuses a file where a book has two
  two-sided lines for one prop. Do not remove either.
- **No timestamps:** Action Network lines carry none; two books' lines may not have been live at the same time.
  Book 15 (Consensus) and 30 (Open) are not books.
- **Junk quotes:** some BetMGM prices are implausible pregame (e.g. 1.5 passing TDs at +220/−300 vs DK −115/−115).
  Screen: de-vigged P(over) 0.35-0.65, hold < 10%.
- **NFL scoreboard ignores `date`:** use `season=&week=`.
- **Players who played without a stat row** are missing from nflverse player stats: graded 0 via snap counts;
  no snaps = void (as books grade).
- **Blank player team** in Action Network: match against both teams in the game; name match, else last name +
  first initial; never guess.
- **Injury news is invisible to the model** (it projects from past usage) and **nflverse injury reports lag**: on
  Friday night of 2026 week 4 they had game statuses for 9 of 291 rows, while ESPN listed Breece Hall Out from
  15:26 UTC that Friday. Live statuses come from ESPN's site API (`nflbet.sources.injuries`); the S1 tracker flags picks
  with injury news against them. ESPN depth charts do NOT track injuries (9 listed offensive starters were Out on
  2026-10-03); use them only for healthy starter changes (`nflbet.sources.depth`).
- **ParlayAPI NFL props:** an unfiltered call stops at its 10,000-row cap (mostly correct-score and milestone rows),
  so filter by `bookmakers` and `markets`; each book files a market under its own key (DK `player_receiving_yards`,
  FanDuel `player_rec_yds`; map in `nflbet.sources.parlay.KEYS`). Free tier: 1,000 requests a month, 3 per props call.
- **Action Network props went empty after 2026 week 4:** every `games/{id}/props` answer is an empty shell, past games
  included (`docs/evidence/an_props_probe/`). Official S1 is on ParlayAPI DK + FanDuel from week 9
  (docs/s1_live_rules.md, "Source switch"); the run alarms (red job) when its line source fails.
- **PinnRadar (Pinnacle) free key** (secret `PINN_API`): 100 requests a day in total, 429 until UTC midnight. One
  `prematch/fixtures?sport_id=5&include_specials=1` call returns every NFL prop; no price history. Props show max_risk 250.
  Used only for the record-only props CLV (docs/props_clv_rules.md) and a dashboard chip, never as a pick input.
- **nflverse wind and temperature** are empty from 2026 week 5 on (and in 81 outdoor games of 2022, 30 of 2023); the play-by-play `weather` text has them
  (`mh_training.fill_weather`). Models that saw a gap as "missing" forecast outdoor touchdowns too low.
- **nflverse's schedule can name the wrong quarterback** before a game (MIA in 2026 week 16). Simulator runs that look forward
  take quarterbacks and Out/Doubtful from ESPN through `gamesim/starters.py` (docs/sim_starters.md).
- Sandbox cannot reach Action Network. ESPN's API hosts (`site.api.espn.com`, `site.web.api.espn.com`, `sports.core.api.espn.com`) are open in Will's "API's" cloud environment (added 2026-12-06), so a session on it can read ESPN directly; on any other environment they are blocked, so fetch in GitHub Actions. Nothing runs on a schedule (no `schedule:` triggers, no pinger): workflows are dispatched by hand or by cron-job.org jobs Will creates himself, one dispatch per game window (docs/scheduler.md).

## Player-prop engine (Will's blueprint, 2026-11-12; docs/engine/README.md)
- `src/nflbet/engine/`: Engine A (`replication/`) and Engine B (`challenger/`) never import each other, a price, a line
  reader or a research layer (`props`, `gamesim`, `ats`). Pricing reads predictions and never writes them.
- Seasons and tests are in docs/engine_preregistration.md: fit 2018-2021, tune 2022-2023, 2024-2025 test outcome
  accuracy once per frozen version, prices tested prospectively only (one exception, Will 2026-12-22: a descriptive
  2024-25 DraftKings look for the new markets, docs/engine_newmarkets_preregistration.md). Nothing tuned on 2024-2025 elsewhere in the
  repo may be carried into an engine.
- The engine's only pick-list exception is the paper fills above (rules frozen in docs/engine/paper_rules.md). No
  other paper portfolio, priced-sides list or decision record without a new exception. From week 16 its Engine B record uses B-1.2 for
  passing attempts and passing yards (Will, 2026-12-22); Test M and the Agreement B flag stay on B-1.1. No order code;
  `engine.LIVE_EXECUTION` stays False.
- Novig contracts are matched exactly or not at all (`engine/contracts.py`); the cost of a side is read from the
  other side's resting orders; fees come from the market's own fee record saved with the quote.

## Agent team rules
- Teammates (`.claude/agents/`: ux, backend on Sonnet at medium effort in their own worktrees; adversary on
  Fable) claim subtasks from the team's shared task list and settle contracts with each other directly.
- Teammates must request a security review from the `adversary` teammate, and address or answer every finding,
  before opening a pull request for the lead session.

## Session habits
- Ask the advisor before committing to a big plan, when the same error shows up a second time, and before calling a
  long task done.
- Keep one task per session; when context passes ~150K tokens or the task changes, run /compact or start a new session.
- Don't spawn a subagent for a single lookup or one page; use explorer/researcher (haiku) only for broad searches.
- Read files with offset/limit or grep first, and pipe long test/build output through tail or grep for failures.
