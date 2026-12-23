"""Runner for docs/gamesim_five_piece_preregistration.md.
  inputs <mode> <cache> <win_totals.csv>   pre-game inputs of every arm -> /tmp/five_piece_<mode>.pkl
  step0 <cache> <win_totals.csv>           structure checks of the main sample; prints no score
  sim <mode> <arm> <part> <parts>          simulate one part of one arm (parts give the same numbers as one whole run)
  score <mode>                             data/backtests/gamesim_five_piece_<mode>.json; mode main refuses to run twice
mode: shakedown (2017-2021, descriptive) | main (2007-2011, once). Usage: PYTHONPATH=src python scripts/gamesim_package_run.py ..."""
import hashlib
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import package as PK, package_score as PS, teams as TM, wintotal as WT

BT = config.ROOT / "data" / "backtests"
SIMS, SEED, PER = 4000, 101, 15                        # PER = games per chunk in run.simulate_games at 4,000 runs
MODES = {"shakedown": dict(history=2015, league=2016, seasons=range(2017, 2022)), "main": dict(history=2006, league=2006, seasons=range(2007, 2012))}
WT_SHA = "f8806756ab873564398c74b38006ec939d64372e803323c406e1dd5d707fa360"
SCHED = "schedules.parquet"


def arms() -> dict:
    on = tuple(p for p in PK.PIECES if p != "timeouts" or PK.to_late() != 1.0)
    return {"base": (), "package": on, **{"without_" + p: tuple(q for q in on if q != p) for p in on}}


def games_of(cache, mode):
    m = MODES[mode]
    return pl.read_parquet(f"{cache}/{SCHED}").filter(pl.col("game_type") == "REG", pl.col("season").is_in(list(m["seasons"])), pl.col("result").is_not_null()) \
        .select("season", "week", "game_id", "home_team", "away_team", "result", "total", "spread_line", "total_line", (pl.col("location") == "Neutral").alias("neutral")) \
        .sort("season", "week", "game_id")


def read_pbp(cache, mode):
    m = MODES[mode]
    return pl.concat([pl.read_parquet(f"{cache}/pbp_{s}.parquet") for s in range(m["history"], max(m["seasons"]) + 1)], how="diagonal_relaxed")


def z(csv):
    if hashlib.sha256(Path(csv).read_bytes()).hexdigest() != WT_SHA:
        sys.exit("win-total file is not the pinned upstream version")
    return WT.z_values(WT.load_win_totals(csv), "zp")


def inputs(mode, cache, csv):
    g = games_of(cache, mode)
    inp = PK.build(read_pbp(cache, mode), MODES[mode]["league"], z(csv))
    missing = check_inputs(g, inp)
    no_pace = missing.pop("pace", 0)          # a team with no close-game snaps in a game has no row: 0, as V1c is frozen (tempo.game_arrays)
    if missing:
        sys.exit(f"games without both teams' numbers: {missing}")
    pickle.dump({"games": g, "inp": inp}, open(f"/tmp/five_piece_{mode}.pkl", "wb"))
    print(mode, g.height, "games; team-games with no pace row", no_pace, {k: round(v, 4) for k, v in inp["league"].items()})


def check_inputs(g, inp) -> dict:
    need = pl.concat([g.select("game_id", pl.col(c).replace(TM.FRANCHISE).alias("team")) for c in ("home_team", "away_team")])
    out = {}
    for name, f in (*((f"factors{k}", v) for k, v in inp["factors"].items()), ("punt", inp["punt"]), ("pace", inp["pace"])):
        miss = need.join(f.select("game_id", "team"), on=["game_id", "team"], how="anti").height
        if miss:
            out[name] = miss
    return out


