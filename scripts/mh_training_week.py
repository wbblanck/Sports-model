"""The retrained Market Hawk models' own line for each player prop of a coming week, for the dashboard's All models page (docs/mh_training.md).
Forecasts only: no price is read and no side is chosen, and no paper record reads them. The first versions the records use stay as they are.

Run after edge_week.py inputs, prepare and frame for the same week (their files are read, never changed), before the week's first kickoff:
    python scripts/mh_training_week.py weather 2026 17 [hours.json]      the week's game columns: recorded weather for past games, a forecast for coming ones
    python scripts/mh_training_week.py quick 2026 17        the 34 quick models (xgboost 3.4.1)
    PYTHONPATH=<xgboost 3.5.0>:src:scripts python scripts/mh_training_week.py quick35 2026 17
    python scripts/mh_training_week.py tabpfn 2026 17       tabpfn_v2, a part per prop type
    python scripts/mh_training_week.py tft 2026 17          tft_v1, five seeds a prop type
    python scripts/mh_training_week.py save 2026 17 <by_model.parquet>     retrained.parquet and retrained.json beside the week's forecasts.parquet

The chances of past seasons, which set each model's spread, come from data/cache/mh_training and data/cache/allmodels (copies are kept with the project's files).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("TABPFN_ALLOW_CPU_LARGE_DATASET", "true")

import numpy as np
import polars as pl

import mh_training as T
import mh_training_slow as SL
from nflbet.config import ROOT

GRID = {"long_rec": (0, 90), "long_rush": (0, 80), "long_cmp": (0, 90)}      # the other props use edge_week.GRID
AVERAGE = "average of every quick model"


def home(season: int, week: int):
    return ROOT / "data" / "cache" / "edge_week" / f"{season}_w{week:02d}"


def patch(season: int, week: int):
    """Point the training code at the week's files, in this process only."""
    W = home(season, week)
    T.FRAME, T.INPUTS, T.HERE = W / "frame.parquet", W / "mh_training_inputs.parquet", W / "mh_training"
    T.HERE.mkdir(exist_ok=True)
    return W


# ------------------------------------------------------------------------------------------ weather

def open_meteo(lat: float, lon: float, kick: dt.datetime) -> tuple[float, float, float] | None:
    """Mean wind (mph), mean temperature (F) and rain or snow (mm) from the kickoff hour through three hours later, as Market Hawk reads a forecast."""
    import urllib.parse
    import urllib.request
    a = kick.replace(minute=0)
    q = urllib.parse.urlencode({"latitude": lat, "longitude": lon, "hourly": "wind_speed_10m,temperature_2m,precipitation", "wind_speed_unit": "mph", "temperature_unit": "fahrenheit",
                                "timezone": "UTC", "start_hour": f"{a:%Y-%m-%dT%H:%M}", "end_hour": f"{a + dt.timedelta(hours=3):%Y-%m-%dT%H:%M}"})
    try:
        with urllib.request.urlopen(f"https://api.open-meteo.com/v1/forecast?{q}", timeout=20) as r:
            h = json.load(r)["hourly"]
    except Exception as e:  # noqa: BLE001 - named in the record, and the next source is used
        print("Open-Meteo:", type(e).__name__, getattr(e, "code", ""))
        return None
    v = [h[c] for c in ("wind_speed_10m", "temperature_2m", "precipitation")]
    return None if any(x is None for c in v for x in c) else (float(np.mean(v[0])), float(np.mean(v[1])), float(sum(v[2])))


def usual(g: pl.DataFrame, stadium: str, month: int, sched: pl.DataFrame) -> dict:
    """What that stadium's games of that month averaged since 2010."""
    ids = sched.filter(pl.col("stadium_id") == stadium, pl.col("gameday").str.slice(5, 2).cast(pl.Int64) == month)["game_id"].implode()
    d = g.filter(pl.col("game_id").is_in(ids), pl.col("wx_outdoor") == 1, pl.col("wx_wind").is_not_null(), pl.col("wx_cold").is_not_null())
    assert d.height >= 5, f"{stadium}: only {d.height} games to average"
    return {c: float(d[c].mean()) for c in ("wx_wind", "wx_wind_10", "wx_cold")}


