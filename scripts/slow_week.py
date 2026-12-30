"""The slow models' own chance for every prop of a coming week, touchdowns included, saved one by one beside the week's other forecasts.

The ten models the weekly run leaves out for time: T-props-2, TabICLv2, tabpfn_v2, tft_v1 and the six blends that use the last two. The audit's own program
(edge_slow.py, unchanged) makes them from the inputs edge_week.py prepared. They work in their own folders, so no paper record and no saved average reads them.

Run after edge_week.py and td_week.py for the same week:
    python scripts/slow_week.py all 2026 17                 every step, about an hour on four cores (finished parts are kept)
    python scripts/slow_week.py step 2026 17 <props|tds> <arms NAME | tabpfn | tft | blends> [stats=pass_att,rec]
    python scripts/slow_week.py check 2026 15 --replay      a finished week made this way against the audit's own chances
    python scripts/slow_week.py save 2026 17                data/live/model_forecasts/2026_w17/slow_by_model.parquet and .json (slow_by_model_rebuilt_after_games
                                                            when they were made after the week was played, from its pregame inputs)
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("TABPFN_ALLOW_CPU_LARGE_DATASET", "true")

import numpy as np
import polars as pl

import edge_week as EW
from nflbet.config import ROOT

CACHE, KEY = ROOT / "data" / "cache", ["market", "game_id", "player_id", "line"]
SHARED = ("engine", "frame.parquet", "mh_game_inputs.parquet", "players.parquet", "info.json", "engine_frame_B-1.2_B-1.2.parquet")
PARTS, BASE = {"props": "", "tds": "_tds"}, EW.work
MODELS = ("T-props-2", "TabICLv2", "tabpfn_v2", "tft_v1", "c1", "c2", "c3", "c6", "r_tft", "r_lgbm_tft")
STEPS = [["arms", "T-props-2"], ["arms", "TabICLv2"], ["tabpfn"], ["tft"], ["blends"]]


def work(season: int, week: int, part: str) -> Path:
    b = BASE(season, week)
    return b.with_name(f"{b.name}{PARTS[part]}_slow")


def folder(season: int, week: int, part: str) -> None:
    """Links to the week's own inputs and lines, and to the two base models' forecasts of the seasons before."""
    import edge_slow as SL
    src, W = BASE(season, week), work(season, week, part)
    src = src.with_name(src.name + PARTS[part])
    (W / "saved").mkdir(parents=True, exist_ok=True)
    for n in (*SHARED, "lines.parquet"):
        assert (src / n).exists(), f"{src.name} has no {n}: run edge_week.py and td_week.py for this week first"
        (W / n).unlink(missing_ok=True)
        (W / n).symlink_to((src / n).resolve())
    for name in ("tabpfn", "tft"):
        (W / "saved" / name).mkdir(exist_ok=True)
        for f in (SL.SAVED / name).glob("*.npy"):
            if int(f.stem.replace("_yds", "").split("_")[-1 if name == "tabpfn" else -2]) < season and not (W / "saved" / name / f.name).exists():
                (W / "saved" / name / f.name).symlink_to(f.resolve())


def point(season: int, week: int, part: str, stats: tuple):
    """The audit's programs, pointed at this folder."""
    if part == "tds":
        import edge_td as T                                               # also sets the stat list to touchdowns only
        EW.GRID = {"tds": (0, 1)}
    EW.work = lambda s, w: work(s, w, part)
    EC, W = EW.patch(season, week)
    EW.only_week(EC, week)
    if part == "tds":
        T.HERE = W
        T.only_touchdowns()
    import edge_slow as SL
    SL.STATS, SL.SAVED = stats, W / "saved"
    return EC, SL, W


def rows(SL, m: str, season: int, week: int):
    E1, AM, games, d, y = SL.table(m)
    s = d["season"].to_numpy()
    return E1, AM, games, d, y, s, (s == season) & (d["week"].to_numpy() == week)


def whole_season(season_col: np.ndarray, season: int, now: np.ndarray, p: np.ndarray) -> np.ndarray:
    """edge_slow.blends reads one number for each row of the season: the week's own, nothing for the weeks before."""
    out = np.full(len(season_col), np.nan)
    out[now] = p
    return out[season_col == season]


