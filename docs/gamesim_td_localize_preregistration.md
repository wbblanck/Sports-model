# Game simulator: localizing the touchdown gap (pre-registration, 2026-12-05)

Step A of `docs/gamesim_plan.md` (Will, 2026-12-04: "create scheduled plan for the rest"). Committed with the new counters and script **before any
binned simulated or real number below is computed**. Diagnosis only: nothing in the engine's behavior, tables or clock changes here; fixes belong
to step B, which needs its own pre-registration. 2025 and 2026 weeks 1-12 are the fit sample, so everything is descriptive.

## Where this starts
- Gap to explain (full-refit engine, league-average teams, 100,000 games, `docs/gamesim_rules_results.md`): 4.60 touchdowns per game against 5.13 real
  (2025) and 5.10 (2026 weeks 1-12); 0.46 / 0.53 of it is scrimmage touchdowns.
- **A0 (average teams vs real teams) was done by the independent review** (`docs/reviews/2026-12-04_sim_and_column_review.md`, branch
  `claude/project-thread-3pn8mq`): simulating the 265 actual 2025 games with team factors leaves the gap at 0.52. Not repeated here.
- The review also found, by reading the engine, four leads; each is a check below. Real-side game-level standard errors showed the old flag rule
  (5% and 0.1 per game) cannot tell noise from signal, so it is replaced.

## Checks (all per game, both teams combined, from the snap's pre-snap yard line `yardline_100`)
Scrimmage snaps are the engine's `play` snaps and, on the real side, nflverse pass and run plays in the regular season with a down and a yard line
of 1-99, excluding two-point tries and no-play penalties (the `league.scrimmage` filter without penalty rows). A "run" is `play_type == "run"`
(scrambles included), matching the engine's run + scramble. A touchdown on a snap is an offensive touchdown from scrimmage (`touchdown == 1` and
`td_team == posteam`). Gains are `yards_gained` on completions, runs and scrambles (touchdowns count their distance).
Yard-line bins: 1, 2, 3, 4-5, 6-10, 11-20, 21-30, 31-40, 41-50, 51-60, 61-70, 71-80, 81-90, 91-99.

- **L1 inside the 10 (run/pass mix).** Per bin 1, 2, 3, 4-5, 6-10, and by down within them: snaps per game, run share, touchdowns per snap, real vs engine.
  Lead: the engine's field-position adjustment of the pass probability has 5-yard buckets (1-5, 6-10), so yards 1-3 and 4-5 cannot differ.
- **L2 long-play hazard.** Per bin from 11-20 to 91-99: snaps per game, touchdowns per snap, gains of 20+ and 40+ yards per game, real vs engine.
  Lead: the yards pool for snaps 21+ from the goal is built from plays at the 50 or deeper, where gains are cut at the goal line. A deep-pool gain
  of g yards can only come from a snap at least g yards out, so for spots beyond the 50 the pooled share of gains that reach the goal is smaller than the
  real chance. Prediction written before the numbers: the engine's touchdowns per snap relative to real fall as the spot moves from the 51-60 bin to the 91-99 bin.
  The prediction is "consistent" if the ratio (engine / real) in the 81-90 and 91-99 bins are both at least 0.15 below the ratio in the 51-60 bin, and "not
  consistent" otherwise.
- **L3 fumble cancellation.** The engine draws a fumble independently of the yardage draw and a drawn touchdown with a fumble becomes a fumble at the spot.
  Counter: drawn touchdowns, and drawn touchdowns cancelled by the fumble draw, per game. Real side: offensive scrimmage touchdowns with `fumble_lost == 1` (expected 0; it is the
  pools' own rule, so the pool already excludes them). The counter equals the size of the lead.
- **L4 snaps in own territory.** Per bin: snaps per game, real vs engine (a gap of the sign "more snaps from far out" would show drives lasting longer before they score).
- **Side observation, not a hypothesis:** the engine's half-the-distance penalty can leave the ball at a distance of 0 (`ceil(yl / 2)` from the 1); the counter
  `n_out` and `td_out` reports snaps and touchdowns from a yard line outside 1-99 so the bin tables add up. Reported only.

## Statistics and flag rule (declared now)
- Real standard error: per-game values of each quantity over the sample's games, SE = sd / sqrt(games); for rates (touchdowns per snap, run share) the
  ratio estimator with game-level sums (delta method). The engine's sampling error with 100,000 games is ignored (under 1% of the real SE).
- A bin or measure is **flagged** if |engine − real| >= 2 real SE in **both** samples (2025 and 2026 weeks 1-12) with the same sign.
- Decomposition of each bin's touchdown gap (real − engine, per game, exact): snap-count part = (real snaps − engine snaps) x real rate; rate part =
  (real rate − engine rate) x engine snaps. Parts and bins sum to the scrimmage touchdown gap.
- A check **localizes** a share of the gap if its flagged bins' touchdown gaps (both parts summed over flagged bins) are at least 0.10 per game in both
  samples. The three checks together **explain** the gap if their flagged gaps, plus the L3 counter, reach at least 70% of the 0.53 (2025) and of 0.50 (2026)
  touchdown gap in both samples. No significance test; a flag is a pointer, not a proof of cause.
- "No localization" is a valid result: it would say the shortfall is spread over many small gaps.

## Known answers first (`tests/test_gamesim_rules.py`)
- Counter accounting: bin touchdowns plus `td_out` equal scrimmage touchdowns; drawn touchdowns minus fumble-cancelled equal scrimmage touchdowns;
  down counters within 1-10 sum to the bin counts; runs <= snaps; gains 40+ <= gains 20+. Counters leave results identical with the same seed.
- Real-side accounting (script asserts): bin touchdowns sum to the scrimmage touchdown count `gamesim_td_diag.json` already holds (4.864 / 4.933 per game).

## Output and use
`scripts/gamesim_td_localize.py` writes `data/backtests/gamesim_td_localize.json` and prints the tables; results go in a new section of
`docs/gamesim_rules_results.md`. Nothing here changes a table or rule. The engine stays unusable for totals and spreads; the held-out check (2026
weeks 14-18, once, on or after 2027-01-13) is unchanged. No betting claim.

## Amendments (2026-12-05, written after the first run printed its tables and before any verdict; the first run crashed on a zero before finishing)
1. **Counter fix.** The first run showed the engine with gains of 40+ yards from 21-40 yards out (0.15-0.18 per game), which cannot exist in real data: real
   touchdown gains equal the distance, the engine's raw gain is not capped. The gains 20+/40+ counters now use `min(yards, pre-snap yard line)`. Observation only, no change to the simulation.
2. **Zero real touchdowns.** In 2026 weeks 1-12 the 91-99 bin has no real touchdown, so its engine/real ratio and z are undefined (z set to 0 = no information). The L2
   prediction is judged on the bins with a defined ratio (81-90 in 2026; 81-90 and 91-99 in 2025).
3. **Flag accounting read two ways.** "Flagged bins' touchdown gaps" is ambiguous: the *literal* reading takes both parts (snap and rate) of any bin flagged on any
   measure in both samples; the *part-specific* reading takes the snap part if snaps are flagged and the rate part if touchdowns per snap are flagged. Both are reported;
   the 70% rule is judged on the literal reading, the part-specific one is the cautious bound.
