# Test M: input check and builds for weeks 12 and 14 (2026-12-17)

Required by the amendment of 2026-12-17 (docs/engine_preregistration.md). Counts only; no probability was compared with a
price, and no log loss was computed.

## nflverse input check
Fresh 2026 nflverse downloads (cut before the target week) against the rows saved by the week 11 and week 13 builds:

| Table | Week 11 build vs fresh (weeks 1-10) | Week 13 build vs fresh (weeks 1-12) |
|---|---|---|
| snaps, pbp, rosters, schedule | identical | identical |
| player stats, columns the engines read | 9 rows with a changed `position` | identical |
| player stats, other columns | differ (names, headshot URLs, EPA/CPOE/air-yard columns) | differ in 5 (names, headshot URL, three EPA columns) |

The engines read only the stat columns in `player_week.STATS` plus `position`; EPA, air-yard and name columns are not used.
The 9 revised positions affect only data older than the week 13 build, which already matched. Weeks 12 and 14 are built from
the downloads made today; their saved inputs are in each week's `inputs/`.

## Builds (frozen parameters of A-1.0 and B-1.1; both frozen-record checks true; accounting violations none)
| Week | Games forecast | Games dropped (no snapshot) | Props matched | Dropped: price screens | Dropped: no forecast |
|---|---|---|---|---|---|
| 12 | 5 of 16 | 11 | 197 | 4 | 2 |
| 14 | 15 of 15 | 0 | 599 | 4 | 1 |

Week 13's `counts.json` was also written now (it had no counts file). Run with `PYTHONPATH=scripts python scripts/engine_forecast.py 2026 <week>`
then `scripts/engine_test_m.py --counts <week>`, at commit 37fc458 plus this change. The weekly interim and paper-fill steps were not run.

## Added 2026-12-22: week 13 used an early injury snapshot (since rebuilt by the amendment of 2026-12-22)
The week 13 forecast was built on Thursday 2026-12-03 (23:06 UTC), before Sunday's injury snapshot existed. For its 11 Sunday games
(kickoffs 2026-12-06, 1 PM ET on) `data/live/engine_forecasts/2026_w13/manifest.json` names `20261203T2300Z_w13.json.gz`, but
`20261206T1729Z_w13.json.gz` was saved later and is also before each of those kickoffs. The frozen rule asks for the latest snapshot
before kickoff. Of weeks 11 to 14 only week 13 is affected. The weekly job skips a week that already has a manifest, so the single
grading run after week 18 would use the early one unless a dated amendment allows a rebuild.
Disclosure: a reviewer rebuilt week 13 on 2026-12-22 and saw its log loss (same 260 props): Engine A 0.7603 as saved, 0.7580 rebuilt;
Engine B 0.7469 as saved, 0.7353 rebuilt. Nothing was replaced.
