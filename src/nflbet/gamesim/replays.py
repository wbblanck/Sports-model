"""Full simulated games, play by play, for the Simulator page to replay (scripts/sim_replays.py). Display only: nothing here
feeds a tracker, a test or a pick.

The simulator's next version plays each game of the week SIMS times, with its player layer on (players.py): every throw goes to a
receiver and every run to a runner, so a box score is the sum of the plays. The first KEEP games it plays are saved whole, in the
order they were played, so none is picked for its score. The win chances come from all SIMS games.

The player layer did not beat the simpler way of simulating props (docs/gamesim_players.md), so its lines are a story, not a forecast.
"""
from __future__ import annotations

import datetime as dt
import gzip
import json
from pathlib import Path

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import next_version as NV, package as PK, players as PL, starters as ST
from nflbet.props import live as Lv
from nflbet.props.sim import inputs
from nflbet.sources import injuries as INJ

DIR = Lv.LIVE / "sim_replays"
SIMS, KEEP, SEED = 4000, 20, 303
CONC = json.loads((config.ROOT / "data" / "backtests" / "gamesim_players_c.json").read_text())["chosen"]      # how much a player's share moves from game to game
PLAY_COLS = ("i", "sec", "qtr", "side", "yl", "down", "togo", "kind", "gain", "td", "lost", "fg", "home0", "away0", "home", "away", "who")
# kind: -3 spike, -2 kneel, -1 kickoff returned for a touchdown, 1 punt, 2 field goal, 3 run, 4 scramble, 5 sack, 6 catch, 7 incomplete,
# 8 interception, 10 penalty
ABC = "".join(chr(c) for c in range(35, 127) if chr(c) != "\\")        # 91 characters that need no escape in JSON
B = len(ABC)


