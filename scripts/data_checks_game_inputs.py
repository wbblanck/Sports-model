"""Sports-model's game inputs for check 1 (docs/data_checks_preregistration.md): G-C rating and XGBoost inputs, G-D
simulator team numbers and game terms. One row per regular-season game; every column is built by the repo's own code.

    PYTHONPATH=src:scripts python scripts/data_checks_game_inputs.py <nflverse dir> <win_totals.csv> <nfeloqb clone> <out.parquet>

<nflverse dir>: schedules.parquet, injuries.parquet, snaps.parquet, players.parquet, pbp_<1999..2026>.parquet.
Nothing here reads a result against a line; outcomes are used only as the history of later games."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import polars as pl

import batch4
import kickoff_tz as KT
import qb_opp_defense as QOD
import starter_prob as SPS
from nflbet.ats import elo as E, hfa_wf as HF, qbdef as Q, xgb as X
from nflbet.config import ROOT
from nflbet.gamesim import (coverage as CV, ftn_test as FT, inputs_game as IG, league as L, opp_adjust as OA, package as PK,
                            personnel as P, special_teams as ST, starter_prob as S, surface as SU, teams as TM, wintotal as WT)

BT = ROOT / "data" / "backtests"
J = lambda n: json.loads((BT / f"{n}.json").read_text())  # noqa: E731
FR = TM.FRANCHISE


def reg(sched):
    return sched.filter(pl.col("game_type") == "REG")


def sided(sched, tg: pl.DataFrame, cols, tag: str) -> pl.DataFrame:
    """A per team-game table (game_id, team, cols) as home_/away_ columns, one row per game."""
    g = reg(sched).select("game_id", pl.col("home_team").replace(FR).alias("h"), pl.col("away_team").replace(FR).alias("a"))
    t = tg.select("game_id", pl.col("team").replace(FR).alias("team"), *cols).unique(["game_id", "team"], keep="first", maintain_order=True)
    for side, key in (("home", "h"), ("away", "a")):
        g = g.join(t.rename({c: f"{tag}:{side}_{c}" for c in cols}), left_on=["game_id", key], right_on=["game_id", "team"], how="left")
    return g.drop("h", "a")


def numeric(f: pl.DataFrame, skip=()) -> list[str]:
    return [c for c, t in f.schema.items() if c not in ("season", "week", "game_id", "team", "opp", *skip) and (t.is_numeric() or t == pl.Boolean)]


def ratings(d: str, sched: pl.DataFrame, pbp: pl.DataFrame, inj: pl.DataFrame, nfeloqb: str) -> list[pl.DataFrame]:
    out = []
    s = batch4.build(d, 2026)
    out.append(s.select("game_id", *[pl.col(c).cast(pl.Float64).alias(f"C:xgb:{c}") for c in X.FEATURES]))
    gk, k1 = J("gamesim_constants"), J("batch1_constants")
    qg = P.qb_games(pbp)
    r0 = gk["personnel"]["replacement"]
    rec = P.qb_delta(sched, qg, P.QBRater(qg, r0))          # recorded starters: known only after the game
    out.append(sided(sched, rec, ["qb_delta"], "C:recorded_starter"))
    k = J("qb_opp_defense_constants")
    qgo = Q.qb_games_opp(pbp)
    for arm in ("P", "J"):                                  # opponent-adjusted quarterback ratings, frozen settings
        rater = QOD.arm_raters(qgo, r0, arm, tuple(k[arm]["setting"]))
        out.append(sided(sched, P.qb_delta(sched, qgo, rater), ["qb_delta"], f"C:qbdef_{arm}"))
    # probability-weighted and expected-starter quarterback values (docs/starter_probability_preregistration.md)
    sp = J("starter_prob_constants")
    recs = SPS.build(d)
    rows = []
    for g in recs:
        row = {"game_id": g["game_id"]}
        for side in ("home", "away"):
            p = S.softmax_p(g[side]["X"], np.array(sp["w"]), sp["b_other"])
            row[f"C:starter_prob:{side}_expected_delta"] = float(np.dot(p, g[side]["d"]))
            row[f"C:starter_prob:{side}_pick_delta"] = g[side]["d_pick"]
        rows.append(row)
    out.append(pl.DataFrame(rows))
    nq = pl.read_csv(f"{nfeloqb}/Other Data/weekly_qb_states.csv", infer_schema_length=100000, ignore_errors=True)
    cols = ["value_pre", "value_pre_def_adj", "opponent_def_value_pre"]
    nq = nq.select("game_id", "player_id", *[pl.col(c).cast(pl.Float64) for c in cols]).unique(["game_id", "player_id"])
    g = reg(sched).select("game_id", "home_qb_id", "away_qb_id")
    for side in ("home", "away"):
        g = g.join(nq.rename({c: f"C:nfeloqb:{side}_{c}" for c in cols}), left_on=["game_id", f"{side}_qb_id"],
                   right_on=["game_id", "player_id"], how="left")
    out.append(g.drop("home_qb_id", "away_qb_id"))
    saved = pl.read_parquet("/mnt/project-files/edge_audit_2026-12-23/game_ratings.parquet")
    for name in sorted(saved["model"].unique().to_list()):
        f = saved.filter(pl.col("model") == name)
        keep = [pl.col("margin").alias(f"C:rating:{name}_margin")]
        if f["total"].drop_nulls().len():
            keep.append(pl.col("total").alias(f"C:rating:{name}_total"))
        out.append(f.select("game_id", *keep).unique("game_id"))
    return out


def sim(d: str, sched: pl.DataFrame, pbp: pl.DataFrame, qb_plays: pl.DataFrame, inj: pl.DataFrame, win_csv: str) -> list[pl.DataFrame]:
    out = []
    recent = pbp
    T = L.fit(pbp.filter(pl.col("season").is_between(2016, 2020)))
    gs = TM.game_stats(recent, T)
    lg = TM.league_rates(gs.filter(pl.col("season").is_between(2016, 2020)))
    base = TM.factors(gs, lg, *PK.HKR)
    out.append(sided(sched, base, numeric(base), "D:factors"))
    part_a = TM.factors_by_target(gs, lg, TM.part_a_settings())
    out.append(sided(sched, part_a, numeric(part_a), "D:factors_partA"))
    adj = OA.factors_adj(gs, lg, *PK.HKR, PK.lambdas(), "joint")
    out.append(sided(sched, adj, numeric(adj), "D:opp_adjusted"))
    wt = WT.load_win_totals(win_csv)
    zv = WT.z_values(wt, "zp")
    wtf = PK.team_factors(gs, lg, zv, False, True)
    out.append(sided(sched, wtf, numeric(wtf), "D:win_total"))
    teams = reg(sched).select("season", "week", "game_id", pl.col("home_team").replace(FR).alias("h"), pl.col("away_team").replace(FR).alias("a"))
    z = pl.DataFrame([{"season": s, "team": t, "z": float(v)} for (s, t), v in zv.items()])
    zt = pl.concat([teams.select("season", "game_id", pl.col(c).alias("team")) for c in ("h", "a")]).join(
        z.with_columns(pl.col("season").cast(teams["season"].dtype)), on=["season", "team"], how="inner")
    out.append(sided(sched, zt, ["z"], "D:win_total_z"))
    pace = PK.pace_factors(recent)
    out.append(sided(sched, pace, numeric(pace), "D:pace"))
    games = pl.concat([teams.select("season", "week", "game_id", pl.col(a).alias("team"), pl.col(b).alias("opp"))
                       for a, b in (("h", "a"), ("a", "h"))]).filter(pl.col("season") >= 2010)
    events = ST.events(recent)
    played = reg(sched).filter(pl.col("home_score").is_not_null())["game_id"]
    games = games.filter(pl.col("game_id").is_in(played.to_list())).sort("season", "week", "game_id", "team")
    for kind in ("FG", "PUNT", "KO"):
        ev = events[kind]
        ev = ST.with_expectation(ev, kind)
        const = ST.constants(ev, kind, games)
        f = ST.factors(games, ev, kind, *ST.BASE, const)
        out.append(sided(sched, f, ["own", "opp_role"], f"D:special_teams_{kind}"))
    snaps = pl.read_parquet(f"{d}/snaps.parquet")
    ids = pl.read_parquet(f"{d}/players.parquet")
    qg = P.qb_games(qb_plays)
    qbd = P.qb_delta(sched, qg, P.QBRater(qg, J("gamesim_constants")["personnel"]["replacement"]))
    loss = P.injury_loss(inj, snaps, ids, sched)
    per = P.inputs(qbd, loss, sched)
    out.append(sided(sched, per, ["ol", "skill", "opp_dl", "opp_lb", "opp_db"], "D:injury_loss"))
    import nflreadpy as nfl
    part = nfl.load_participation(seasons=list(range(2016, 2026)))
    tg = CV.team_games(CV.labeled(pbp.filter(pl.col("season").is_between(2016, 2025)), part))
    pre = CV.pregame(tg, [200.0])
    man = pl.DataFrame([{"game_id": g, "team": t, "def_man_rate": float(v)} for (g, t), v in pre["man"].items()])
    out.append(sided(sched, man, ["def_man_rate"], "D:coverage"))
    split = pl.DataFrame([{"game_id": g, "team": t, **{k: float(v) for k, v in d_.items()}} for (g, t), d_ in pre["split"][200.0].items()])
    out.append(sided(sched, split, numeric(split), "D:coverage_split"))
    # one season at a time, timestamps dropped: the seasons' date columns do not share a time zone
    ftn = pl.concat([nfl.load_ftn_charting(seasons=[y]).select(pl.selectors.exclude(pl.selectors.temporal())) for y in range(2022, 2027)],
                    how="diagonal_relaxed")
    sc = L.scrimmage(pbp.filter(pl.col("season") >= 2022))
    j = sc.join(ftn.drop("season", "week").rename({"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"}).with_columns(
        pl.col("play_id").cast(sc["play_id"].dtype)), on=["game_id", "play_id"], how="left")
    off, dfn = FT.ftn_counts(j)
    order = reg(sched).select("game_id", "season", "week")
    for name, (num, den, side) in FT.RATES.items():
        tab = (off if side == "off" else dfn).select("game_id", pl.col("team").replace(FR), num, den)
        league = float(tab[num].sum() / tab[den].sum())
        r = FT.pre_rates(tab, num, den, league, float(tab[den].mean()), order)
        out.append(sided(sched, r, ["pre"], f"D:ftn_{name}"))
    # game-level terms
    fair = pl.read_parquet("/mnt/project-files/edge_audit_2026-12-23/game_models.parquet").filter(pl.col("model") == "sim G3").select("game_id", pl.col("margin").alias("fair"))
    frame = reg(sched).filter(pl.col("result").is_not_null()).select(
        "season", "week", "game_id", "result", (pl.col("location") == "Neutral").alias("neutral")).join(fair.unique("game_id"), on="game_id").with_columns(pl.lit(0.5).alias("p_home"))
    x = IG.prep(frame, sched)
    x = x.with_columns(pl.Series("venue", IG.venue_term(x)))
    out.append(x.select("game_id", *[pl.col(c).cast(pl.Float64).alias(f"D:terms:{c}") for c in ("div_fair", "early_fair", "venue")]))
    every = IG.prep(reg(sched).select("season", "week", "game_id", "result", pl.lit(False).alias("neutral"), pl.lit(0.0).alias("fair")), sched)
    out.append(every.select("game_id", *[pl.col(c).cast(pl.Float64).alias(f"D:terms:{c}") for c in ("rest", "hbye", "abye")]))
    # the week-1 term's own input is the home-field flag in week 1 (its other one is the simulator's margin, a model output)
    out.append(reg(sched).select("game_id", ((pl.col("week") == 1) & (pl.col("location") != "Neutral")).cast(pl.Float64).alias("D:terms:week1_nonneutral")))
    sf = SU.features(sched.filter(pl.col("game_type") == "REG"))
    out.append(sf.select("game_id", *[pl.col(c).cast(pl.Float64).alias(f"D:surface:{c}") for c in ("M", "M_NA", "M_AN")]))
    flags = HF.flags(sched)
    out.append(flags.select("game_id", *[pl.col(c).cast(pl.Float64).alias(f"D:hfa_flags:{c}") for c in numeric(flags)]))
    rows = reg(sched).to_dicts()
    hours, xs = KT.x_rows(rows)
    out.append(pl.DataFrame({"game_id": [r["game_id"] for r in rows], "D:kickoff:hours": [float(h) for h in hours], "D:kickoff:body_clock": xs}))
    out.append(reg(sched).select("game_id", pl.col("temp").cast(pl.Float64).alias("D:recorded_weather:temp"),
                                 pl.col("wind").cast(pl.Float64).alias("D:recorded_weather:wind")))
    return out


QB_COLS = ["season_type", "qb_dropback", "qb_epa", "passer_player_id", "rusher_player_id", "posteam", "defteam",
           "game_id", "game_date", "season", "week"]


def plays(d: str, first: int, cols=None) -> pl.DataFrame:
    return pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet", columns=cols) for s in range(first, 2027)], how="diagonal_relaxed")


def main(d: str, win_csv: str, nfeloqb: str, out_path: str, stage: str | None = None) -> None:
    """Each stage runs in its own process: together they do not fit in 15 GB."""
    stages = ("ratings", "sim")
    if stage is None:
        for s_ in stages:
            subprocess.run([sys.executable, __file__, d, win_csv, nfeloqb, out_path, s_], check=True)
        base = reg(pl.read_parquet(f"{d}/schedules.parquet")).filter(pl.col("season") >= 2010).select("game_id", "season", "week")
        for s_ in stages:
            base = base.join(pl.read_parquet(f"{out_path}.{s_}"), on="game_id", how="left")
        base = base.sort("season", "week", "game_id")
        base.write_parquet(out_path)
        print(base.shape)
        return
    sched = pl.read_parquet(f"{d}/schedules.parquet")
    inj = pl.read_parquet(f"{d}/injuries.parquet").filter(pl.col("game_type") == "REG")
    qb_plays = plays(d, 1999, QB_COLS)
    if stage == "ratings":
        parts = ratings(d, sched, qb_plays, inj, nfeloqb)
    else:
        parts = sim(d, sched, plays(d, 2009), qb_plays, inj, win_csv)
    merged = reg(sched).select("game_id")
    for f in parts:
        merged = merged.join(f.unique("game_id", keep="first", maintain_order=True), on="game_id", how="left")
    merged.with_columns([pl.col(c).cast(pl.Float64) for c in merged.columns[1:]]).write_parquet(f"{out_path}.{stage}")
    print(stage, merged.shape, flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
