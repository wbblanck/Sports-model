"""After-the-run checks for the TabFM props test (docs/props_tabfm_preregistration.md, amendment 3). Not part of the test.

1. The recorded baseline and engine row scores average to the means recorded by the 2026-12-22 all-models run.
2. Engine B-1.1 reads inputs built from who played. Engine B-1.2 does not. This sets TabFM beside B-1.2 on the same rows,
   in the six markets where the test compared TabFM with B-1.1. Added after the results were seen: descriptive, no verdict.

    PYTHONPATH=src:scripts python scripts/props_tabfm_check.py
"""
from __future__ import annotations

import json
import os

os.environ["ENGINE_B_VERSION"] = "B-1.2"

import numpy as np
import polars as pl

import engine_b_events_explore as EV
import engine_b_tune as T
import engine_test_s_b as SB
import props_tabfm as PT
from nflbet.engine import baselines as BL
from nflbet.engine import scoring as S
from nflbet.engine.challenger import joint as J
from nflbet.engine.challenger import model as M

OUT = PT.BT / "props_tabfm_b12_check.json"
SINGLE = ("rush_att", "rush_yds", "rec", "rec_yds")
COMBO = ("pass_rush_yds", "rush_rec_yds")


def recorded_means() -> dict:
    d = pl.concat([pl.read_parquet(p) for p in sorted(PT.OTHER.glob("*.parquet"))])
    tests = json.loads((PT.BT / "props_all_models_test.json").read_text())["tests"]
    out = {}
    for m in PT.MARKETS:
        for against, model in (("baseline", "baseline"), ("live engine", PT.engine_of(m))):
            if model is None:
                continue
            # a recorded test averages its comparator over the tested model's rows: take the widest such test
            x = max((x for x in tests.values() if (x["market"], x["against"]) == (m, against)), key=lambda x: x["rows"])
            keys = d.filter((pl.col("market") == m) & (pl.col("model") == x["model"])).select("player_id", "game_id")
            g = keys.join(d.filter((pl.col("market") == m) & (pl.col("model") == model)), on=["player_id", "game_id"])
            assert g.height == x["rows"] and abs(g["score"].mean() - x["other"]) < 1e-9, f"{m} {model}: {g.height} {g['score'].mean()} vs {x['rows']} {x['other']}"
            out[f"{m}|{against}"] = {"model": model, "rows": x["rows"], "mean": x["other"]}
    return out


def main() -> int:
    assert M.VERSION == "B-1.2"
    matched = recorded_means()
    P = EV.load_params("B-1.2")
    df = T.load(PT.ERAS["confirm"])
    masks = T.masks(df)
    runs, _ = J.simulate(P, P["rho"], df, masks, SB.SIMS, np.random.default_rng(SB.SEED))
    combo = pl.read_csv(PT.BT / "engine_test_new2_rows.csv.gz").filter(pl.col("model") == "B-1.2")
    out = {}
    for m in SINGLE + COMBO:
        z = np.load(PT.CACHE / "confirm" / f"scores_{m}.npz")
        if m in SINGLE:
            d = df.filter(pl.Series(masks[m]))
            y = d[BL.MARKETS[m][0]].fill_null(0).to_numpy().astype(float)
            b12 = d.select("player_id", "game_id").with_columns(pl.Series("b12", S.crps_samples(runs[m], y)))
        else:
            b12 = combo.filter(pl.col("market") == m).select("player_id", "game_id", pl.col("engine_score").alias("b12"))
        key = pl.DataFrame({"player_id": z["player"], "game_id": z["game"]})
        j = key.join(b12, on=["player_id", "game_id"], how="left", maintain_order="left")
        assert j.height == key.height and j["b12"].null_count() == 0, f"{m}: a row Engine B-1.2 did not score"
        v = j["b12"].to_numpy()
        b = PT.boot(z["tabfm"] - v, z["week"])
        out[m] = {"rows": int(len(v)), "tabfm": float(z["tabfm"].mean()), "b12": float(v.mean()), "b11": float(z["engine"].mean()),
                  "tabfm_minus_b12": b["mean"], "lo": b["lo"], "hi": b["hi"]}
        print(m, {k: round(x, 4) for k, x in out[m].items()}, flush=True)
    OUT.write_text(json.dumps({"recorded_means_matched": matched, "tabfm_vs_b12": out}, indent=1) + "\n")
    print(len(matched), "recorded means matched")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