def sim(mode, arm, part, parts):
    if mode == "main" and (BT / "gamesim_five_piece_main.json").exists():
        sys.exit("the main test is spent")
    d = pickle.load(open(f"/tmp/five_piece_{mode}.pkl", "rb"))
    g = d["games"]
    chunks = np.array_split(np.arange(0, g.height, PER), parts)[part]
    lo, hi = int(chunks[0]), min(int(chunks[-1]) + PER, g.height)
    gg, draws = g[lo:hi], {}
    o, m = PK.simulate(gg, d["inp"], on=arms()[arm], sims=SIMS, seed=SEED + lo, draws=draws)
    t = draws["totals"]
    out = gg.join(o.select("game_id", "fair", "sim_total", "sim_snaps"), on="game_id", how="left", maintain_order="left").with_columns(
        pl.Series("med_margin", np.median(m, 1).astype(float)), pl.Series("med_total", np.median(t, 1).astype(float)),
        pl.Series("crps_margin", PS.crps(m, gg["result"].to_numpy())), pl.Series("crps_total", PS.crps(t, gg["total"].to_numpy())))
    out.write_parquet(f"/tmp/five_piece_{mode}_{arm}_{part}.parquet")
    print(mode, arm, part, out.height, "games", flush=True)


def gather(mode, arm, n):
    f = BT / f"gamesim_five_piece_{mode}_{arm}.parquet"
    parts = sorted(Path("/tmp").glob(f"five_piece_{mode}_{arm}_[0-9]*.parquet"))
    x = pl.concat([pl.read_parquet(p) for p in parts]).sort("season", "week", "game_id")
    if x.height != n or x["game_id"].n_unique() != n:
        sys.exit(f"{arm}: {x.height} of {n} games")
    x.write_parquet(f)
    return x


def compare(b, p):
    """Every reported statistic, p minus b (negative = p closer)."""
    y, tot, s = b["result"].to_numpy().astype(float), b["total"].to_numpy().astype(float), b["season"].to_numpy()
    cl = s * 100 + b["week"].to_numpy()
    f = lambda x: {"fair": x["fair"].to_numpy(), "total": x["sim_total"].to_numpy()}  # noqa: E731
    d = PS.differences(f(b), f(p), y, tot, s)
    main = {k: {**PS.cluster_t(v, cl), "boot95": PS.bootstrap(v, cl)} for k, v in d.items()}
    a = lambda c, t: np.abs(p[c].to_numpy() - t) - np.abs(b[c].to_numpy() - t)  # noqa: E731
    lr = lambda x, c: PS.level_removed(x[c].to_numpy(), tot, s)  # noqa: E731
    other = {"margin_median_abs": a("med_margin", y), "total_median_abs": np.abs(lr(p, "med_total")) - np.abs(lr(b, "med_total")),
             "margin_squared": (p["fair"].to_numpy() - y) ** 2 - (b["fair"].to_numpy() - y) ** 2,
             "total_squared": lr(p, "sim_total") ** 2 - lr(b, "sim_total") ** 2,
             "margin_crps": (p["crps_margin"] - b["crps_margin"]).to_numpy(), "total_crps": (p["crps_total"] - b["crps_total"]).to_numpy()}
    early = b["week"].to_numpy() <= 6
    split = {**{str(q): s == q for q in np.unique(s)}, "weeks_1_6": early, "later_weeks": ~early}
    return {"main": main, "other_scores": {k: PS.cluster_t(v, cl) for k, v in other.items()},
            "splits": {k: {j: PS.cluster_t(d[j][m], cl[m]) for j in ("S1", "S2")} for k, m in split.items()}}


def level(x):
    y, t = x["result"].to_numpy(), x["total"].to_numpy()
    return {"margin_mae": float(np.abs(x["fair"].to_numpy() - y).mean()), "total_mae": float(np.abs(x["sim_total"].to_numpy() - t).mean()),
            "total_mae_level_removed": float(np.abs(PS.level_removed(x["sim_total"].to_numpy(), t, x["season"].to_numpy())).mean()),
            "mean_total": float(x["sim_total"].mean()), "mean_margin": float(x["fair"].mean()), "mean_snaps": float(x["sim_snaps"].mean())}


