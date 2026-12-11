"""Tune-season exploration of the volume-share input (docs/volume_share_rebuild.md). Allowed on 2022-2023 only: fit on 2018-2021,
score 2022-2023 on the Test S sample (B-1.1 eligible rows where the player took a snap); no 2024-2025 table is read.

Variants of the list that feeds `active_share` (design.py), for the three volumes (pass attempts, carries, targets):
  L0   the list as B-1.1 built it: every row of the team-game (players who played, plus roster-ACT players who did not)
  L1   the same list, but only the roster-ACT rows count (a live forecast has no rows for who actually played)
  L2   L1 with the quarterbacks cut to one: the lowest depth-chart rank among those on the list
and two feature sets: F0 as B-1.1, F3 without `active_share` and `log_expected`.

    python scripts/volume_share_tune.py [--out PATH]
"""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine_feature_check as FC  # noqa: E402
from nflbet.config import ROOT  # noqa: E402
from nflbet.engine import baselines as BL, scoring as S  # noqa: E402
from nflbet.engine.challenger import counts as C, design as D, model as M  # noqa: E402
from nflbet.engine.data import nflverse as N, player_week as PW  # noqa: E402
from nflbet.engine.features import build as B, facts as F  # noqa: E402

FIT, TUNE = (2018, 2019, 2020, 2021), (2022, 2023)
OUTCOME = {"attempts": "attempts", "carries": "carries", "targets": "targets"}
KMAX = {"attempts": 90, "carries": 60, "targets": 30}
MARKET = {"attempts": "pass_att", "carries": "rush_att", "targets": "rec"}
MODE = {"act": "L0", "drop": False}


def active_share_listed(df: pl.DataFrame, vol: str, only_listed: bool, aligned: bool = False) -> np.ndarray:
    own = df[f"al_{vol}"].to_numpy().astype(float) if aligned else df[f"p_{vol}_w8"].to_numpy().astype(float)
    if only_listed:
        own = own * df["listed"].to_numpy()
    key = (df["game_id"] + "|" + df["team"]).to_numpy()
    _, inv = np.unique(key, return_inverse=True)
    tot = np.bincount(inv, weights=own)[inv]
    team = df[f"o_{D.TEAM[vol]}_w8"].to_numpy().astype(float) / np.maximum(df["o_n_w8"].to_numpy(), 1) * 8
    return np.where(team > 0, tot / np.maximum(team, 1e-9), np.nan)


def matrix(df: pl.DataFrame, vol: str, route_share: bool = True):
    """design.matrix with the share list chosen by MODE (copy of the B-1.1 code path; only the `act` line and the drop differ)."""
    saved = D.active_share
    aligned = MODE["act"] in ("L3", "L4")
    if MODE["act"].startswith("H"):
        D.active_share = lambda d, v: d[f"actH_{v}"].to_numpy().astype(float)
    else:
        D.active_share = lambda d, v: active_share_listed(d, v, MODE["act"] != "L0", aligned)
    try:
        X, names = _orig(df, vol, False)
    finally:
        D.active_share = saved
    if MODE["act"] in ("L4", "H3"):              # the share inside log_expected uses the same team window too
        act = df[f"actH_{vol}"].to_numpy().astype(float) if MODE["act"] == "H3" else active_share_listed(df, vol, True, True)
        share8 = np.where(df[f"o_{D.TEAM[vol]}_w8"].to_numpy() > 0, df[f"al_{vol}"].to_numpy() / np.maximum(df[f"o_{D.TEAM[vol]}_w8"].to_numpy(), 1e-9), np.nan)
        team_pg = D._rate(df, f"o_{D.TEAM[vol]}_w8", "o_n_w8")
        i = names.index("log_expected")
        X[:, i] = np.log1p(np.nan_to_num(share8 / np.clip(act, 0.3, None)) * np.nan_to_num(team_pg))
    if MODE["drop"]:
        keep = [i for i, n in enumerate(names) if n not in ("active_share", "active_share_missing", "log_expected")]
        return X[:, keep], [names[i] for i in keep]
    return X, names


_orig = D.matrix
D.matrix = matrix                       # the model code calls D.matrix, so the variant reaches fit and forecast alike


def precompute(df: pl.DataFrame, aligned: bool) -> pl.DataFrame:
    """actH_<vol>: the list's share of the team's volume as a live forecast sees it: the listed rows that are eligible for the
    volume's market, whether or not they went on to play. (B-1.1's Test S and fit filter rows to `eligible & played` BEFORE
    the matrix is built, so its active_share only counts players who played: who played leaks into the feature.)"""
    key = (df["game_id"] + "|" + df["team"]).to_numpy()
    _, inv = np.unique(key, return_inverse=True)
    out = []
    for vol, market in M.ELIG.items():
        col = f"al_{vol}" if aligned else f"p_{vol}_w8"
        own = df[col].to_numpy().astype(float) * df["listed"].to_numpy() * BL.eligible(df, market).to_numpy()
        tot = np.bincount(inv, weights=own)[inv]
        team = df[f"o_{D.TEAM[vol]}_w8"].to_numpy().astype(float) / np.maximum(df["o_n_w8"].to_numpy(), 1) * 8
        out.append(pl.Series(f"actH_{vol}", np.where(team > 0, tot / np.maximum(team, 1e-9), np.nan)))
    return df.with_columns(out)


def starter_list(act: pl.DataFrame, depth: pl.DataFrame) -> pl.DataFrame:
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


