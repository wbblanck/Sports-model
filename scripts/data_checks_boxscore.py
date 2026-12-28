"""Check 2 of docs/data_checks_preregistration.md: the simulator's reading of play-by-play against official box scores.

    PYTHONPATH=src python scripts/data_checks_boxscore.py <nflverse dir> <ESPN cache dir> <out.json>

The nflverse dir holds schedules.parquet, pbp_<season>.parquet and team_stats.parquet
(`nflreadpy.load_team_stats(seasons=2006..2026, summary_level="week")`).

Ours: `nflbet.gamesim.teams.game_stats` with kneels and spikes added back from the same file; kicks, punts, fumbles lost and
points read from the plays. Official: ESPN's box score for the game (fetched once, cached)."""
from __future__ import annotations

import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import polars as pl
import requests

from nflbet.audit import datachecks as C
from nflbet.gamesim import league as L, teams as TM

FR = TM.FRANCHISE
SEASONS = range(2006, 2027)
URL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary"
STATS = ["completions", "pass_attempts", "pass_yards", "sacks", "interceptions", "rush_attempts", "rush_yards", "fg_made", "fg_tried",
         "xp_made", "xp_tried", "punts", "fumbles_lost", "points"]


# nflverse's schedule carries the ESPN id of another game for these two (found because the box score's final score differs)
ESPN_ID_FIX = {"2006_11_OAK_KC": "261119012", "2010_10_HOU_JAX": "301114030"}
TEAM_STATS = {"completions": "completions", "pass_attempts": "attempts", "pass_yards": "passing_yards", "sacks": "sacks_suffered",
              "interceptions": "passing_interceptions", "rush_attempts": "carries", "rush_yards": "rushing_yards", "fg_made": "fg_made",
              "fg_tried": "fg_att", "xp_made": "pat_made", "xp_tried": "pat_att", "fumbles_lost": "fumbles_lost_total"}


def fetch(espn: str, cache: Path) -> dict | None:
    p = cache / f"{espn}.json"
    if p.exists():
        return json.loads(p.read_text())
    for wait in (2, 4, 8, None):
        try:
            r = requests.get(URL, params={"event": espn}, timeout=30)
            if r.status_code == 200:
                j = r.json()
                comp = j["header"]["competitions"][0]["competitors"]
                keep = {"score": [{"home_away": c["homeAway"], "id": c["team"]["id"], "score": c.get("score")} for c in comp],
                        "teams": [{"id": t["team"]["id"], "stats": {s["name"]: s.get("displayValue") for s in t["statistics"]}}
                                  for t in j.get("boxscore", {}).get("teams", [])],
                        "players": [{"id": t["team"]["id"], "tables": {s["name"]: {"keys": s.get("keys"), "totals": s.get("totals")}
                                                                       for s in t["statistics"]}}
                                    for t in j.get("boxscore", {}).get("players", [])]}
                p.write_text(json.dumps(keep))
                return keep
        except (requests.RequestException, KeyError, ValueError):
            pass
        if wait is None:
            return None
        time.sleep(wait)


def _num(x) -> float | None:
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def _split(x, sep: str, i: int) -> float | None:
    parts = str(x).split(sep) if x not in (None, "") else []
    return _num(parts[i]) if len(parts) == 2 else None


def official(box: dict) -> dict:
    """{'home'|'away': {stat: value or None}}."""
    out = {}
    for s in box["score"]:
        ts = next((t["stats"] for t in box["teams"] if t["id"] == s["id"]), {})
        tables = next((t["tables"] for t in box["players"] if t["id"] == s["id"]), {})

        def total(table: str, key: str):
            t = tables.get(table)
            if not t or not t.get("keys") or not t.get("totals") or key not in t["keys"]:
                return None
            return t["totals"][t["keys"].index(key)]

        def made_tried(key: str, i: int):
            if not ts:
                return None
            k = next((x for x in (tables.get("kicking") or {}).get("keys") or [] if x.startswith(key)), None)
            return 0.0 if k is None else _split(total("kicking", k), "/", i)

        punts = next((x for x in (tables.get("punting") or {}).get("keys") or [] if x == "punts"), None)
        out[s["home_away"]] = {
            "completions": _split(ts.get("completionAttempts"), "/", 0), "pass_attempts": _split(ts.get("completionAttempts"), "/", 1),
            "pass_yards": _num(total("receiving", "receivingYards")), "sacks": _split(ts.get("sacksYardsLost"), "-", 0),
            "interceptions": _num(ts.get("interceptions")), "rush_attempts": _num(ts.get("rushingAttempts")),
            "rush_yards": _num(ts.get("rushingYards")), "fg_made": made_tried("fieldGoalsMade", 0), "fg_tried": made_tried("fieldGoalsMade", 1),
            "xp_made": made_tried("extraPointsMade", 0), "xp_tried": made_tried("extraPointsMade", 1),
            "punts": _num(total("punting", punts)) if punts else (0.0 if ts and tables else None),
            "fumbles_lost": _num(ts.get("fumblesLost")), "points": _num(s["score"])}
    return out


