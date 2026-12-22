# Game simulator: missing-rule additions (pre-registration, 2026-12-04)

Requested by Will (2026-12-04) after the rules audit. Committed before any new rate table or new engine output exists.
Builds on `gamesim_refit_preregistration.md` (same fit sample: 2025 weeks 1-18 and 2026 weeks 1-12; held-out: 2026 weeks 14-18).

## Additions (all behind an `ext` switch in `engine.simulate`; `ext=None` reproduces today's engine exactly)
1. **No try after a game-ending overtime touchdown.** The try is skipped when the six points already end the game under the
   overtime rule in force (2022-2024 sudden-death rules, 2025 both-teams rule).
2. **Timeouts.** Three per half per team (two per overtime period), reset at the half. A team uses one after a
   clock-running play with a league probability by time bucket, whether it is trailing/tied/leading, and timeouts left
   (fitted). A timeout stops the clock after the play. Seconds-per-snap tables are refit on 2025-26 using plays *not*
   followed by a timeout, so timeouts are not counted twice.
3. **Spikes.** After a clock-running play, an offense that is not leading spikes by league probability by time bucket and
   down (fitted); a spike uses a down, gains nothing, stops the clock, and takes a fitted number of seconds.
4. **Kneel-downs.** The leading offense kneels when the remaining kneel-downs can run out the clock given the defense's
   timeouts (40 s per kneel without a timeout, 3 s with one; the defense calls a timeout when time remains). Replaces the
   fixed "2:00 left" rule. This is a rule-based decision, not a fitted one.
5. **Onside kicks.** After a score, a kicking team that is trailing attempts one by league probability by score margin and
   time bucket (fitted); recovery probability and start positions from 2025-26 attempts.

## Not added, and why
- **Declined penalties:** a declined foul changes nothing, so there is nothing to model.
- **Offsetting fouls:** replay of the down, already how accepted no-play fouls are treated.
- **Fouls on kicks:** kickoff start positions are measured at the first snap, so accepted kickoff fouls are already inside them.
- **Loss-of-down fouls (e.g. intentional grounding):** rare; left out and listed as still missing.

## Known answers first (hand cases, before any league-average run)
1. Overtime: a first-possession TD under the 2022-2024 rule ends the game at margin 6 (no try); under the 2025 rule it does not end the game and a try is played.
2. Kneel: leading, 1:00 left, 1st down, defense with 0 timeouts kneels; with 3 timeouts at 2:00 it does not kneel on 1st down.
3. Timeouts: counts never go below 0 or above 3; they reset at the half.
4. Onside: with the kicking team leading, attempts are zero.

## Descriptive checks (fit sample, in-sample; held-out 2026 weeks 14-18 judged once after week 18)
Per game vs real: timeouts used per team per half, spikes, kneel-downs, onside attempts and recoveries, overtime decided-game
margin shares (6 vs 7), snaps, punts, 4th-down go share, safeties. Pass for the held-out weeks = each within 15% of real
(counts under 0.5 per game within 0.1 absolute). Reported either way. No betting claim: 2025 is in the fit.
