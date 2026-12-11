"""Starter-only quarterback list backtest (docs/qb_starter_list_preregistration.md). Frozen B-1.1 count model, 2023 weeks 4-18.

Runs one week at a time as a live forecast does (every fact of the week and later removed, the week's games added as
unplayed team-games, rows only for listed players) with two lists: the full projected list and the list cut to one
quarterback (lowest depth-chart rank on the list). Writes per-row results to --out (default /tmp/qb_starter_rows.parquet);
reads no 2024-2025 table. Needs the 2022-2023 tables in data/cache/engine (nflbet.engine.data.nflverse.ingest).

    python scripts/qb_starter_backtest.py [--out PATH] [--weeks 4-18]
"""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
from __future__ import annotations

import gzip
import hashlib
import json
import pickle
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine_feature_check as FC  # noqa: E402
from nflbet.config import ROOT  # noqa: E402
from nflbet.engine import baselines as BL, forecast as FO  # noqa: E402
from nflbet.engine.challenger import model as M  # noqa: E402
from nflbet.engine.data import nflverse as N, player_week as PW  # noqa: E402
from nflbet.engine.features import build as B, facts as F  # noqa: E402

SEASON = 2023
FLOOR = 1e-9


def starter_trim(act: pl.DataFrame, depth: pl.DataFrame) -> pl.DataFrame:
    """act: (player_id, game_id, team, position) list. depth: (game_id, team, player_id, depth_rank) of listed quarterbacks.
    Each team-game keeps its non-quarterbacks and the quarterback with the lowest depth rank on the list; a team-game with no
    ranked quarterback on the list keeps all its quarterbacks."""
    q = act.filter(pl.col("position") == "QB").join(depth.select("game_id", "team", "player_id", "depth_rank"),
                                                    on=["game_id", "team", "player_id"], how="left")
    keep = []
    for (_, _), g in q.group_by(["game_id", "team"], maintain_order=True):
        ranked = g.filter(pl.col("depth_rank").is_not_null()).sort("depth_rank", "player_id")
        chosen = [ranked["player_id"][0]] if ranked.height else g["player_id"].to_list()
        keep += [(g["game_id"][0], p) for p in chosen]
    kp = pl.DataFrame({"game_id": [a for a, _ in keep], "player_id": [b for _, b in keep]}, schema={"game_id": pl.Utf8, "player_id": pl.Utf8})
    kept = act.filter(pl.col("position") == "QB").join(kp, on=["game_id", "player_id"], how="inner")
    return pl.concat([act.filter(pl.col("position") != "QB"), kept.select(act.columns)], how="vertical_relaxed")


def load_params():
    shas = json.loads((ROOT / "data" / "backtests" / "engine_params_sha256.json").read_text())
    name = "engine_B-1.1_params.pkl.gz"
    path = ROOT / "data" / "backtests" / name
    assert hashlib.sha256(path.read_bytes()).hexdigest() == shas[name], "B-1.1 parameters do not hash as recorded"
    with gzip.open(path, "rb") as f:
        return pickle.load(f)["P"]


def arm_scores(P, rows: pl.DataFrame) -> pl.DataFrame:
    """Per quarterback row: forecast mean and the pmf (all positions passed so active_share sees the whole list)."""
    pmf = M.count_pmf(P, rows, "attempts")
    k = np.arange(pmf.shape[1])
    out = rows.select("game_id", "team", "player_id", "position", "p_n_w3", "p_attempts_w3").with_columns(
        pl.Series("mean", (pmf * k).sum(axis=1)))
    return out, pmf


