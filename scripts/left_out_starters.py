"""The test of docs/left_out_starters_preregistration.md: do the other passing models forecast expected starters the page leaves out?

Works in data/cache/left_out/, laid out as scripts/edge_week.py lays out a week, so the models' own code runs unchanged. Only the feature rows of the tested
starters differ: short games are left out of their history. Needs the week 17 folder of scripts/edge_week.py and data/cache/mh_training.

    python scripts/left_out_starters.py build                    tables, the tested starters, the lines asked about
    XGB341=<xgboost 3.4.1> python scripts/left_out_starters.py quick [plain|asis]     the 35 Market Hawk models, a season and prop at a time (this Python has 3.5.0); then chances
    ENGINE_B_VERSION=B-1.2 python scripts/left_out_starters.py stage <old|2026> <proj|b11|b12|bg12|a10|arms> [name] [plain|asis]     (proj, and a10 of old: a season at a time, its year in place of name)
        plain: nobody swapped (check 2); asis: plain, and the quick models' table before the depth chart fix, as the saved forecasts were made (check 1). Both go for quick too
    python scripts/left_out_starters.py sim                      player_sim with the fix, shown beside
    python scripts/left_out_starters.py report                   checks and result
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import time
from multiprocessing import get_context

os.environ.setdefault("OMP_NUM_THREADS", "1")

import numpy as np
import polars as pl

from nflbet.config import ROOT
from nflbet.engine.data import nflverse as N

W = ROOT / "data" / "cache" / "edge_week" / "2026_w17"
LO = ROOT / "data" / "cache" / "left_out"
MODE = next((m for m in ("plain", "asis") if m in sys.argv), "swapped")
PLAIN = MODE != "swapped"
MARKETS = ("pass_att", "pass_cmp", "pass_yds")
OUTCOME = {"pass_att": "attempts", "pass_cmp": "completions", "pass_yds": "passing_yards"}
QUICK = LO / ("quick" if MODE == "swapped" else f"quick_{MODE}")
GRID = {"pass_att": (10, 60), "pass_cmp": (5, 45), "pass_yds": (90, 460)}
SEASONS = (2022, 2023, 2024, 2025, 2026)
LAST = 13                                                                # the last week of 2026 this test may read
KEY = ["market", "game_id", "player_id"]


def starts() -> pl.DataFrame:
    """Every start of the tested kind since 2013 (those before 2022 feed the simple guess only)."""
    return pl.read_parquet(LO / "starts.parquet")


def swap(df: pl.DataFrame, new: pl.DataFrame) -> pl.DataFrame:
    """df with the rows of `new` (same player and game) taking new's values wherever new has the column."""
    cols = [c for c in new.columns if c in df.columns and c not in ("player_id", "game_id")]
    j = df.join(new.select("player_id", "game_id", *[pl.col(c).cast(df.schema[c]).alias(f"_n_{c}") for c in cols], pl.lit(True).alias("_s")), on=["player_id", "game_id"], how="left", maintain_order="left")
    return j.with_columns([pl.when(pl.col("_s")).then(pl.col(f"_n_{c}")).otherwise(pl.col(c)).alias(c) for c in cols]).select(df.columns)


