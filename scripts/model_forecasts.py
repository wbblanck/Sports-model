"""Every quick model's own line for each player prop of a week, for the dashboard's All models page. Forecasts only: no price is read and no side is chosen.

A model's own line is where it gives the over and the under the same chance, read off the chances edge_week.py made at every half-point line and drawn
straight between two neighboring lines. Passing touchdowns and interceptions are too few for that, so there it is the chance of 2 or more and of 1 or more. Nothing is run again. The file is refused unless averaging the chances gives back the committed average exactly.

    python scripts/model_forecasts.py 2026 16                     the chances still in this machine's cache (after edge_week.py save)
    python scripts/model_forecasts.py 2026 16 by_model.parquet    a saved copy of them

Writes data/live/model_forecasts/<season>_w<week>/forecasts.parquet and manifest.json."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
HOME = ROOT / "data" / "live" / "model_forecasts"
KEY = ["market", "game_id", "player_id", "line"]
WHO = ["market", "game_id", "player_id", "model"]
CHANCE = {"pass_td": 1.5, "pass_int": 0.5, "tds": 0.5}


def own_line(d: pl.DataFrame) -> pl.DataFrame:
    """One row a model, player and stat. `where`: "" when the line lies inside the lines asked about, "low" when even the lowest is likelier under
    (value is then that lowest line), "high" when even the highest is likelier over, "chance" when value is the chance of going over CHANCE's line."""
    fixed = pl.concat([d.filter(pl.col("market") == m, pl.col("line") == x) for m, x in CHANCE.items()]).select(*WHO, pl.col("p").cast(pl.Float64).alias("value"), pl.lit("chance").alias("where"))
    d = d.filter(~pl.col("market").is_in(list(CHANCE)))
    d = d.sort(*WHO, "line").with_columns(pl.col("p").cast(pl.Float64))
    nxt = d.with_columns(pl.col("line").shift(-1).over(WHO).alias("l2"), pl.col("p").shift(-1).over(WHO).alias("p2"))
    mid = (nxt.filter(pl.col("p") >= 0.5, pl.col("p2") < 0.5).group_by(WHO).agg(pl.all().sort_by("line").first())
           .select(*WHO, (pl.col("line") + (pl.col("p") - 0.5) / (pl.col("p") - pl.col("p2")) * (pl.col("l2") - pl.col("line"))).alias("value"), pl.lit("").alias("where")))
    end = d.group_by(WHO).agg(pl.col("line").first().alias("lo"), pl.col("p").first().alias("plo"), pl.col("line").last().alias("hi"), pl.col("p").last().alias("phi"))
    low = end.filter(pl.col("plo") < 0.5).select(*WHO, pl.col("lo").alias("value"), pl.lit("low").alias("where"))
    high = end.filter(pl.col("phi") >= 0.5).select(*WHO, pl.col("hi").alias("value"), pl.lit("high").alias("where"))
    return pl.concat([mid.join(pl.concat([low, high]), on=WHO, how="anti"), low, high, fixed]).sort(WHO)


def main() -> None:
    import edge_week as EW
    import nflreadpy as nr
    season, week = int(sys.argv[1]), int(sys.argv[2])
    src = sorted((ROOT / "data" / "live" / "edge_forward" / f"{season}_w{week:02d}").glob("manifest_*.json"))[-1]
    man = json.loads(src.read_text())
    saved = pl.read_parquet(src.with_name(src.name.replace("manifest_", "chances_").replace(".json", ".parquet")))
    d = pl.read_parquet(sys.argv[3]) if len(sys.argv) > 3 else EW.gathered(season, week)
    d = d.join(saved.select(KEY), on=KEY, how="semi")
    back = saved.join(EW.average(d).with_columns(pl.col("p_average").cast(pl.Float32).alias("again")).drop("models", "p_average"), on=KEY, how="left")
    assert back.filter(pl.col("p_average").is_not_null())["again"].equals(back.filter(pl.col("p_average").is_not_null())["p_average"]), "these are not the chances behind the committed average"
    avg = saved.filter(pl.col("p_average").is_not_null()).select(*KEY, pl.col("p_average").alias("p"), pl.lit("average of every quick model").alias("model"))
    out = own_line(pl.concat([d.select(*KEY, "p", "model"), avg.select(*KEY, pl.col("p").cast(d.schema["p"]), "model")]))
    assert out.height == out.unique(WHO).height == d.unique(WHO).height + avg.unique(WHO).height
    ro = (nr.load_rosters_weekly([season]).filter(pl.col("week") < week, pl.col("gsis_id").is_not_null()).sort("week").group_by("gsis_id").agg(pl.col("full_name").last(), pl.col("team").last())
          .rename({"gsis_id": "player_id", "full_name": "player_name"}))
    out = out.join(ro, on="player_id", how="left").with_columns(pl.col("value").round(3).cast(pl.Float32))
    lost = out.filter(pl.col("player_name").is_null())["player_id"].unique().to_list()
    away = out.filter(~pl.struct("game_id", "team").map_elements(lambda r: r["team"] in r["game_id"].split("_")[2:], return_dtype=pl.Boolean))["player_name"].unique().to_list()
    assert not lost and not away, f"no name: {lost}; last team not in the game: {away}"
    home = HOME / f"{season}_w{week:02d}"
    home.mkdir(parents=True, exist_ok=True)
    f = home / "forecasts.parquet"
    out.write_parquet(f, compression="zstd", compression_level=19)
    (home / "manifest.json").write_text(json.dumps({"season": season, "week": week, "saved_utc": man["saved_utc"], "from": f"data/live/edge_forward/{src.parent.name}/{src.name}", "from_sha256": man["sha256"],
                                                    "models": sorted(d["model"].unique().to_list()), "players": out["player_id"].n_unique(), "rows": out.height, "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}, indent=1) + "\n")
    print(out.group_by("market", "where").len().sort("market", "where"), out.height, f"{f.stat().st_size / 1e3:.0f} KB")


if __name__ == "__main__":
    main()