def align(feats: pl.DataFrame, pw: pl.DataFrame, tg: pl.DataFrame) -> pl.DataFrame:
    """al_<vol>: the player's volume FOR THIS TEAM in the team's previous 8 games (zero for games he did not play), so a sum over
    the listed players is on the same window as the team's own last-8 total. Player windows in the feature table count his last
    8 PLAYED games, across seasons and teams."""
    seq = tg.select("game_id", "team", "kickoff").sort("team", "kickoff").with_columns(pl.int_range(pl.len()).over("team").alias("seq"))
    src = pw.select("player_id", "game_id", "team", *OUTCOME.values()).join(seq.select("game_id", "team", "seq"), on=["game_id", "team"], how="inner")
    rows = feats.select("player_id", "game_id", "team").join(seq.select("game_id", "team", "seq"), on=["game_id", "team"], how="left")
    acc = {v: np.zeros(rows.height) for v in OUTCOME.values()}
    for k in range(1, 9):
        look = src.select("player_id", "team", (pl.col("seq") + k).alias("seq"), *[pl.col(v).fill_null(0).alias(f"_{v}") for v in OUTCOME.values()])
        j = rows.join(look, on=["player_id", "team", "seq"], how="left")
        for v in OUTCOME.values():
            acc[v] += j[f"_{v}"].fill_null(0).to_numpy()
    return feats.with_columns([pl.Series(f"al_{v}", acc[v]) for v in OUTCOME.values()])


def load_frames():
    seasons = list(range(2017, 2024))
    raw = FC.load(seasons)
    players, sched = N.read("players"), N.read("schedules")
    games_ = F.games(sched)
    pw, _ = PW.build(raw["stats"], raw["snaps"], players)
    tg = F.team_game(raw["stats"], raw["pbp"], games_, F.scores(sched))
    dr = F.depth_rank(raw["depth_weekly"], None, tg)
    act = F.active(raw["rosters"], tg)
    out = {}
    for name, lst in (("full", act), ("start", starter_list(act, dr))):
        feats = B.build(pw, tg, None, lst, dr)
        flag = lst.select("player_id", "game_id").with_columns(pl.lit(1.0).alias("listed"))
        feats = feats.join(flag, on=["player_id", "game_id"], how="left").with_columns(pl.col("listed").fill_null(0.0))
        out[name] = align(feats, pw, tg)
    stats = pw.select("player_id", "game_id", *OUTCOME.values())
    return out, stats


def fit_counts(df: pl.DataFrame) -> dict:
    P = {"scaler": {}, "count": {}, "hurdle": {}, "family": dict(M.FAMILY), "route_share": False}
    for vol, market in M.ELIG.items():
        rows = df.filter(pl.Series(M._mask(df, market)))
        X, _ = D.matrix(rows, vol, False)
        P["scaler"][vol] = D.Scaler(X)
        Xs, y, pos, inst = P["scaler"][vol](X), rows[OUTCOME[vol]].to_numpy(), rows["position"].to_numpy(), D.instability(rows, vol)
        P["count"][vol] = C.fit_nb(Xs, y, pos, inst)
        nz = y > 0
        P["hurdle"][vol] = {"zero": C.fit_logit(Xs, (y == 0).astype(float)), "nb": C.fit_nb(Xs[nz], y[nz], pos[nz], inst[nz])}
    return P


def evaluate(feats: pl.DataFrame, stats: pl.DataFrame, label: str, result: dict) -> None:
    feats = precompute(feats, MODE["act"] in ("H2", "H3"))
    df = feats.join(stats, on=["player_id", "game_id"], how="left").with_columns([pl.col(c).fill_null(0) for c in OUTCOME.values()])
    fit, tune = df.filter(pl.col("season").is_in(FIT)), df.filter(pl.col("season").is_in(TUNE))
    P = fit_counts(fit)
    for vol, market in M.ELIG.items():
        rows = tune.filter(pl.Series(M._mask(tune, market)))
        y = rows[OUTCOME[vol]].to_numpy()
        pmf = M.count_pmf(P, rows, vol)
        cdf = np.cumsum(pmf, axis=1)
        crps = S.crps(cdf, y)
        week = (rows["season"] * 100 + rows["week"]).to_numpy()
        result[label][market] = {"n": int(len(y)), "crps": float(crps.mean()), "bias": float((pmf * np.arange(pmf.shape[1])).sum(axis=1).mean() - y.mean()),
                                 "per_row": crps.tolist(), "week": week.tolist(),
                                 "row_ids": (rows["game_id"] + "|" + rows["player_id"]).to_list(),
                                 "act": D.active_share(rows, vol).tolist() if False else None}
    print(label, {m: round(result[label][m]["crps"], 4) for m in result[label]}, flush=True)


def main() -> int:
    a = sys.argv[1:]
    out = Path(a[a.index("--out") + 1]) if "--out" in a else Path("/tmp/volume_share_tune.json")
    frames, stats = load_frames()
    result = {}
    for label, frame, act, drop in (("L0F0", "full", "L0", False), ("L0F3", "full", "L0", True),
                                    ("H0", "full", "H0", False), ("H1", "start", "H1", False),
                                    ("H2", "full", "H2", False), ("H3", "full", "H3", False)):
        MODE["act"], MODE["drop"] = act, drop
        result[label] = {}
        evaluate(frames[frame], stats, label, result)
    out.write_text(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
