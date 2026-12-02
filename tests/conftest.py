import datetime as dt

import pytest


@pytest.fixture(autouse=True)
def _clock_before_novig_pregame_fee(monkeypatch):
    """Pin the clock the Novig fee rule reads to before 2026-12-01, so a test of a quote does not change on that date.
    Tests of the new rule pass `now` themselves."""
    from nflbet.sources import venues
    monkeypatch.setattr(venues, "now_utc", lambda: dt.datetime(2026, 11, 25, 12, tzinfo=dt.timezone.utc))
