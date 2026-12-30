"""Who starts at quarterback, and who is out, for simulator runs that look forward (docs/sim_starters.md).

nflverse's schedule names a starter before each game, and in 2026 week 16 it named one who did not play (MIA). So a run takes,
for each game not yet started, the highest quarterback on ESPN's depth chart whom ESPN's injury list does not have as absent,
and adds ESPN's Out and Doubtful players to nflverse's injury report. The schedule's name stays only where ESPN cannot say.

Two phases, told apart by the age of the ESPN snapshot: `gameday` if it was taken inside the 90 minutes before kickoff, when the
inactive list is out, else `projected`. A game that has started is never changed."""
from __future__ import annotations

import datetime as dt
import gzip
import json
import re
from pathlib import Path
from zoneinfo import ZoneInfo

import polars as pl

from nflbet.props import live as Lv
from nflbet.sources import depth as D, injuries as INJ

FRESH = dt.timedelta(minutes=15)                 # a saved snapshot this new is used as it is (the same run saved it)
INACTIVES = dt.timedelta(minutes=90)             # NFL inactive lists come out this long before kickoff
OUT = ["Out", "Doubtful"]                        # the two statuses the simulator's injury layer was fitted on
WORD = [*OUT, "Questionable", "Active"]          # ESPN statuses that replace nflverse's; a reserve list does not
SCRATCH = "Coach's Decision"                     # ESPN's detail for a healthy inactive: not an injury
POSITION = {"SAF": "S"}                          # nflverse's player table and injury report name safeties differently
LOG = Lv.LIVE / "sim_starters_2026.csv"
STAMP = "%Y%m%dT%H%MZ"


def _newest(folder: Path, week: int):
    """(time taken, body) of the newest saved snapshot for the week, or (None, None)."""
    files = sorted(folder.glob(f"*_w{week}.json.gz"))
    if not files:
        return None, None
    taken = dt.datetime.strptime(files[-1].name.split("_")[0], STAMP).replace(tzinfo=dt.timezone.utc)
    return taken, json.loads(gzip.decompress(files[-1].read_bytes()))


def _rows(parse, body) -> bool:
    """The body parses and holds something. An empty injury list would read as "nobody hurt"."""
    try:
        return body is not None and parse(body).height > 0
    except Exception:  # noqa: BLE001 - an odd answer is no answer
        return False


def _snapshot(kind: str, week: int, now: dt.datetime, fetch, root: Path, parse):
    """(time taken, body): the saved snapshot if it is fresh, else a new one (saved), else whatever usable one is saved."""
    try:
        taken, body = _newest(root / kind, week)
    except Exception:  # noqa: BLE001 - a damaged file
        taken, body = None, None
    if not _rows(parse, body):
        taken, body = None, None
    if taken is not None and now - taken <= FRESH:
        return taken, body
    try:
        new = fetch()
        if not _rows(parse, new):
            raise ValueError("no rows")
    except Exception as e:  # noqa: BLE001 - an ESPN failure never stops a run
        print(f"starters: ESPN {kind} fetch failed ({type(e).__name__}); using {'the snapshot of ' + taken.strftime(STAMP) if taken else 'the schedule'}")
        return taken, body
    path = root / kind / f"{now.strftime(STAMP)}_w{week}.json.gz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt") as f:
        json.dump(new, f)
    return now, new


def kickoffs(sched: pl.DataFrame, season: int, week: int) -> dict:
    """{game_id: kickoff in UTC} for the week (nflverse times are US Eastern)."""
    g = sched.filter(pl.col("game_type") == "REG", pl.col("season") == season, pl.col("week") == week)
    return {r["game_id"]: dt.datetime.fromisoformat(f"{r['gameday']}T{r['gametime'] or '00:00'}").replace(tzinfo=ZoneInfo("America/New_York"))
            .astimezone(dt.timezone.utc) for r in g.iter_rows(named=True)}


def scratches(body: dict) -> set[str]:
    """ESPN ids listed as healthy inactives. In the week they are left from the last game, so they say nothing."""
    out = set()
    for team in body.get("injuries", []):
        for it in team.get("injuries", []):
            if (it.get("details") or {}).get("type") != SCRATCH:
                continue
            for link in (it.get("athlete") or {}).get("links", []):
                if m := re.search(r"/id/(\d+)", link.get("href", "")):
                    out.add(m.group(1))
                    break
    return out


