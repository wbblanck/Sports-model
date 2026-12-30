"""Every quick model's anytime touchdown chance for the games of a coming week, saved before kickoff (docs/td_forward_rules.md).

scripts/edge_week.py makes the week's inputs for the other stats and must have run `inputs`, `prepare`, `frame` and `volumes` for the week. This script reads
those same inputs from its own folder, asks the audit's own programs about one or more touchdowns only (as scripts/edge_td.py does for past seasons), and
leaves edge_week.py's forecasts alone.

    python scripts/td_week.py all 2026 16            every quick stage, side by side (add --replay for a finished week prepared with edge_week.py --replay)
    python scripts/td_week.py stage 2026 16 <name>   mh | mh35 | proj | b12 | bg12 | a10 | arms <name> | sims | slow <name>
    python scripts/td_week.py check 2026 15 --replay the replay against the chances edge_td.py made for the same week
    python scripts/td_week.py save 2026 16           data/live/td_forward/2026_w16/chances_<time>.parquet and manifest_<time>.json, and by_model_<time> with each model's own chance
    python scripts/td_week.py each 2026 16           each model's own chance beside the newest saved forecast, if it was saved without them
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

import edge_td as T  # first: it sets EDGE_MARKETS to touchdowns only

import polars as pl

import edge_week as EW
from nflbet.config import ROOT
from nflbet.engine.data import nflverse as N

SAVED = ROOT / "data" / "live" / "td_forward"
SHARED = ("engine", "frame.parquet", "mh_game_inputs.parquet", "players.parquet", "info.json")
QUICK = (["mh"], ["mh35"], ["proj"], ["bg12"], ["a10"], ["arms", "R-props-1"], ["arms", "CatBoost"], ["sims"])
KEY = ["market", "game_id", "player_id", "line"]
FROM_EDGE_WEEK = EW.work


def work(season: int, week: int):
    w = FROM_EDGE_WEEK(season, week)
    return w.with_name(w.name + "_tds")


def folder(season: int, week: int) -> None:
    """This script's folder: links to edge_week.py's inputs, and one line (0.5 touchdowns) for each expected player."""
    src, W = FROM_EDGE_WEEK(season, week), work(season, week)
    (W / "sims").mkdir(parents=True, exist_ok=True)
    for n in (*SHARED, f"game_ridge_v2_forecasts_2018_{season}.csv", f"sims/volumes_{season}.npz"):
        assert (src / n).exists(), f"edge_week.py has not made {n} for this week"
        (W / n).unlink(missing_ok=True)
        (W / n).symlink_to((src / n).resolve())
    who = pl.read_parquet(W / "players.parquet").select("player_id", "game_id")
    who.with_columns(pl.lit("tds").alias("market"), pl.lit(0.5).alias("line"), pl.lit(season).cast(pl.Int64).alias("season"), pl.lit(week).cast(pl.Int64).alias("week")).write_parquet(W / "lines.parquet")


def point(season: int, week: int):
    """The audit's programs, pointed at this folder and at touchdowns."""
    EW.work, EW.GRID = work, {"tds": (0, 1)}
    EC, W = EW.patch(season, week)
    T.HERE = W
    EW.only_week(EC, week)
    T.only_touchdowns()
    return EC, W


def stage(season: int, week: int, name: list[str]) -> None:
    EC, W = point(season, week)
    s = name[0]
    if s in ("mh", "mh35"):
        import xgboost
        assert xgboost.__version__ == ("3.4.1" if s == "mh" else "3.5.0"), f"xgboost {xgboost.__version__}: these fits differ between versions"
        EC.mh("2026", s == "mh35")
    elif s in ("proj", "b12", "bg12", "a10"):
        getattr(EC, s)("2026")
    elif s == "arms":
        EC.setup("2026")[1].stage_arms(name[1])
    elif s == "sims":
        T.AUDIT = W
        T.sims(season)
    elif s == "slow":
        import edge_slow as SL
        SL.STATS, sys.argv = ("tds",), ["edge_slow.py", "arms", "2026", name[1], "tds"]
        SL.arms("2026", name[1])
    else:
        raise SystemExit(f"no stage {s}")