def weather(season: int, week: int, given: str | None = None) -> None:
    """given: a file of Open-Meteo's hours read elsewhere, {game: [wind mph, temperature F, rain or snow mm]}, four hours each from the kickoff hour."""
    import csv

    from nflbet.engine.data import nflverse as N
    from nflbet.sources.weather import kickoff_utc
    W = patch(season, week)
    g = pl.read_parquet(W / "mh_game_inputs.parquet")
    text = pl.concat([pl.read_parquet(f, columns=["game_id", "weather"]).drop_nulls().unique("game_id") for f in sorted((N.DIR / "pbp").glob("*.parquet"))])
    g = T.fill_weather(g, text).with_columns(pl.col("wx_wind", "wx_cold", "wx_precip").cast(pl.Float64).fill_nan(None))
    sched = N.read("schedules")
    where = {r["stadium_id"]: r for r in csv.DictReader(open(ROOT / "data" / "weather" / "stadiums.csv"))}
    seen = {r["game_id"]: r for r in csv.DictReader(open(ROOT / "data" / "live" / "windrain" / f"records_{season}.csv")) if r["wind_mph"] and r["precip_mm"]}       # rows are in time order: the newest stays
    hours = json.loads(open(given).read()) if given else {}
    assert all(len(v) == 3 and all(len(c) == 4 for c in v) for v in hours.values())
    now, rows, log, blocked = dt.datetime.now(dt.timezone.utc), [], {}, False
    ahead = g.filter(pl.col("season") == season, pl.col("game_week") == week, pl.col("wx_outdoor") == 1)["game_id"].to_list()
    for r in sched.filter(pl.col("game_id").is_in(ahead)).iter_rows(named=True):
        gid, s = r["game_id"], where[r["stadium_id"]]
        f = (float(np.mean(hours[gid][0])), float(np.mean(hours[gid][1])), float(sum(hours[gid][2]))) if gid in hours else None if blocked else open_meteo(float(s["lat"]), float(s["lon"]), kickoff_utc(r["gameday"], r["gametime"]))
        blocked = f is None
        u = usual(g, r["stadium_id"], int(r["gameday"][5:7]), sched)
        if f:
            v, src = {"wx_wind": f[0], "wx_wind_10": max(f[0] - 10, 0), "wx_cold": max(40 - f[1], 0), "wx_precip": float(f[2] >= 1)}, "Open-Meteo forecast"
        elif gid in seen:
            w = float(seen[gid]["wind_mph"])
            v, src = u | {"wx_wind": w, "wx_wind_10": max(w - 10, 0), "wx_precip": float(float(seen[gid]["precip_mm"]) >= 1)}, f"wind and rain forecast saved {seen[gid]['run_utc']}, usual cold"
        else:
            v, src = u | {"wx_precip": 0.0}, "usual for the stadium and month, dry"
        rows.append({"game_id": gid} | v)
        log[gid] = {k: round(x, 2) for k, x in v.items()} | {"from": src}
    f = pl.DataFrame(rows)
    g = g.join(f, on="game_id", how="left", suffix="_f", maintain_order="left").with_columns([pl.coalesce(f"{c}_f", c).alias(c) for c in f.columns[1:]]).drop([f"{c}_f" for c in f.columns[1:]])
    assert g.filter(pl.col("game_id").is_in(ahead)).select(f.columns).null_count().sum_horizontal().item() == 0
    g.write_parquet(T.INPUTS)
    (W / "mh_training_weather.json").write_text(json.dumps({"made_utc": now.isoformat(timespec="seconds"), "games": log}, indent=1) + "\n")
    print(json.dumps(log, indent=1))


# ------------------------------------------------------------------------------------------ forecasts

def quick_one(job: tuple) -> str:
    season, week, market, which = job
    patch(season, week)
    return T.forecast_one((market, season, "week", which))


def quick(season: int, week: int, which: str) -> None:
    import xgboost
    assert xgboost.__version__ == ("3.5.0" if which == "35" else "3.4.1"), xgboost.__version__       # the version each was tested with
    t0 = time.time()
    with get_context("spawn").Pool(int(os.environ.get("WORKERS", 4))) as p:
        for f in p.imap_unordered(quick_one, [(season, week, m, which) for m in T.HEAVY], chunksize=1):
            print(f"{f} ({time.time() - t0:.0f} s)", flush=True)


