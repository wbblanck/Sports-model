"""Every quick model's chance for the games of a coming week, saved before kickoff (docs/edge_forward_rules.md, rules F1, F2 and F4).

The audit's own code makes the forecasts (edge_chances.py, edge_sims.py, edge_slow.py, unchanged). Those programs score past games, so the coming week is
handed to them as if it had been played and everybody on the expected list had finished with zeros. No model uses a week's own numbers for that week's
forecast, so the zeros never reach a forecast: `check` proves it by giving a finished week the same treatment and comparing with the audit's chances.

    python scripts/edge_week.py inputs 2026 17 <market-hawk checkout> <tweaks ref>    fresh nflverse tables, Market Hawk's game columns and forecasts
    python scripts/edge_week.py prepare 2026 16           the week's inputs, in data/cache/edge_week/2026_w16/ (needs the warehouse through the week before)
    python scripts/edge_week.py prepare 2026 15 --replay  the same for a finished week, for the players who went on to play
    python scripts/edge_week.py stage 2026 16 <stage..>   one stage: mh | mh35 | proj | b11 | b12 | bg12 | a10 | arms <name> | sims | tprops1
    python scripts/edge_week.py all 2026 16               the game simulator's volumes, then every stage, side by side
    python scripts/edge_week.py check 2026 15             the replay against the audit's saved chances
    python scripts/edge_week.py save 2026 16              data/live/edge_forward/2026_w16/chances_<time>.parquet and manifest_<time>.json
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import polars as pl

from nflbet.config import ROOT
from nflbet.engine.data import nflverse as N

REPLAY = "--replay" in sys.argv
AUDIT, SAVED = ROOT / "data" / "cache" / "edge_audit", ROOT / "data" / "live" / "edge_forward"
WAREHOUSE = N.DIR
CUT = ("player_stats", "snap_counts", "pbp")                              # facts of games: only weeks before the forecast one are kept
SKILL = ("QB", "RB", "WR", "TE")
# lines asked about: every half point a book could post (the audit's own range of posted lines, widened)
GRID = {"pass_att": (10, 60), "pass_cmp": (5, 45), "pass_yds": (90, 460), "pass_td": (0, 6), "pass_int": (0, 4), "rush_att": (0, 35), "rush_yds": (0, 180),
        "rec": (0, 18), "rec_yds": (0, 210), "pass_rush_yds": (90, 500), "rush_rec_yds": (0, 240)}
XGB341 = os.environ.get("XGB341", "/tmp/xgb341")                         # pip install --target of xgboost 3.4.1: the audit's version for every XGBoost model but xgb_v3_huber_35 (3.5.0)
MIN_MODELS = 30                                                            # as in the audit (edge_chances.EVERY_MIN)
QUICK = (["mh35"], ["proj"], ["b11"], ["b12"], ["bg12"], ["a10"], ["arms", "R-props-1"], ["arms", "CatBoost"], ["sims"])
GROUPS = ("pass_cmp,pass_yds", "rec", "rec_yds,pass_rush_yds", "rush_yds,rush_rec_yds,rush_att,pass_att", "pass_td,pass_int")


def work(season: int, week: int):
    return ROOT / "data" / "cache" / "edge_week" / f"{season}_w{week:02d}{'_replay' if REPLAY else ''}"


# ------------------------------------------------------------------------------------------------ the week's inputs

def zeros(like: pl.DataFrame, rows: pl.DataFrame) -> pl.DataFrame:
    """rows with every column of `like`: numbers the rows do not give are 0, texts empty."""
    out = rows.select([pl.col(c).cast(t, strict=False) if c in rows.columns else (pl.lit(0) if t.is_numeric() else pl.lit(None)).cast(t).alias(c) for c, t in like.schema.items()])
    return pl.concat([like, out])


def expected(season: int, week: int, targets: pl.DataFrame, now: dt.datetime) -> tuple[pl.DataFrame, dict, dict[str, set]]:
    """The live list the engines use: last weekly roster and depth chart, minus anyone ESPN lists as out in the newest saved injury file."""
    import gzip

    import engine_forecast as FE
    from nflbet.engine import forecast as FO
    from nflbet.sources import injuries as INJ
    ids = N.read("players").select(pl.col("espn_id").cast(pl.Utf8), pl.col("gsis_id").alias("player_id")).drop_nulls().unique("espn_id")
    snaps = [p.name for p in sorted(FE.INJURIES.glob("*.json.gz")) if FO.stamp_utc(p.name) and FO.stamp_utc(p.name) <= now]
    assert snaps, "no saved injury file"
    name = snaps[-1]
    listed = INJ.parse(json.load(gzip.open(FE.INJURIES / name, "rt")))
    absent = {s: FO.absent_ids(listed.filter(pl.col("status") == s), ids) for s in FO.ABSENT}
    depth = N.read("depth_charts", [season]).filter(pl.col("pos_abb").is_in(FO.SKILL))
    rosters = N.read("rosters_weekly", [season]).filter(pl.col("week") < week)
    who = FO.projected_active(rosters, {g: set().union(*absent.values()) for g in targets["game_id"].unique()}, targets, FO.chart_teams(depth, targets))
    return who, {"injury_file": name, "listed_absent": len(set().union(*absent.values()))}, absent


def injury_rows(absent: dict[str, set], inj: pl.DataFrame, season: int, week: int) -> pl.DataFrame:
    """ESPN's absent players as rows of the week's injury report. Only Out and Doubtful get a game type: the game simulator counts those as missing, and the
    real reports it was built on do not list injured reserve. The engines' list leaves out every row here."""
    out = pl.DataFrame([{"gsis_id": p, "report_status": "Out" if s != "Doubtful" else s, "game_type": "REG" if s in ("Out", "Doubtful") else None} for s in absent for p in sorted(absent[s])],
                       schema={"gsis_id": pl.Utf8, "report_status": pl.Utf8, "game_type": pl.Utf8})
    who = N.read("players").select("gsis_id", "position", pl.col("latest_team").alias("team")).drop_nulls("gsis_id").unique("gsis_id")
    return out.join(who, on="gsis_id", how="left", maintain_order="left").with_columns(pl.lit(season).cast(inj.schema["season"]).alias("season"), pl.lit(week).cast(inj.schema["week"]).alias("week"))


