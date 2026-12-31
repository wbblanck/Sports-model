"""The backup-game fix for the All models page (docs/full_games_split_result.md): for the quarterback expected to start, games where he played under half the
snaps do not count in his last-8 averages. Made beside the week's saved files, which stay as they are; no paper record reads this file and no price is read.

Only where the test passed: passing attempts, completions, passing yards, and passing and rushing yards of player_sim, player_sim_recalibrated and
game_sim_props. Rushing, receiving and touchdown numbers keep today's averages.

Run after depth_fix_week.py save for the same week, in the same folder, before the week's first kickoff:
    python scripts/backup_fix_week.py sims 2026 17                       both simulators again without and with the fix; stops unless "without" is the saved forecast
    python scripts/backup_fix_week.py save 2026 17 <by_model.parquet>    backupfix.parquet and backupfix.json (the same by_model as depth_fix_week.py)
"""
from __future__ import annotations

import copy
import datetime as dt
import hashlib
import json
import sys

import numpy as np
import polars as pl

from nflbet.config import ROOT
from nflbet.engine.features import full_games as FG
from nflbet.gamesim import mix_live as ML, props as GP
from nflbet.gamesim.teams import FRANCHISE
from nflbet.props import sim as SIM

MARKETS = ("pass_att", "pass_cmp", "pass_yds", "pass_rush_yds")
MODELS = ("game_sim_props", "player_sim", "player_sim_recalibrated")
RULE = "K6"
WHO = ["market", "game_id", "player_id", "model"]


def starters(season: int, week: int, W) -> pl.DataFrame:
    """(player_id, season, week) of the quarterback expected to start each past and coming game, from the pregame lists. The coming week's list has nobody ruled out on it."""
    listed = pl.read_parquet(W / "engine" / "features" / "player_game_b12.parquet").filter(pl.col("listed") == 1)
    e = FG.expected_qbs(listed).join(listed.select("player_id", "game_id", "season", "week", "team"), on=["player_id", "game_id"])
    now = e.filter(pl.col("season") == season, pl.col("week") == week)
    games = json.loads((W / "info.json").read_text())["games"]
    assert now.height == 2 * len(games) and set(now["game_id"]) == set(games), "not one expected starter for every team"
    return e


def recalibrated(p: float, a: float, b: float) -> float:
    q = min(max(p, 0.01), 0.99)
    return float(1 / (1 + np.exp(-(a + b * np.log(q / (1 - q))))))


def play(rows: list[dict], new: dict, draw, rng) -> tuple[dict, dict]:
    """Every row in the saved order on one random stream, as the saved forecast was made. A row the rule changes is played a second time from the same point of the
    stream, so the two differ by the rule alone and nobody else's draws move. draw(row, rng) -> samples, or None to pass the row over."""
    old, fixed = {}, {}
    for r in rows:
        key = (r["player_id"], r["week"])
        again = copy.deepcopy(rng) if key in new else None
        s = draw(r, rng)
        if s is None:
            continue
        old[key] = s
        if again is not None:
            fixed[key] = draw(new[key], again)
    return old, fixed


def table(runs: dict, over, want: dict, model: str, cal: dict | None) -> list[tuple]:
    out = []
    for key, s in runs.items():
        for m, ln, g in want[key]:
            p = over(s[m], ln) if m in s else None
            if p is None:
                continue
            out.append((model, m, g, key[0], ln, p))
            if cal and m in cal:
                out.append((f"{model}_recalibrated", m, g, key[0], ln, recalibrated(p, *cal[m])))
    return out


