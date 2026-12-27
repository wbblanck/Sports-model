# 2026 week 16: which games here are backups

CIN at IND and WAS at MIN were saved by the GitHub run on 2026-12-26 21:03 UTC, before kickoff.

HOU at PHI (noted 2026-12-24, after kickoff): no timer run of Refresh all started, and the runs started by hand that day were
all more than 6 hours before kickoff, so main held no forecast saved before kickoff (2026-12-24 20:15 ET). Under the rule written before the game (data/live/tabpfn_backup/README.md), the
backup is the record. Its rows are copied unchanged from data/live/tabpfn_backup/2026_w16/, committed on 2026-12-23 02:33 UTC
(commit 9240e60).

GB at CHI, BUF at DEN and LA at SEA (noted 2026-12-27 UTC, after the games): main held no forecast saved before kickoff, so the
backup is the record. Its rows are copied unchanged from data/live/tabpfn_backup/2026_w16_fri_sat/, committed on 2026-12-25 UTC
(commit 552e5d7), before the first of these kickoffs.

Both backups were made in a Claude session. Each one's injury snapshot is in its own folder. The manifest marks their runs
"from_backup": true. The commit named in each backup run is a
temporary copy of main made in that session, so it is not in this repository. The Friday run's "target_rows_sha256" covers the
five games that run forecast, of which the three above are used here.

The agreement tracker's TabPFN side rule reads these folders, so its next build adds sides for these four games, after their
results are known, from the forecasts and price snapshots saved before kickoff.