def build() -> None:
    import full_games_explore as E
    from nflbet.engine import baselines as BL
    from nflbet.engine.features import build as B, full_games as FG
    N.DIR = W / "engine"
    pw, tg = E.inputs(range(2010, 2027))
    listed = pl.read_parquet(N.DIR / "features" / "player_game_b12.parquet").filter(pl.col("listed") == 1)
    ex = FG.expected_qbs(FG.listed_rank(listed, listed))
    d = {r: E.frame(r, "D6", range(2012, 2027), pw, tg) for r in ("B-1.1", "B-1.2")}
    x = d["B-1.2"].join(ex, on=["player_id", "game_id"], how="semi").filter(pl.col("week") > 1, (pl.col("season") < 2026) | (pl.col("week") <= LAST), pl.col("listed") == 1, pl.col("played"))
    now = x.drop([c for c in x.columns if c.startswith("all_p_")])         # eligible() then reads the windows without the short games
    s = x.filter(~BL.eligible(x, "pass_att") & BL.eligible(now, "pass_att")).select("player_id", "game_id", "season", "week", "team", *OUTCOME.values()).sort("season", "week", "team")
    LO.mkdir(parents=True, exist_ok=True)
    s.write_parquet(LO / "starts.parquet")
    print("starts:", s.group_by("season").len().sort("season").rows(), "tested:", s.filter(pl.col("season") >= 2022).height)
    test = s.filter(pl.col("season") >= 2022).select("player_id", "game_id")
    # the same history columns as engine_test_new.frame, from games of half the snaps or more
    fr = pl.read_parquet(W / "frame_depth.parquet").filter((pl.col("season") < 2026) | (pl.col("week") <= LAST))
    ys = [c for c in fr.columns if c.startswith("y_")]
    keep = [c for c in fr.columns if c.startswith("h_")]
    flag = FG.counts(pw, tg.select("game_id", "team", "kickoff"), "K6")
    q = fr.filter(pl.col("player_id").is_in(test["player_id"].unique().implode())).join(flag, on=["player_id", "game_id"], how="left").with_columns((pl.col("played") & pl.col("counts").fill_null(True)).alias("played"))
    h = B._windows(q.select("player_id", "game_id", "season", "kickoff", "played", *ys), ["player_id"], ys, "h_").select("player_id", "game_id", *keep).join(test, on=["player_id", "game_id"], how="semi")
    for f in ("depth_charts", "injuries", "participation", "pbp", "player_stats", "players", "rosters_weekly", "schedules", "snap_counts"):
        (LO / "engine").mkdir(exist_ok=True)
        cut = f in ("pbp", "player_stats", "snap_counts", "rosters_weekly", "injuries")          # nothing of 2026 after week 13 is on this folder's shelves
        if (LO / "engine" / f).is_symlink():                                                  # a link to the week's own folder: writing through it would change that folder
            (LO / "engine" / f).unlink()
        (LO / "engine" / f).mkdir(exist_ok=True)
        for x in (W / "engine" / f).glob("*.parquet"):
            y = LO / "engine" / f / x.name
            y.unlink(missing_ok=True)
            if cut and x.stem == "2026":
                pl.read_parquet(x).filter(pl.col("week") <= LAST).write_parquet(y)
            else:
                y.symlink_to(x.resolve())
    (LO / "engine" / "features").mkdir(exist_ok=True)
    for r, f in (("B-1.1", "player_game.parquet"), ("B-1.2", "player_game_b12.parquet")):
        old = pl.read_parquet(W / "engine" / "features" / f).filter((pl.col("season") < 2026) | (pl.col("week") <= LAST))
        new = d[r].join(test, on=["player_id", "game_id"], how="semi").select(old.columns)
        assert new.height == test.height
        swap(old, new).write_parquet(LO / "engine" / "features" / f)
        old.write_parquet(LO / "engine" / "features" / f"plain_{f}")
    mine = d["B-1.1"].join(test, on=["player_id", "game_id"], how="semi")
    out = swap(swap(fr, mine.select([c for c in mine.columns if c in fr.columns and not c.startswith("y_")])), h)
    assert out.select(ys).equals(fr.select(ys))
    out.write_parquet(LO / "frame.parquet")
    fr.write_parquet(LO / "plain_frame.parquet")
    for f in ("mh_training_inputs.parquet", "mh_game_inputs.parquet", "game_ridge_v2_forecasts_2018_2026.csv"):
        (LO / f).unlink(missing_ok=True)
        (LO / f).symlink_to((W / f).resolve())
    # lines: every line of the page for the tested starters, and for 40 ordinary starts a season (checks 1 and 2)
    usual = fr.join(ex, on=["player_id", "game_id"], how="semi").filter(pl.col("season") >= 2022, pl.col("week") > 1)
    usual = usual.filter(BL.eligible(usual, "pass_att")).join(test, on=["player_id", "game_id"], how="anti").sort("season", "game_id", "player_id").group_by("season", maintain_order=True).map_groups(lambda g: g.sample(40, seed=1))
    who = pl.concat([s.filter(pl.col("season") >= 2022).select("player_id", "game_id", "season", "week").with_columns(pl.lit(True).alias("tested")),
                     usual.select("player_id", "game_id", pl.col("season").cast(s.schema["season"]), pl.col("week").cast(s.schema["week"])).with_columns(pl.lit(False).alias("tested"))])
    lines = pl.concat([who.with_columns(pl.lit(m).alias("market")).join(pl.DataFrame({"line": [x + 0.5 for x in range(*GRID[m])]}), how="cross") for m in MARKETS])
    lines.with_columns(pl.col("season", "week").cast(pl.Int64)).write_parquet(LO / "lines.parquet")
    print("asked about:", who.group_by("season", "tested").len().sort("season", "tested").rows())


