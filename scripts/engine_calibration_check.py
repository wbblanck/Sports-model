"""Does Engine B-1.1's mean forecast spread out more than outcomes do? (docs/engine_calibration_check_preregistration.md)

    python scripts/engine_calibration_check.py        # exploration on the TUNE seasons 2022-2023 only; no verdict, no test

Frozen parameters of the engine version in the code tree (B-1.1 on main; B-1.2 on branch claude/project-thread-yi59u6, run from a
checkout of it with this script and src/nflbet/props/recalibrate.py copied in), hash-checked; simulated marginals for the Test S
sample of 2022-2023, mean of the runs as the forecast. Nothing after 2023 is loaded.
Writes data/backtests/engine_calibration_check_<version>.json and docs/engine_calibration_check_<version>.md.
Lives in scripts/ and imports the research recalibration helper; the engine package itself imports nothing from it."""
from __future__ import annotations

import gzip
import hashlib
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import polars as pl

from nflbet import config
from nflbet.props import recalibrate as R

TUNE, SIMS, SEED = (2022, 2023), 1000, 7
MIN_REL_GAIN, MAX_SLOPE = 0.01, 0.95          # the registered decision rule
ROOT = config.ROOT


def summarize(d: pl.DataFrame, seasons=TUNE) -> dict:
    """`d`: rows of one market with `season`, `position`, `pred` (mean forecast), `actual`. Pooled slope and intercept of actual on pred,
    and the two-fold (fit one season, score the other) change in squared error from a per-position linear recalibration."""
    p, y = d["pred"].to_numpy().astype(float), d["actual"].to_numpy().astype(float)
    slope, intercept = np.polyfit(p, y, 1)
    z = d.rename({"position": "pos", "pred": "proj"})
    folds, base_total, new_total = [], 0.0, 0.0
    for a, b in ((seasons[0], seasons[1]), (seasons[1], seasons[0])):
        tr, te = z.filter(pl.col("season") == a), z.filter(pl.col("season") == b)
        adj = R.apply_linear(te, R.fit_linear(tr))
        yt, pt = te["actual"].to_numpy().astype(float), te["proj"].to_numpy().astype(float)
        base, new = float(np.sum((pt - yt) ** 2)), float(np.sum((adj - yt) ** 2))
        folds.append((new - base) / len(yt))
        base_total, new_total = base_total + base, new_total + new
    mse = base_total / len(y)
    rel = (base_total - new_total) / base_total
    terc = np.digitize(p, np.quantile(p, [1 / 3, 2 / 3]))
    return {"n": len(y), "mean_actual": float(y.mean()), "mean_pred": float(p.mean()), "slope": float(slope),
            "intercept": float(intercept), "mse": float(mse), "cv_rel_gain": float(rel),
            "cv_fold_change": folds, "terciles_pred_actual": [[float(p[terc == i].mean()), float(y[terc == i].mean())] for i in range(3)],
            "flag": bool(rel >= MIN_REL_GAIN and all(f < 0 for f in folds) and slope < MAX_SLOPE)}


def load_params() -> dict:
    from nflbet.engine.challenger import model as M

    name = f"engine_{M.VERSION}_params.pkl.gz"
    shas = json.loads((ROOT / "data" / "backtests" / "engine_params_sha256.json").read_text())
    path = ROOT / "data" / "backtests" / name
    if name not in shas or not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != shas[name]:
        sys.exit(f"REFUSED: {name} does not hash as recorded")
    with gzip.open(path, "rb") as f:
        return pickle.load(f)["P"]          # the repo's own committed file, hash-checked above


def tune_frame(list_share: bool = False) -> pl.DataFrame:
    """Features and outcomes of the tune seasons, rebuilt in memory from raw data of 2010-2023 only. B-1.2 (`list_share`) reads
    the list-share table its own script builds (scripts/engine_b12_features.py, branch claude/project-thread-yi59u6)."""
    sys.path.insert(0, str(ROOT / "scripts"))
    import engine_feature_check as C
    from nflbet.engine.data import nflverse as N, player_week as PW
    from nflbet.engine.features import facts as F

    seasons = list(range(2010, TUNE[1] + 1))
    if list_share:
        import engine_b12_features as B12
        base = B12.build(seasons)
    else:
        base, _ = C.features(C.load(seasons), N.read("players"), F.games(N.read("schedules")))
    feats = base.filter(pl.col("season").is_in(list(TUNE)))
    outcomes = ["attempts", "completions", "passing_yards", "carries", "rushing_yards", "targets", "receptions", "receiving_yards"]
    pw, _ = PW.build(N.read("player_stats", list(TUNE)), N.read("snap_counts", list(TUNE)), N.read("players"))
    df = feats.join(pw.select("player_id", "game_id", *outcomes), on=["player_id", "game_id"], how="left")
    return df.with_columns([pl.col(c).fill_null(0) for c in outcomes])


def main() -> None:
    from nflbet.engine import baselines as BL
    from nflbet.engine.challenger import model as M

    P, frame = load_params(), tune_frame(bool(getattr(M, "LIST_SHARE", False)))
    out_json = ROOT / "data" / "backtests" / f"engine_calibration_check_{M.VERSION}.json"
    out_md = ROOT / "docs" / f"engine_calibration_check_{M.VERSION}.md"
    assert set(frame["season"].unique().to_list()) <= set(TUNE)
    res = {}
    for i, (market, (ycol, _, _)) in enumerate(BL.MARKETS.items()):
        keep = (M.sample(frame, market) if hasattr(M, "sample")           # B-1.2: eligible, played and on the list, weeks 2-18
                else BL.eligible(frame, market).to_numpy() & frame["played"].to_numpy())
        rows = frame.filter(pl.Series(keep))
        x = M.simulate(P, rows, market, SIMS, np.random.default_rng([SEED, i]))
        d = rows.select("season", "position", pl.col(ycol).cast(pl.Float64).alias("actual")).with_columns(
            pl.Series("pred", x.mean(axis=1).astype(float)))
        res[market] = summarize(d)
    out_json.write_text(json.dumps({"tune": TUNE, "sims": SIMS, "engine": M.VERSION, "markets": res}, indent=1))
    L = [f"# Engine {M.VERSION} mean-forecast calibration on the tune seasons {TUNE[0]}-{TUNE[1]} (exploration)", "",
         "Pre-registration: docs/engine_calibration_check_preregistration.md. No verdict, no test. Flag = cross-validated relative gain >= "
         f"{MIN_REL_GAIN:.0%} in both folds and pooled slope < {MAX_SLOPE}.", "",
         "| Market | Rows | Mean actual | Mean forecast | Slope | CV relative gain | Flag |", "|---|---|---|---|---|---|---|"]
    for m, r in res.items():
        L.append(f"| {m} | {r['n']:,} | {r['mean_actual']:.3f} | {r['mean_pred']:.3f} | {r['slope']:.3f} | {r['cv_rel_gain']:+.2%} | "
                 f"{'**yes**' if r['flag'] else 'no'} |")
    out_md.write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
