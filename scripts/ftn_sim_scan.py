"""Exploratory, descriptive scan: could FTN charting data help calibrate the game simulator?

Regular seasons 2022 and 2023 ONLY (declared exploration seasons). No lines/prices/market data are read.
Everything printed is a hypothesis, not a finding. Run:  PYTHONPATH=src python scripts/ftn_sim_scan.py
Prints markdown to stdout. Optional first argument: pbp cache dir (default below).
Needs nflreadpy (network, for load_ftn_charting) and the cached pbp_2022/2023 parquet files.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import polars as pl

import nflreadpy as nfl
from nflbet.gamesim import league as L

SEASONS = [2022, 2023]  # never add other seasons here
CACHE = Path(sys.argv[1] if len(sys.argv) > 1 else
             "/tmp/claude-0/-home-user/c497331a-1bfb-55f2-8348-ec943f86bf46/scratchpad/cache")


def md(df: pl.DataFrame, nd: int = 3) -> str:
    cols = df.columns
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in df.iter_rows():
        out.append("| " + " | ".join(f"{v:.{nd}f}" if isinstance(v, float) else str(v) for v in r) + " |")
    return "\n".join(out)


def H(t: str):
    print(f"\n## {t}\n")


# ---------------------------------------------------------------- self-tests (known answers)
def split_half_by_team(g: pl.DataFrame, num: str, den: str) -> tuple[float, int]:
    """g: one row per team-game with season, team, week, num, den. Returns (corr of odd-vs-even-game ratio across
    teams, n teams), computed within one season (caller passes one season)."""
    g = g.sort("team", "week").with_columns((pl.col("week").cum_count().over("team") % 2).alias("half"))
    h = g.group_by("team", "half").agg((pl.col(num).sum() / pl.col(den).sum()).alias("r"))
    w = h.pivot(on="half", index="team", values="r").drop_nulls()
    a, b = w["0"].to_numpy(), w["1"].to_numpy()
    return float(np.corrcoef(a, b)[0, 1]), len(a)


def selftest():
    rng = np.random.default_rng(1)

    def synth(tau):
        p = 0.5 + tau * rng.standard_normal(32)
        rows = [(f"T{t}", w, int(rng.binomial(35, np.clip(p[t], 0.01, 0.99))), 35) for t in range(32) for w in range(1, 18)]
        return pl.DataFrame(rows, schema=["team", "week", "n", "d"], orient="row")

    r_planted = np.mean([split_half_by_team(synth(0.04), "n", "d")[0] for _ in range(300)])
    r_noise = np.mean([split_half_by_team(synth(0.0), "n", "d")[0] for _ in range(300)])
    exp = 0.04 ** 2 / (0.04 ** 2 + 0.25 / 298)
    assert abs(r_planted - exp) < 0.08, (r_planted, exp)
    assert abs(r_noise) < 0.05, r_noise
    # hand case: team A odd games 1/2, even games 3/4 -> ratios 0.5 and 0.75 ; team B reversed; corr = -1
    g = pl.DataFrame({"team": ["A"] * 4 + ["B"] * 4, "week": [1, 2, 3, 4] * 2,
                      "n": [1, 3, 1, 3, 3, 1, 3, 1], "d": [2, 4, 2, 4, 4, 2, 4, 2]})
    # A: odd-position games (index 0,2 -> half 0): n=1+1 /d=2+2 =0.5 ; even: (3+3)/(4+4)=0.75. B: 6/8 = .75 ; 2/4=.5
    r, n = split_half_by_team(g, "n", "d")
    assert abs(r + 1) < 1e-9 and n == 2
    print(f"Self-tests passed: planted tau=0.04 mean split-half r={r_planted:.2f} (theory {exp:.2f}); "
          f"no-signal mean r={r_noise:.2f}; hand case r={r:.0f}.")


# ---------------------------------------------------------------- data
def load() -> tuple[pl.DataFrame, pl.DataFrame, dict]:
    ftn = nfl.load_ftn_charting(seasons=SEASONS)
    assert set(ftn["season"].unique().to_list()) <= set(SEASONS)
    ftn = ftn.with_columns(pl.col("nflverse_play_id").cast(pl.Int64).alias("play_id"),
                           pl.col("nflverse_game_id").alias("game_id"))
    assert ftn.select(["game_id", "play_id"]).is_duplicated().sum() == 0
    pbp = pl.concat([pl.read_parquet(CACHE / f"pbp_{s}.parquet") for s in SEASONS], how="diagonal_relaxed")
    pbp = pbp.with_columns(pl.col("play_id").cast(pl.Int64))
    info = {"ftn_rows": ftn.height}
    reg_all = pbp.filter(pl.col("season_type") == "REG")
    m_any = ftn.join(reg_all.select("game_id", "play_id"), on=["game_id", "play_id"], how="inner")
    info["ftn_in_reg_pbp"] = m_any.height
    not_in = ftn.join(reg_all.select("game_id", "play_id"), on=["game_id", "play_id"], how="anti")
    info["not_in_week_gt18"] = int((not_in["week"] > 18).sum())
    info["not_in_total"] = not_in.height
    info["not_in_in_any_pbp"] = not_in.join(pbp.select("game_id", "play_id"), on=["game_id", "play_id"], how="inner").height
    sc = L.scrimmage(pbp)
    info["scrim_rows"] = sc.height
    j = sc.join(ftn.drop("season", "week"), on=["game_id", "play_id"], how="left")
    j = j.with_columns(pl.col("ftn_game_id").is_not_null().alias("has_ftn"))
    info["scrim_with_ftn"] = int(j["has_ftn"].sum())
    return j, ftn, info


def prep(j: pl.DataFrame) -> pl.DataFrame:
    z = lambda c: pl.col(c).fill_null(0) == 1  # noqa: E731
    sk, scr = z("sack"), z("qb_scramble") & ~z("sack")
    it = z("interception") & ~sk & ~scr
    j = j.with_columns(sk.alias("sk"), scr.alias("sc"), it.alias("it"))
    j = j.with_columns(
        (pl.col("is_db") & ~pl.col("sk") & ~pl.col("sc")).alias("att"),
        (z("complete_pass") & ~pl.col("sk") & ~pl.col("sc") & ~pl.col("it")).alias("cp"))
    j = j.with_columns(
        (pl.col("att") & (pl.col("is_throw_away") == False)).alias("tgt"),  # noqa: E712  (null stays null->False)
        pl.col("is_rpo").fill_null(False).alias("rpo_f"))
    return j


# ---------------------------------------------------------------- 1. columns
def columns_table(ftn: pl.DataFrame, j: pl.DataFrame):
    defs = {
        "ftn_game_id": "FTN game ID", "nflverse_game_id": "nflverse game ID", "season": "season", "week": "week",
        "ftn_play_id": "FTN play ID", "nflverse_play_id": "nflverse/GSIS play ID",
        "starting_hash": "hash the ball was placed (L/M/R)",
        "qb_location": "pre-snap QB position (U under center, S shotgun, P pistol)",
        "n_offense_backfield": "players in the backfield at the snap", "n_defense_box": "defenders in the box at the snap",
        "is_no_huddle": "no huddle", "is_motion": "motion occurred before or at the snap",
        "is_play_action": "play-action pass", "is_screen_pass": "screen pass", "is_rpo": "run-pass option",
        "is_trick_play": "trick play", "is_qb_out_of_pocket": "QB moved out of the pocket",
        "is_interception_worthy": "interception-worthy pass", "is_throw_away": "QB threw it away",
        "read_thrown": "which read the throw went to (0 first, 1 second, 2 third+, CHK checkdown, DES designed, "
                       "SD scramble drill); 0 only coded from 2023, NA for 2022 primary reads",
        "is_catchable_ball": "catchable ball (generally on target, not defended away)",
        "is_contested_ball": "contested ball (receiver facing physical contact at the catch)",
        "is_created_reception": "reception only due to an exceptional play by the receiver",
        "is_drop": "receiver drop", "is_qb_sneak": "QB sneak", "n_blitzers": "number of blitzers",
        "n_pass_rushers": "number of pass rushers", "is_qb_fault_sack": "sack that is the QB's fault",
        "date_pulled": "date nflverse pulled the data (metadata)"}
    pas = j.filter(pl.col("is_db") & pl.col("has_ftn"))
    run = j.filter(pl.col("is_run") & pl.col("has_ftn"))
    rows = []
    for c, t in ftn.schema.items():
        if c in ("play_id", "game_id"):  # helper join keys added by this script
            continue
        nn = ftn[c].is_not_null().mean()
        nn_pass = pas[c].is_not_null().mean() if c in pas.columns else None
        nn_run = run[c].is_not_null().mean() if c in run.columns else None
        tr = ftn[c].cast(pl.Float64).mean() if t == pl.Boolean else None
        rows.append((c, str(t), nn, nn_pass, nn_run, tr, defs.get(c, "definition not found")))
    df = pl.DataFrame(rows, schema=["column", "type", "non-null (all FTN rows)", "non-null (our dropbacks)",
                                    "non-null (our designed runs)", "share True (all FTN rows)", "definition (nflverse dictionary)"],
                      orient="row")
    print(md(df, 3))


# ---------------------------------------------------------------- 3. split tabulations
def agg_pass(d: pl.DataFrame, by: str | None) -> pl.DataFrame:
    exprs = [pl.len().alias("dropbacks"), pl.col("att").sum().alias("att"),
             (pl.col("cp").sum() / pl.col("att").sum()).alias("comp%"),
             (pl.col("yards_gained").filter(pl.col("att")).sum() / pl.col("att").sum()).alias("yds/att"),
             (pl.col("sk").sum() / pl.len()).alias("sack%/db"),
             (pl.col("sc").sum() / (pl.len() - pl.col("sk").sum())).alias("scr%/nonsack db"),
             (pl.col("it").sum() / pl.col("att").sum()).alias("int%/att"),
             pl.col("tgt").sum().alias("targets"),
             (pl.col("is_catchable_ball").filter(pl.col("tgt")).fill_null(False).sum() / pl.col("tgt").sum()).alias("catchable%/tgt"),
             (pl.col("is_drop").filter(pl.col("tgt")).fill_null(False).sum() / pl.col("tgt").sum()).alias("drop%/tgt"),
             (pl.col("is_interception_worthy").filter(pl.col("att")).fill_null(False).sum() / pl.col("att").sum()).alias("IW%/att")]
    return d.group_by(by).agg(exprs) if by else d.select(exprs)


def split_table(db: pl.DataFrame, label: str, expr: pl.Expr):
    d = db.with_columns(expr.alias("_k")).filter(pl.col("_k").is_not_null())
    allp = agg_pass(d, None).with_columns(pl.lit("ALL (same rows)").alias("_k"))
    t = agg_pass(d, "_k").sort("_k").with_columns(pl.col("_k").cast(pl.String))
    t = pl.concat([allp.select(t.columns), t])
    print(f"\n**{label}**\n")
    print(md(t.rename({"_k": label}), 3))
    base = allp.row(0, named=True)
    t2 = t.filter(pl.col("_k") != "ALL (same rows)")
    dd = t2.select(pl.col("_k").alias(label), pl.col("dropbacks"),
                   *[(pl.col(c) - base[c]).alias("d_" + c) for c in
                     ["comp%", "yds/att", "sack%/db", "scr%/nonsack db", "int%/att", "catchable%/tgt", "drop%/tgt"]])
    print(f"\ndifference from the all-pass average ({label}):\n")
    print(md(dd, 3))


def splits(j: pl.DataFrame):
    db = j.filter(pl.col("is_db") & pl.col("has_ftn"))
    print(f"Matched dropbacks used: {db.height}. 'tgt' (target) = pass attempt that was not a throw-away.")
    print("Rates: comp% = completions/attempts; sack% per dropback; scramble% per non-sack dropback; int% per attempt.")
    split_table(db, "play_action", pl.col("is_play_action"))
    split_table(db, "screen", pl.col("is_screen_pass"))
    split_table(db, "rpo", pl.col("is_rpo"))
    split_table(db, "motion", pl.col("is_motion"))
    split_table(db, "no_huddle", pl.col("is_no_huddle"))
    split_table(db, "n_blitzers", pl.when(pl.col("n_blitzers").is_null()).then(None).otherwise(
        pl.when(pl.col("n_blitzers") >= 3).then(pl.lit("3+")).otherwise(pl.col("n_blitzers").cast(pl.String))))
    split_table(db, "n_pass_rushers", pl.when(pl.col("n_pass_rushers").is_null()).then(None).otherwise(
        pl.when(pl.col("n_pass_rushers") <= 3).then(pl.lit("<=3")).when(pl.col("n_pass_rushers") >= 6).then(pl.lit("6+"))
        .otherwise(pl.col("n_pass_rushers").cast(pl.String))))
    split_table(db, "qb_location", pl.col("qb_location"))
    split_table(db, "qb_out_of_pocket (post-snap)", pl.col("is_qb_out_of_pocket"))
    # air yards (pbp) on attempts only
    a = j.filter(pl.col("att") & pl.col("has_ftn") & pl.col("air_yards").is_not_null()).with_columns(
        pl.when(pl.col("air_yards") < 0).then(pl.lit("a: <0")).when(pl.col("air_yards") < 5).then(pl.lit("b: 0-4"))
        .when(pl.col("air_yards") < 10).then(pl.lit("c: 5-9")).when(pl.col("air_yards") < 20).then(pl.lit("d: 10-19"))
        .otherwise(pl.lit("e: 20+")).alias("ay"))
    t = a.group_by("ay").agg(pl.len().alias("att"), (pl.col("cp").sum() / pl.len()).alias("comp%"),
                             (pl.col("yards_gained").sum() / pl.len()).alias("yds/att"),
                             (pl.col("it").sum() / pl.len()).alias("int%/att"),
                             (pl.col("is_catchable_ball").fill_null(False).sum() / pl.len()).alias("catchable%"),
                             (pl.col("is_drop").fill_null(False).sum() / pl.len()).alias("drop%"),
                             (pl.col("is_interception_worthy").fill_null(False).sum() / pl.len()).alias("IW%"),
                             (pl.col("is_play_action").fill_null(False).sum() / pl.len()).alias("PA share")).sort("ay")
    print(f"\n**air-yards bucket (pbp air_yards, attempts with a value: {a.height}; all attempts matched {j.filter(pl.col('att') & pl.col('has_ftn')).height})**\n")
    print(md(t, 3))
    # play action x air yards (does PA just change depth?)
    t = a.filter(pl.col("is_play_action").is_not_null()).group_by("ay", "is_play_action").agg(
        pl.len().alias("att"), (pl.col("cp").sum() / pl.len()).alias("comp%"),
        (pl.col("yards_gained").sum() / pl.len()).alias("yds/att")).sort("ay", "is_play_action")
    print("\n**play action within air-yards bucket (is the PA difference just depth?)**\n")
    print(md(t, 3))


def run_and_formation(j: pl.DataFrame):
    r = j.filter(pl.col("is_run") & pl.col("has_ftn") & ~pl.col("is_pen"))
    base = r["yards_gained"].mean()
    print(f"Designed runs matched: {r.height}; mean yards {base:.3f}.\n")
    for label, e in [("box defenders", pl.when(pl.col("n_defense_box") <= 5).then(pl.lit("<=5")).when(pl.col("n_defense_box") >= 8)
                      .then(pl.lit("8+")).otherwise(pl.col("n_defense_box").cast(pl.String))),
                     ("rpo", pl.col("is_rpo")), ("motion", pl.col("is_motion")), ("qb_location", pl.col("qb_location")),
                     ("qb_sneak", pl.col("is_qb_sneak")), ("no_huddle", pl.col("is_no_huddle"))]:
        t = r.with_columns(e.alias("_k")).filter(pl.col("_k").is_not_null()).group_by("_k").agg(
            pl.len().alias("runs"), pl.col("yards_gained").mean().alias("yds/run"),
            (pl.col("yards_gained") >= 10).mean().alias("10+ share")).sort("_k").with_columns(pl.col("_k").cast(pl.String))
        t = t.with_columns((pl.col("yds/run") - base).alias("diff vs all runs")).rename({"_k": label})
        print(f"\n**{label}**\n")
        print(md(t, 3))
    # pass rate by pre-snap flags (non-penalty snaps: dropbacks + designed runs)
    s = j.filter(pl.col("has_ftn") & ~pl.col("is_pen") & (pl.col("is_db") | pl.col("is_run")))
    print(f"\nPass rate (dropbacks / (dropbacks + designed runs)) by pre-snap flag; overall {s['is_db'].mean():.3f} on {s.height} snaps.\n")
    for label, c in [("qb_location", "qb_location"), ("is_no_huddle", "is_no_huddle"), ("is_motion", "is_motion")]:
        t = s.filter(pl.col(c).is_not_null()).group_by(c).agg(pl.len().alias("snaps"), pl.col("is_db").mean().alias("pass rate")).sort(c)
        print(md(t.with_columns(pl.col(c).cast(pl.String)), 3) + "\n")
    # accepted-penalty rate by flag (includes no-play penalty rows)
    sp = j.filter(pl.col("has_ftn") & (pl.col("is_pen") | pl.col("is_db") | pl.col("is_run")))
    print("Accepted-penalty no-play share of snaps (incl. penalty rows) by pre-snap flag:\n")
    for c in ["is_motion", "is_no_huddle"]:
        t = sp.filter(pl.col(c).is_not_null()).group_by(c).agg(pl.len().alias("snaps"), pl.col("is_pen").mean().alias("penalty share")).sort(c)
        print(md(t.with_columns(pl.col(c).cast(pl.String)), 4) + "\n")


# ---------------------------------------------------------------- 4. team stability
def team_games(j: pl.DataFrame) -> tuple[pl.DataFrame, list[tuple[str, str, str, str]]]:
    """One row per team-game with numerators/denominators for each team rate. (name, group, num, den)."""
    f = j.filter(pl.col("has_ftn") & ~pl.col("is_pen"))
    fl = lambda c: pl.col(c).fill_null(False)  # noqa: E731
    f = f.with_columns(
        pl.col("is_db").cast(pl.Int32).alias("db"), pl.col("tgt").cast(pl.Int32).alias("tg"),
        (pl.col("is_db") & fl("is_play_action")).cast(pl.Int32).alias("pa"),
        (pl.col("is_db") & fl("is_screen_pass")).cast(pl.Int32).alias("scr_ftn"),
        (pl.col("is_db") & (pl.col("n_blitzers").fill_null(0) >= 1)).cast(pl.Int32).alias("blz"),
        (pl.col("is_db") | pl.col("is_run")).cast(pl.Int32).alias("snap"),
        ((pl.col("is_db") | pl.col("is_run")) & fl("is_motion")).cast(pl.Int32).alias("mot"),
        ((pl.col("is_db") | pl.col("is_run")) & fl("is_no_huddle")).cast(pl.Int32).alias("nh"),
        (pl.col("tgt") & fl("is_drop")).cast(pl.Int32).alias("drp"),
        (pl.col("tgt") & fl("is_catchable_ball")).cast(pl.Int32).alias("catch"),
        (pl.col("att") & fl("is_interception_worthy")).cast(pl.Int32).alias("iw"),
        pl.col("att").cast(pl.Int32).alias("att_i"), pl.col("sk").cast(pl.Int32).alias("sk_i"),
        pl.col("it").cast(pl.Int32).alias("it_i"), pl.col("cp").cast(pl.Int32).alias("cp_i"),
        (pl.col("att") & ~pl.col("it")).cast(pl.Int32).alias("natt"),
        (pl.col("yards_gained") * pl.col("cp")).alias("cp_y"),
        (pl.col("is_run") | pl.col("sc")).cast(pl.Int32).alias("rn"),
        (pl.col("yards_gained") * (pl.col("is_run") | pl.col("sc"))).alias("rn_y"))
    keys = ["season", "week", "game_id"]
    off = f.group_by(*keys, "posteam").agg(*[pl.col(c).sum() for c in
          ["db", "tg", "pa", "scr_ftn", "blz", "snap", "mot", "nh", "drp", "catch", "iw", "att_i", "sk_i", "it_i", "cp_i", "natt", "cp_y", "rn", "rn_y"]]).rename({"posteam": "team"})
    de = f.group_by(*keys, "defteam").agg(pl.col("db").sum(), pl.col("blz").sum()).rename({"defteam": "team", "db": "db_d", "blz": "blz_d"})
    g = off.join(de, on=[*keys, "team"], how="inner")
    spec = [  # (label, group, num, den)
        ("FTN play-action rate (per dropback)", "ftn", "pa", "db"),
        ("FTN screen rate (per dropback)", "ftn", "scr_ftn", "db"),
        ("FTN blitz rate faced (>=1 blitzer, per dropback)", "ftn", "blz", "db"),
        ("FTN blitz rate used by defense (>=1 blitzer)", "ftn", "blz_d", "db_d"),
        ("FTN motion rate (per snap)", "ftn", "mot", "snap"),
        ("FTN no-huddle rate (per snap)", "ftn", "nh", "snap"),
        ("FTN drop rate by team's receivers (per target)", "ftn", "drp", "tg"),
        ("FTN catchable-ball rate by team's QB (per target)", "ftn", "catch", "tg"),
        ("FTN interception-worthy rate (per attempt)", "ftn", "iw", "att_i"),
        ("SIM completion rate (comp / non-int attempts)", "sim", "cp_i", "natt"),
        ("SIM interception rate (per attempt)", "sim", "it_i", "att_i"),
        ("SIM sack rate (per dropback)", "sim", "sk_i", "db"),
        ("SIM yards per completion", "sim", "cp_y", "cp_i"),
        ("SIM yards per rush (runs + scrambles)", "sim", "rn_y", "rn"),
    ]
    return g, spec


def team_stability(j: pl.DataFrame):
    g, spec = team_games(j)
    thr = float(np.tanh(1.96 / np.sqrt(32 - 3)))
    print(f"With 32 teams, a correlation must exceed about +/-{thr:.2f} to be distinguishable from zero (95%). "
          "Split-half = odd-numbered vs even-numbered games of one season (all games, ratio of sums). "
          "Spearman-Brown = 2r/(1+r), the reliability of the full season.\n")
    rows = []
    for label, grp, num, den in spec:
        r_s, n_s = {}, {}
        for s in SEASONS:
            r_s[s], n_s[s] = split_half_by_team(g.filter(pl.col("season") == s), num, den)
        full = g.group_by("season", "team").agg((pl.col(num).sum() / pl.col(den).sum()).alias("v"))
        a = full.filter(pl.col("season") == SEASONS[0]).select("team", pl.col("v").alias("a"))
        b = full.filter(pl.col("season") == SEASONS[1]).select("team", pl.col("v").alias("b"))
        ab = a.join(b, on="team")
        y2y = float(np.corrcoef(ab["a"].to_numpy(), ab["b"].to_numpy())[0, 1])
        sd = float(full["v"].std())
        sb = lambda r: 2 * r / (1 + r)  # noqa: E731
        rows.append((label, r_s[2022], r_s[2023], sb(np.mean([r_s[2022], r_s[2023]])), y2y, ab.height,
                     float(full["v"].mean()), sd))
    t = pl.DataFrame(rows, schema=["rate", "split-half r 2022", "split-half r 2023", "Spearman-Brown (avg)",
                                   "2022 vs 2023 r", "teams in both", "mean", "sd across team-seasons"], orient="row")
    print(md(t, 3))
    return g


# ---------------------------------------------------------------- 5. catchable/drop/IW and completion/interception
def decomposition(j: pl.DataFrame, g: pl.DataFrame):
    a = j.filter(pl.col("att") & pl.col("has_ftn"))
    ok = a.filter(pl.col("is_catchable_ball").is_not_null() & pl.col("is_drop").is_not_null())
    print(f"Attempts matched: {a.height}; with catchable and drop flags non-null: {ok.height}.\n")
    inc = ok.filter(~pl.col("cp") & ~pl.col("it"))
    cat = (pl.when(pl.col("is_drop")).then(pl.lit("a: drop")).when(pl.col("is_throw_away")).then(pl.lit("b: throw-away"))
           .when(pl.col("is_catchable_ball")).then(pl.lit("c: catchable, not a drop (defended / other)"))
           .otherwise(pl.lit("d: not catchable (and not throw-away)")))
    t = inc.with_columns(cat.alias("cause")).group_by("cause").agg(pl.len().alias("incompletions")).sort("cause").with_columns(
        (pl.col("incompletions") / inc.height).alias("share of incompletions"))
    print(f"**What incompletions are (priority order shown; non-sack, non-scramble, non-intercepted attempts; n={inc.height})**\n")
    print(md(t, 3))
    comp_rate = ok["cp"].mean()
    print(f"\nOverall completion rate (completions / attempts): {comp_rate:.3f}; interception rate {ok['it'].mean():.4f}\n")
    t = ok.group_by("is_catchable_ball").agg(pl.len().alias("attempts"), (pl.len() / ok.height).alias("share of attempts"),
                                             pl.col("cp").mean().alias("comp%"), pl.col("it").mean().alias("int%"),
                                             pl.col("is_drop").mean().alias("drop%")).sort("is_catchable_ball")
    print("**Completion and interception by the catchable-ball flag**\n")
    print(md(t.with_columns(pl.col("is_catchable_ball").cast(pl.String)), 4))
    t = ok.group_by("is_interception_worthy").agg(pl.len().alias("attempts"), pl.col("it").mean().alias("int%"),
                                                  pl.col("cp").mean().alias("comp%")).sort("is_interception_worthy")
    print("\n**Interception-worthy flag vs actual interception**\n")
    print(md(t.with_columns(pl.col("is_interception_worthy").cast(pl.String)), 4))
    iw = ok.filter(pl.col("is_interception_worthy"))
    ints = ok.filter(pl.col("it"))
    print(f"\nShare of actual interceptions flagged IW: {ints['is_interception_worthy'].mean():.3f} (n={ints.height}); "
          f"share of IW throws that were intercepted: {iw['it'].mean():.3f} (n={iw.height}).\n")
    cpl = ok.filter(pl.col("cp"))
    print(f"Completions: share catchable {cpl['is_catchable_ball'].mean():.3f}; contested {cpl['is_contested_ball'].fill_null(False).mean():.3f}; "
          f"created reception {cpl['is_created_reception'].fill_null(False).mean():.3f}.\n")
    # decomposition: P(comp) = P(catchable & not drop)*P(comp | that) ...
    t = ok.with_columns(pl.when(pl.col("is_drop")).then(pl.lit("drop")).when(pl.col("is_throw_away")).then(pl.lit("throw-away"))
                        .when(pl.col("is_catchable_ball")).then(pl.lit("catchable, no drop")).otherwise(pl.lit("not catchable")).alias("k"))
    t = t.group_by("k").agg(pl.len().alias("attempts"), pl.col("cp").mean().alias("comp% within"),
                            pl.col("it").mean().alias("int% within")).with_columns(
        (pl.col("attempts") / ok.height).alias("share of attempts")).sort("k")
    print("**Attempt classes and their completion odds (what a catchability layer would split the completion draw into)**\n")
    print(md(t, 4))
    # team-level: is team completion rate explained by catchable rate?
    full = g.group_by("season", "team").agg(*[pl.col(c).sum() for c in ["cp_i", "natt", "catch", "drp", "tg", "it_i", "att_i", "iw"]]).with_columns(
        (pl.col("cp_i") / pl.col("natt")).alias("comp"), (pl.col("catch") / pl.col("tg")).alias("catchable"),
        (pl.col("drp") / pl.col("tg")).alias("drop"), (pl.col("it_i") / pl.col("att_i")).alias("int"),
        (pl.col("iw") / pl.col("att_i")).alias("iw_r"))
    cm = lambda x, y: float(np.corrcoef(full[x].to_numpy(), full[y].to_numpy())[0, 1])  # noqa: E731
    print(f"\nAcross the {full.height} team-seasons (2022+2023 pooled): corr(team completion rate, team catchable rate) = "
          f"{cm('comp', 'catchable'):.2f}; corr(completion, drop rate) = {cm('comp', 'drop'):.2f}; "
          f"corr(interception rate, interception-worthy rate) = {cm('int', 'iw_r'):.2f}; "
          f"corr(interception rate, completion rate) = {cm('int', 'comp'):.2f}.\n")


def main():
    print("# ftn_sim_scan output (regular seasons 2022-2023 only; descriptive; hypotheses only)\n")
    selftest()
    j, ftn, info = load()
    j = prep(j)
    H("0. Join check")
    print(f"FTN rows (2022-23, all weeks incl. any playoffs): {info['ftn_rows']}; of those found in the regular-season pbp: "
          f"{info['ftn_in_reg_pbp']} ({info['ftn_in_reg_pbp'] / info['ftn_rows']:.4f}).")
    print(f"Scrimmage rows after `league.scrimmage` (REG, pass/run/accepted-penalty no-plays): {info['scrim_rows']}; "
          f"with an FTN row: {info['scrim_with_ftn']} ({info['scrim_with_ftn'] / info['scrim_rows']:.4f}).\n")
    print(f"FTN rows not in the regular-season pbp: {info['not_in_total']}; of these in week > 18 (postseason): "
          f"{info['not_in_week_gt18']}; present in pbp under any season type: {info['not_in_in_any_pbp']}.\n")
    t = j.group_by("season").agg(pl.len().alias("scrimmage rows"), pl.col("has_ftn").mean().alias("FTN match rate"),
                                 pl.col("has_ftn").filter(pl.col("is_db")).mean().alias("match rate, dropbacks"),
                                 pl.col("has_ftn").filter(pl.col("is_run")).mean().alias("match rate, designed runs"),
                                 pl.col("has_ftn").filter(pl.col("is_pen")).mean().alias("match rate, penalty no-plays")).sort("season")
    print(md(t, 4))
    unm = j.filter(~pl.col("has_ftn") & ~pl.col("is_pen")).group_by("season").agg(pl.col("game_id").n_unique().alias("games with unmatched non-penalty plays"),
                                                                                  pl.len().alias("unmatched plays")).sort("season")
    print("\n" + md(unm))
    H("1. Every FTN column")
    columns_table(ftn, j)
    H("3. Descriptive splits (dropbacks)")
    splits(j)
    H("3b. Runs and formation flags (pre-snap)")
    run_and_formation(j)
    H("4. Team-level stability")
    g = team_stability(j)
    H("5. Catchable / drop / interception-worthy vs completion and interception")
    decomposition(j, g)
    H("read_thrown among attempts (for reference)")
    a = j.filter(pl.col("att") & pl.col("has_ftn"))
    t = a.group_by("season", "read_thrown").agg(pl.len().alias("attempts"), pl.col("cp").mean().alias("comp%"),
                                                pl.col("it").mean().alias("int%")).sort("season", "read_thrown")
    print(md(t.with_columns(pl.col("read_thrown").fill_null("NA")), 3))


if __name__ == "__main__":
    main()
