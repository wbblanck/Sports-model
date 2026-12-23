# Backup TabPFN forecast: 2026 week 16, HOU at PHI (kickoff 2026-12-24 20:15 ET)

Written and committed before kickoff. This is the first run of the forecasts inside Refresh all, so this copy exists in case
that run does not happen or fails.

**Which one counts (fixed now, before the game):** if main holds a forecast for 2026_16_HOU_PHI saved before kickoff, that
one is the record and this backup is never used. Only if main holds none is this one added to
data/live/tabpfn_forecasts/, unchanged, with a dated note saying so. It is never chosen by comparing the two or after seeing
a result.

Made in a Claude session with the code of main at 434a309 (the manifest's "commit" field names a
temporary copy), scripts/props_ml_forecast.py 2026 16 --within=48, injury snapshot 20261223T0230Z_w16.json.gz (saved here).
Its injury news is from Tuesday night ET, so it is older than what a game-day run would use.