def ours(pbp: pl.DataFrame, T: dict) -> dict:
    """{(game_id, team): {stat: value}} for one season's play-by-play."""
    p = pbp.filter(pl.col("season_type") == "REG").with_columns(
        pl.col("posteam").replace(FR), pl.col("defteam").replace(FR), pl.col("td_team").replace(FR))
    out: dict = {}

    def add(frame: pl.DataFrame, team: str, stats: dict) -> None:
        g = frame.filter(pl.col(team).is_not_null()).group_by("game_id", team).agg(**stats)
        for r in g.iter_rows(named=True):
            row = out.setdefault((r["game_id"], r[team]), dict.fromkeys(STATS, 0.0))
            for k in stats:
                row[k] += float(r[k] or 0)

    gs = TM.game_stats(p, T)
    add(gs, "team", {"completions": pl.col("comp").sum(), "pass_attempts": pl.col("att").sum(), "pass_yards": pl.col("comp_y").sum(),
                     "sacks": pl.col("sack").sum(), "interceptions": pl.col("int").sum(), "rush_attempts": pl.col("run").sum(),
                     "rush_yards": pl.col("run_y").sum()})
    two = pl.col("two_point_attempt").fill_null(0) == 0
    add(p.filter(pl.col("play_type") == "qb_spike", two), "posteam", {"pass_attempts": pl.len()})
    add(p.filter(pl.col("play_type") == "qb_kneel", two), "posteam", {"rush_attempts": pl.len(), "rush_yards": pl.col("yards_gained").sum()})
    add(L.scrimmage(p).filter(~pl.col("is_pen")), "posteam", {"fumbles_lost": pl.col("fumble_lost").fill_null(0).sum()})
    fg = p.filter(pl.col("play_type") == "field_goal")
    add(fg, "posteam", {"fg_tried": pl.len(), "fg_made": (pl.col("field_goal_result") == "made").sum()})
    xp = p.filter(pl.col("play_type") == "extra_point", pl.col("extra_point_result").is_not_null())     # as league.xp_rate
    add(xp, "posteam", {"xp_tried": pl.len(), "xp_made": (pl.col("extra_point_result") == "good").sum()})
    add(p.filter(pl.col("play_type") == "punt"), "posteam", {"punts": pl.len()})
    add(p.filter(pl.col("touchdown") == 1), "td_team", {"points": pl.len() * 6})
    add(fg, "posteam", {"points": (pl.col("field_goal_result") == "made").sum() * 3})
    add(xp, "posteam", {"points": (pl.col("extra_point_result") == "good").sum()})
    add(p.filter(pl.col("two_point_conv_result") == "success"), "posteam", {"points": pl.len() * 2})
    add(p.filter(pl.col("safety") == 1), "defteam", {"points": pl.len() * 2})
    add(p.filter((pl.col("defensive_two_point_conv") == 1) | (pl.col("defensive_extra_point_conv") == 1)), "defteam", {"points": pl.len() * 2})
    return out


