"""Step 0 for docs/kickoff_timezone_preregistration.md: schedule fields only (no scores, no spreads, no results).

Usage: python -I scripts/kickoff_tz_step0.py <schedules.parquet>
"""
import sys
import pandas as pd

EAST = {"BUF","MIA","NE","NYJ","NYG","PHI","BAL","WAS","PIT","CLE","CIN","ATL","CAR","JAX","TB","DET","IND"}
PACIFIC = {"LV","OAK","LA","LAC","SD","SEA","SF"}  # STL (St. Louis, Central) is not Pacific; Amendment 2
COLS = ["season", "week", "game_type", "gameday", "weekday", "gametime", "home_team", "away_team", "location"]


def load(path):
    return pd.read_parquet(path, columns=COLS)


def clock(s, weekday=None, season=None):
    """Eastern clock hour. Amendment 2: nflverse stores 2000-2005 Monday-night kickoffs as '09:00' (9 PM, no
    AM/PM); a Monday '09:00' in a season up to 2005 is read as 21:00."""
    h = s.str.slice(0, 2).astype(float)
    m = s.str.slice(3, 5).astype(float)
    out = h + m / 60.0
    if weekday is not None:
        fix = (s == "09:00") & (weekday == "Monday") & (season <= 2005)
        out = out.where(~fix, out + 12.0)
    return out


def classify(d):
    d = d.copy()
    d["hours"] = clock(d["gametime"], d["weekday"], d["season"])
    pair = ((d.home_team.isin(EAST) & d.away_team.isin(PACIFIC)) | (d.home_team.isin(PACIFIC) & d.away_team.isin(EAST)))
    d["pair"] = pair & (d.location == "Home")
    d["evening"] = d.pair & (d.hours >= 20.0)
    d["day"] = d.pair & (d.hours >= 12.5) & (d.hours <= 17.0)
    return d


def main(path):
    d = load(path)
    print("columns:", list(d.columns))
    print("dtypes:", d.dtypes.astype(str).to_dict())
    print("game types:", d.game_type.value_counts().to_dict())
    d = d[d.game_type == "REG"].copy()
    print("REG rows:", len(d), "seasons", d.season.min(), d.season.max())
    print("missing gametime by season (REG):", d.gametime.isna().groupby(d.season).sum()[lambda s: s > 0].to_dict())
    d = d[d.gametime.notna()]
    d["hours"] = clock(d.gametime, d.weekday, d.season)
    print("\nEastern-clock sanity: most common (weekday, gametime):")
    print(d.groupby(["weekday", "gametime"]).size().sort_values(ascending=False).head(14).to_string())
    print("\nLocation values:", d.location.value_counts().to_dict())
    nz = d[d.location != "Home"][["season", "week", "weekday", "gametime", "home_team", "away_team", "location"]]
    print("\nNeutral-site rows (weeks, times):")
    print(nz[nz.season >= 2017].to_string(index=False))
    codes = set(d.home_team) | set(d.away_team)
    print("\nteam codes:", sorted(codes))
    print("codes outside EAST/PACIFIC/other known:", sorted(codes - EAST - PACIFIC))
    c = classify(d)
    by = c.groupby("season").agg(pair=("pair", "sum"), evening=("evening", "sum"), day=("day", "sum"))
    print("\nEastern-vs-Pacific pairs, qualifying evening (>=20:00) and daytime (12:30-17:00), by season (REG):")
    print(by.to_string())
    ev = by.loc[1999:2011, "evening"].sum()
    print("\n1999-2011 qualifying evening games:", int(ev), "(must be <= 42 to match Smith's Set 2 n=42, 1995-2011)")
    post = by.loc[2012:2025]
    print("2012-2025 evening N =", int(post.evening.sum()), " daytime N =", int(post.day.sum()))
    print("2026 (all weeks present in file) evening, day:", by.loc[2026, ["evening", "day"]].to_dict() if 2026 in by.index else None)
    print("\nEvening games by weekday 2012-2025:")
    print(c[c.evening & (c.season >= 2012) & (c.season <= 2025)].groupby("weekday").size().to_dict())
    print("Evening games with kickoff 20:00 exactly, 2012-2025:", int(((c.hours == 20.0) & c.evening & c.season.between(2012, 2025)).sum()))
    print("Evening game clock values 2012-2025:", c[c.evening & c.season.between(2012, 2025)].gametime.value_counts().to_dict())


if __name__ == "__main__":
    main(sys.argv[1])
