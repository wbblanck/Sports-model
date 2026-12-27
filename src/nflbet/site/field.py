"""Team marks, and how a graded pick's stat added up play by play (nflverse play-by-play)."""
from __future__ import annotations

import polars as pl

TEAMS = "ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET GB HOU IND JAX KC LA LAC LV MIA MIN NE NO NYG NYJ PHI PIT SEA SF TB TEN WAS".split()
FIX = {"JAC": "JAX", "LAR": "LA", "WSH": "WAS"}

# market -> (who gets the credit, the column that is added up). Checked against the recorded results before anything is drawn.
CREDIT = {"rec": ("receiver_player_id", "complete_pass"), "rec_yds": ("receiver_player_id", "receiving_yards"), "rush_att": ("rusher_player_id", "rush_attempt"),
          "rush_yds": ("rusher_player_id", "rushing_yards"), "pass_att": ("passer_player_id", "pass_attempt"), "pass_yds": ("passer_player_id", "passing_yards"),
          "pass_cmp": ("passer_player_id", "complete_pass")}
PBP = ["game_id", "season_type", "home_team", "away_team", "total_home_score", "total_away_score", "week", "play_id", "qtr", "time", "game_seconds_remaining", "time_of_day", "play_type", "two_point_attempt", "sack",
       *sorted({c for pair in CREDIT.values() for c in pair})]


def tile(team: str | None, cls: str = "") -> str:
    """A team's square mark (assets/logos.css)."""
    t = FIX.get(team or "", team or "")
    return f'<i class="tl {t if t in TEAMS else ""} {cls}" aria-hidden="true"></i>'


# ------------------------------------------------------------------------------------------------ play by play

def plays(pbp: pl.DataFrame | None, week: int, pid: str, market: str) -> pl.DataFrame | None:
    if pbp is None or market not in CREDIT:
        return None
    who, col = CREDIT[market]
    q = pbp.filter(pl.col("week") == week, pl.col(who) == pid, pl.col("two_point_attempt").fill_null(0) == 0, pl.col("play_type").is_in(["pass", "run", "qb_spike", "qb_kneel"]))
    if market == "pass_att":
        q = q.filter(pl.col("sack").fill_null(0) == 0)
    return q.with_columns(pl.col(col).fill_null(0).alias("gain")).filter(pl.col("gain") != 0).sort("play_id")


def elapsed(r: dict) -> float:
    """Game seconds since kickoff. Overtime runs on from 3,600."""
    q = int(r["qtr"] or 1)
    if q <= 4:
        return 3600 - float(r["game_seconds_remaining"] or 0)
    m, s = (str(r["time"] or "0:00").split(":") + ["0"])[:2]
    return 3600 + max(0, 600 - int(m or 0) * 60 - int(s or 0))


def climb_data(pbp: pl.DataFrame | None, r: dict) -> dict | None:
    """The stat after every play that moved it. None unless the total matches the graded result exactly."""
    q = plays(pbp, int(r["week"]), r["player_id"], r["market"])
    if q is None or r.get("actual") in (None, "") or not q.height:
        return None
    t, pts = 0.0, []
    for p in q.to_dicts():
        t += float(p["gain"])
        pts.append([wall(p["time_of_day"]), round(elapsed(p)), round(t, 1), f'{"OT" if (p["qtr"] or 0) > 4 else "Q" + str(int(p["qtr"]))} {p["time"]}'])
    if abs(t - float(r["actual"])) > 0.01:
        return None
    return {"g": q["game_id"][0], "q": pts}


def wall(ts) -> int:
    """Clock time of a play, in seconds since the epoch, or 0 when nflverse has none."""
    import datetime as dt
    try:
        return int(dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp())
    except ValueError:
        return 0


def clocks(pbp: pl.DataFrame, gids: set[str]) -> dict[str, list[list[int]]]:
    """For each game, clock time against game time about every eight plays, so a replay runs at the pace the game did."""
    out = {}
    for g in sorted(gids):
        rows = [(wall(p["time_of_day"]), round(elapsed(p))) for p in pbp.filter(pl.col("game_id") == g, pl.col("time_of_day").is_not_null(), pl.col("qtr").is_not_null()).sort("play_id").to_dicts()]
        rows = [x for x in rows if x[0]]
        if len(rows) < 20:
            continue
        keep, hi = [], (0, -1)
        for i, x in enumerate(rows):
            if (i % 8 == 0 or i == len(rows) - 1) and x[0] >= hi[0] and x[1] >= hi[1]:
                keep.append(list(x))
                hi = x
        out[g] = keep
    return out