# ------------------------------------------------------------------------------------------ the 35 Market Hawk models

def quick_one(job: tuple) -> str:
    """One season and prop, fitted on the rows it has always been fitted on; the tested starters are forecast, never learned from."""
    market, s, which = job
    if which == "all":                                                    # the page's models but xgb_v3_huber_35 are made with xgboost 3.4.1 (XGB341: a folder holding it)
        sys.path.insert(0, os.environ["XGB341"])
    import xgboost
    assert xgboost.__version__ == ("3.4.1" if which == "all" else "3.5.0"), xgboost.__version__
    import allmodels_lib as AM
    import mh_training as T
    test = set(starts().filter(pl.col("season") == s).select("player_id", "game_id").iter_rows())
    T.INPUTS, T.HERE = LO / "mh_training_inputs.parquet", QUICK
    if PLAIN:
        T.FRAME = LO / f"{MODE}_frame.parquet"
        return T.forecast_one((market, s, "week", which))
    T.FRAME = LO / f"frame_{s}.parquet"
    T.SETTINGS_ = T.SETTINGS
    load = T.load

    def split(m, last):
        D = load(m, last)
        keep = np.array([k not in test for k in D["d"].select("player_id", "game_id").iter_rows()])
        cut = lambda o: {"X": {k: v[keep] for k, v in o["X"].items()}, **{k: o[k][keep] for k in ("y", "season", "week", "position")}}
        assert (~keep).sum() == len(test), (m, last, (~keep).sum())
        D["own"]["keep"] = keep
        return D | {"base": cut(D["own"])}

    def average_so_far(o, s):                                              # mh_training.weekly_mean, the tested starters' own games left out of the averages
        te, out = np.flatnonzero(o["season"] == s), []
        for i in te:
            a = o["keep"] & ((o["season"] < s) | ((o["season"] == s) & (o["week"] < o["week"][i])))
            out.append(AM.position_mean(o["y"][a], o["position"][a], o["position"][i:i + 1])[0])
        return np.array(out)
    set_ = json.loads(T.SETTINGS.read_text())
    assert set_[market]["rows"] == {"linear": "own", "trees": "own"}
    set_[market]["rows"] = {"linear": "base", "trees": "base"}
    (LO / "quick").mkdir(exist_ok=True)
    f = LO / "quick" / f"settings_{market}_{s}_{which}.json"
    f.write_text(json.dumps(set_))
    T.load, T.SETTINGS, mean = split, f, T.weekly_mean
    T.weekly_mean = average_so_far
    try:
        return T.forecast_one((market, s, "week", which))
    finally:
        T.load, T.SETTINGS, T.weekly_mean = load, T.SETTINGS_, mean


def quick() -> None:
    a, b = pl.read_parquet(LO / "plain_frame.parquet"), pl.read_parquet(LO / "frame.parquet")
    if MODE == "asis":
        pl.read_parquet(W / "frame.parquet").filter((pl.col("season") < 2026) | (pl.col("week") <= LAST)).write_parquet(LO / "asis_frame.parquet")
    for s in SEASONS if MODE == "swapped" else ():
        t = starts().filter(pl.col("season") == s)
        swap(a, b.join(t, on=["player_id", "game_id"], how="semi")).write_parquet(LO / f"frame_{s}.parquet")
    t0 = time.time()
    with get_context("spawn").Pool(4, maxtasksperchild=1) as p:            # a fresh process each: two versions of xgboost
        for f in p.imap_unordered(quick_one, [(m, s, w) for w in ("all", "35") for s in SEASONS for m in MARKETS if not (QUICK / "week" / f"{m}_{s}{'_35' if w == '35' else ''}.parquet").exists()], chunksize=1):
            print(f, round(time.time() - t0), flush=True)