def dry_until_known(g: pl.DataFrame, season: int, week: int) -> pl.DataFrame:
    """Market Hawk's game columns with rain or snow (a 0/1 column) set to 0 where a game is outdoors and not played yet. The column is empty for a coming game and
    for one training game; the ridge models learn a "missing" weight from that single game and would add it to every outdoor player. Any other column that
    is empty in the coming week but almost never in training (under 1% of games) stops the run for the same reason."""
    ahead = (pl.col("season") == season) & (pl.col("game_week") >= week)
    g = g.with_columns(pl.when(ahead & (pl.col("wx_outdoor") == 1)).then(pl.col("wx_precip").fill_nan(None).fill_null(0.0)).otherwise(pl.col("wx_precip")).alias("wx_precip"))
    num = [c for c in g.columns if g[c].dtype.is_numeric()]
    x = g.select("season", "game_week", *[pl.col(c).cast(pl.Float64).fill_nan(None).alias(f"_{c}") for c in num])
    new, old = x.filter((pl.col("season") == season) & (pl.col("game_week") == week)), x.filter(pl.col("season").is_between(2012, season - 1))
    odd = [c for c in num if new[f"_{c}"].null_count() and old[f"_{c}"].null_count() < 0.01 * old.height]
    assert not odd, f"empty in the coming week but almost never in training: {odd}"
    return g


def weather(season: int, week: int) -> None:
    f = work(season, week) / "mh_game_inputs.parquet"
    g = dry_until_known(pl.read_parquet(f), season, week)
    f.unlink()                                                            # it may be a link to the audit's file, which must not change
    g.write_parquet(f)