def run_all(season: int, week: int) -> None:
    folder(season, week)
    W, flag = work(season, week), ["--replay"] if EW.REPLAY else []
    (W / "logs").mkdir(exist_ok=True)
    env = os.environ | {"ENGINE_B_VERSION": "B-1.2", "OMP_NUM_THREADS": "2", "POLARS_MAX_THREADS": "2"}
    old = f"{EW.XGB341}:{ROOT / 'src'}:{ROOT / 'scripts'}"

    def go(name: list[str]) -> tuple[str, int]:
        t0, tag = time.time(), "_".join(name)
        with open(W / "logs" / f"{tag}.log", "w") as f:
            code = subprocess.run([sys.executable, __file__, "stage", str(season), str(week), *name, *flag], env=env | ({"PYTHONPATH": old} if name == ["mh"] else {}), stdout=f, stderr=subprocess.STDOUT, cwd=ROOT).returncode
        print(f"{tag}: {'ok' if code == 0 else f'FAILED ({code})'} ({time.time() - t0:.0f} s)", flush=True)
        return tag, code
    first = go(["b12"])                                                   # makes the engine table the next ones read
    with ThreadPoolExecutor(2) as ex:
        bad = [t for t, c in [first, *ex.map(go, QUICK)] if c]
    if bad:
        raise SystemExit(f"failed: {bad}")


def gathered(season: int, week: int) -> pl.DataFrame:
    W, cols = work(season, week), ["model", *KEY, "p"]
    d = pl.concat([pl.read_parquet(f).select(cols) for f in [*sorted((W / "2026" / "scores").glob("*.parquet")), W / "sims" / f"{season}.parquet"]])
    d = d.filter(pl.col("market") == "tds", pl.col("p").is_finite())
    assert d.unique(cols[:5]).height == d.height and d["p"].is_between(0, 1).all()
    return d


def average(d: pl.DataFrame) -> pl.DataFrame:
    """The average of every quick model as in edge_td.combine: on the log-odds scale, chances held as there, 30 or more models."""
    import edge_chances as EC
    import line_plus_model as L
    p = pl.col("p").clip(L.CLIP, 1 - L.CLIP)
    return (d.filter(~pl.col("model").str.starts_with("T-props")).with_columns((p / (1 - p)).log().alias("z")).group_by(KEY).agg(pl.len().alias("models"), pl.col("z").mean())
            .filter(pl.col("models") >= EC.EVERY_MIN).select(*KEY, "models", (1 / (1 + (-pl.col("z")).exp())).alias("p_average")))


def check(season: int, week: int) -> None:
    new = gathered(season, week)
    old = pl.read_parquet(ROOT / "data" / "cache" / "edge_td" / "chances.parquet").filter(pl.col("game_id").str.starts_with(f"{season}_{week:02d}_"))
    j = old.join(new, on=["model", *KEY], suffix="_new", how="inner").with_columns((pl.col("p") - pl.col("p_new")).abs().alias("gap"))
    with pl.Config(tbl_rows=60, fmt_str_lengths=40):
        print(j.group_by("model").agg(pl.len(), pl.col("gap").max().alias("largest"), pl.col("gap").mean().alias("mean")).sort("largest", descending=True))
    a = old.filter(pl.col("model") == "average of every model").join(average(new), on=KEY, how="left").with_columns((pl.col("p") - pl.col("p_average")).abs().alias("gap"))
    print(f"average of every model: {a.height} players, {a['p_average'].null_count()} missing, largest difference {a['gap'].max():.4f}, mean {a['gap'].mean():.5f}")