def chances_one(job: tuple) -> pl.DataFrame:
    """Chances at the page's lines: spread, level and blends from the seasons before, as scripts/mh_training_week.py makes them."""
    import allmodels_lib as AM
    import mh_training_week as MW
    m, s = job
    MW.home = lambda *a: LO
    ask = pl.read_parquet(LO / "lines.parquet").filter(pl.col("season") == s).select("player_id", "game_id", "week").unique()
    fit, memo = AM.fit_wrapper, {}

    def once(market, f, y):                                               # the seasons before are the same whatever the week
        k = hashlib.sha1(np.asarray(f).tobytes()).hexdigest()
        if k not in memo:
            memo[k] = fit(market, f, y)
        return memo[k]
    AM.fit_wrapper = once
    try:
        return pl.concat([MW.chances(s, w, m, [x + 0.5 for x in range(*GRID[m])], False, QUICK).join(ask, on=["player_id", "game_id"], how="semi") for w in sorted(ask["week"].unique())])
    finally:
        AM.fit_wrapper = fit


def quick_chances() -> None:
    with get_context("spawn").Pool(4) as p:
        d = pl.concat(p.map(chances_one, [(m, s) for s in SEASONS for m in MARKETS], chunksize=1))
    d.write_parquet(LO / f"chances_{QUICK.name}.parquet")
    print("quick chances:", d.height, "models", d["model"].n_unique())


# ------------------------------------------------------------------------------------------ this project's 8 models

def expected_games() -> pl.DataFrame:
    return starts().filter(pl.col("season") >= 2022).select("player_id", pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32))


def stage(era: str, name: str, arm: str = "") -> None:
    """One stage of scripts/edge_chances.py on this folder's tables; plain = the tables nobody was swapped in."""
    import edge_week as EW
    EW.work = lambda *a: LO                                                # nflverse tables and loaders of the week 17 folder, cut below
    EC, _ = EW.patch(2026, 17)
    home = LO / MODE
    home.mkdir(exist_ok=True)
    for f in ("lines.parquet", "game_ridge_v2_forecasts_2018_2026.csv"):
        if not (home / f).exists():
            (home / f).symlink_to((LO / f).resolve())
    if not (home / "frame.parquet").exists():
        (home / "frame.parquet").symlink_to(LO / ("frame.parquet" if MODE == "swapped" else f"{MODE}_frame.parquet"))
    EC.HERE, EC.ERA = home, {"old": (2022, 2023, 2024, 2025), "2026": (2026,)}
    EC.INPUTS = {k: LO / "mh_game_inputs.parquet" for k in EC.ERA}
    if PLAIN:                                                             # the engines read their tables from the folder: give them the unswapped ones
        p = LO / "engine_plain"
        (p / "features").mkdir(parents=True, exist_ok=True)
        for x in (LO / "engine").iterdir():
            if x.name != "features" and not (p / x.name).exists():
                (p / x.name).symlink_to(x.resolve())
        for f in ("player_game.parquet", "player_game_b12.parquet"):
            if not (p / "features" / f).exists():
                (p / "features" / f).symlink_to(LO / "engine" / "features" / f"plain_{f}")
        N.DIR = p
    ask = EC.setup
    if name == "proj":                                                    # a season at a time, so an earlier season's tested starters are not among the past misses that set the spread
        EC.HERE = home / f"proj_{arm}"
        EC.HERE.mkdir(exist_ok=True)
        for f, g in (("lines.parquet", LO / "lines.parquet"), ("frame.parquet", LO / (f"frame_{arm}.parquet" if MODE == "swapped" else f"{MODE}_frame.parquet"))):
            if not (EC.HERE / f).exists():
                (EC.HERE / f).symlink_to(g)
        EC.ERA[era] = (int(arm),)

    def setup(e):
        A, L, E1, AM = ask(e)
        A.MARKETS = L.MARKETS = MARKETS
        A.TN.COMBOS = ()
        L.HEADS = ("pass_cmp",)
        return A, L, E1, AM
    EC.setup = setup
    if name == "a10":                                                     # each game has its own draws: only the games asked about need playing
        if era == "old":
            EC.ERA["old"] = (int(arm),)
        A = EC.setup(era)[0]
        games, table = pl.read_parquet(home / "lines.parquet")["game_id"].unique().implode(), A.TN.frame
        A.TN.frame = lambda seasons: table(seasons).filter(pl.col("game_id").is_in(games)) if tuple(seasons) == tuple(A.TEST) else table(seasons)
        EC.setup = lambda e: (A, None, None, None)
    if name == "proj":
        projections(EC, era)
        (home / era / "scores").mkdir(parents=True, exist_ok=True)
        shutil.copy(EC.HERE / era / "scores" / "proj.parquet", home / era / "scores" / f"proj_{arm}.parquet")
    elif name == "arms":
        EC.setup(era)[1].stage_arms(arm)
    else:
        getattr(EC, name)(era)


