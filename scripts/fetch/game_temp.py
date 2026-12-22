"""Game-time temperature (deg F) and wind (knots) per outdoor game, 2017-2026 weeks 1-12 of 2026, for docs/gamesim_weather_preregistration.md.
Runs in GitHub Actions (the sandbox cannot reach Open-Meteo). Same sample, window and archive as game_wind.py; reads only where and when
games were played (no scores, no lines).

  python scripts/fetch/game_temp.py     # data/weather/game_temp.csv: game_id, stadium_id, kickoff_utc, temp_f, wind_kn

Resumable: finished stadium-seasons are appended to game_temp_partial.csv and skipped on the next run; game_temp.csv is written only when
every stadium-season is done."""
from __future__ import annotations

import csv
import datetime as dt
import sys
import time
import urllib.error

import nflreadpy as nfl
import polars as pl

from nflbet import config
from nflbet.sources import weather

DIR = config.ROOT / "data" / "weather"
SEASONS = list(range(2017, 2027))
LAST_2026_WEEK = 12
ARCHIVE_LAG_DAYS = 7
BUDGET_S = 300 * 60
FIELDS = ["game_id", "stadium_id", "season", "kickoff_utc", "temp_f", "wind_kn"]


def sample_games() -> pl.DataFrame:
    s = nfl.load_schedules(seasons=SEASONS).select(["game_id", "season", "week", "gameday", "gametime", "stadium_id",
                                                     "roof", "location", "game_type"])
    s = s.filter(pl.col("game_type") == "REG", pl.col("location") != "Neutral", pl.col("roof").is_in(["outdoors", "open"]),
                 pl.col("gameday").is_not_null(), pl.col("gametime").is_not_null())
    return s.filter((pl.col("season") < 2026) | (pl.col("week") <= LAST_2026_WEEK))


def main() -> None:
    import csv as _csv
    coords = {r["stadium_id"]: (float(r["lat"]), float(r["lon"])) for r in _csv.DictReader(open(DIR / "stadiums.csv"))}
    g = sample_games()
    missing = sorted(set(g["stadium_id"].to_list()) - set(coords))
    if missing:
        sys.exit(f"stadiums without coordinates: {missing}")
    cutoff = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=ARCHIVE_LAG_DAYS)).date().isoformat()
    g = g.filter(pl.col("gameday") < cutoff)
    part = DIR / "game_temp_partial.csv"
    done = set()
    if part.exists():
        done = {(r["stadium_id"], int(r["season"])) for r in csv.DictReader(open(part))}
    else:
        with open(part, "w", newline="") as f:
            csv.DictWriter(f, FIELDS).writeheader()
    groups = list(g.group_by(["stadium_id", "season"], maintain_order=True))
    todo = [(k, grp) for k, grp in groups if (k[0], int(k[1])) not in done]
    print(f"{len(groups)} stadium-seasons, {len(done)} already done, {len(todo)} to fetch", flush=True)
    t0 = time.monotonic()
    for (sid, season), grp in todo:
        lat, lon = coords[sid]
        kicks = [weather.kickoff_utc(d, t) for d, t in zip(grp["gameday"], grp["gametime"])]
        start, end = min(kicks).date() - dt.timedelta(days=1), max(kicks).date() + dt.timedelta(days=1)
        res = None
        while res is None:
            if time.monotonic() - t0 > BUDGET_S:
                print(f"time budget used at {sid} {season}; partial file kept, next run resumes", flush=True)
                return
            try:
                res = weather.fetch_hourly_temp_wind(lat, lon, start, end)
            except urllib.error.HTTPError as e:
                if e.code != 429:
                    raise
                print(f"rate limited at {sid} {season}; waiting", flush=True)
                time.sleep(120)
        temp, wind = res
        with open(part, "a", newline="") as f:
            w = csv.DictWriter(f, FIELDS)
            for gid, k in zip(grp["game_id"], kicks):
                tm, wm = weather.window_mean(temp, k), weather.window_mean(wind, k)
                w.writerow({"game_id": gid, "stadium_id": sid, "season": season, "kickoff_utc": k.strftime("%Y-%m-%dT%H:%MZ"),
                            "temp_f": "" if tm is None else round(tm, 2), "wind_kn": "" if wm is None else round(wm, 2)})
        print(f"{sid} {season}: {grp.height} games", flush=True)
    pl.read_csv(part).drop("season").sort("game_id").write_csv(DIR / "game_temp.csv")
    print(DIR / "game_temp.csv")


if __name__ == "__main__":
    main()