def prepare(season: int, week: int) -> None:
    import engine_b12_features as B12
    import engine_feature_check as FC
    from nflbet.engine import forecast as FO
    from nflbet.engine.features import facts as F
    W, now = work(season, week), dt.datetime.now(dt.timezone.utc)
    eng = W / "engine"
    for t in sorted(p for p in WAREHOUSE.iterdir() if p.is_dir() and p.name != "features"):
        (eng / t.name).mkdir(parents=True, exist_ok=True)
        for f in t.glob("*.parquet"):
            if not (eng / t.name / f.name).exists():
                (eng / t.name / f.name).symlink_to(f)
    sched = N.read("schedules")
    targets = FO.target_games(F.games(sched), season, week)
    info = {"season": season, "week": week, "prepared_utc": now.isoformat(timespec="seconds"), "games": sorted(targets["game_id"].unique())}
    if REPLAY:
        real = pl.read_parquet(WAREHOUSE / "features" / "player_game.parquet").filter(pl.col("season") == season, pl.col("week") == week)
        who = real.filter(pl.col("played")).select("player_id", "game_id", "team", "position")
    else:
        done = sched.filter(pl.col("season") == season, pl.col("game_type") == "REG", pl.col("week") < week)
        have = [set(N.read(t, [season])["game_id"].unique()) for t in CUT]
        missing = sorted(set(done["game_id"]) - set.intersection(*have))
        assert not missing, f"nflverse has no complete numbers yet for {missing}"
        who, more, absent = expected(season, week, targets, now)
        info |= more
    who = who.filter(pl.col("position").is_in(SKILL)).unique(["player_id", "game_id"], keep="first", maintain_order=True)
    names = N.read("players").select(pl.col("gsis_id").alias("player_id"), pl.col("display_name")).unique("player_id")
    opp = targets.select("game_id", "team", "season", "week", pl.col("opponent").alias("opponent_team"))
    rows = who.join(opp, on=["game_id", "team"]).join(names, on="player_id", how="left").with_columns(
        pl.lit("REG").alias("season_type"), pl.col("position").alias("position_group"), pl.col("display_name").alias("player_display_name"), pl.col("display_name").alias("player_name"))

    def put(table: str, d: pl.DataFrame, file: str = f"{season}.parquet") -> None:
        p = eng / table / file
        p.unlink(missing_ok=True)
        d.write_parquet(p)
    for t in CUT:
        d = N.read(t, [season]).filter(pl.col("week") < week)
        put(t, zeros(d, rows) if t == "player_stats" else d)
    ro = N.read("rosters_weekly", [season]).filter(pl.col("week") < week)
    if not REPLAY:                                                       # a replay keeps the week's real active list and injury report
        put("rosters_weekly", pl.concat([ro, rows.select("season", "week", "team", "position", pl.lit("ACT").alias("status"), pl.lit("REG").alias("game_type"), pl.col("player_id").alias("gsis_id"),
                                                         pl.col("display_name").alias("full_name")).cast({c: ro.schema[c] for c in ("season", "week")})], how="diagonal"))
        inj = N.read("injuries", [season]).filter(pl.col("week") < week)                  # the week's own report is the ESPN list used above
        out = injury_rows(absent, inj, season, week)
        put("injuries", pl.concat([inj, out], how="diagonal"))
    later = (pl.col("season") == season) & (pl.col("week") >= week)
    blank = [c for c in ("home_score", "away_score", "result", "total", "overtime") if c in sched.columns]
    put("schedules", sched.with_columns([pl.when(later).then(None).otherwise(pl.col(c)).alias(c) for c in blank]), "all.parquet")
    who.write_parquet(W / "players.parquet")
    if not REPLAY:
        weather(season, week)
    # features, built by the engines' own builders on all seasons
    N.DIR = eng
    (eng / "features").mkdir(exist_ok=True)
    seasons = list(range(2010, season + 1))
    raw = FC.load(seasons)
    base, _ = FC.features(raw, N.read("players"), F.games(N.read("schedules")))
    base.write_parquet(eng / "features" / "player_game.parquet")
    del raw
    b12 = B12.build(seasons)
    b12.write_parquet(eng / "features" / "player_game_b12.parquet")
    if not REPLAY:                                                       # the engines' own list of the week must be the list used here
        mine, its = (set(d.select("player_id", "game_id").iter_rows()) for d in (who, b12.filter(pl.col("game_id").is_in(info["games"]), pl.col("listed") == 1)))
        assert mine == its, f"the two lists of the week differ by {len(mine ^ its)} players"
    lines = pl.concat([who.select("player_id", "game_id").with_columns(pl.lit(m).alias("market")).join(pl.DataFrame({"line": [x + 0.5 for x in range(a, b)]}), how="cross") for m, (a, b) in GRID.items()])
    lines.with_columns(pl.lit(season).cast(pl.Int64).alias("season"), pl.lit(week).cast(pl.Int64).alias("week")).write_parquet(W / "lines.parquet")
    (W / "info.json").write_text(json.dumps(info, indent=1) + "\n")
    print(json.dumps(info | {"players": who.height, "games": len(info["games"])}))