def projections(EC, era: str) -> None:
    """The two projections read box scores, not the feature table: their weighted average leaves out the short games of the tested starts (full_games_p1)."""
    import full_games_explore as E
    import full_games_p1 as P1
    from nflbet.props import player_proj as PP
    if not PLAIN:
        pw, _ = E.inputs(range(2010, 2027))
        ex, plain = expected_games(), PP.features
        import full_games_sim as FS

        def features(st, imp, *stat):
            f, last = plain(st, imp, *stat), int(st["season"].max())
            if st["season"].n_unique() != 3:                              # the fit of the correction: nobody is swapped there
                return f
            names = [c[2:] for c in f.columns if c.startswith("u_") and c[2:] in st.columns]
            key = [pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32)]
            d = st.with_columns(FS.dropped(st, "K6", pw.with_columns(pl.col("season").cast(st.schema["season"]), pl.col("week").cast(st.schema["week"]))).alias("_drop"))
            u = d.with_columns(*[pl.when("_drop").then(None).otherwise(pl.col(m).cast(pl.Float64)).ewm_mean(half_life=PP.HALF_LIFE, ignore_nulls=True).forward_fill().shift(1).over("player_id").alias(f"n_{m}")
                                 for m in names]).select("player_id", "t", *[f"n_{m}" for m in names])
            j = f.join(u, on=["player_id", "t"], how="left", maintain_order="left").with_columns(key[0].alias("_y"), key[1].alias("_k"))
            j = j.join(ex.with_columns(pl.lit(True).alias("_use")), left_on=["player_id", "_y", "_k"], right_on=["player_id", "season", "week"], how="left", maintain_order="left")
            return j.with_columns([pl.when(pl.col("_use").fill_null(False) & (pl.col("_y") == last) & pl.col(f"n_{m}").is_not_null()).then(pl.col(f"n_{m}")).otherwise(pl.col(f"u_{m}")).alias(f"u_{m}") for m in names]).select(f.columns)
        PP.features = features
    EC.proj(era)


# ------------------------------------------------------------------------------------------ player_sim, checks, result

def sim_one(season: int) -> pl.DataFrame:
    """player_sim with the short games left out, for the tested starters, as scripts/backup_fix_week.py makes it for a coming week."""
    import edge_week as EW
    import full_games_explore as E
    import full_games_sim as FS
    from nflbet.props import sim as SIM
    EW.work = lambda *a: LO
    EW.patch(2026, 17)
    who = starts().filter(pl.col("season") == season).select("player_id", "season", "week")
    sm = SIM.Simulator(fit_season=season - 1, seasons=[season - 1, season])
    pw, _ = E.inputs(range(2010, season + 1))
    r6 = {(r["player_id"], r["week"]): r for r in FS.rates(sm.pg, sm.pos_mean, "K6", pw, who).filter(pl.col("season") == season).iter_rows(named=True)}
    want, rng, out = set(who.select("player_id", "week").iter_rows()), np.random.default_rng(11), []
    game = {(p, w): g for p, g, w in starts().filter(pl.col("season") == season).select("player_id", "game_id", "week").iter_rows()}
    for r in SIM.inputs(sm.pg, sm.sched, season, sm.pos_mean, sm.dfac).iter_rows(named=True):
        k = (r["player_id"], r["week"])
        if k in want:
            x = SIM.simulate_row(r | {c: r6[k][c] for c in ("tgt_share", "catch", "ypr", "car_share", "ypc", "att_share", "cmp", "ypcmp")}, sm.vol, sm.pools, rng, w=sm.w)
            out += [("player_sim", m, game[k], k[0], ln + 0.5, float(np.mean(x[m] > ln + 0.5))) for m in MARKETS for ln in range(*GRID[m])]
    return pl.DataFrame(out, schema=["model", *KEY, "line", "p"], orient="row")