def tabpfn(season: int, week: int, markets: tuple) -> None:
    import allmodels_explore as E1
    from allmodels_explore4 import model as regressor
    from nflbet.propsml import arms as P
    patch(season, week)
    set_, df, g = json.loads(T.SETTINGS.read_text()), pl.read_parquet(T.FRAME), pl.read_parquet(T.INPUTS)
    for m in markets:
        t0 = time.time()
        d, y = E1.rows_of(df, m)
        X, s = E1.blocks(d, m, g)["v3"].astype("float32"), d["season"].to_numpy()
        tr, new = np.flatnonzero(s < season), (s == season) & (d["week"].to_numpy() == week)
        ctx = tr[P.context_rows(len(tr))]
        if set_[m].get("tabpfn_v2", {}).get("chosen") == "classifier":
            p = SL.mean_of_classes(SL.classifier().fit(X[ctx], np.minimum(y[ctx], SL.TOP).astype(int)), X[new])
        else:
            r = regressor()
            r.memory_saving_mode = False
            r.fit(X[ctx], y[ctx])
            p = r.predict(X[new])
        np.save(T.HERE / f"tabpfn_{m}.npy", p)
        print(f"tabpfn {m}: {len(p)} rows ({time.time() - t0:.0f} s)", flush=True)


def tft(season: int, week: int) -> None:
    import allmodels_explore as E1
    import allmodels_lib as AM
    import allmodels_tft as TF
    import edge_week as EW
    EW.patch(season, week)                                # the usage history must hold the coming week's players too
    patch(season, week)
    df, g, hist, jobs = pl.read_parquet(T.FRAME), pl.read_parquet(T.INPUTS), TF.history(range(2010, season + 1)), []
    for m in T.HEAVY:
        d, y = E1.rows_of(df, m)
        path = T.HERE / f"tft_{m}.npz"
        seq, mask = TF.sequences(hist.with_columns(stat=TF.stat_column(m)), d)
        keep = (d["season"].to_numpy() < season) | (d["week"].to_numpy() == week)                     # of this season only the coming week is asked for
        np.savez(path, static=E1.blocks(d, m, g)["all"].astype(np.float32)[keep], seq=seq[keep], mask=mask[keep], y=y.astype(np.float32)[keep], season=d["season"].to_numpy()[keep])
        jobs += [(m, season, k, str(path), m not in AM.YARDS and m not in SL.LONGEST) for k in range(SL.SEEDS) if not (T.HERE / f"tft_{m}_{k}.npy").exists()]
    t0 = time.time()
    with ProcessPoolExecutor(int(os.environ.get("WORKERS", 4)), mp_context=get_context("spawn"), initializer=TF.init) as ex:
        for (m, _, k, *_), pred, epochs, secs in ex.map(TF.job, jobs):
            np.save(T.HERE / f"tft_{m}_{k}.npy", pred)
            print(f"tft {m} seed {k}: {epochs} epochs, {secs:.0f} s (total {time.time() - t0:.0f} s)", flush=True)


# ------------------------------------------------------------------------------------------ the page's file

def chances(season: int, week: int, market: str, lines: list[float], slow_too: bool, here=None) -> pl.DataFrame:
    """Each model's chance of going over each line, for the coming week's players. Spread and level from the seasons before, as in the test."""
    import allmodels_lib as AM
    import mh_training_eval as V
    from mh_training_prices import over
    W, past = home(season, week), V.new_forecasts(market, season - 1)
    made = here or W / "mh_training"                                       # depth_fix_week.py keeps its own forecasts
    a, b = pl.read_parquet(made / "week" / f"{market}_{season}.parquet"), pl.read_parquet(made / "week" / f"{market}_{season}_35.parquet")
    raw = ["player_id", "game_id", "season", "week", "position", "outcome", *[c for c in a.columns if c in V.MODELS], "xgb_v3_huber_35"]
    now = a.join(b.select(*V.KEY, "xgb_v3_huber_35"), on=V.KEY, how="left", maintain_order="left").select(raw)
    d = T.finish(pl.concat([past.select(raw), now]))
    s, y = d["season"].to_numpy(), d["outcome"].to_numpy()
    old, new = s < season, (s == season) & (d["week"].to_numpy() == week)
    set_ = json.loads(T.SETTINGS.read_text())[market]
    level = set_.get("level", {}).get("chosen") == "level"
    mine, slow = {n: d[n].to_numpy()[new] for n in V.MODELS}, {}
    if slow_too:
        slow = SL.forecasts(market, d.filter(old), True)
        mine["tabpfn_v2"] = np.load(W / "mh_training" / f"tabpfn_{market}.npy")
        mine["tft_v1"] = np.mean([np.load(W / "mh_training" / f"tft_{market}_{k}.npy") for k in range(SL.SEEDS)], axis=0)
        mine |= {n: np.mean([mine[p] for p in parts], axis=0) for n, parts in SL.BLENDS.items()}
    keys, out = d.filter(new).select("game_id", "player_id"), []
    for n in mine:
        f, g = (d[n].to_numpy()[old] if n in V.MODELS else slow[n]), mine[n]
        assert len(g) == keys.height and np.isfinite(g).all() and np.isfinite(f).all(), (market, n)
        if level and not (n == "tft_v1" and market not in SL.LONGEST):                                  # tft_v1 keeps its old version there
            i, k = T.straighten(f, y[old])
            f, g = np.maximum(i + k * f, 1e-3), np.maximum(i + k * g, 1e-3)
        w = AM.fit_wrapper(market, f, y[old])
        for x in lines:
            out.append(keys.with_columns(pl.lit(market).alias("market"), pl.lit(n).alias("model"), pl.lit(x).alias("line"), pl.Series("p", over(market, w, g, np.full(len(g), x)))))
    return pl.concat(out)