def inputs(season: int, week: int, repo: str, ref: str) -> None:
    """Everything `prepare` and the stages read that changes from week to week. Run after nflverse has the week before."""
    W = work(season, week)
    (W / "sims").mkdir(parents=True, exist_ok=True)
    man = json.loads(N.MANIFEST.read_text())
    for k in [k for k in man if k.endswith(f"/{season}") or k in ("schedules/all", "players/all")]:
        man.pop(k)                                                       # fetched again
    N.MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True))
    N.ingest([season])
    env = os.environ | {"PYTHONPATH": f"{ROOT / 'src'}:{ROOT / 'scripts'}"}
    subprocess.run([sys.executable, "scripts/mh_game_inputs.py", repo, str(season), str(W / "mh_game_inputs.parquet"), ref], check=True, cwd=ROOT, env=env)
    subprocess.run([sys.executable, "scripts/edge_game_ridge.py", repo], check=True, cwd=ROOT, env=env)
    name = f"game_ridge_v2_forecasts_2018_{season}.csv"
    (W / name).unlink(missing_ok=True)
    (W / name).write_bytes((AUDIT / name).read_bytes())


def volumes(season: int, week: int) -> None:
    """Simulator G3's attempts and carries, 10,000 runs of each game of the week, from the tables `prepare` wrote (they hold the week's injured players).
    The props mix's own live code runs it: a coming game has no plays, and only that code still gives its teams their strengths (without it every game came out alike)."""
    from nflbet.gamesim import mix_live as ML
    W = work(season, week)
    N.DIR = W / "engine"
    data = {"pbp": pl.concat([N.read("pbp", [y]) for y in range(2015, season + 1)], how="diagonal_relaxed"), "sched": N.read("schedules"), "inj": N.read("injuries"),
            "snaps": N.read("snap_counts"), "players": N.read("players")}
    listed, now = set(pl.read_parquet(W / "players.parquet")["player_id"]), data["sched"].filter(pl.col("season") == season, pl.col("week") == week, pl.col("game_type") == "REG")
    for g, side, q, name in [(r["game_id"], x, r[f"{x}_qb_id"], r[f"{x}_qb_name"]) for r in now.iter_rows(named=True) for x in ("home", "away")]:
        if q not in listed:
            print(f"warning: {g}: the schedule's {side} starter ({name}) is not expected to play")
    out, att, car = ML.game_volumes(season, week, data)
    assert att.mean(1).std(0).min() > 0.3, "the teams' strengths did not reach the simulator"
    (W / "sims").mkdir(exist_ok=True)
    (W / "sims" / f"volumes_{season}.npz").unlink(missing_ok=True)        # it may be a link to the audit's file, which must not change
    np.savez_compressed(W / "sims" / f"volumes_{season}.npz", att=att.astype(np.int16), car=car.astype(np.int16), week=out["week"].to_numpy(), home=out["home_team"].to_numpy(), away=out["away_team"].to_numpy())


# ------------------------------------------------------------------------------------------------ running the audit's code on them