def save(season: int, week: int) -> None:
    from nflbet.engine import forecast as FO
    from nflbet.engine.features import facts as F
    assert not EW.REPLAY
    W, now = work(season, week), dt.datetime.now(dt.timezone.utc)
    info = json.loads((W / "info.json").read_text())
    d = gathered(season, week)
    out = average(d)
    t = d.filter(pl.col("model") == "T-props-1").select(*KEY, pl.col("p").alias("p_tprops1"))
    out = out.join(t, on=KEY, how="full", coalesce=True)
    kick = {g: FO.kickoff_utc(k) for g, k in F.games(N.read("schedules")).filter(pl.col("game_id").is_in(info["games"])).select("game_id", "kickoff").iter_rows()}
    ok = [g for g, k in kick.items() if k > now + dt.timedelta(minutes=2)]                    # two minutes to commit; a game that has started is never saved
    out = out.filter(pl.col("game_id").is_in(ok)).with_columns(pl.col("p_average", "p_tprops1").cast(pl.Float32)).sort(KEY)
    stamp, home = now.strftime("%Y%m%dT%H%MZ"), SAVED / f"{season}_w{week:02d}"
    home.mkdir(parents=True, exist_ok=True)
    f = home / f"chances_{stamp}.parquet"
    assert not f.exists()
    out.write_parquet(f, compression="zstd", compression_level=19)
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    man = info | {"saved_utc": now.isoformat(timespec="seconds"), "games": sorted(ok), "not_saved_started": sorted(set(kick) - set(ok)), "rows": out.height, "models": sorted(d["model"].unique()),
                  "commit": head, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
    (home / f"manifest_{stamp}.json").write_text(json.dumps(man, indent=1) + "\n")
    print(json.dumps({k: v for k, v in man.items() if k not in ("models", "games")} | {"games": len(ok), "models": len(man["models"])}, indent=1))
    each(season, week)


def each(season: int, week: int) -> None:
    """Each model's own chance, beside the newest saved forecast. Refused unless the chances give back that forecast's average and T-props-1 exactly."""
    W, home = work(season, week), SAVED / f"{season}_w{week:02d}"
    src = sorted(home.glob("manifest_*.json"))[-1]
    man, old = json.loads(src.read_text()), pl.read_parquet(src.with_name(src.name.replace("manifest_", "chances_").replace(".json", ".parquet")))
    f = home / src.name.replace("manifest_", "by_model_").replace(".json", ".parquet")
    assert not f.exists(), f"{f.name} is already saved"
    d = gathered(season, week).filter(pl.col("game_id").is_in(man["games"]))
    assert proves(d, old) and sorted(d["model"].unique()) == man["models"], "these are not the chances behind the saved forecast"
    d.sort("model", *KEY).write_parquet(f, compression="zstd", compression_level=19)
    made = max(p.stat().st_mtime for p in [*(W / "2026" / "scores").glob("*.parquet"), W / "sims" / f"{season}.parquet"])
    f.with_suffix(".json").write_text(json.dumps({"season": season, "week": week, "from": src.name, "from_sha256": man["sha256"], "made_utc": dt.datetime.fromtimestamp(made, dt.timezone.utc).isoformat(timespec="seconds"),
                                                  "saved_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "models": man["models"], "players": d["player_id"].n_unique(), "rows": d.height,
                                                  "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}, indent=1) + "\n")
    print(f"{f.name}: {len(man['models'])} models, {d['player_id'].n_unique()} players, {d.height} rows, {f.stat().st_size / 1e3:.0f} KB")


def proves(d: pl.DataFrame, old: pl.DataFrame) -> bool:
    """Do these chances give back the saved average and T-props-1 exactly?"""
    t = d.filter(pl.col("model") == "T-props-1").select(*KEY, pl.col("p").cast(pl.Float32).alias("t"))
    j = old.join(average(d).select(*KEY, pl.col("p_average").cast(pl.Float32).alias("a")), on=KEY, how="left", maintain_order="left").join(t, on=KEY, how="left", maintain_order="left")
    return j["a"].equals(j["p_average"]) and j["t"].equals(j["p_tprops1"])


def main() -> int:
    a = [x for x in sys.argv[1:] if x != "--replay"]
    if len(a) < 3:
        print(__doc__)
        return 2
    what, season, week = a[0], int(a[1]), int(a[2])
    if what == "stage":
        stage(season, week, a[3:])
    else:
        {"folder": folder, "all": run_all, "check": check, "save": save, "each": each}[what](season, week)
    return 0


if __name__ == "__main__":
    sys.exit(main())