def sim() -> None:
    with get_context("spawn").Pool(3) as p:
        d = pl.concat(p.map(sim_one, SEASONS, chunksize=1))
    d.write_parquet(LO / "chances_sim.parquet")
    print("player_sim:", d.select("player_id", "game_id").unique().height, "of", starts().filter(pl.col("season") >= 2022).height, "starts")


COLS = ["model", *KEY, "line", "p"]


def stages(mode: str) -> pl.DataFrame:
    return pl.concat([pl.read_parquet(f).select(COLS) for e in ("old", "2026") for f in sorted((LO / mode / e / "scores").glob("*.parquet"))])


def gap(a: pl.DataFrame, b: pl.DataFrame) -> pl.DataFrame:
    """Largest and average difference between two sets of chances, by model."""
    j = a.join(b, on=COLS[:-1], how="inner", suffix="_2").with_columns((pl.col("p") - pl.col("p_2")).abs().alias("d"))
    return j.group_by("model").agg(pl.len().alias("compared"), pl.struct("player_id", "game_id").n_unique().alias("starts"), pl.col("d").max().alias("largest"), pl.col("d").mean().alias("average")).sort("model")


def checks() -> None:
    """Checks 1 and 2 of the plan. Reads ordinary starters only; prints nothing about the tested ones."""
    pl.Config.set_tbl_rows(60)
    usual = pl.read_parquet(LO / "lines.parquet").filter(~pl.col("tested")).select("player_id", "game_id").unique()
    test = starts().select("player_id", "game_id")
    k = ["player_id", "game_id"]
    print("CHECK 1, the 35: unchanged code against the saved forecasts (every row of the season)")
    for s in (2022, 2023, 2024, 2025):
        for m in MARKETS:
            for tail in ("", "_35"):
                a = pl.read_parquet(LO / "quick_asis" / "week" / f"{m}_{s}{tail}.parquet")
                b = pl.read_parquet(ROOT / "data/cache/mh_training" / ("explore" if s <= 2023 else "test") / f"{m}_{s}{tail}.parquet")
                c = [x for x in a.columns if x in b.columns and a[x].dtype == pl.Float64]
                j = a.join(b, on=k, how="inner", suffix="_2")
                d = {x: float((j[x] - j[f"{x}_2"]).abs().max()) for x in c}
                w = max(d, key=d.get)
                print(f"  {m} {s}{tail}: {a.height} and {b.height} rows, {j.height} matched, largest difference {d[w]:.6f} ({w})")
    print("CHECK 2, the 35: ordinary starters with and without the tested starters added")
    for m in MARKETS:
        for s in SEASONS:
            w = {}
            for tail in ("", "_35"):
                a, b = (pl.read_parquet(LO / q / "week" / f"{m}_{s}{tail}.parquet") for q in ("quick", "quick_plain"))
                extra = a.join(b, on=k, how="anti")
                t = test.join(a, on=k, how="semi").height
                assert extra.join(test, on=k, how="anti").height == 0 and extra.height == t and b.join(a, on=k, how="anti").height == 0
                j = b.join(a, on=k, how="inner", suffix="_2")
                w |= {x: float((j[x] - j[f"{x}_2"]).abs().max()) for x in b.columns if b[x].dtype == pl.Float64}
            x = max(w, key=w.get)
            print(f"  {m} {s}: {j.height} rows, tested starters added {t}, largest difference {w[x]:.6f} ({x})")
    saved = pl.concat([pl.read_parquet(f"/mnt/project-files/edge_audit_2026-12-23/chances_{e}.parquet").select(COLS) for e in ("old", "2026")])
    plain, asis, new = (stages(x).join(usual, on=k, how="semi") for x in ("plain", "asis", "swapped"))
    arms = ["CatBoost", "R-props-1"]
    print("CHECK 1, the 8: unchanged tables against the saved chances")
    print(gap(pl.concat([plain.filter(~pl.col("model").is_in(arms)), asis]), saved))
    print("CHECK 2, the 8")
    print(gap(new, plain))