def patch(season: int, week: int):
    """Point the warehouse, the audit's folder and nflreadpy's loaders at the week's inputs, for this process only."""
    W = work(season, week)
    N.DIR = W / "engine"
    import nflreadpy as nr
    for loader, table in (("load_player_stats", "player_stats"), ("load_snap_counts", "snap_counts"), ("load_pbp", "pbp"), ("load_rosters_weekly", "rosters_weekly"), ("load_injuries", "injuries")):
        setattr(nr, loader, lambda seasons=None, *a, _t=table, **k: N.read(_t, [seasons] if isinstance(seasons, int) else list(seasons)))
    nr.load_schedules = lambda seasons=True, *a, **k: N.read("schedules") if seasons is True else N.read("schedules").filter(pl.col("season").is_in([seasons] if isinstance(seasons, int) else list(seasons)))
    nr.load_players = lambda *a, **k: N.read("players")
    from nflbet.props import player_proj as PP
    PP.features = lambda *a, _f=PP.features, **k: projection_features(_f, (season, week), *a, **k)
    import edge_chances as EC
    EC.HERE, EC.K = W, max(b - a for a, b in GRID.values())
    EC.ERA = {"2026": (season,)}
    EC.INPUTS = {"2026": W / "mh_game_inputs.parquet"}
    return EC, W


def projection_features(original, now: tuple[int, int], st: pl.DataFrame, imp: pl.DataFrame, *stat):
    """player_proj.features divides what a defense allowed by the league's average over all the rows it is given, so the coming week's zeros would pull that
    average down. Each defense's total of the week is therefore set to the average of the earlier games (on its first player), which leaves the average as it was.
    Every other number of the week comes from earlier games."""
    from nflbet.props.core import STAT
    names, group = list(stat[0] if stat else STAT), ["opponent_team", "pos", "t"]
    new = (pl.col("season") == now[0]) & (pl.col("week") >= now[1])
    mean = st.filter(~new).group_by(group).agg(pl.col(names).sum()).group_by("pos").agg(pl.col(names).mean().name.suffix("_league"))
    st = st.join(mean, on="pos", how="left", maintain_order="left").with_columns((pl.int_range(pl.len()).over(group) == 0).alias("_first"))
    st = st.with_columns([pl.when(~new).then(pl.col(m).cast(pl.Float64)).when(pl.col("_first")).then(pl.col(f"{m}_league")).otherwise(0.0).alias(m) for m in names])
    return original(st.drop("_first", *[f"{m}_league" for m in names]), imp, *stat)


def only_week(EC, week: int) -> None:
    """The stages score a whole season; the week's rows are the only ones with lines, so nothing else is kept. Ask only for them where that saves time."""
    setup = EC.setup

    def smaller(era):
        A, L, E1, AM = setup(era)
        rows = A.rows
        A.rows = lambda m: rows(m).filter(pl.col("week") == week)
        return A, L, E1, AM
    EC.setup = smaller


def frame(season: int, week: int) -> None:
    """The quick models' table: the audit's saved rows of 2012 to last season, and this season built again with the coming week in it."""
    import allmodels_explore as E1
    import engine_test_new as TN
    EC, W = patch(season, week)
    E1.SEASONS = (season,)
    full = N.read                                                         # of the play-by-play only the columns the longest plays need: a player's last 8 games can lie years back
    need = ["game_id", "season_type", "two_point_attempt", "complete_pass", "receiving_yards", "receiver_player_id", "passer_player_id", "rush_attempt", "rushing_yards", "rusher_player_id"]
    N.read = lambda t, seasons=None: pl.concat([pl.read_parquet(N.path("pbp", s), columns=need) for s in seasons if N.path("pbp", s).exists()], how="diagonal_relaxed") if t == "pbp" else full(t, seasons)
    new = E1.add_counts(TN.frame(tuple(range(2012, season + 1)))).filter(pl.col("season") == season)
    old = pl.read_parquet(AUDIT / "frame.parquet").filter(pl.col("season") < season)
    pl.concat([old, new.select(old.columns).cast(dict(old.schema))]).write_parquet(W / "frame.parquet")
    print("frame", old.height, new.height)