def sims(season: int, week: int) -> None:
    import edge_week as EW
    import full_games_explore as E
    import full_games_sim as FS
    _, W = EW.patch(season, week)
    want: dict = {}
    for r in pl.read_parquet(W / "lines.parquet").filter(pl.col("season") == season).iter_rows(named=True):
        want.setdefault((r["player_id"], r["week"]), []).append((r["market"], r["line"], r["game_id"]))
    sim = SIM.Simulator(fit_season=season - 1, seasons=[season - 1, season])
    rows = list(SIM.inputs(sim.pg, sim.sched, season, sim.pos_mean, sim.dfac).iter_rows(named=True))
    start = starters(season, week, W)
    pw, _ = E.inputs(range(2010, season + 1))
    r6 = FS.rates(sim.pg, sim.pos_mean, RULE, pw, start.select("player_id", "season", "week")).filter(pl.col("season") == season, pl.col("week") == week)
    r6 = {(r["player_id"], r["week"]): r for r in r6.iter_rows(named=True)}
    cols = ("tgt_share", "catch", "ypr", "car_share", "ypc", "att_share", "cmp", "ypcmp")
    new = {}
    for r in rows:
        key = (r["player_id"], r["week"])
        if key in want and any(r[c] != r6[key][c] for c in cols):
            assert r["pos"] == "QB" and start.filter(pl.col("player_id") == key[0], pl.col("season") == season, pl.col("week") == week).height == 1
            new[key] = r | {c: r6[key][c] for c in cols}
    cal = json.loads((ROOT / "data/backtests/sim_calibration.json").read_text())["constants"]
    # 1. the player simulator, as Simulator.run
    a0, a1 = play([r for r in rows if (r["player_id"], r["week"]) in want], new, lambda r, g: SIM.simulate_row(r, sim.vol, sim.pools, g, w=sim.w), np.random.default_rng(11))
    # 2. the game simulator's plays shared among players, as edge_sims.chances
    z = np.load(W / "sims" / f"volumes_{season}.npz", allow_pickle=True)
    idx = {}
    for i, (w, h, a) in enumerate(zip(z["week"], z["home"], z["away"])):
        idx[(int(w), FRANCHISE.get(h, h))], idx[(int(w), FRANCHISE.get(a, a))] = (i, 0), (i, 1)
    att, car, size = z["att"], z["car"], ML.nb_size()

    def shared(r, g):
        gi = idx.get((r["week"], FRANCHISE.get(r["team"], r["team"])))
        return None if gi is None else GP.simulate_row_vol(r, att[gi[0], :, gi[1]].astype(np.int64), car[gi[0], :, gi[1]].astype(np.int64), sim.pools, g, "nb", size)
    b0, b1 = play([r for r in rows if (r["player_id"], r["week"]) in want], new, shared, np.random.default_rng(31))
    share = lambda s, ln: float(np.mean(s > ln))
    make = lambda a, b: pl.DataFrame(table(a, share, want, "player_sim", cal) + table(b, GP.p_over, want, "game_sim_props", None),
                                     schema=["model", "market", "game_id", "player_id", "line", "p"], orient="row")
    old, fixed = make(a0, b0), make(a1, b1)
    key = ["model", "market", "game_id", "player_id", "line"]
    saved = pl.read_parquet(W / "sims" / f"{season}.parquet")
    j = saved.join(old, on=key, how="full", suffix="_again", coalesce=True)
    gap = (j["p"] - j["p_again"]).abs().max()
    assert j["p"].null_count() == j["p_again"].null_count() == 0 and gap < 1e-9, f"the saved forecast was not reproduced (largest difference {gap})"
    print(f"saved forecast reproduced: {saved.height} chances, largest difference {gap}")
    names = pl.read_parquet(W / "engine" / "players" / "all.parquet").select(pl.col("gsis_id").alias("player_id"), "display_name")
    who = start.filter(pl.col("season") == season, pl.col("week") == week).join(names, on="player_id", how="left").sort("game_id", "team")
    pct = FS.dropped(sim.pg, RULE, pw)
    left = sim.pg.with_columns(pct.alias("_drop")).filter(pl.col("t") < season * 100 + week).filter(pl.col("t").rank("ordinal", descending=True).over("player_id") <= SIM.ROLL, pl.col("_drop"))   # his last 8 before the week
    (W / "backup_fix").mkdir(exist_ok=True)
    fixed.filter(pl.col("market").is_in(MARKETS)).write_parquet(W / "backup_fix" / "chances.parquet")
    (W / "backup_fix" / "starters.json").write_text(json.dumps({"starters": [r | {"changed": (r["player_id"], week) in new,
        "left_out": [f"{s} week {w}" for s, w in left.filter(pl.col("player_id") == r["player_id"]).sort("t").select("season", "week").iter_rows()] if (r["player_id"], week) in new else []}
        for r in who.select("player_id", "game_id", "team", pl.col("display_name").alias("name")).iter_rows(named=True)]}, indent=1) + "\n")
    print("starters:", ", ".join(f"{r['team']} {r['display_name']}{' *' if (r['player_id'], week) in new else ''}" for r in who.iter_rows(named=True)))


