"""The football pieces of the dashboard: team tiles, the strip of turf with the prop's line on it, a stat climbing toward its line play by play, and the
wall of graded picks. Everything here is drawn from the committed records, nflverse game logs and nflverse play-by-play."""
from __future__ import annotations

import json

import polars as pl

from nflbet.site.parts import data_attr, esc

TEAMS = "ARI ATL BAL BUF CAR CHI CIN CLE DAL DEN DET GB HOU IND JAX KC LA LAC LV MIA MIN NE NO NYG NYJ PHI PIT SEA SF TB TEN WAS".split()
FIX = {"JAC": "JAX", "LAR": "LA", "WSH": "WAS"}

# market -> (who gets the credit, the column that is added up). Checked against the recorded results before anything is drawn.
CREDIT = {"rec": ("receiver_player_id", "complete_pass"), "rec_yds": ("receiver_player_id", "receiving_yards"), "rush_att": ("rusher_player_id", "rush_attempt"),
          "rush_yds": ("rusher_player_id", "rushing_yards"), "pass_att": ("passer_player_id", "pass_attempt"), "pass_yds": ("passer_player_id", "passing_yards"),
          "pass_cmp": ("passer_player_id", "complete_pass")}
PBP = ["game_id", "week", "play_id", "qtr", "time", "game_seconds_remaining", "time_of_day", "play_type", "two_point_attempt", "sack",
       *sorted({c for pair in CREDIT.values() for c in pair})]


def tile(team: str | None, cls: str = "") -> str:
    """A team's square mark, cut from one sheet of 32."""
    t = FIX.get(team or "", team or "")
    if t not in TEAMS:
        return f'<i class="tm none {cls}" aria-hidden="true"></i>'
    i = TEAMS.index(t)
    return f'<i class="tm {cls}" style="--x:{i % 8};--y:{i // 8}" aria-hidden="true"></i>'


def step(top: float) -> float:
    return next((s for s in (1, 2, 5, 10, 20, 25, 50, 100) if top / s <= 7), 100)


def lands(v: float, line: float, side: str) -> bool:
    return v != line and (v > line) == (side == "over")


def strip(games: list[tuple[int, str, float]], line: float, side: str) -> str:
    """A strip of turf from zero up. The yellow line is the prop's line, the lit side wins the bet, and each ball is where a recent game ended."""
    top = max([v for *_, v in games] + [line * 1.45, line + 1]) * 1.06
    s, x = step(top), lambda v: 3 + max(0.0, v) / top * 94
    yards = "".join(f'<i class="yd" style="left:{x(k * s):.1f}%"><u>{k * s:g}</u></i>' for k in range(int(top // s) + 1))
    seen: dict[int, int] = {}
    balls = ""
    for i, (w, o, v) in enumerate(games):
        k = round(x(v) / 5)
        n = seen[k] = seen.get(k, 0) + 1
        balls += f'<i class="bl{" hit" if lands(v, line, side) else ""}" style="left:{x(v):.1f}%;--k:{n - 1};--i:{i}" title="Week {w}, {esc(o)}: {v:g}"></i>'
    a, b = (0, x(line)) if side == "under" else (x(line), 100)
    hit = sum(lands(v, line, side) for *_, v in games)
    said = f"Last {len(games)} games: {', '.join(f'{v:g}' for *_, v in games)}. {hit} of {len(games)} landed {side} {line:g}." if games else f"Line {line:g}. No earlier game this season."
    return (f'<span class="fs" style="--u:{s / top * 94:.2f}%" role="img" aria-label="{said}"><i class="lit" style="left:{a:.1f}%;right:{100 - b:.1f}%"></i>{yards}'
            f'<i class="fd" style="left:{x(line):.1f}%"><b>{line:g}</b></i>{balls}</span>')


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


def span_of(d: dict, line: float) -> tuple[float, float]:
    """The chart's bottom and top: from zero, or lower when a player lost yards."""
    vs = [t for _, _, t, _ in d["q"]]
    low, top = min(0.0, *vs), max(*vs, line)
    return (low - (top - low) * 0.06 if low < 0 else 0.0), top + (top - low) * 0.22


def climb(d: dict, line: float, side: str, end: int) -> str:
    """The stat's path through the game on turf: up is more, the yellow line is the prop's line, the lit side wins."""
    low, top = span_of(d, line)
    y = lambda v: 100 - (v - low) / (top - low) * 100
    path, last = f"M0 {y(0):.1f}", 0.0
    for _, e, t, _ in d["q"]:
        path += f"H{e / end * 1000:.0f}V{y(t):.1f}"
        last = t
    qs = "".join(f'<i class="qt" style="left:{k * 900 / end * 100:.2f}%"><u>Q{k + 1}</u></i>' for k in range(4)) + (f'<i class="qt" style="left:{3600 / end * 100:.2f}%"><u>OT</u></i>' if end > 3600 else "")
    lit = f"top:{y(line):.1f}%;bottom:0" if side == "under" else f"top:0;bottom:{100 - y(line):.1f}%"
    return (f'<span class="cb" data-y="{low:g} {top:g}" role="img" aria-label="Finished with {last:g}, line {line:g}. {len(d["q"])} plays moved it."><i class="lit" style="{lit}"></i>{qs}<i class="fl2" style="top:{y(line):.1f}%"><b>{line:g}</b></i>'
            f'<svg viewBox="0 0 1000 100" preserveAspectRatio="none" aria-hidden="true"><path d="{path}H1000" vector-effect="non-scaling-stroke"/></svg><i class="bl end" style="left:100%;top:{y(last):.1f}%"></i></span>')


def wall_of(picks: list[dict]) -> str:
    """Every graded pick as its team's tile, week by week. Lit won, dark lost. picks: week, team, player, bet, result, rid."""
    wk: dict[int, list[dict]] = {}
    for p in picks:
        wk.setdefault(int(p["week"]), []).append(p)
    out = ""
    for w, ps in sorted(wk.items(), reverse=True):
        won, lost = sum(p["result"] == "W" for p in ps), sum(p["result"] == "L" for p in ps)
        out += (f'<li><span class="wn"><b>Week {w}</b>{won}–{lost}</span><span class="wt2">'
                + "".join(f'<button type="button" class="dc {p["result"]}" data-open="{esc(p["rid"])}" style="--i:{i}" aria-label="{esc(p["player"])} {esc(p["bet"])}, {"won" if p["result"] == "W" else "lost"}">{tile(p["team"])}</button>'
                          for i, p in enumerate(ps)) + "</span></li>")
    return f'<ul class="wall">{out}</ul>'


def replay_attr(clock: dict) -> str:
    return data_attr(clock) if clock else ""


def dumps(x) -> str:
    return esc(json.dumps(x, separators=(",", ":")))
