"""T-props-1 forecasts for the games of one 2026 week (docs/props_tabpfn_price_preregistration.md). Same inputs and rules as
the engines' Test M forecasts (scripts/engine_forecast.py, docs/engine_preregistration.md amendment of 2026-11-17): only
what was known before each kickoff. Reads no price. Markets: pass_att and rush_att (the two that passed the confirm run).

  python scripts/props_ml_forecast.py 2026 13              writes data/live/tabpfn_forecasts/2026_w13/
  python scripts/props_ml_forecast.py 2026 12 --dry-run    the same, to $PROPS_ML_DRY (default /tmp), for checks
  python scripts/props_ml_forecast.py 2026 14 --track      the tracking run (docs/props_tracking_rules.md): pass_yds and rush_yds from T-props-1
                                                           and rec_yds from I-props-1 (TabICLv2), written to data/live/props_track_forecasts/.
                                                           The default run is unchanged: pass_att and rush_att only, to data/live/tabpfn_forecasts/
                                                           (the price test and the agreement tracker read only that folder).

Per player and market it saves the predictive CDF on the integer grid (P(Y <= k)), so a probability at any line can be read
later, plus quantiles. Refuses if the frozen record (context rows, weights, package) no longer matches.
"""
import datetime as dt
import gzip
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import polars as pl

import engine_forecast as FE
import engine_b_tune as T
import props_ml_explore as E
import props_ml_freeze as FZ
import props_ml_freeze_i as FZI
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, forecast as FO
from nflbet.engine.data import nflverse as N, player_week as PW
from nflbet.engine.features import build as B, facts as F
from nflbet.sources import injuries as INJ
from nflbet.propsml import arms as A, bakeoff as K

