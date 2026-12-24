# January 13 check: a detail the plans left open (2026-12-24)

Scope: the weeks 15-18 per-game table of `gamesim_five_piece_preregistration.md` ("how this joins the January 13 check"),
step C arm and step C + package arm only.

Neither that plan nor `gamesim_january_next_version.md` states the first play-by-play season or the call order for these two
arms. Set here, to match the two columns added by the next-version plan:

- Inputs from one `package.build` call on play-by-play 2015-2026, league level season 2025.
- For each arm, one call with the 2026 weeks 2-12 games and a second call with the weeks 15-18 games, each sorted by week
  then `game_id`, `run.py`'s default chunk size. 4,000 simulations per game, seed 101.

No week 15-18 score or play had been read for this check when this was written. Week 15 had already been played. Nothing
else registered changes. The thread that added the next-version columns agreed that neither plan settles this.