def missing(season: int, week: int, W, shown: set, new: pl.DataFrame, every: pl.DataFrame) -> pl.DataFrame:
    """The three models' chances for expected starters the page leaves out because they threw too few passes in their last three games: with the rule where it
    changes them, the saved ones where it does not. Passing and rushing yards only for one with enough carries, as for everyone else on the page."""
    from nflbet.engine import baselines as BL
    ids = [r["player_id"] for r in json.loads((W / "backup_fix" / "starters.json").read_text())["starters"] if r["player_id"] not in shown]
    d = pl.read_parquet(W / "engine" / "features" / "player_game_b12.parquet").filter(pl.col("season") == season, pl.col("week") == week, pl.col("player_id").is_in(ids))
    runs = d.filter(BL.eligible(d, "rush_att"))["player_id"].to_list()
    mine = every.filter(pl.col("player_id").is_in(ids), pl.col("model").is_in(MODELS)).select(new.columns)
    key = [c for c in new.columns if c != "p"]
    mine = pl.concat([mine.join(new, on=key, how="anti"), new.filter(pl.col("player_id").is_in(ids))])
    return mine.filter((pl.col("market") != "pass_rush_yds") | pl.col("player_id").is_in(runs))


def people_of(W, starters: list[dict]) -> pl.DataFrame:
    return pl.DataFrame([{"game_id": r["game_id"], "player_id": r["player_id"], "player_name": r["name"], "team": r["team"]} for r in starters])