def save(season: int, week: int, by_model: str) -> None:
    """The page's file: the retrained models' lines (the 8 slow ones once every one of their files is there), and the average of every quick model with the 35 quick ones replaced (the 11 others from by_model)."""
    import edge_week as EW
    import mh_training_eval as V
    import nflreadpy as nr
    from model_forecasts import HOME, KEY, WHO, own_line
    out_dir, W = HOME / f"{season}_w{week:02d}", home(season, week)
    src = json.loads((out_dir / "manifest.json").read_text())
    span = lambda m: [0.5] if m == "tds" else [x + 0.5 for x in range(*(GRID | EW.GRID)[m])]
    slow_too = all((W / "mh_training" / f).exists() for m in T.HEAVY for f in (f"tabpfn_{m}.npy", *(f"tft_{m}_{k}.npy" for k in range(SL.SEEDS))))
    print("with" if slow_too else "without", "the 8 slow models")
    d = pl.concat([chances(season, week, m, span(m), slow_too) for m in T.HEAVY]).select(*KEY, "p", "model")
    rest = pl.read_parquet(by_model).select(d.columns).filter(~pl.col("model").is_in(V.MODELS), ~pl.col("model").str.starts_with("T-props")).cast({"p": pl.Float64})
    avg = EW.average(pl.concat([d.filter(pl.col("model").is_in(V.MODELS)), rest])).select(*KEY, pl.col("p_average").alias("p"), pl.lit(AVERAGE).alias("model"))
    out = own_line(pl.concat([d, avg]))
    assert out.height == out.unique(WHO).height
    old = pl.read_parquet(out_dir / "forecasts.parquet")
    for m in old["market"].unique():                       # one page, one list of players
        a, b = (set(x.filter(pl.col("market") == m)["player_id"]) for x in (old, out))
        assert a == b, f"{m}: the two files differ by {len(a ^ b)} players"
    ro = (nr.load_rosters_weekly([season]).filter(pl.col("week") < week, pl.col("gsis_id").is_not_null()).sort("week").group_by("gsis_id").agg(pl.col("full_name").last(), pl.col("team").last())
          .rename({"gsis_id": "player_id", "full_name": "player_name"}))
    out = out.join(ro, on="player_id", how="left").with_columns(pl.col("value").round(3).cast(pl.Float32))
    away = out.filter(pl.col("player_name").is_null() | ~pl.struct("game_id", "team").map_elements(lambda r: r["team"] in r["game_id"].split("_")[2:], return_dtype=pl.Boolean))["player_id"].unique().to_list()
    assert not away, f"no name, or last team not in the game: {away}"
    f, wx = out_dir / "retrained.parquet", json.loads((W / "mh_training_weather.json").read_text())
    out.write_parquet(f, compression="zstd", compression_level=19)
    (out_dir / "retrained.json").write_text(json.dumps({"season": season, "week": week, "saved_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "injuries": json.loads((W / "info.json").read_text())["injury_file"],
                                                        "beside": src["sha256"], "models": sorted(d["model"].unique().to_list()), "average_of": len(V.MODELS) + rest["model"].n_unique(), "weather": wx["games"], "rows": out.height,
                                                        "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}, indent=1) + "\n")
    print(out.group_by("market", "where").len().sort("market", "where"), out.height, f"{f.stat().st_size / 1e3:.0f} KB")


def main() -> int:
    if len(sys.argv) < 4:
        print(__doc__)
        return 2
    what, season, week, rest = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4:]
    {"weather": lambda: weather(season, week, *rest), "quick": lambda: quick(season, week, "all"), "quick35": lambda: quick(season, week, "35"),
     "tabpfn": lambda: tabpfn(season, week, tuple(rest) or T.HEAVY), "tft": lambda: tft(season, week), "save": lambda: save(season, week, rest[0])}[what]()
    return 0


if __name__ == "__main__":
    sys.exit(main())
