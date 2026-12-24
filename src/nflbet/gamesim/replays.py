"""Full simulated games, play by play, for the Simulator page to replay (scripts/sim_replays.py). Display only: nothing here
feeds a tracker, a test or a pick.

The simulator's next version plays each game of the week SIMS times. The first KEEP games it plays are saved whole, in the
order they were played, so none is picked for its score. The win chances come from all SIMS games.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import polars as pl

from nflbet.gamesim import next_version as NV, package as PK
from nflbet.props import live as Lv

DIR = Lv.LIVE / "sim_replays"
SIMS, KEEP, SEED = 4000, 20, 303
PLAY_COLS = ("i", "sec", "qtr", "side", "yl", "down", "togo", "kind", "gain", "td", "lost", "fg", "home0", "away0", "home", "away")
# kind: -3 spike, -2 kneel, -1 kickoff returned for a touchdown, 1 punt, 2 field goal, 3 run, 4 scramble, 5 sack, 6 catch, 7 incomplete,
# 8 interception, 10 penalty
ABC = "".join(chr(c) for c in range(35, 127) if chr(c) != "\\")        # 91 characters that need no escape in JSON
B = len(ABC)


def pack(p: np.ndarray) -> str:
    """Eight characters a play: seconds left (2), quarter + side + down + yard line (2), yards to go, kind + touchdown or lost ball or
    good kick, and yards gained + points scored + who scored them (2). retro.js reads them back."""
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
        out.append("".join(ABC[n] for n in nums))
    return "".join(out)


def play(game: pl.DataFrame, inp: dict, pa: dict, qb: dict, sims: int = SIMS, keep: int = KEEP, seed: int = SEED) -> dict:
    """One game: the share of simulated games each side wins, the average score and the first `keep` games."""
    steps: list = []
    draws: dict = {}
    _, margins = NV.simulate(game, inp, pa, qb, sims=sims, seed=seed, draws=draws, plays=steps)[:2]
    m, t = margins[0], draws["totals"][0]
    rows = np.concatenate([s[s[:, 0] < keep] for s in steps])
    r = game.row(0, named=True)
    return {"id": r["game_id"], "away": r["away_team"], "home": r["home_team"], "win": [round(float((m < 0).mean()), 4), round(float((m > 0).mean()), 4)],
            "avg": [round(float((t - m).mean() / 2), 1), round(float((t + m).mean() / 2), 1)],
            "final": [[int((t[i] - m[i]) / 2), int((t[i] + m[i]) / 2)] for i in range(keep)],
            "runs": [pack(rows[rows[:, 0] == i]) for i in range(keep)]}


def week(season: int, wk: int, data: dict, sims: int = SIMS, keep: int = KEEP) -> dict:
    pbp, sched = data["pbp"], data["sched"]
    games = sched.filter(pl.col("game_type") == "REG", pl.col("season") == season, pl.col("week") == wk).select(
        "season", "week", "game_id", "home_team", "away_team", (pl.col("location") == "Neutral").alias("neutral"), "gameday", "gametime").sort("gameday", "gametime", "game_id")
    inp = PK.build(pbp, season - 1, data["zv"], upcoming=games)
    pa = NV.play_action_shift(pbp, data["ftn"], upcoming=games)
    qb = NV.qb_injury_shift(pbp, sched, data["inj"], data["snaps"], data["players"])
    return {"season": season, "week": wk, "made_utc": Lv.now_utc().strftime("%Y-%m-%dT%H:%M:%SZ"), "sims": sims,
            "games": [play(games[i], inp, pa, qb, sims, keep, SEED + i) for i in range(games.height)]}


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