def save(season: int, week: int, by_model: str) -> None:
    import depth_fix_week as DF
    import edge_week as EW
    from mh_training_week import AVERAGE
    from model_forecasts import HOME, KEY, own_line
    W, out_dir = EW.work(season, week), HOME / f"{season}_w{week:02d}"
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    assert (out_dir / "depthfix.parquet").exists(), "run depth_fix_week.py save first"
    f = W / "backup_fix" / "chances.parquet"
    made_from = [W / "sims" / f"{season}.parquet", W / "engine" / "features" / "player_game_b12.parquet"]
    assert f.exists() and all(f.stat().st_mtime > x.stat().st_mtime for x in made_from), "missing or older than the week's tables: run sims again"
    names = json.loads((W / "backup_fix" / "starters.json").read_text())["starters"]
    changed = [r["player_id"] for r in names if r["changed"]]
    ids = [*KEY, "model"]
    new = pl.read_parquet(f).select(*ids, "p")
    assert set(new["player_id"]) == set(changed) and set(new["model"]) == set(MODELS) and set(new["market"]) == set(MARKETS)
    hawk, _, rest = DF.chances(season, week, by_model, MARKETS)
    every = pl.concat([hawk.cast(dict(rest.schema)), rest])
    avg = lambda d: EW.average(d).select(*KEY, pl.col("p_average").alias("p"), pl.lit(AVERAGE).alias("model")).select(*ids, "p")
    line = lambda d: own_line(d.select(*KEY, "p", "model")).with_columns(pl.col("value").round(3).cast(pl.Float32))
    # what the page shows today must come out of these chances exactly, before anything is put in their place
    shown = lambda n, models: pl.read_parquet(out_dir / n).filter(pl.col("model").is_in(models), pl.col("market").is_in(MARKETS)).select(*WHO, "value", "where")
    page = pl.read_parquet(out_dir / "forecasts.parquet").filter(pl.col("market") == "pass_att")
    now = pl.concat([shown("forecasts.parquet", MODELS), shown("depthfix.parquet", [AVERAGE])])
    # model_forecasts.py keeps a player and prop for the page only where the week's committed file has them
    man = sorted((ROOT / "data" / "live" / "edge_forward" / f"{season}_w{week:02d}").glob("manifest_*.json"))[-1]
    kept = pl.read_parquet(man.with_name(man.name.replace("manifest_", "chances_").replace(".json", ".parquet"))).select(KEY)
    old = pl.concat([rest.filter(pl.col("model").is_in(MODELS)).select(*ids, "p").join(kept, on=KEY, how="semi"), avg(every)])
    a, b = line(old).sort(WHO), now.sort(WHO)
    assert a.select(*WHO, "value", "where").equals(b), "these chances do not give the page's own numbers"
    assert new.join(every, on=ids, how="anti").height == 0, "a fixed chance has no saved one"
    mine = pl.concat([every.join(new, on=ids, how="anti"), new.select(every.columns).cast(dict(every.schema))])
    who = pl.col("player_id").is_in(changed)
    fixed = pl.concat([new.join(kept, on=KEY, how="semi"), avg(mine).filter(who)])
    assert avg(mine).filter(~who).sort(KEY).equals(avg(every).filter(~who).sort(KEY))
    people = pl.read_parquet(out_dir / "forecasts.parquet").select("game_id", "player_id", "player_name", "team").unique(["game_id", "player_id"])
    out = line(fixed).join(people, on=["game_id", "player_id"], how="left")
    assert out["player_name"].null_count() == 0 and out.height == out.unique(WHO).height
    was = a.filter(who).select(*WHO, pl.col("value").alias("before"))
    added = missing(season, week, W, set(page["player_id"]), new, every)
    out = pl.concat([out, line(added).join(people_of(W, names), on=["game_id", "player_id"]).select(out.columns)])
    # the models tested on starters like them (left_out_week.py) and those models' own average, the three simulators not in it
    f = ROOT / "data" / "cache" / "left_out_week" / W.name / "chances.parquet"
    assert f.exists() and f.stat().st_mtime > made_from[1].stat().st_mtime, "run left_out_week.py first"
    tested = pl.read_parquet(f).select(*ids, "p").cast(dict(added.schema))
    assert set(tested["player_id"]) <= set(added["player_id"]) and not set(tested["model"]) & set(MODELS)
    out = pl.concat([out, line(tested).join(people_of(W, names), on=["game_id", "player_id"]).select(out.columns)])
    was = pl.concat([was, line(every.join(added, on=ids, how="semi")).select(*WHO, pl.col("value").alias("before"))])
    out = out.join(was, on=WHO, how="left").sort(WHO)
    assert out["before"].null_count() == line(tested).height
    out.write_parquet(out_dir / "backupfix.parquet", compression="zstd", compression_level=19)
    # every chance with and without the fix, for grading the two against each other after the games
    lines = pl.concat([fixed, added, tested]).join(pl.concat([old, every.join(added, on=ids, how="semi").select(*ids, "p")]), on=ids, how="left", suffix="_before").sort(*WHO, "line")
    assert lines["p_before"].null_count() == tested.height
    lines.write_parquet(out_dir / "backupfix_by_line.parquet", compression="zstd", compression_level=19)
    on = set(fixed["player_id"]) - set(added["player_id"])
    pack = lambda r: {k: r[k] for k in ("player_id", "game_id", "team", "name", "left_out")}
    (out_dir / "backupfix.json").write_text(json.dumps({"season": season, "week": week, "saved_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "beside": {p: sha(out_dir / p) for p in ("forecasts.parquet", "retrained.parquet", "depthfix.parquet")}, "models": sorted({*MODELS, AVERAGE}), "markets": list(MARKETS),
        "starters": [pack(r) for r in names if r["player_id"] in on], "added": [pack(r) for r in names if r["player_id"] in set(added["player_id"])],
        "tested": {m: n for m, n in tested.filter(pl.col("model") != AVERAGE).group_by("market").agg(pl.col("model").n_unique()).sort("market").iter_rows()}, "no_forecast": [pack(r) for r in names if r["player_id"] not in set(page["player_id"]) | set(added["player_id"])], "rows": out.height,
        "sha256": sha(out_dir / "backupfix.parquet"), "by_line_sha256": sha(out_dir / "backupfix_by_line.parquet")}, indent=1) + "\n")
    with pl.Config(tbl_rows=200):
        print(out.select("team", "player_name", "market", "model", "before", "value", "where"))


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    {"sims": lambda: sims(int(sys.argv[2]), int(sys.argv[3])), "save": lambda: save(int(sys.argv[2]), int(sys.argv[3]), sys.argv[4])}[sys.argv[1]]()