def stage(season: int, week: int, name: list[str]) -> None:
    EC, W = patch(season, week)
    only_week(EC, week)
    s = name[0]
    if s in ("mh", "mh35"):
        import xgboost
        assert xgboost.__version__ == ("3.4.1" if s == "mh" else "3.5.0"), f"xgboost {xgboost.__version__}: these fits differ between versions"
        EC.mh("2026", s == "mh35")
    elif s in ("proj", "b11", "b12", "bg12", "a10"):
        getattr(EC, s)("2026")
    elif s == "arms":
        EC.setup("2026")[1].stage_arms(name[1])
    elif s == "sims":
        import edge_sims as ES
        ES.CACHE, ES.OUT = W, W / "sims"
        ES.OUT.mkdir(exist_ok=True)
        ES.chances(season)
    elif s == "tprops1":
        import edge_slow as SL
        sys.argv = ["edge_slow.py", "arms", "2026", "T-props-1", *name[1:]]
        SL.arms("2026", "T-props-1")
    else:
        raise SystemExit(f"no stage {s}")


def run_all(season: int, week: int) -> None:
    W, me = work(season, week), [sys.executable, __file__]
    flag = ["--replay"] if REPLAY else []
    env = os.environ | {"ENGINE_B_VERSION": "B-1.2", "OMP_NUM_THREADS": "2", "POLARS_MAX_THREADS": "2"}
    (W / "logs").mkdir(exist_ok=True)

    def go(name: list[str], more: dict = {}) -> tuple[str, int]:
        t0, tag = time.time(), "_".join([*name, *[v.split(",")[0] for k, v in more.items() if k == "EDGE_MARKETS"]])
        with open(W / "logs" / f"{tag}.log", "w") as f:
            code = subprocess.run([*me, "stage", str(season), str(week), *name, *flag], env=env | more, stdout=f, stderr=subprocess.STDOUT, cwd=ROOT).returncode
        print(f"{tag}: {'ok' if code == 0 else f'FAILED ({code})'} ({time.time() - t0:.0f} s)", flush=True)
        return tag, code
    if not (W / "frame.parquet").exists():
        subprocess.run([*me, "frame", str(season), str(week), *flag], env=env, check=True, cwd=ROOT)
    subprocess.run([*me, "volumes", str(season), str(week), *flag], env=env, check=True, cwd=ROOT)
    old = f"{XGB341}:{ROOT / 'src'}:{ROOT / 'scripts'}"
    first = go(["b12"])                                                   # makes the engine table the next ones read
    with ThreadPoolExecutor(2) as ex:
        jobs = [ex.submit(go, ["mh"], {"EDGE_MARKETS": g, "PYTHONPATH": old}) for g in GROUPS] + [ex.submit(go, n) for n in QUICK if n != ["b12"]]
        bad = [t for t, c in [first, *[j.result() for j in jobs]] if c]
    if bad:
        raise SystemExit(f"failed: {bad}")


# ------------------------------------------------------------------------------------------------ the saved forecast

def gathered(season: int, week: int) -> pl.DataFrame:
    W, cols = work(season, week), ["model", "market", "game_id", "player_id", "line", "p"]
    files = sorted((W / "2026" / "scores").glob("*.parquet"))
    d = pl.concat([pl.read_parquet(f).select(cols) for f in files] + [pl.read_parquet(W / "sims" / f"{season}.parquet").select(cols)])
    d = d.filter(pl.col("market").is_in(list(GRID)), pl.col("p").is_finite())
    assert d.unique(cols[:5]).height == d.height and d["p"].is_between(0, 1).all()
    return d


def average(d: pl.DataFrame) -> pl.DataFrame:
    """Plain average on the log-odds scale of every quick model, as in edge_chances.combine: chances held to 1-99%, 30 or more models."""
    p = pl.col("p").clip(0.01, 0.99)
    return (d.filter(~pl.col("model").str.starts_with("T-props")).with_columns((p / (1 - p)).log().alias("z")).group_by("market", "game_id", "player_id", "line").agg(pl.len().alias("models"), pl.col("z").mean())
            .filter(pl.col("models") >= MIN_MODELS).select("market", "game_id", "player_id", "line", "models", (1 / (1 + (-pl.col("z")).exp())).alias("p_average")))


