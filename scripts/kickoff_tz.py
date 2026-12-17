"""Definitions for docs/kickoff_timezone_preregistration.md (P1 literature replication, P2 body-clock term).

Schedule-only helpers: nothing here reads a score or a spread except p1_x, which is only called by the confirm script.
"""
from datetime import datetime
from zoneinfo import ZoneInfo

import numpy as np

ET = ZoneInfo("America/New_York")
ZONE = {t: "America/New_York" for t in "BUF MIA NE NYJ NYG PHI BAL WAS PIT CLE CIN ATL CAR JAX TB DET".split()}
ZONE.update({"IND": "America/Indiana/Indianapolis", "DEN": "America/Denver", "ARI": "America/Phoenix"})
ZONE.update({t: "America/Chicago" for t in "CHI GB MIN KC HOU DAL TEN NO STL".split()})
ZONE.update({t: "America/Los_Angeles" for t in "LV OAK LA LAC SD SEA SF".split()})   # Amendment 2: OAK, SD, STL added
EAST = {t for t, z in ZONE.items() if z in ("America/New_York", "America/Indiana/Indianapolis")}
PACIFIC = {t for t, z in ZONE.items() if z == "America/Los_Angeles"}
REF_HOUR = 14.0


def clock_hours(gametime, weekday, season):
    """Eastern clock hour (float) or nan. Amendment 2: a Monday '09:00' in a season up to 2005 is 21:00."""
    if gametime is None or gametime != gametime:
        return float("nan")
    h = int(gametime[:2]) + int(gametime[3:5]) / 60.0
    if gametime == "09:00" and weekday == "Monday" and season <= 2005:
        h += 12.0
    return h


def body_hour(gameday, hours, team):
    """Clock hour (fractional) in the team's home zone when the game kicks off at Eastern clock `hours` on `gameday`."""
    y, m, d = (int(v) for v in gameday.split("-"))
    k = datetime(y, m, d, int(hours), int(round((hours % 1) * 60)), tzinfo=ET)
    loc = k.astimezone(ZoneInfo(ZONE[team]))
    return loc.hour + loc.minute / 60.0


def x_term(gameday, hours, home, away, location, ref=REF_HOUR):
    """P2 term X = D_visitor - D_home (hours); 0 for neutral-site games or missing kickoff clock."""
    if location != "Home" or hours != hours:
        return 0.0
    return abs(body_hour(gameday, hours, away) - ref) - abs(body_hour(gameday, hours, home) - ref)


def x_rows(rows, ref=REF_HOUR):
    """rows: dicts with season, weekday, gameday, gametime, home_team, away_team, location. Returns (hours, X) lists. Uses no outcome column."""
    hours = [clock_hours(r["gametime"], r["weekday"], r["season"]) for r in rows]
    xs = [x_term(r["gameday"], h, r["home_team"], r["away_team"], r["location"], ref) for r, h in zip(rows, hours)]
    return hours, xs


def add_x(df, ref=REF_HOUR):
    """Same for a pandas frame (used by the explore and confirm scripts): adds hours and X."""
    out = df.copy()
    cols = ["season", "weekday", "gameday", "gametime", "home_team", "away_team", "location"]
    out["hours"], out["X"] = x_rows(out[cols].to_dict("records"), ref)
    return out


def p1_group(home, away, location, hours):
    """'evening' (>= 20:00), 'day' (12:30-17:00 inclusive) or None, for a non-neutral Eastern-versus-Pacific game."""
    if location != "Home" or hours != hours:
        return None
    if not ((home in EAST and away in PACIFIC) or (home in PACIFIC and away in EAST)):
        return None
    if hours >= 20.0:
        return "evening"
    if 12.5 <= hours <= 17.0:
        return "day"
    return None


def p1_x(home, away, result, spread_line):
    """Pacific team's margin minus the points the Pacific team is favoured by (positive = Pacific beat the spread).
    result = home - away; spread_line > 0 means the home team is favoured by that many points (nflverse); push -> nan."""
    pac_home = home in PACIFIC
    margin = result if pac_home else -result
    fav = spread_line if pac_home else -spread_line
    x = margin - fav
    return float("nan") if x == 0 else float(x)


def cluster_boot(score, clusters, reps=4000, seed=7, tail=0.025):
    """Mean with a cluster-bootstrap interval (resampling clusters, as gamesim.ftn_test.cluster_interval)."""
    score = np.asarray(score, float)
    cl, inv = np.unique(clusters, return_inverse=True)
    cs, cw = np.bincount(inv, weights=score), np.bincount(inv)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(cl), (reps, len(cl)))
    est = cs[idx].sum(1) / cw[idx].sum(1)
    return float(cs.sum() / cw.sum()), float(np.quantile(est, tail)), float(np.quantile(est, 1 - tail))


def fit_ct(resid, nn, X):
    """Least squares, no intercept: resid ~ c*nn + t*X. Returns (c, t, se_t)."""
    A = np.column_stack([nn, X]).astype(float)
    beta, *_ = np.linalg.lstsq(A, resid, rcond=None)
    e = resid - A @ beta
    s2 = e @ e / (len(resid) - 2)
    cov = s2 * np.linalg.inv(A.T @ A)
    return float(beta[0]), float(beta[1]), float(np.sqrt(cov[1, 1]))