def causes(differences: list[dict], d: str, sched: pl.DataFrame) -> None:
    """Name each mismatch's cause, in place. Referee for counting stats: nflverse's own team totals (built from the league's
    stat codes, not from play types). If they equal ESPN, our reading of the plays is what differs; if they equal ours, the
    two sources' records differ. Punts: blocked punts. Points: the schedule's final score. Fumbles: see below."""
    ts = pl.read_parquet(f"{d}/team_stats.parquet").filter(pl.col("season_type") == "REG").with_columns(pl.col("team").replace(FR))
    ts = {(r["game_id"], r["team"]): r for r in ts.iter_rows(named=True)}
    plays = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet", columns=["game_id", "season_type", "play_type", "posteam", "punt_blocked",
                                                                        "fumble_lost", "fumbled_1_team", "extra_point_result", "desc",
                                                                        "safety", "two_point_attempt", "complete_pass", "incomplete_pass",
                                                                        "interception", "sack", "qb_scramble", "pass_attempt", "rush_attempt",
                                                                        "yards_gained", "passing_yards", "rushing_yards",
                                                                        "lateral_rushing_yards"])
                       for s in SEASONS], how="vertical_relaxed").filter(pl.col("season_type") == "REG") \
        .with_columns(pl.col("posteam", "fumbled_1_team").replace(FR))
    rules = reading_rules(plays)
    multi = set(plays.filter(pl.col("fumble_lost") == 1, pl.col("desc").str.count_matches("FUMBLES") >= 2)["game_id"])
    safety = set(plays.filter(pl.col("safety") == 1)["game_id"])
    count = lambda f, team: {(g, t): n for g, t, n in f.group_by("game_id", team).len().iter_rows()}  # noqa: E731
    blocked = count(plays.filter(pl.col("play_type") == "punt", pl.col("punt_blocked") == 1), "posteam")
    every_fumble = count(plays.filter(pl.col("fumble_lost") == 1), "fumbled_1_team")
    aborted = count(plays.filter(pl.col("play_type") == "extra_point", pl.col("extra_point_result") == "aborted"), "posteam")
    final = {}
    for g in sched.iter_rows(named=True):
        final[(g["game_id"], FR.get(g["home_team"], g["home_team"]))] = g["home_score"]
        final[(g["game_id"], FR.get(g["away_team"], g["away_team"]))] = g["away_score"]
    for x in differences:
        key, stat, ours_, off = (x["game_id"], x["team"]), x["stat"], x["ours"], x["official"]
        if stat == "punts" and ours_ - blocked.get(key, 0) == off:
            x["cause"] = "records differ: ESPN does not count a blocked punt as a punt"
        elif stat == "fumbles_lost" and every_fumble.get(key, 0) == off:
            x["cause"] = "our reading: the simulator counts fumbles only on runs and passes; official adds returns and kicks"
        elif stat == "xp_tried" and ours_ - aborted.get(key, 0) == off:
            x["cause"] = "records differ: ESPN does not count a botched snap as an extra point try"
        else:
            ref = final.get(key) if stat == "points" else (ts.get(key, {}).get(TEAM_STATS.get(stat, ""), None))
            if ref is not None and ref == off and ref != ours_:
                x["cause"] = name_reading(x, rules, multi, safety)
            elif ref is not None and ref == ours_ and ref != off:
                x["cause"] = "records differ: the league totals in nflverse agree with us, not ESPN"
            else:
                x["cause"] = "unknown"


OFFENCE = ["completions", "pass_attempts", "pass_yards", "rush_attempts", "rush_yards"]


def reading_rules(plays: pl.DataFrame) -> dict:
    """{rule name: {(game_id, team): {stat: amount the rule leaves out}}}: the ways our reading of a counted play can differ."""
    two = pl.col("two_point_attempt").fill_null(0) == 0
    one = lambda c: (pl.col(c).fill_null(0) == 1).cast(pl.Int64)  # noqa: E731
    stat_line = dict(completions=one("complete_pass").sum(), pass_attempts=(one("pass_attempt") * (1 - one("sack"))).sum(),
                     pass_yards=pl.col("passing_yards").sum(), rush_attempts=one("rush_attempt").sum(),
                     rush_yards=pl.col("rushing_yards").sum())
    result = pl.col("passing_yards").is_not_null() | pl.col("rushing_yards").is_not_null() | (one("pass_attempt") == 1) | (one("rush_attempt") == 1)
    plays = plays.filter(two)
    no_play = plays.filter(pl.col("play_type") == "no_play", ~pl.col("desc").str.contains("No Play"), result)
    kick_play = plays.filter(pl.col("play_type").is_in(["punt", "field_goal"]), result)
    scrambles = plays.filter(one("qb_scramble") == 1, pl.col("play_type") != "no_play",
                             (one("complete_pass") + one("incomplete_pass") + one("interception")) > 0)
    scramble_line = dict(completions=one("complete_pass").sum(), pass_attempts=pl.len().cast(pl.Int64), pass_yards=pl.col("passing_yards").sum(),
                         rush_attempts=-pl.len().cast(pl.Int64), rush_yards=-pl.col("yards_gained").sum())
    run = pl.col("play_type") == "run"
    lateral = plays.filter(pl.col("play_type").is_in(["pass", "run"]), one("sack") == 0, one("qb_scramble") == 0)
    lateral_line = dict(
        completions=pl.lit(0).first(), pass_attempts=pl.lit(0).first(), rush_attempts=pl.lit(0).first(),
        pass_yards=(pl.col("passing_yards") - pl.col("yards_gained")).filter(pl.col("play_type") == "pass", one("complete_pass") == 1).sum(),
        rush_yards=(pl.col("rushing_yards").fill_null(0) + pl.col("lateral_rushing_yards").fill_null(0) - pl.col("yards_gained")).filter(run).sum())
    group = lambda f, line: {(r["game_id"], r["posteam"]): r for r in f.group_by("game_id", "posteam").agg(**line).iter_rows(named=True)}  # noqa: E731
    return {"a play that counted is labelled no_play (penalty added after it)": group(no_play, stat_line),
            "a pass or run from a punt or field goal play is left out": group(kick_play, stat_line),
            "a scramble label on a pass makes us count it as a run": group(scrambles, scramble_line),
            "lateral yards are left out": group(lateral, lateral_line)}