def main() -> int:
    a = sys.argv[1:]
    out_path = Path(a[a.index("--out") + 1]) if "--out" in a else Path("/tmp/qb_starter_rows.parquet")
    lo, hi = (4, 18)
    if "--weeks" in a:
        lo, hi = (int(x) for x in a[a.index("--weeks") + 1].split("-"))
    P = load_params()
    raw = FC.load([SEASON - 1, SEASON])
    players = N.read("players")
    sched = N.read("schedules")
    games_ = F.games(sched)
    full_pw, _ = PW.build(raw["stats"], raw["snaps"], players)
    y_all = full_pw.select("game_id", "player_id", pl.col("attempts").alias("y"))
    inj = (N.read("injuries", [SEASON]).filter(pl.col("report_status").is_in(["Out", "Doubtful"]))
           .select(pl.col("gsis_id").alias("player_id"), pl.col("week").cast(pl.Int64)).drop_nulls().unique())
    results = []
    for W in range(lo, hi + 1):
        later = games_.filter((pl.col("season") == SEASON) & (pl.col("week") >= W))["game_id"].to_list()
        stats = raw["stats"].filter(~((pl.col("season") == SEASON) & (pl.col("week") >= W)))
        snaps = raw["snaps"].filter(~((pl.col("season") == SEASON) & (pl.col("week") >= W)))
        pbp = raw["pbp"].filter(~pl.col("game_id").is_in(later))
        sched_cut = sched.filter(~pl.col("game_id").is_in(later))
        pw, _ = PW.build(stats, snaps, players)
        tg = F.team_game(stats, pbp, games_, F.scores(sched_cut)).with_columns(pl.lit(True).alias("played"))
        assert tg.filter((pl.col("season") == SEASON) & (pl.col("week") >= W)).height == 0, "a later game leaked into the history"
        targets = FO.target_games(games_, SEASON, W)
        tg_all = pl.concat([tg, targets], how="diagonal_relaxed")
        absent = {g: set(inj.filter(pl.col("week") == W)["player_id"].to_list()) for g in targets["game_id"].unique().to_list()}
        act_proj = FO.projected_active(raw["rosters"].filter(pl.col("season") == SEASON), absent, targets, {})
        dr = F.depth_rank(raw["depth_weekly"], None, tg_all)
        act_start = starter_trim(act_proj, dr)
        hist_active = F.active(raw["rosters"], tg)
        res = {}
        for arm, lst in (("full", act_proj), ("start", act_start)):
            feats = B.build(pw, tg_all, None, pl.concat([hist_active, lst], how="diagonal_relaxed"), dr)
            rows = feats.filter(pl.col("game_id").is_in(targets["game_id"].unique().to_list())).sort("game_id", "team", "player_id")
            assert rows.height == lst.height and not rows["played"].any()
            res[arm] = (rows, *arm_scores(P, rows))
        rows_f, sc_f, pmf_f = res["full"]
        rows_s, sc_s, pmf_s = res["start"]
        el = BL.eligible(rows_f, "pass_att").to_numpy()
        act_f = rows_f.select("game_id", "team", "player_id")
        # active_share of each full-arm row, for the subgroup report
        from nflbet.engine.challenger import design as D
        acts = D.active_share(rows_f, "attempts")
        f = (sc_f.with_columns(pl.Series("eligible", el), pl.Series("act_full", acts),
                               pl.Series("rank", rows_f["depth_rank"].to_numpy()))
             .with_columns(pl.Series("pmf_full_idx", np.arange(rows_f.height))))
        s = sc_s.select("game_id", "player_id", pl.col("mean").alias("mean_start")).with_columns(pl.Series("pmf_start_idx", np.arange(rows_s.height)))
        j = f.filter(pl.col("position") == "QB").join(s, on=["game_id", "player_id"], how="inner").join(y_all, on=["game_id", "player_id"], how="left")
        j = j.with_columns(pl.col("y").fill_null(0).cast(pl.Int64), pl.lit(W).alias("week"))
        ys = j["y"].to_numpy()
        kmax = pmf_f.shape[1] - 1
        lf = np.log(np.maximum(pmf_f[j["pmf_full_idx"].to_numpy(), np.minimum(ys, kmax)], FLOOR))
        ls = np.log(np.maximum(pmf_s[j["pmf_start_idx"].to_numpy(), np.minimum(ys, kmax)], FLOOR))
        n_changed = rows_f.group_by("game_id", "team").agg((pl.col("position") == "QB").sum().alias("n_qb"))
        j = (j.with_columns(pl.Series("logp_full", lf), pl.Series("logp_start", ls)).drop("pmf_full_idx", "pmf_start_idx")
             .join(n_changed, on=["game_id", "team"], how="left"))
        results.append(j)
        print(f"week {W}: {j.height} quarterback rows in both arms", flush=True)
    out = pl.concat(results)
    out.write_parquet(out_path)
    print(f"wrote {out_path} ({out.height} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
