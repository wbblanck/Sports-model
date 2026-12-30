# Amendment to the anytime touchdown price tests, 2026-12-28

`scripts/props_tabfm_td.py` changed after the DraftKings-style price test and the Kalshi test had both run. Two lines of its
report stage used f-string syntax that needs Python 3.12; the project supports 3.11 and its checks run on 3.11, so the two
test files could not be imported there and the checks failed on main.

- No rule, sample, number or pass criterion changed. Rebuilt on 3.11, the report's generated text matches
  `docs/props_tabfm_td.md`; the only differences are the sections added to that file by hand after its review.
- SHA-256 of the file that ran, as recorded in `docs/props_tabfm_td_lock.json` and `docs/props_tabfm_kalshi_lock.json`:
  `b95669e2907309002849fe4ceee23b4dddc9ac5482bb5464dbe901a5ecee7f5a` (commit 419728c).
- SHA-256 now: `aedd5af1ba5c64ea75b809bd1780060bda314ffb650fcc2d0bb3704e11f69188`.
- The two lock files are left as they were. Their stages therefore refuse to run on the new file; to rerun a locked stage,
  check out commit 419728c.
