# Underdog line-gap test: pre-registration (2026-12-09)

Will (2026-12-09), after reading a PropsEdge article ("How to Win on Underdog Fantasy", 2026-09-26): option (b), a
pre-registered test of its central claim. This file is committed **before any outcome for the sampled games is read** and before
the analysis code is written. It is a test, not a tracker: no pick, tab or entry list comes out of it. A tab built on its result would
need its own CLAUDE.md exception (a ninth) and its own pre-registration.

## What was read before this was written (disclosure)
- The saved ParlayAPI snapshots (`data/live/parlay/`) were read for **counts only**: how many Underdog lines match DK/FanDuel
  (14,471 of 25,292 over-lines, 57%) and how many legs would meet the rule below (counts in "Sample"). No stat, result or grade was read.
- Underdog's payout table was read from its help center (2026-12-09). The same-line check earlier in this thread (0.4% of legs clear
  the 3-pick break-even) compared Underdog's line to books at the **same** line against de-vigged book probabilities, and used no outcomes.
- Because the hypothesis comes from an outside article and is fixed here before outcomes are read, the pooled test is a single pre-registered test, not
  an exploration result. There is no earlier season of Underdog lines to explore on.

## Claim being tested
The article says the edge is not in picks that match the sportsbooks, but in Underdog lines that sit away from the sportsbook line
in the pick's favour: take "Higher" where Underdog's number is lower than the books', "Lower" where it is higher. We test the plainest form
of that claim with no probability model:

**H1.** A leg whose Underdog line is better for its side than the DK/FanDuel line by at least 5% of the book line returns more than
nothing at Underdog's own per-pick price. (Nothing = break-even at the price the app charges, including the app's margin.)

## Definitions
- **Underdog leg:** one side (over or under) of an Underdog standard, full-game player line in the markets S1 uses (pass_yds, pass_att,
  pass_cmp, rush_yds, rush_att, rec, rec_yds, pass_rush_yds, rush_rec_yds), as parsed by `nflbet.sources.parlay.parse_pickem`
  (period FULL only; a side whose reported decimal is not within 0.04 of sqrt(3.5) x its multiplier is dropped).
- **Per-pick cost c** = 1 / (sqrt(3.5) x m), m = the leg's payout multiplier as Underdog reports it (the 2-pick standard entry pays 3.5x,
  Underdog help center, 2026-12-09). **Return** of a graded leg = 1/c - 1 if it wins, -1 if it loses, 0 for a push (the your-venues convention,
  docs/your_venues_rules.md). It is the expected-value equivalent of a 2-pick entry's leg, not an entry ledger.
- **Book line:** the DK/FanDuel line for the same game, player and market in the same snapshot, used only if every book that has the prop shows the
  **same** line. Otherwise the leg is not eligible.
- **Favourable gap (relative)** = (Underdog line - book line) / book line for an under; (book line - Underdog line) / book line for an over; the
  book line must be above zero.
- **Snapshot:** for each game, the **last** saved ParlayAPI snapshot taken **before kickoff** that has the leg. Kickoff = the `commence_time` of the
  game in the snapshot. A leg is one row per (game, player, market, side): later snapshots replace earlier ones; none after kickoff is used.

## Sample
- **One pooled test, weeks 8-18 of 2026:** every committed ParlayAPI snapshot of a 2026 regular-season game with Underdog rows (they start part-way
  through week 8; earlier snapshots hold DK and FanDuel only), through the last week-18 game. Weeks 14-18 snapshots come from the manual S1 and mix runs
  already made before kickoff (no schedule or cron is added for them). A game with no pre-kickoff snapshot is dropped, not back-filled.
- **Counts under the rule so far** (`scripts/pickem_gap_test.py --counts`, no outcome read): 8,242 Underdog legs in weeks 8-13, 5,538 of them with a unanimous
  DK/FanDuel line, **291 with a favourable gap of 5% or more**. So the sample is small now and grows only as weeks 14-18 are saved.
- **Design change, made before any outcome was read:** this file first had two separate tests (T1 on weeks 8-13, T2 on weeks 14-18). The counts above showed
  T1 alone could not reach its own 300-leg minimum and would be nearly blind to anything but a very large edge, so the test was pooled instead of spending
  a one-shot on it. Any look before the end is descriptive (`--interim`), as CLAUDE.md requires of interim looks.
- The test is run **once, after the last week-18 kickoff**, and the runner refuses earlier, with uncommitted changes, or a second time.

## Outcome
nflverse player stats via `props.core.load_stats`, matching players with `props.core.join`: a matched player with no stat row but offensive snaps is graded 0; no
snaps = void (as books and Underdog do); an ambiguous or unmatched name is excluded and counted in the report. Pushes return 0 and stay in the sample.

## Test
- **Statistic:** mean return per leg over eligible, graded legs with a favourable gap of 5% or more.
- **Pass:** mean return above 0 with a one-sided p < 0.05, at least 300 such graded legs and at least 4 weeks present. p from a game-clustered
  bootstrap, 10,000 resamples, seed 0 (resample games, keep each game's legs together; p = share of resamples with mean <= 0).
- **Verdict:** a pass is a screen. A tab or any entry list would still need its own CLAUDE.md exception and pre-registration, ideally on lines saved after
  this result. A fail, or too few legs, means the idea cannot be shown from this sample; the 3-pick-tab idea based on this article is then closed for 2026.
  "Cannot tell" is a valid result.
- **Multiplicity:** one primary rule, so no Holm adjustment is needed.

## Power (stated before the result)
Return per leg has a standard deviation near 0.93 (a win of about +0.87 against a loss of -1 at a 55% hit rate). With 291 legs the standard error is about
0.055, so the smallest true mean return the test can detect with 80% power at one-sided 0.05 is about **+14%** per leg; with 600 legs about +10%. A true edge
of +3% to +5% would not be seen. A fail therefore means "no large edge", not "no edge".

## Descriptive only (reported, not tested, no pass or fail)
- Mean return and hit rate in gap bins (any favourable gap, 3%, 8%, 10%, 15%), by market, and by week.
- **Controls:** same-line legs (gap zero) and unfavourable-gap legs (Underdog line worse for the side by 5% or more). A real line effect predicts the
  controls sit below the favourable group; if they all sit about the same, the line gap is not what is moving results.
- Hit rate against the books' own no-vig probability for the same-line legs (calibration of the reference).
- Number of legs excluded for unmatched names, voids, and non-unanimous book lines.

## Known-answer checks before any real outcome is read
`scripts/pickem_gap_test.py` is validated first on hand cases (cost, return, win/loss/push, clustering) and on planted data: a planted +12% edge in
favourable-gap legs is found, a planted zero edge is not (the false-positive share over 200 draws stays near 5%).

## Not allowed
Changing the 5% rule, the cost rule or the sample after seeing a result; adding thresholds, markets or venues as tested hypotheses because a descriptive
bin looks good; using PrizePicks or Sleeper (not priced per leg here); running the primary test more than once; any schedule.