def together(d: pl.DataFrame) -> pl.DataFrame:
    """The plain average on the log-odds scale, clipped as the page clips."""
    q = pl.col("p").clip(0.01, 0.99)
    return d.group_by(KEY + ["line"]).agg(pl.len().alias("n"), (q / (1 - q)).log().mean().alias("z")).with_columns((1 / (1 + (-pl.col("z")).exp())).alias("p"))


def guess() -> pl.DataFrame:
    """What earlier starters of this kind did, up to the season before."""
    s, out = starts(), []
    for r in s.filter(pl.col("season") >= 2022).iter_rows(named=True):
        old = s.filter(pl.col("season") < r["season"])
        for m in MARKETS:
            y = old[OUTCOME[m]].to_numpy()
            out += [("simple guess", m, r["game_id"], r["player_id"], x + 0.5, float((y > x + 0.5).mean())) for x in range(*GRID[m])]
    return pl.DataFrame(out, schema=COLS, orient="row")


def errors(d: pl.DataFrame) -> pl.DataFrame:
    """One error per model, prop and start: the squared gaps added over the lines."""
    s = starts().unpivot(on=list(OUTCOME.values()), index=["player_id", "game_id", "season", "week"], variable_name="o", value_name="y").with_columns(pl.col("o").replace_strict({v: k for k, v in OUTCOME.items()}).alias("market"))
    j = d.join(s, on=KEY, how="inner")
    e = j.group_by("model", *KEY, "season", "week").agg(pl.len().alias("lines"), ((pl.col("p") - (pl.col("y") > pl.col("line")).cast(pl.Float64)) ** 2).sum().alias("e"))
    assert e.filter(pl.col("lines") != pl.col("market").replace_strict({m: b - a for m, (a, b) in GRID.items()})).height == 0
    return e


def against(e: pl.DataFrame, a: str, b: str, m: str, seasons=SEASONS) -> dict:
    """a's error minus b's on the starts both have; whole weeks resampled 4,000 times."""
    x = e.filter(pl.col("market") == m, pl.col("season").is_in(seasons))
    j = x.filter(pl.col("model") == a).join(x.filter(pl.col("model") == b), on=KEY, how="inner", suffix="_2").sort("season", "week", "game_id", "player_id")
    g = j.with_columns((pl.col("e") - pl.col("e_2")).alias("d")).group_by("season", "week", maintain_order=True).agg(pl.col("d").sum(), pl.len().alias("n"))
    d, n, rng = g["d"].to_numpy(), g["n"].to_numpy(), np.random.default_rng(20261231)
    i = rng.integers(0, len(d), (4000, len(d)))
    r = d[i].sum(1) / n[i].sum(1)
    return {"starts": j.height, "weeks": len(d), "error": float(j["e"].mean()), "other": float(j["e_2"].mean()), "diff": float(d.sum() / n.sum()), "low": float(np.quantile(r, 0.025)), "high": float(np.quantile(r, 0.975)),
            "chance": float((r < 0).mean()), "p": float((1 + (r >= 0).sum()) / 4001)}