def pack(p: np.ndarray, team: tuple[dict, dict] | None = None) -> str:
    """Nine characters a play: seconds left (2), quarter + side + down + yard line (2), yards to go, kind + touchdown or lost ball or
    good kick, yards gained + points scored + who scored them (2), and the player's place in his team's list. retro.js reads them back.
    `team`: lineup() of the home and the away team; without it every play belongs to the passer, who is first."""
    out = []
    for r in p:
        v = {k: int(x) for k, x in zip(PLAY_COLS, r)}
        v["sec"] = int(np.ceil(r[1]))                    # a part of a second left is still time on the clock, and the quarter goes with it
        if v["qtr"] < 5:
            v["qtr"] = min(4, max(1, 5 - int(np.ceil(r[1] / 900))))
        h, a = v["home"] - v["home0"], v["away"] - v["away0"]
        flag = 1 if v["td"] else 2 if v["lost"] else 3 if v["fg"] else 0                    # a lost ball returned for a touchdown is a touchdown by the other side
        tail = (min(max(v["gain"], -40), 99) + 40) * 18 + (9 + h if h else a)
        one = ((v["qtr"] - 1) * 2 + v["side"]) * 5 + min(v["down"], 5) - 1
        spot = one * 100 + min(max(v["yl"], 0), 99)
        nums = (v["sec"] // B, v["sec"] % B, spot // B, spot % B, min(v["togo"], B - 1), (v["kind"] + 3) * 4 + flag, tail // B, tail % B)
        slot = 0 if team is None else team[v["side"]]["catch"][v["who"]] if v["kind"] in (6, 7, 8) else team[v["side"]]["run"][v["who"]] if v["kind"] == 3 else 0
        out.append("".join(ABC[n] for n in (*nums, slot)))
    return "".join(out)


def lineup(rows: list[dict], squad: dict[str, dict], qb: str | None, f_scr: float, spare: dict) -> dict:
    """One team's players for the simulator. rows: this week's `props.sim.inputs` rows of anyone on `squad` (player id -> name and
    position of the active players who are not Out or Doubtful). The passer is `qb`, the starter the schedule names; if he is not
    on the squad, the quarterback there with the largest share of his team's throws. `spare` = running numbers for a passer with fewer
    than three games. The other quarterbacks sit."""
    passers = [r for r in rows if r["pos"] == "QB"]
    if qb not in squad:
        qb = max(passers, key=lambda r: r["att_share"] or 0)["player_id"]
    one = {**spare, **next((r for r in passers if r["player_id"] == qb), {}), "player_id": qb, "pos": "QB", "att_share": 1.0, "tgt_share": 0.0}
    r = PL.team_roster([one] + sorted((r for r in rows if r["pos"] != "QB"), key=lambda r: r["player_id"]), f_scr)
    ids = [qb] + sorted({*r["rec_ids"], *r["rus_ids"]} - {qb})
    return {"roster": r, "names": [[squad[i]["name"], squad[i]["pos"]] for i in ids],
            "catch": [ids.index(i) for i in r["rec_ids"]], "run": [ids.index(i) for i in r["rus_ids"]]}


def lineups(season: int, wk: int, data: dict, games: pl.DataFrame, folder: Path = Lv.LIVE / "injuries",
            starting: dict[str, str] | None = None) -> dict[str, dict]:
    """{team: lineup, with its kicker} for the week's games. Active players come from nflverse's weekly rosters; anyone ESPN's last saved injury list or
    nflverse's report has as Out, Doubtful or on a reserve list is left out."""
    import nflreadpy as nfl

    men = nfl.load_rosters_weekly(seasons=[season]).filter(pl.col("week") <= wk)
    men = men.filter(pl.col("week") == men["week"].max(), pl.col("status") == "ACT", pl.col("gsis_id").is_not_null())
    seen = sorted(folder.glob(f"*_w{wk}.json.gz"))
    hurt = INJ.parse(json.loads(gzip.decompress(seen[-1].read_bytes()))).filter(pl.col("status").is_in(list(INJ.ABSENT)))["espn_id"].to_list() if seen else []
    told = data["inj"].filter(pl.col("season") == season, pl.col("week") == wk, pl.col("report_status").is_in(["Out", "Doubtful"]))["gsis_id"].to_list()
    squads: dict[str, dict] = {}
    for m in men.filter(~pl.col("espn_id").cast(pl.Utf8).is_in(hurt), ~pl.col("gsis_id").is_in(told)).iter_rows(named=True):
        squads.setdefault(m["team"], {})[m["gsis_id"]] = {"name": m["full_name"], "pos": m["position"]}
    sim = Lv._sim_with_upcoming(season, Lv.upcoming_rows(season, wk))
    rows = inputs(sim.pg, sim.sched, season, sim.pos_mean, sim.dfac).filter(pl.col("week") == wk)
    qbs = rows.filter(pl.col("pos") == "QB", pl.col("att_share") > 0.5)
    spare = {"car_share": float(qbs["car_share"].median()), "ypc": float(qbs["ypc"].median())}
    f_scr = PL.scramble_share(data["pbp"].filter(pl.col("season").is_between(2016, 2020)))
    kicks = data["pbp"].filter(pl.col("season") == season, pl.col("kicker_player_id").is_not_null(), pl.col("play_type").is_in(["field_goal", "extra_point"])).sort("week")
    named = {**dict(games.select("home_team", "home_qb_id").iter_rows()), **dict(games.select("away_team", "away_qb_id").iter_rows())}
    out = {}
    for team, qb in named.items():
        squad = squads[team]
        if qb not in squad and qb == (starting or {}).get(team):      # ESPN's pick plays even if the roster list lags
            man = data["players"].filter(pl.col("gsis_id") == qb)["display_name"].to_list()
            squad = {**squad, qb: {"name": man[0] if man else qb, "pos": "QB"}}
        mine = [r for r in rows.iter_rows(named=True) if r["player_id"] in squad and (r["team"] == team or r["player_id"] == qb)]
        last = [i for i in kicks.filter(pl.col("posteam") == team)["kicker_player_id"].to_list()[::-1] if i in squad]
        only = [i for i, m in squad.items() if m["pos"] == "K"]
        foot = last[0] if last else only[0] if len(only) == 1 else None
        out[team] = {**lineup(mine, squad, qb, f_scr, spare), "kicker": squad[foot]["name"] if foot else ""}
    return out


def play(game: pl.DataFrame, inp: dict, pa: dict, qb: dict, sims: int = SIMS, keep: int = KEEP, seed: int = SEED, team: tuple[dict, dict] | None = None) -> dict:
    """One game: the share of simulated games each side wins, the average score, both teams' players and the first `keep` games.
    `team`: lineup() of the home and the away team."""
    steps: list = []
    draws: dict = {}
    roster = None if team is None else PL.draw([(team[0]["roster"], team[1]["roster"])], sims, CONC, np.random.default_rng(seed))
    _, margins = NV.simulate(game, inp, pa, qb, sims=sims, seed=seed, draws=draws, plays=steps, roster=roster)[:2]
    m, t = margins[0], draws["totals"][0]
    rows = np.concatenate([s[s[:, 0] < keep] for s in steps])
    r = game.row(0, named=True)
    who = {} if team is None else {"players": [team[1]["names"], team[0]["names"]], "kickers": [team[1]["kicker"], team[0]["kicker"]]}
    return {"id": r["game_id"], "away": r["away_team"], "home": r["home_team"], "win": [round(float((m < 0).mean()), 4), round(float((m > 0).mean()), 4)],
            "avg": [round(float((t - m).mean() / 2), 1), round(float((t + m).mean() / 2), 1)], **who,
            "final": [[int((t[i] - m[i]) / 2), int((t[i] + m[i]) / 2)] for i in range(keep)],
            "runs": [pack(rows[rows[:, 0] == i], team) for i in range(keep)]}


def week(season: int, wk: int, data: dict, sims: int = SIMS, keep: int = KEEP, now: dt.datetime | None = None, before: dict | None = None) -> dict:
    """The week's games, played with ESPN's quarterbacks and Out list as of `now` (starters.py). A game that has started keeps
    the one saved in `before`; one with nothing saved is played with the schedule's quarterbacks."""
    now = now or Lv.now_utc()
    pbp = data["pbp"]
    sched, report, picks = ST.current(data, season, wk, now)
    games = sched.filter(pl.col("game_type") == "REG", pl.col("season") == season, pl.col("week") == wk).select(
        "season", "week", "game_id", "home_team", "away_team", (pl.col("location") == "Neutral").alias("neutral"), "gameday", "gametime", "home_qb_id", "away_qb_id").sort("gameday", "gametime", "game_id")
    inp = PK.build(pbp, season - 1, data["zv"], upcoming=games)
    pa = NV.play_action_shift(pbp, data["ftn"], upcoming=games)
    qb = NV.qb_injury_shift(pbp, sched, report, data["snaps"], data["players"])
    starting = {r["team"]: r["qb_id"] for r in picks.iter_rows(named=True) if r["source"] == "espn"}
    team = lineups(season, wk, {**data, "inj": report}, games, starting=starting)
    started = {g for g, k in ST.kickoffs(sched, season, wk).items() if k <= now}
    old = {g["id"]: g for g in (before or {}).get("games", [])}
    qbs = {(r["game_id"], r["side"]): r["qb_id"] for r in picks.iter_rows(named=True)}
    out = []
    for i in range(games.height):
        gid = games["game_id"][i]
        if gid in started and gid in old:
            out.append(old[gid])
            continue
        one = play(games[i], inp, pa, qb, sims, keep, SEED + i, (team[games["home_team"][i]], team[games["away_team"][i]]))
        if (gid, "home") in qbs:
            one["qb"] = [qbs[gid, "away"], qbs[gid, "home"]]
        out.append(one)
    return {"season": season, "week": wk, "made_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "sims": sims, "games": out}


def stale(saved: dict, picks: pl.DataFrame, kick: dict, now: dt.datetime) -> str | None:
    """Why the saved week must be simulated again, or None. `picks`: starters.pick for the games not yet started."""
    made = dt.datetime.fromisoformat(saved["made_utc"].replace("Z", "+00:00"))
    games = {g["id"]: g for g in saved["games"]}
    qbs = {(r["game_id"], r["side"]): r["qb_id"] for r in picks.iter_rows(named=True)}
    for gid in picks["game_id"].unique(maintain_order=True).to_list():
        if games.get(gid, {}).get("qb") != [qbs[gid, "away"], qbs[gid, "home"]]:
            return f"a starting quarterback changed ({gid})"
        if made < kick[gid] - ST.INACTIVES <= now:
            return f"the inactive list is out ({gid})"
    return None


def path(season: int, wk: int, folder: Path = DIR) -> Path:
    return folder / f"{season}_w{wk:02d}.json"


def save(d: dict, folder: Path = DIR) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    p = path(d["season"], d["week"], folder)
    p.write_text(json.dumps(d, separators=(",", ":")) + "\n")
    return p


def latest(folder: Path = DIR) -> dict | None:
    """The newest saved week, None if there is none."""
    files = sorted(folder.glob("*_w*.json")) if folder.exists() else []
    return json.loads(files[-1].read_text()) if files else None