def tabpfn(SL, season: int, week: int) -> None:
    """edge_slow.tabpfn for this season, asked about the week's players only."""
    import allmodels_explore4 as E4
    from nflbet.propsml import arms as P
    reg = E4.model()
    reg.memory_saving_mode = False
    for m in SL.STATS:
        f, t0 = SL.SAVED / "tabpfn" / f"{m}_{season}.npy", time.time()
        if f.exists():
            continue
        E1, AM, games, d, y, s, now = rows(SL, m, season, week)
        X, tr = E1.blocks(d, m, games)["v3"].astype("float32"), np.flatnonzero(s < season)
        ctx = tr[P.context_rows(len(tr))]
        reg.fit(X[ctx], y[ctx])
        np.save(f, whole_season(s, season, now, reg.predict(X[now])))
        print(f"tabpfn_v2 {m}: {now.sum()} rows ({time.time() - t0:.0f} s)", flush=True)


def tft(SL, season: int, week: int) -> None:
    """edge_slow.tft for this season, asked about the week's players only."""
    from concurrent.futures import ProcessPoolExecutor
    from multiprocessing import get_context

    import allmodels_tft as TF
    out, jobs, at = SL.SAVED / "tft", [], {}
    hist = TF.history(range(2010, season + 1))
    for m in SL.STATS:
        todo = [k for k in range(TF.SEEDS) if not (out / f"{m}_{season}_{k}.npy").exists()]
        if not todo:
            continue
        E1, AM, games, d, y, s, now = rows(SL, m, season, week)
        keep, path = (s < season) | now, SL.SAVED / f"tft_{m}.npz"
        seq, mask = TF.sequences(hist.with_columns(stat=TF.stat_column(m)), d)
        np.savez(path, static=E1.blocks(d, m, games)["all"].astype(np.float32)[keep], seq=seq[keep], mask=mask[keep], y=y.astype(np.float32)[keep], season=s[keep])
        at[m] = (s, now)
        jobs += [(m, season, k, str(path), m not in AM.YARDS) for k in todo]
    t0 = time.time()
    with ProcessPoolExecutor(int(os.environ.get("WORKERS", 4)), mp_context=get_context("spawn"), initializer=TF.init) as ex:
        for (m, _, k, *_), pred, epochs, secs in ex.map(TF.job, jobs):
            np.save(out / f"{m}_{season}_{k}.npy", whole_season(at[m][0], season, at[m][1], pred))
            print(f"tft_v1 {m} seed {k}: {epochs} epochs, {secs:.0f} s (total {time.time() - t0:.0f} s)", flush=True)


def step(season: int, week: int, part: str, what: list[str], stats: str | None) -> None:
    folder(season, week, part)
    every = tuple(EW.GRID) if part == "props" else ("tds",)
    stats = tuple(stats.split(",")) if stats else every
    EC, SL, W = point(season, week, part, stats)
    if what[0] == "arms":
        assert os.environ.get("ENGINE_B_VERSION") == "B-1.2", "set ENGINE_B_VERSION=B-1.2"
        if what[1] == "TabICLv2":
            from nflbet.propsml import bakeoff as B
            start = B.TabICLDist.__init__

            def one_at_a_time(self, *a, **k):                             # its ensemble's members together need more than 14 GB on the large stats
                start(self, *a, **k)
                self.model.batch_size = 1
            B.TabICLDist.__init__ = one_at_a_time
        sys.argv = ["edge_slow.py", "arms", "2026", what[1], ",".join(stats)]
        SL.arms("2026", what[1])
    elif what[0] == "blends":
        import xgboost
        assert xgboost.__version__ == "3.4.1", f"xgboost {xgboost.__version__}: the blends' XGBoost parts differ between versions"
        SL.blends("2026")
    else:
        {"tabpfn": tabpfn, "tft": tft}[what[0]](SL, season, week)


def run_all(season: int, week: int, stats: str | None = None) -> None:
    for what in STEPS:
        for part in PARTS:
            old = {"PYTHONPATH": f"{EW.XGB341}:{ROOT / 'src'}:{ROOT / 'scripts'}"} if what[0] == "blends" else {}
            t0, log = time.time(), CACHE / "edge_week" / f"slow_{season}_w{week:02d}_{part}_{'_'.join(what)}.log"
            env = os.environ | {"ENGINE_B_VERSION": "B-1.2", "OMP_NUM_THREADS": "1" if what[0] == "tft" else "4"} | old
            cmd = [sys.executable, __file__, "step", str(season), str(week), part, *what, *([f"stats={stats}"] if stats and part == "props" else []), *(["--replay"] if EW.REPLAY else [])]
            with open(log, "w") as f:
                code = subprocess.run(cmd, env=env, stdout=f, stderr=subprocess.STDOUT, cwd=ROOT).returncode
            print(f"{part} {' '.join(what)}: {'ok' if code == 0 else f'FAILED ({code}), see {log}'} ({time.time() - t0:.0f} s)", flush=True)
            if code:
                raise SystemExit(1)


