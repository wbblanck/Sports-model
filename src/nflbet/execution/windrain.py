"""Wind-and/or-rain unders tracker C1 (docs/wind_rain_rules.md): pure logic, no network.

A game is flagged when its forecast wind is at least 15 mph or its forecast rain/snow is at least 1.0 mm, both over
the kickoff hour and the next three (market-hawk's bad-weather guard, thresholds copied unchanged). A flagged game
is an under pick. Eligibility, the official-row rule and grading are the wind tracker's (execution.wind).
"""
from __future__ import annotations

import datetime as dt

from nflbet.execution import wind as W

WIND_MPH = 15.0
PRECIP_MM = 1.0
HOURS = 4                      # kickoff hour and the next three
START_KICKOFF_UTC = "2026-12-08T00:00Z"   # games kicking off at or after this count (first after the rules commit)


def window(hourly: dict[str, tuple[float | None, float | None]], kickoff: dt.datetime) -> tuple[float, float] | None:
    """hourly: {'YYYY-MM-DDTHH:00' (UTC): (wind mph, precipitation mm)}. Returns (mean wind mph, summed precipitation
    mm) over the kickoff hour (rounded down) and the next three, or None if any of the four hours is missing."""
    start = kickoff.astimezone(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
    winds, rain = [], []
    for i in range(HOURS):
        v = hourly.get((start + dt.timedelta(hours=i)).strftime("%Y-%m-%dT%H:00"))
        if v is None or v[0] is None or v[1] is None:
            return None
        winds.append(float(v[0]))
        rain.append(float(v[1]))
    return sum(winds) / len(winds), sum(rain)


def trigger(wind_mph: float | None, precip_mm: float | None) -> str:
    """'wind', 'rain', 'both' or '' (not flagged; also '' when either value is missing)."""
    if wind_mph is None or precip_mm is None:
        return ""
    w, r = wind_mph >= WIND_MPH, precip_mm >= PRECIP_MM
    return "both" if w and r else ("wind" if w else ("rain" if r else ""))


def counts(kickoff_utc: str) -> bool:
    """Whether a game with this ISO kickoff is in the sample (kickoff at or after START_KICKOFF_UTC)."""
    return kickoff_utc >= START_KICKOFF_UTC


__all__ = ["window", "trigger", "counts", "WIND_MPH", "PRECIP_MM"]
