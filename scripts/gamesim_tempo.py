"""Team tempo test (docs/gamesim_tempo_preregistration.md, amendments 1-2).

Usage: python scripts/gamesim_tempo.py step0|explore|confirm|desc2026|back <pinned cache dir>

step0    schedule and pbp column checks and game counts only (no snap counts, no points, no tempo ratios).
explore  2017-2021 weeks 2-18: grid choice, persistence diagnostic, clock scalars, all arms, power; writes the frozen
         choices to data/backtests/gamesim_tempo_frozen.json (refuses to overwrite).
confirm  2022-2025 weeks 2-18, once: reads the frozen file, writes data/backtests/gamesim_tempo_confirm.json (refuses if it exists).
desc2026 2026 weeks 2-12, descriptive, same frozen choices.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, league as L, run as R, teams as TM, tempo as TP
from nflbet.quant.stats import holm

BT = config.ROOT / "data" / "backtests"
MODES = {"explore": ([2017, 2018, 2019, 2020, 2021], 2021), "confirm": ([2022, 2023, 2024, 2025], 2025), "desc2026": ([2026], 2026), "back": ([2012, 2013, 2014, 2015], 2015)}
GRID = [(h, k, r) for h in (4, 8, 16) for k in (4, 8, 16) for r in (0.5, 0.7, 0.85)]
SIMS, SEED, BIS_SIMS, BIS_SEED, PLACEBO_SEED = 1000, 101, 200, 202, 11


def games_table(d, seasons, last_week=None):
    s = pl.read_parquet(f"{d}/schedules.parquet").filter(pl.col("game_type") == "REG", pl.col("season").is_in(seasons), pl.col("week") >= 2)
    if last_week:
        s = s.filter(pl.col("week") <= last_week)
    return s.select("season", "week", "game_id", "home_team", "away_team", "result", "home_score", "away_score", "total_line",
                    (pl.col("location") == "Neutral").alias("neutral"))


EXTRA = "/mnt/project-files/data_snapshots/nflverse_pre2015_2026-12-17"      # pbp 2009-2014 (Amendment 4)


def load_pbp(d, last, first=2015):
    return pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet" if s >= 2015 else f"{EXTRA}/pbp_{s}.parquet") for s in range(first, last + 1)],
                     how="diagonal_relaxed")


def step0(d):
    s = pl.read_parquet(f"{d}/schedules.parquet").filter(pl.col("game_type") == "REG", pl.col("season").is_between(2017, 2025))
    print("schedule columns present:", all(c in s.columns for c in ("game_id", "season", "week", "home_team", "away_team", "location", "home_score", "away_score", "result")))
    print(s.group_by("season").agg(pl.len().alias("reg_games"), (pl.col("week") >= 2).sum().alias("wk2plus_rows"),
                                   pl.col("home_score").is_null().sum().alias("missing_score"),
                                   (pl.col("location") == "Neutral").sum().alias("neutral")).sort("season"))
    need = ["game_seconds_remaining", "half_seconds_remaining", "qtr", "score_differential", "play_id", "posteam", "defteam", "down"]
    for sea in (2017, 2021, 2022, 2025):
        p = pl.read_parquet(f"{d}/pbp_{sea}.parquet", columns=need + ["season_type"]).filter(pl.col("season_type") == "REG")
        print(sea, "non-null share", {c: round(1 - p[c].null_count() / p.height, 4) for c in need})


def actual_snaps(pbp):
    return L.scrimmage(pbp).group_by("game_id").agg(pl.len().alias("snaps"))


def sim_arm(games, fac, tb, kicks, xps, hfa, tempo, c, sims, seed):
    out, m = R.simulate_games(games, fac, tb, kicks, xps, hfa, sims=sims, seed=seed, tempo=tempo, want_snaps=True, clock_mult=c)
    return out


def fit_clock(games, fac, tb, kicks, xps, hfa, tempo, target):
    lo, hi = 0.8, 1.25
    while hi - lo > 0.005:
        mid = round((lo + hi) / 2, 4)
        s = float(sim_arm(games, fac, tb, kicks, xps, hfa, tempo, mid, BIS_SIMS, BIS_SEED)["sim_snaps"].mean())
        print("  clock", mid, round(s, 3), "target", round(target, 3), flush=True)
        lo, hi = (mid, hi) if s > target else (lo, mid)       # more seconds per snap -> fewer snaps
    return round((lo + hi) / 2, 4)


def metrics(x):
    """x: game rows with sim_snaps, sim_total, fair, snaps, total, result."""
    es, ep = (x["sim_snaps"] - x["snaps"]).abs(), (x["sim_total"] - x["total"]).abs()
    return {"snap_bias": float((x["sim_snaps"] - x["snaps"]).mean()), "snap_mae": float(es.mean()),
            "total_bias": float((x["sim_total"] - x["total"]).mean()), "total_mae": float(ep.mean()),
            "snap_corr": float(np.corrcoef(x["sim_snaps"], x["snaps"])[0, 1]), "total_corr": float(np.corrcoef(x["sim_total"], x["total"])[0, 1]),
            "margin_mae": float((x["fair"] - x["result"]).abs().mean())}


def prepare(mode, d):
    seasons, last = MODES[mode]
    k = json.loads((BT / "gamesim_constants.json").read_text())
    T = json.loads((BT / "gamesim_league.json").read_text())
    tb = E.Tables(T)
    pbp = load_pbp(d, last, 2009 if mode == "back" else 2015)
    kicks, xps = R.kick_pools(pbp)
    gs = TM.game_stats(pbp, T)
    fac = TM.factors(gs, k["league"], k["h"], k["k"], k["r"])
    games = games_table(d, seasons, 12 if mode == "desc2026" else None)
    act = actual_snaps(pbp.filter(pl.col("season").is_in(seasons)))
    games = games.join(act, on="game_id", how="left").with_columns((pl.col("home_score") + pl.col("away_score")).alias("total"))
    tg = TP.team_game_seconds(pbp, T)
    tgn = TP.team_game_seconds(pbp, T, neutral=True)
    return dict(k=k, T=T, tb=tb, kicks=kicks, xps=xps, fac=fac, games=games, tg=tg, tgn=tgn)


def arrays(ctx, hkr):
    g = ctx["games"]
    f1 = TP.tempo_factors(ctx["tg"], *hkr)
    fv = TP.tempo_factors(ctx["tgn"], *hkr)
    t1 = TP.game_arrays(g, f1)
    rz = TP.realized(ctx["tg"]).select("game_id", "team", "lrho")
    gg = g.with_columns(pl.col("home_team").replace(TM.FRANCHISE), pl.col("away_team").replace(TM.FRANCHISE))
    ho = gg.join(rz.rename({"team": "home_team", "lrho": "ho"}), on=["game_id", "home_team"], how="left")["ho"].fill_null(0.0).to_numpy()
    ao = gg.join(rz.rename({"team": "away_team", "lrho": "ao"}), on=["game_id", "away_team"], how="left")["ao"].fill_null(0.0).to_numpy()
    return {"T1": t1, "T2": TP.game_arrays(g, f1, with_def=True), "V1": TP.game_arrays(g, fv), "O1": np.column_stack([ho, ao]),
            "P1": TP.permute_within_week(g, t1, PLACEBO_SEED)}


def run_arms(ctx, arr, scalars, sims, specs):
    """specs: list of (name, array key or None, scalar name). Returns {name: game table with sim columns}."""
    g, out = ctx["games"], {}
    for name, key, sc in specs:
        o = sim_arm(g, ctx["fac"], ctx["tb"], ctx["kicks"], ctx["xps"], ctx["k"]["hfa"], None if key is None else arr[key], scalars[sc], sims, SEED)
        out[name] = g.select("season", "week", "game_id", "snaps", "total", "result").join(o.select("game_id", "sim_snaps", "sim_total", "fair"), on="game_id")
        print(name, {k_: round(v, 3) for k_, v in metrics(out[name]).items()}, flush=True)
    return out


SPECS = [("B0c", None, "B0c"), ("T1c", "T1", "T1c"), ("B0", None, "one"), ("T1", "T1", "one"), ("T2c", "T2", "T2c"),
         ("V1c", "V1", "V1c"), ("O1c", "O1", "O1c"), ("P1c", "P1", "P1c")]
CLOCK_ARMS = {"B0c": None, "T1c": "T1", "T2c": "T2", "V1c": "V1", "O1c": "O1", "P1c": "P1"}


def compare(a, b, name_a, name_b):
    x = a.join(b.select("game_id", pl.col("sim_snaps").alias("s_b"), pl.col("sim_total").alias("t_b")), on="game_id")
    cl = (x["season"].to_numpy() * 100 + x["week"].to_numpy())
    d1 = ((x["sim_snaps"] - x["snaps"]).abs() - (x["s_b"] - x["snaps"]).abs()).to_numpy()
    d2 = ((x["sim_total"] - x["total"]).abs() - (x["t_b"] - x["total"]).abs()).to_numpy()
    return {"S1": TP.cluster_bootstrap(d1, cl), "S2": TP.cluster_bootstrap(d2, cl), "sd_game_S1": float(d1.std()), "sd_game_S2": float(d2.std()),
            "n": int(x.height), "a": name_a, "b": name_b}


def power(d1_sd, n_clusters, n_games):
    """Smallest detectable mean difference (two-sided Holm-second level 0.05 and 0.025 views, 80% power), treating season-weeks as clusters."""
    per = n_games / n_clusters
    se = d1_sd / np.sqrt(per) / np.sqrt(n_clusters)
    return {"se": float(se), "mde_0.05": float((1.96 + 0.8416) * se), "mde_0.025": float((2.2414 + 0.8416) * se)}


def explore(d):
    out = BT / "gamesim_tempo_frozen.json"
    if out.exists():
        sys.exit("frozen file exists: explore is not rerun")
    ctx = prepare("explore", d)
    g = ctx["games"]
    print("explore games", g.height, "missing snaps", int(g["snaps"].null_count()))
    gl = TP.grid_loss(ctx["tg"], GRID, MODES["explore"][0])
    best = min(gl, key=lambda r: (r["loss"], (r["h"], r["k"], r["r"]) != (8, 8, 0.7)))
    hkr = (best["h"], best["k"], best["r"])
    print("grid best", hkr, "loss", best["loss"], "zero", best["zero"])
    persist = TP.persistence(ctx["tg"], MODES["explore"][0])
    arr = arrays(ctx, hkr)
    target = float(g["snaps"].mean())
    scalars = {"one": 1.0}
    for nm, key in CLOCK_ARMS.items():
        scalars[nm] = fit_clock(g, ctx["fac"], ctx["tb"], ctx["kicks"], ctx["xps"], ctx["k"]["hfa"], None if key is None else arr[key], target)
        print(nm, "clock", scalars[nm], flush=True)
    res = run_arms(ctx, arr, scalars, SIMS, SPECS)
    cmp_main = compare(res["T1c"], res["B0c"], "T1c", "B0c")
    cmp_pl = compare(res["T1c"], res["P1c"], "T1c", "P1c")
    ncl = int(g.select((pl.col("season") * 100 + pl.col("week")).n_unique())[0, 0])
    pw = {"S1": power(cmp_main["sd_game_S1"], ncl, g.height), "S2": power(cmp_main["sd_game_S2"], ncl, g.height)}
    frozen = {"grid": gl, "chosen_hkr": list(hkr), "persistence": persist, "scalars": scalars, "target_snaps_explore": target,
              "explore_metrics": {k_: metrics(v) for k_, v in res.items()}, "explore_T1c_vs_B0c": cmp_main, "explore_T1c_vs_P1c": cmp_pl,
              "power_from_explore_sd": pw, "cache_sha256_schedules": hashlib.sha256(Path(f"{d}/schedules.parquet").read_bytes()).hexdigest()}
    out.write_text(json.dumps(frozen, indent=1, default=float))
    print("frozen written", out)


def final(mode, d):
    fr = json.loads((BT / "gamesim_tempo_frozen.json").read_text())
    out = BT / f"gamesim_tempo_{mode}.json"
    if out.exists():
        sys.exit(f"{out.name} exists: this mode runs once")
    ctx = prepare(mode, d)
    g = ctx["games"]
    print(mode, "games", g.height, "missing snaps", int(g["snaps"].null_count()))
    arr = arrays(ctx, tuple(fr["chosen_hkr"]))
    res = run_arms(ctx, arr, fr["scalars"], SIMS, SPECS)
    cm = compare(res["T1c"], res["B0c"], "T1c", "B0c")
    pl_ = compare(res["T1c"], res["P1c"], "T1c", "P1c")
    hol = holm({"S1": cm["S1"]["p"], "S2": cm["S2"]["p"]})
    verdict = {k_: bool(hol[k_] and cm[k_]["mean"] < 0) for k_ in ("S1", "S2")}
    by_season = {int(s): {k_: metrics(v.filter(pl.col("season") == s)) for k_, v in res.items()} for s in g["season"].unique().to_list()}
    close = float((g["total_line"] - g["total"]).abs().mean())
    out.write_text(json.dumps({"mode": mode, "frozen_chosen_hkr": fr["chosen_hkr"], "metrics": {k_: metrics(v) for k_, v in res.items()},
                               "T1c_vs_B0c": cm, "T1c_vs_P1c": pl_, "T2c_vs_B0c": compare(res["T2c"], res["B0c"], "T2c", "B0c"),
                               "V1c_vs_B0c": compare(res["V1c"], res["B0c"], "V1c", "B0c"), "O1c_vs_B0c": compare(res["O1c"], res["B0c"], "O1c", "B0c"),
                               "holm_reject": hol, "verdict_pass": verdict, "closing_total_mae": close, "by_season": by_season}, indent=1, default=float))
    for k_, v in res.items():
        v.write_parquet(BT / f"gamesim_tempo_{mode}_{k_}.parquet")
    print("written", out)


BACK_SPECS = [("B0c", None, "B0c"), ("V1c", "V1", "V1c"), ("T1c", "T1", "T1c"), ("PV1c", "PV1", "PV1c"), ("B0f", None, "B0f"), ("V1f", "V1", "V1f")]


def back(d):
    """V1c backtest, Amendment 4: 2012-2015 weeks 2-17, once; level-matched scalars fitted on the test games' mean snaps."""
    fr = json.loads((BT / "gamesim_tempo_frozen.json").read_text())
    out = BT / "gamesim_tempo_back.json"
    if out.exists():
        sys.exit(f"{out.name} exists: this mode runs once")
    ctx = prepare("back", d)
    g = ctx["games"]
    print("back games", g.height, "missing snaps", int(g["snaps"].null_count()))
    arr = arrays(ctx, tuple(fr["chosen_hkr"]))
    arr["PV1"] = TP.permute_within_week(g, arr["V1"], PLACEBO_SEED)
    target = float(g["snaps"].mean())
    scalars = {"B0f": fr["scalars"]["B0c"], "V1f": fr["scalars"]["V1c"]}
    for nm, key in (("B0c", None), ("V1c", "V1"), ("T1c", "T1"), ("PV1c", "PV1")):
        scalars[nm] = fit_clock(g, ctx["fac"], ctx["tb"], ctx["kicks"], ctx["xps"], ctx["k"]["hfa"], None if key is None else arr[key], target)
        print(nm, "clock", scalars[nm], flush=True)
    res = run_arms(ctx, arr, scalars, SIMS, BACK_SPECS)
    cm = compare(res["V1c"], res["B0c"], "V1c", "B0c")
    hol = holm({"S1": cm["S1"]["p"], "S2": cm["S2"]["p"]})
    verdict = {k_: bool(hol[k_] and cm[k_]["mean"] < 0) for k_ in ("S1", "S2")}
    by_season = {int(s): {k_: metrics(v.filter(pl.col("season") == s)) for k_, v in res.items()} for s in g["season"].unique().to_list()}
    out.write_text(json.dumps({"mode": "back", "target_snaps": target, "scalars": scalars, "metrics": {k_: metrics(v) for k_, v in res.items()},
                               "V1c_vs_B0c": cm, "V1c_vs_PV1c": compare(res["V1c"], res["PV1c"], "V1c", "PV1c"), "T1c_vs_B0c": compare(res["T1c"], res["B0c"], "T1c", "B0c"),
                               "V1f_vs_B0f": compare(res["V1f"], res["B0f"], "V1f", "B0f"), "holm_reject": hol, "verdict_pass": verdict,
                               "closing_total_mae": float((g["total_line"] - g["total"]).abs().mean()) if g["total_line"].null_count() < g.height else None,
                               "by_season": by_season}, indent=1, default=float))
    for k_, v in res.items():
        v.write_parquet(BT / f"gamesim_tempo_back_{k_}.parquet")
    print("written", out)


if __name__ == "__main__":
    {"step0": lambda d: step0(d), "explore": explore, "confirm": lambda d: final("confirm", d), "desc2026": lambda d: final("desc2026", d), "back": back}[sys.argv[1]](sys.argv[2])