def score(mode):
    f = BT / f"gamesim_five_piece_{mode}.json"
    if mode == "main" and f.exists():
        sys.exit("the main test is spent")
    n = pickle.load(open(f"/tmp/five_piece_{mode}.pkl", "rb"))["games"].height
    have = [a for a in arms() if list(Path("/tmp").glob(f"five_piece_{mode}_{a}_[0-9]*.parquet"))]
    x = {a: gather(mode, a, n) for a in have}
    b, p = x["base"], x["package"]
    y, t = b["result"].to_numpy(), b["total"].to_numpy()
    res = {"mode": mode, "games": n, "pieces": list(arms()["package"]), "package_minus_base": compare(b, p), "level": {a: level(v) for a, v in x.items()},
           "actual": {"mean_total": float(t.mean()), "mean_margin": float(y.mean())},
           "close": {"margin_mae": float(np.abs(b["spread_line"].to_numpy() - y).mean()), "total_mae": float(np.abs(b["total_line"].to_numpy() - t).mean())},
           "package_minus_without": {a[8:]: compare(v, p)["main"] for a, v in x.items() if a.startswith("without_")}}
    m = res["package_minus_base"]["main"]
    if mode == "main":
        res["holm_reject"] = PS.holm2({k: m[k]["p"] for k in ("S1", "S2")})
        res["verdict"] = PS.verdict({k: m[k] for k in ("S1", "S2")})
    f.write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps({"verdict": res.get("verdict"), "main": m, "level": res["level"], "close": res["close"], "actual": res["actual"]}, indent=1, default=float))


COLS = ["season", "week", "game_id", "play_id", "season_type", "posteam", "defteam", "home_team", "away_team", "qtr", "down", "ydstogo", "yardline_100", "play_type",
        "game_seconds_remaining", "half_seconds_remaining", "score_differential", "yards_gained", "qb_dropback", "qb_scramble", "sack", "interception",
        "complete_pass", "incomplete_pass", "touchdown", "fumble_lost", "penalty", "two_point_attempt", "return_touchdown", "return_yards", "kick_distance",
        "touchback", "extra_point_result"]
ROWS = {"kick_distance": "punt", "return_yards": "punt", "touchback": "punt", "extra_point_result": "extra_point"}


def step0(cache, csv):
    """Structure only: columns present, completeness by season against 2009, 32 win totals a season, both teams' numbers for every game."""
    comp, bad = {}, []
    for s in range(2006, 2012):
        p = pl.read_parquet(f"{cache}/pbp_{s}.parquet").filter(pl.col("season_type") == "REG")
        miss = [c for c in COLS if c not in p.columns]
        if miss:
            sys.exit(f"{s}: missing columns {miss}")
        comp[s] = {}
        for c in COLS:
            q = p.filter(pl.col("play_type") == ROWS[c]) if c in ROWS else p.filter(pl.col("play_type").is_in(["pass", "run"]))
            comp[s][c] = 1 - q[c].null_count() / q.height
        comp[s]["games"] = p["game_id"].n_unique()
        comp[s]["scrambles_per_game"] = float(p["qb_scramble"].fill_null(0).sum() / comp[s]["games"])
    for s in (2006, 2007, 2008):
        bad += [(s, c) for c in COLS if comp[s][c] < 0.95 * comp[2009][c]]
    sched = pl.read_parquet(f"{cache}/{SCHED}").filter(pl.col("game_type") == "REG")
    w = WT.load_win_totals(csv, {s: set(sched.filter(pl.col("season") == s)["home_team"].replace(TM.FRANCHISE).to_list()) for s in range(2006, 2012)})
    res = {"incomplete": bad, "win_total_teams": {s: w.filter(pl.col("season") == s).height for s in range(2006, 2012)}, "completeness": comp}
    (BT / "gamesim_five_piece_step0.json").write_text(json.dumps(res, indent=1))
    print("incomplete", bad, "win totals", res["win_total_teams"], {s: (c["games"], round(c["scrambles_per_game"], 2)) for s, c in comp.items()})


if __name__ == "__main__":
    c, a = sys.argv[1], sys.argv[2:]
    {"inputs": inputs, "step0": step0, "score": score, "sim": lambda m, r, i, n: sim(m, r, int(i), int(n))}[c](*a)