def files(season: int, week: int) -> list[Path]:
    return [f for part in PARTS for f in sorted((work(season, week, part) / "2026" / "scores").glob("slow_*.parquet"))]


def gathered(season: int, week: int) -> pl.DataFrame:
    d = pl.concat([pl.read_parquet(f).select("model", *KEY, "p") for f in files(season, week)])
    assert d["p"].is_finite().all() and d["p"].is_between(0, 1).all() and d.unique(["model", *KEY]).height == d.height
    return d


def check(season: int, week: int) -> None:
    old = pl.concat([pl.read_parquet(f).select("model", *KEY, "p") for h in ("edge_audit", "edge_td") for f in (CACHE / h / "2026" / "scores").glob("slow_*.parquet")])
    j = gathered(season, week).join(old, on=["model", *KEY], suffix="_audit").with_columns((pl.col("p") - pl.col("p_audit")).abs().alias("gap"))
    with pl.Config(tbl_rows=200):
        print(j.group_by("model", "market").agg(pl.len(), pl.col("gap").max().alias("largest"), pl.col("gap").mean().alias("mean")).sort("market", "model"))


def save(season: int, week: int) -> None:
    from nflbet.engine import forecast as FO
    from nflbet.engine.data import nflverse as N
    from nflbet.engine.features import facts as F
    assert not EW.REPLAY
    d, home = gathered(season, week), ROOT / "data" / "live" / "model_forecasts" / f"{season}_w{week:02d}"
    n = d.group_by("market").agg(pl.col("model").n_unique(), pl.col("player_id").n_unique().alias("players"))
    assert set(d["model"]) == set(MODELS) and n.height == len(EW.GRID) + 1 and (n["model"] == len(MODELS)).all(), n
    ref = json.loads((home / "manifest.json").read_text())
    base = sorted((ROOT / "data" / "live" / "edge_forward" / home.name).glob("manifest_*.json"))[-1]
    assert json.loads(base.read_text())["sha256"] == ref["from_sha256"], "the week's forecasts were saved again: make these again from the new inputs"
    lines = pl.read_parquet(base.with_name(base.name.replace("manifest_", "chances_").replace(".json", ".parquet"))).select(KEY)
    gone = lines.join(d, on=KEY, how="anti")
    assert gone.height == 0, f"{gone.height} lines of the saved forecast have no slow model"
    made = dt.datetime.fromtimestamp(max(f.stat().st_mtime for f in files(season, week)), dt.timezone.utc)
    kick = {g: FO.kickoff_utc(k) for g, k in F.games(N.read("schedules")).filter(pl.col("game_id").is_in(d["game_id"].unique().to_list())).select("game_id", "kickoff").iter_rows()}
    w = d.with_columns((pl.col("p") * 1000).round(0).cast(pl.UInt16)).pivot(on="model", index=KEY, values="p", aggregate_function=None).select(*KEY, *MODELS).sort(KEY)
    late = sorted(g for g, k in kick.items() if made >= k)
    assert not late or len(late) == len(kick), f"some of the week's games had started, not all: {late}"
    f = home / ("slow_by_model_rebuilt_after_games.parquet" if late else "slow_by_model.parquet")
    assert not f.exists(), f"{f.name} is already saved"
    w.write_parquet(f, compression="zstd", compression_level=19)
    man = {"season": season, "week": week, "from": str(base.relative_to(ROOT)), "from_sha256": ref["from_sha256"], "made_utc": made.isoformat(timespec="seconds"), "saved_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "rebuilt_after_games": bool(late), "unit": "chance of going over the line, in thousandths", "models": list(MODELS), "players": dict(sorted(n.select("market", "players").iter_rows())),
           "rows": w.height, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
    f.with_suffix(".json").write_text(json.dumps(man, indent=1) + "\n")
    print(json.dumps(man, indent=1), f"{f.stat().st_size / 1e6:.2f} MB")


def main() -> int:
    stats = next((x[6:] for x in sys.argv if x.startswith("stats=")), None)
    a = [x for x in sys.argv[1:] if x != "--replay" and not x.startswith("stats=")]
    if len(a) < 3:
        print(__doc__)
        return 2
    what, season, week = a[0], int(a[1]), int(a[2])
    if what == "step":
        step(season, week, a[3], a[4:], stats)
    elif what == "all":
        run_all(season, week, stats)
    else:
        {"check": check, "save": save}[what](season, week)
    return 0


if __name__ == "__main__":
    sys.exit(main())