def pick(sched: pl.DataFrame, season: int, week: int, now: dt.datetime, chart: pl.DataFrame, hurt: pl.DataFrame,
         ids: dict, taken: dt.datetime | None, scratched: set[str] = frozenset()) -> pl.DataFrame:
    """One row per team in a game not yet started: the quarterback to use, where the name came from, the phase and when the
    older of the two ESPN snapshots was taken. chart: depth.parse; hurt: injuries.parse; ids: ESPN id -> nflverse id.
    A healthy inactive (`scratched`) is passed over only when the snapshot is from inside that game's inactive window."""
    status = dict(zip(hurt["espn_id"].to_list(), hurt["status"].to_list()))
    kick = kickoffs(sched, season, week)
    rows = []
    for r in sched.filter(pl.col("game_id").is_in(list(kick))).sort("game_id").iter_rows(named=True):
        k = kick[r["game_id"]]
        if k <= now:
            continue
        for side in ("away", "home"):
            team = r[f"{side}_team"]
            listed = chart.filter(pl.col("team") == team, pl.col("pos") == "QB").sort("rank")["espn_id"].to_list()
            late = bool(taken and taken >= k - INACTIVES)
            healthy = [e for e in listed if status.get(e) not in INJ.ABSENT or (e in scratched and not late)]
            qb = ids.get(healthy[0]) if healthy else None
            rows.append({"game_id": r["game_id"], "team": team, "side": side, "qb_id": qb or r[f"{side}_qb_id"],
                         "source": "espn" if qb else "schedule", "schedule_qb_id": r[f"{side}_qb_id"],
                         "phase": "gameday" if qb and late else "projected",
                         "espn_taken": taken.strftime("%Y-%m-%dT%H:%M:%SZ") if taken else None})
    schema = {c: pl.Utf8 for c in ("game_id", "team", "side", "qb_id", "source", "schedule_qb_id", "phase", "espn_taken")}
    return pl.DataFrame(rows, schema=schema)


def with_starters(sched: pl.DataFrame, picks: pl.DataFrame) -> pl.DataFrame:
    """The schedule with home_qb_id and away_qb_id replaced by the picks, for the games picked."""
    for side in ("home", "away"):
        new = picks.filter(pl.col("side") == side).select("game_id", pl.col("qb_id").alias("_qb"))
        sched = sched.join(new, on="game_id", how="left", maintain_order="left").with_columns(
            pl.coalesce("_qb", f"{side}_qb_id").alias(f"{side}_qb_id")).drop("_qb")
    return sched


def with_injuries(report: pl.DataFrame, season: int, week: int, hurt: pl.DataFrame, ids: dict, players: pl.DataFrame,
                  teams: set[str], scratched: set[str] = frozenset()) -> pl.DataFrame:
    """nflverse's injury report with ESPN's word, for this week's teams that have not played: where ESPN says Out, Doubtful,
    Questionable or Active, that replaces nflverse's status, and only Out and Doubtful count. A healthy inactive and a
    reserve list change nothing, so the report keeps the meaning the injury layer was fitted on.
    players: gsis_id, latest_team, position."""
    named = {g: p for g, p in report.filter(pl.col("season") == season).select("gsis_id", "position").iter_rows() if p}
    who = {g: (t, named.get(g) or POSITION.get(p, p)) for g, t, p in players.select("gsis_id", "latest_team", "position").iter_rows() if g}
    said = {ids[e]: s for e, s in hurt.select("espn_id", "status").iter_rows() if e in ids and s in WORD and e not in scratched}
    mine = (pl.col("season") == season) & (pl.col("week") == week) & pl.col("team").is_in(list(teams)) & pl.col("gsis_id").is_in(list(said))
    add = [{"season": season, "week": week, "game_type": "REG", "team": who[g][0], "gsis_id": g, "position": who[g][1], "report_status": s}
           for g, s in said.items() if s in OUT and g in who and who[g][0] in teams]
    cols = ["season", "week", "game_type", "team", "gsis_id", "position", "report_status"]
    base = report.filter(~mine.fill_null(False)).select(cols)
    return pl.concat([base, pl.DataFrame(add, schema=base.schema)]) if add else base


def current(data: dict, season: int, week: int, now: dt.datetime, root: Path = Lv.LIVE) -> tuple[pl.DataFrame, pl.DataFrame, pl.DataFrame]:
    """(schedule, injury report, picks) as of `now`. data: `sched`, `inj`, `players` as the simulator loads them.
    With no ESPN snapshot at all the schedule and report come back unchanged."""
    sched, report = data["sched"], data["inj"]
    taken_d, chart = _snapshot("depth", week, now, lambda: D.fetch(season), root, D.parse)
    taken_i, hurt = _snapshot("injuries", week, now, INJ.fetch, root, INJ.parse)
    if chart is None or hurt is None:
        print("starters: no ESPN snapshot; the schedule's quarterbacks are used")
        return sched, report, pick(sched, season, week, now, pl.DataFrame(schema={"team": pl.Utf8, "pos": pl.Utf8, "rank": pl.Int64, "espn_id": pl.Utf8}),
                                   pl.DataFrame(schema={"espn_id": pl.Utf8, "status": pl.Utf8}), {}, None)
    scratched, hurt = scratches(hurt), INJ.parse(hurt)
    ids = {str(e): g for e, g in data["players"].select("espn_id", "gsis_id").drop_nulls().iter_rows()}
    picks = pick(sched, season, week, now, D.parse(chart), hurt, ids, min(taken_d, taken_i), scratched)
    for r in picks.filter(pl.col("qb_id") != pl.col("schedule_qb_id")).iter_rows(named=True):
        print(f"starters: {r['game_id']} {r['team']}: ESPN's quarterback {r['qb_id']} is used, not the schedule's {r['schedule_qb_id']}")
    report = with_injuries(report, season, week, hurt, ids, data["players"], set(picks["team"].to_list()), scratched)
    return with_starters(sched, picks), report, picks


def log(picks: pl.DataFrame, now: dt.datetime, path: Path = LOG) -> None:
    """Append which quarterback each forward run used, and from where."""
    if picks.height:
        Lv.append(picks.select(pl.lit(now.strftime("%Y-%m-%dT%H:%M:%SZ")).alias("run_utc"), pl.all()), path)