MARKETS = ("pass_att", "rush_att")
TRACK = (("pass_yds", "T-props-1"), ("rush_yds", "T-props-1"), ("rec_yds", "I-props-1"))      # the tracking run's markets and the model for each
OUT = Path(os.environ["PROPS_ML_OUT"]) if os.environ.get("PROPS_ML_OUT") else ROOT / "data" / "live" / "tabpfn_forecasts"
OUT_TRACK = Path(os.environ["PROPS_ML_OUT"]) if os.environ.get("PROPS_ML_OUT") else ROOT / "data" / "live" / "props_track_forecasts"
QS = (0.1, 0.25, 0.5, 0.75, 0.9)


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    track = "--track" in sys.argv
    if len(args) != 2:
        print(__doc__)
        return 2
    season, week = int(args[0]), int(args[1])
    frozen = json.loads(FZ.REC.read_text())
    if FZ.record_of(FZ.NPZ) != {k: v for k, v in frozen.items() if k != "features_sha256_fit"}:
        print("REFUSED: frozen record does not match")
        return 1
    if track:
        frozen_i = json.loads(FZI.REC.read_text())
        if FZI.record_of(FZI.NPZ) != {k: v for k, v in frozen_i.items() if k != "features_sha256_fit"}:
            print("REFUSED: frozen I-props-1 record does not match")
            return 1
    out = (Path(os.environ.get("PROPS_ML_DRY", "/tmp")) / ("props_track_dry" if track else "props_ml_dry") if dry else (OUT_TRACK if track else OUT)) / f"{season}_w{week:02d}"
    scratch = Path(os.environ.get("PROPS_ML_DRY", "/tmp")) / "props_ml_inputs" / f"{season}_w{week:02d}"   # inputs are hashed, not committed
    cur = FE.fetch_current(season, week, scratch)
    raw = FE.raw_inputs(season, cur)
    players, sched = N.read("players"), raw["sched"]
    games_ = F.games(sched)
    targets = FO.target_games(games_, season, week)
    if targets.height == 0:
        print(f"no regular-season games in {season} week {week}")
        return 1
    snaps = sorted(p.name for p in FE.INJURIES.glob("*.json.gz"))
    names = players.select(pl.col("gsis_id").alias("player_id"), pl.col("display_name").alias("player_name")).drop_nulls("player_id").unique("player_id")
    ids = players.select(pl.col("espn_id").cast(pl.Utf8), pl.col("gsis_id").alias("player_id")).drop_nulls().unique("espn_id")
    used, absent = {}, {}
    for gid, ko in targets.select("game_id", "kickoff").unique(maintain_order=True).iter_rows():
        name = FO.snapshot_before(snaps, ko)
        used[gid] = {"kickoff_et": ko, "injury_snapshot": name}
        if name is not None:
            absent[gid] = FO.absent_ids(INJ.parse(json.load(gzip.open(FE.INJURIES / name, "rt"))), ids)
            used[gid]["absent_listed"] = len(absent[gid])
    no_snap = [g for g, u in used.items() if u["injury_snapshot"] is None]
    # A game's forecast is saved once, before its kickoff, and never rewritten: later runs add only the games not yet saved.
    old_fc, old_man = pl.DataFrame(), {}
    if not dry and (out / "forecasts.parquet").exists():
        old_fc, old_man = pl.read_parquet(out / "forecasts.parquet"), json.loads((out / "manifest.json").read_text())
    now = dt.datetime.now(dt.timezone.utc)
    saved = set(old_man.get("games", {}))
    started = [g for g, u in used.items() if not dry and FO.kickoff_utc(u["kickoff_et"]) <= now]
    skip = set(no_snap) | saved | set(started)
    targets = targets.filter(~pl.col("game_id").is_in(list(skip)))
    if targets.height == 0:
        print(json.dumps({"nothing_new": True, "already_saved": sorted(saved), "kicked_off_unsaved": sorted(set(started) - saved),
                          "no_injury_snapshot": no_snap}, indent=1))
        return 0
    pw, _ = PW.build(raw["stats"], raw["snaps"], players)
    tg = F.team_game(raw["stats"], raw["pbp"], games_, F.scores(sched)).with_columns(pl.lit(True).alias("played"))
    tg_all = pl.concat([tg, targets], how="diagonal_relaxed")
    act_proj = FO.projected_active(raw["rosters"].filter(pl.col("season") == season), absent, targets, FO.chart_teams(cur["depth"], targets))
    active = pl.concat([F.active(raw["rosters"], tg), act_proj], how="diagonal_relaxed")
    feats = B.build(pw, tg_all, F.on_field(raw["part"], raw["pbp"]), active, F.depth_rank(raw["depth_weekly"], raw["depth_dated"], tg_all))
    rows = feats.filter(pl.col("game_id").is_in(targets["game_id"].unique().to_list())).sort("game_id", "team", "player_id")
    assert rows.height == act_proj.height and not rows["played"].any()

    specs = TRACK if track else tuple((m, "T-props-1") for m in MARKETS)
    models = {"T-props-1": A.FrozenT(FZ.NPZ)}
    if track:
        models["I-props-1"] = K.FrozenI(FZI.NPZ)
    parts = []
    for market, model_name in specs:
        model = models[model_name]
        m = BL.eligible(rows, market).to_numpy()
        sub = rows.filter(pl.Series(m))
        if sub.height == 0:
            continue
        from nflbet.engine.challenger import design as D, model as M
        X, _ = D.matrix(sub, M.VOLUME[market], False)
        kmax = T.KMAX[market]
        F_ = model.cdf(market, X, kmax)
        pmf = np.diff(np.hstack([np.zeros((len(F_), 1)), F_]), axis=1)
        mean = (pmf * np.arange(kmax + 1)).sum(axis=1)
        q = {f"q{int(p * 100):02d}": (F_ < p).sum(axis=1).clip(max=kmax) for p in QS}
        parts.append(sub.select("game_id", "team", "player_id", "position").join(names, on="player_id", how="left").with_columns(
            pl.lit(market).alias("market"), *([pl.lit(model_name).alias("model")] if track else []), pl.Series("mean", mean), *[pl.Series(k, v) for k, v in q.items()],
            pl.Series("cdf", [[round(float(x), 5) for x in r] for r in F_])))
    fc = pl.concat(parts) if parts else pl.DataFrame()
    # The frozen baseline's mean for each eligible row, saved with the forecast so grading never rebuilds features after the games.
    # The tracking run adds rec (tracked model: Engine B-1.1, saved by scripts/engine_forecast.py) so all six markets have one.
    base = json.loads((ROOT / "data" / "backtests" / "engine_baselines.json").read_text())["markets"]
    bparts = []
    for market in [m for m, _ in specs] + (["rec"] if track else []):
        sub = rows.filter(pl.Series(BL.eligible(rows, market).to_numpy()))
        if sub.height:
            b = base[market]
            bparts.append(sub.select("game_id", "player_id").with_columns(
                pl.lit(market).alias("market"), pl.lit(b["chosen"]).alias("baseline"), pl.lit(float(b["baselines"][b["chosen"]]["size"])).alias("size"),
                pl.Series("base_mean", BL.means(sub, market, b["constants"])[b["chosen"]])))
    bl = pl.concat(bparts) if bparts else pl.DataFrame()
    old_bl = pl.read_parquet(out / "baselines.parquet") if (not dry and (out / "baselines.parquet").exists()) else pl.DataFrame()
    if old_bl.height:
        bl = pl.concat([old_bl, bl], how="diagonal_relaxed")
    stamp = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    fresh = {g: used[g] | {"saved_utc": stamp} for g in targets["game_id"].unique().to_list()}
    if old_fc.height:
        fc = pl.concat([old_fc, fc], how="diagonal_relaxed")
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    man = {"season": season, "week": week, "version": ("T-props-1 + I-props-1 (tracking)" if track else FZ.VERSION), "run_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "commit": head, "frozen_record_matches": True, "games": old_man.get("games", {}) | fresh, "games_without_snapshot": no_snap,
           "player_games": rows.height + old_man.get("player_games", 0), "forecast_rows": fc.height,
           "runs": old_man.get("runs", []) + [{"saved_utc": stamp, "commit": head, "games_added": sorted(fresh), "target_rows_sha256": FE.sha(rows),
                                                "inputs_sha256": {n: FE.sha(df) for n, df in cur.items()}}],
           "note": "each game is saved once, before its kickoff, and never rewritten; built only from nflverse rows before the target week, the projected active list and the latest injury snapshot before each kickoff"}
    out.mkdir(parents=True, exist_ok=True)
    fc.write_parquet(out / "forecasts.parquet")
    bl.write_parquet(out / "baselines.parquet")
    (out / "manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: v for k, v in man.items() if k != "games"}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