def check(season: int, week: int) -> None:
    """Replay against the audit: the same players, the same lines."""
    new = gathered(season, week)
    old = pl.read_parquet(AUDIT / "chances_2026.parquet").filter(pl.col("game_id").str.starts_with(f"{season}_{week:02d}_"))
    j = old.join(new, on=["model", "market", "game_id", "player_id", "line"], suffix="_new", how="left")
    g = j.filter(~pl.col("model").str.starts_with("average")).group_by("model").agg(pl.len(), pl.col("p_new").null_count().alias("missing"), (pl.col("p") - pl.col("p_new")).abs().max().alias("largest"), (pl.col("p") - pl.col("p_new")).abs().mean().alias("mean")).sort("largest", descending=True)
    with pl.Config(tbl_rows=60, fmt_str_lengths=40):
        print(g)
    a = old.filter(pl.col("model") == "average of every model").join(average(new), on=["market", "game_id", "player_id", "line"], how="left")
    gap = (a["p"] - a["p_average"]).abs()
    print(f"average of every model: {a.height} lines, {a['p_average'].null_count()} missing, largest difference {gap.max():.4f}, mean {gap.mean():.5f}")


def save(season: int, week: int) -> None:
    from nflbet.engine import forecast as FO
    from nflbet.engine.features import facts as F
    assert not REPLAY
    W, now = work(season, week), dt.datetime.now(dt.timezone.utc)
    info = json.loads((W / "info.json").read_text())
    d = gathered(season, week)
    assert (W / "mh_game_inputs.parquet").stat().st_mtime < min(f.stat().st_mtime for f in (W / "2026" / "scores").glob("mh*.parquet")), "the game inputs are newer than the forecasts made from them"
    key = ["market", "game_id", "player_id", "line"]
    out = average(d).join(d.filter(pl.col("model") == "T-props-1").select(*key, pl.col("p").alias("p_tprops1")), on=key, how="full", coalesce=True)
    kick = {g: FO.kickoff_utc(k) for g, k in F.games(N.read("schedules")).filter(pl.col("game_id").is_in(info["games"])).select("game_id", "kickoff").iter_rows()}
    ok = [g for g, k in kick.items() if k > now + dt.timedelta(minutes=2)]                    # two minutes to commit; a game that has started is never saved
    out = out.filter(pl.col("game_id").is_in(ok)).with_columns(pl.col("p_average", "p_tprops1").cast(pl.Float32)).sort(key)
    models = {m: sorted(x) for m, x in d.group_by("market").agg(pl.col("model").unique()).iter_rows()}
    stamp, home = now.strftime("%Y%m%dT%H%MZ"), SAVED / f"{season}_w{week:02d}"
    home.mkdir(parents=True, exist_ok=True)
    f = home / f"chances_{stamp}.parquet"
    assert not f.exists()
    out.write_parquet(f, compression="zstd", compression_level=19)
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    man = info | {"saved_utc": now.isoformat(timespec="seconds"), "games": sorted(ok), "not_saved_started": sorted(set(kick) - set(ok)), "rows": out.height, "players": out["player_id"].n_unique(), "models": models,
                  "commit": head, "made_on": "github" if os.environ.get("GITHUB_ACTIONS") else "session", "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
    (home / f"manifest_{stamp}.json").write_text(json.dumps(man, indent=1) + "\n")
    print(json.dumps({k: v for k, v in man.items() if k not in ("models", "games")} | {"games": len(ok), "models": {m: len(v) for m, v in models.items()}}, indent=1), f"{f.stat().st_size / 1e6:.1f} MB")


def main() -> int:
    a = [x for x in sys.argv[1:] if x != "--replay"]
    if len(a) < 3:
        print(__doc__)
        return 2
    what, season, week = a[0], int(a[1]), int(a[2])
    if what == "inputs":
        inputs(season, week, a[3], a[4])
        return 0
    {"volumes": volumes, "weather": weather, "prepare": prepare, "frame": frame, "all": run_all, "check": check, "save": save}[what](season, week) if what != "stage" else stage(season, week, a[3:])
    return 0


if __name__ == "__main__":
    sys.exit(main())