def name_reading(x: dict, rules: dict, multi_fumble: set, safety: set) -> str:
    key, stat = (x["game_id"], x["team"]), x["stat"]
    if stat in OFFENCE:
        parts = {name: (t.get(key, {}).get(stat) or 0) for name, t in rules.items()}
        if abs(x["ours"] + sum(parts.values()) - x["official"]) < 1e-9:
            return "our reading: " + " + ".join(n for n, v in parts.items() if v)
    elif stat == "fumbles_lost" and x["game_id"] in multi_fumble:
        return "our reading: a play with two or more fumbles counts one loss"
    elif stat == "points" and x["game_id"] in safety:
        return "this check's rule: a safety given to the wrong side"
    return "our reading: exact rule not pinned down"


def summarise(rows: list[dict]) -> dict:
    out = {}
    for s in STATS:
        have = [r for r in rows if r["official"].get(s) is not None]
        a = C.agreement([r["ours"][s] for r in have], [r["official"][s] for r in have])
        out[s] = {**(a or {}), "no_official_value": len(rows) - len(have)}
    return out


def main(d: str, cache: str, out_path: str) -> None:
    cache_dir = Path(cache)
    cache_dir.mkdir(parents=True, exist_ok=True)
    sched = pl.read_parquet(f"{d}/schedules.parquet").filter(
        pl.col("season").is_in(list(SEASONS)), pl.col("game_type") == "REG", pl.col("home_score").is_not_null())
    games = sched.select("game_id", "season", "week", "espn", "home_team", "away_team").to_dicts()
    for g in games:
        g["espn"] = ESPN_ID_FIX.get(g["game_id"], g["espn"])
    with ThreadPoolExecutor(4) as ex:
        boxes = dict(zip([g["game_id"] for g in games], ex.map(lambda g: fetch(str(g["espn"]), cache_dir) if g["espn"] else None, games)))
    T = json.loads((Path(__file__).resolve().parents[1] / "data" / "backtests" / "gamesim_league.json").read_text())
    rows, missing = [], []
    for season in SEASONS:
        mine = ours(pl.read_parquet(f"{d}/pbp_{season}.parquet"), T)
        for g in (g for g in games if g["season"] == season):
            box = boxes[g["game_id"]]
            off = official(box) if box else {}
            for side in ("home", "away"):
                team = FR.get(g[f"{side}_team"], g[f"{side}_team"])
                key = (g["game_id"], team)
                o = off.get(side)
                if key not in mine or not o or all(o[s] is None for s in STATS if s != "points"):
                    missing.append({"game_id": g["game_id"], "team": team, "why": "no plays" if key not in mine else "no ESPN box score"})
                    continue
                rows.append({"game_id": g["game_id"], "season": season, "team": team, "ours": mine[key], "official": o})
    res = {"games_with_final_score": len(games), "team_games_compared": len(rows), "not_compared": missing, "stats": summarise(rows),
           "by_season": {s: summarise([r for r in rows if r["season"] == s]) for s in sorted({r["season"] for r in rows})},
           "differences": [{"game_id": r["game_id"], "team": r["team"], "stat": s, "ours": r["ours"][s], "official": r["official"][s]}
                           for r in rows for s in STATS if r["official"].get(s) is not None and r["ours"][s] != r["official"][s]]}
    res["not_supplied_by_espn"] = [{"game_id": r["game_id"], "team": r["team"], "stat": s, "ours": r["ours"][s]}       # listed, not passed
                                   for r in rows for s in STATS if r["official"].get(s) is None]
    causes(res["differences"], d, sched)
    res["causes"] = pl.DataFrame(res["differences"]).group_by("stat", "cause").len().sort("stat", "len", descending=[False, True]).to_dicts()
    Path(out_path).write_text(json.dumps(res, indent=1))
    for s, v in res["stats"].items():
        print(s, v)
    for c in res["causes"]:
        print(c)
    gaps = pl.DataFrame(res["not_supplied_by_espn"])
    print("not supplied:", gaps.group_by("stat").agg(pl.len(), (pl.col("ours") != 0).sum().alias("we_count")).sort("stat").to_dicts())
    print("games", len(games), "team-games compared", len(rows), "not compared", len(missing))


if __name__ == "__main__":
    main(*sys.argv[1:])