def report() -> None:
    k = ["player_id", "game_id"]
    test = starts().filter(pl.col("season") >= 2022).select(k)
    d = pl.concat([pl.read_parquet(LO / "chances_quick.parquet").select(COLS), stages("swapped")]).join(test, on=k, how="semi")
    names = sorted(d["model"].unique())
    assert len(names) == 43, (len(names), names)
    avg, g = together(d), guess()
    assert (avg["n"] == pl.select(pl.when(avg["market"] == "pass_cmp").then(42).otherwise(43)).to_series()).all() and avg.select(KEY).unique().height == 3 * test.height, avg.group_by("n").len()
    y = starts().unpivot(on=list(OUTCOME.values()), index=k, variable_name="o", value_name="y").with_columns(pl.col("o").replace_strict({v: m for m, v in OUTCOME.items()}).alias("market"))
    knows = g.join(y, on=KEY).with_columns(pl.lit("knows").alias("model"), (0.5 * pl.col("p") + 0.5 * (pl.col("y") > pl.col("line"))).alias("p")).select(COLS)
    high = pl.concat([g.filter(pl.col("market") == "pass_att").with_columns((pl.col("line") + 20).alias("line")).filter(pl.col("line") < GRID["pass_att"][1]),
                      g.filter(pl.col("market") == "pass_att", pl.col("line") < GRID["pass_att"][0] + 20).with_columns(pl.lit(1.0).alias("p"))]).with_columns(pl.lit("20 too high").alias("model")).select(COLS)
    ALL = "the 43 together"
    e = errors(pl.concat([d, avg.with_columns(pl.lit(ALL).alias("model")).select(COLS), g, knows, high, pl.read_parquet(LO / "chances_sim.parquet").select(COLS)]))
    e.write_parquet(LO / "errors.parquet")
    b = "simple guess"
    out = {"checks": {"3 guess against itself": against(e, b, b, "pass_att"), "4 knows": {m: against(e, "knows", b, m) for m in MARKETS}, "4 twenty too high": against(e, "20 too high", b, "pass_att")}, "props": {}}
    assert out["checks"]["3 guess against itself"]["diff"] == 0 and all(v["high"] < 0 for v in out["checks"]["4 knows"].values()) and out["checks"]["4 twenty too high"]["low"] > 0
    for m in MARKETS:
        r = {"the 43 together against the simple guess": against(e, ALL, b, m)}
        t = r["the 43 together against the simple guess"]
        r["pass"] = t["diff"] < 0 and t["chance"] > 0.5
        r["2022-2023"], r["2024-2026"] = against(e, ALL, b, m, (2022, 2023)), against(e, ALL, b, m, (2024, 2025, 2026))
        r["player_sim against the simple guess"], r["the 43 together against player_sim"] = against(e, "player_sim", b, m), against(e, ALL, "player_sim", m)
        r["each model"] = dict(sorted(((n, against(e, n, b, m)) for n in names if not (m == "pass_cmp" and n == "B-1.1 (as run live)")), key=lambda v: v[1]["diff"]))
        out["props"][m] = r
    order = sorted(MARKETS, key=lambda m: out["props"][m]["the 43 together against the simple guess"]["p"])
    top = 0.0
    for i, m in enumerate(order):
        top = max(top, min(1.0, (3 - i) * out["props"][m]["the 43 together against the simple guess"]["p"]))
        out["props"][m]["holm_p"] = top
    (ROOT / "data" / "backtests" / "left_out_starters.json").write_text(json.dumps(out, indent=1) + "\n")
    line = lambda n, r: print(f"  {n:45s} n={r['starts']} error {r['error']:.2f} vs {r['other']:.2f}  diff {r['diff']:+.2f} [{r['low']:+.2f}, {r['high']:+.2f}] chance {r['chance']:.1%}")
    for m, r in out["props"].items():
        print(m, "PASS" if r["pass"] else "FAIL", "holm p", round(r["holm_p"], 4))
        for n, v in r.items():
            if isinstance(v, dict) and "diff" in v:
                line(n, v)
        x = list(r["each model"].items())
        print("   models with lower error than the guess:", sum(v["diff"] < 0 for _, v in x), "of", len(x))
        for n, v in x[:3] + x[-3:]:
            line("- " + n, v)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    a = sys.argv[1]
    {"build": build, "quick": quick, "stage": lambda: stage(*[x for x in sys.argv[2:] if x not in ("plain", "asis")]), "chances": quick_chances, "sim": sim, "checks": checks, "report": report}[a]()
