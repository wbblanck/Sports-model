"""FTN charting flags vs player-prop projections (docs/ftn_flags_preregistration.md).

    python scripts/ftn_flags_eval.py --power   # step 1: power analysis on 2022 weeks 5+ (permuted residuals)
    python scripts/ftn_flags_eval.py           # step 2: train 2022-2023, confirm 2024-2025, run once

Writes data/backtests/ftn_flags_power.json or data/backtests/ftn_flags.json and docs/ftn_flags_report.md."""
from __future__ import annotations

import json
import sys
from statistics import NormalDist

import numpy as np
import polars as pl

from nflbet import config
from nflbet.props import ftn_flags as F
from nflbet.props import player_proj as M
from nflbet.props.core import STAT

HISTORY = [2021]                    # player stats for usage history only: no 2021 row is trained or confirmed on
BURN, TRAIN, CONFIRM = 2022, [2022, 2023], [2024, 2025]
ALPHA = 0.05
QB_ATT_FLOOR = 20.0                 # pass_att usage for the QB tests (as docs/pressure_preregistration.md)
FLOOR = {"rec": 2.0, "rec_yds": 20.0}   # receiver usage floors (docs/accuracy_preregistration.md)
# test -> (market, rows, F1 source, F2 source)
TESTS = {"T1": ("pass_int", "qb", "iw", None), "T2": ("pass_cmp", "qb", "cb", None),
         "T3": ("rec", "rcv", "cb", "dr"), "T4": ("rec_yds", "rcv", "cb", "dr")}
STAT_X = {k: STAT[k] for k in ("pass_int", "pass_cmp", "pass_att", "rec", "rec_yds")}


def build_rows(st: pl.DataFrame, imp: pl.DataFrame, ftn: pl.DataFrame, pbp: pl.DataFrame) -> dict[str, pl.DataFrame]:
    """Rows per test with usage, factors, F1, F2 (1 where a test has none), CR (receiver tests) and actual.
    `st`: player stats (M.stats), `imp`: M.implied_points, `ftn`: FTN charting, `pbp`: pbp with the columns of
    `ftn_flags.plays`. Everything here is pre-game: factors come from strictly earlier games."""
    L = M.long(M.features(st, imp, STAT_X), STAT_X)
    p = F.plays(ftn, pbp)
    iw = F.factors(F.qb_games(p))
    cb = F.factors(F.team_games(p))
    dr = F.factors(F.receiver_games(p, "dr"))
    cr = F.factors(F.receiver_games(p, "cr"))
    qb = L.filter(pl.col("pos") == "QB")
    starters = qb.filter(pl.col("market") == "pass_att", pl.col("usage") >= QB_ATT_FLOOR).select("player_id", "season", "week")
    out = {}
    for name, (market, kind, s1, s2) in TESTS.items():
        if kind == "qb":
            x = qb.filter(pl.col("market") == market).join(starters, on=["player_id", "season", "week"])
            x = F.attach(x, iw if s1 == "iw" else cb, "player_id" if s1 == "iw" else "team", "F1") \
                .with_columns(pl.lit(1.0).alias("F2"), pl.lit(1.0).alias("CR"))
        else:
            x = L.filter(pl.col("market") == market, pl.col("pos").is_in(["WR", "TE", "RB"]),
                         pl.col("usage") >= FLOOR[market])
            x = F.attach(x, cb, "team", "F1")
            x = F.attach(x, dr, "player_id", "F2")
            x = F.attach(x, cr, "player_id", "CR")
        out[name] = x.filter(pl.col("season") >= BURN)
    return out


def load() -> dict[str, pl.DataFrame]:
    import nflreadpy as nfl

    seasons = HISTORY + [BURN, *TRAIN[1:], *CONFIRM]
    flag_seasons = sorted({BURN, *TRAIN, *CONFIRM})
    st = M.stats(seasons, STAT_X)
    imp = M.implied_points(seasons)
    ftn = nfl.load_ftn_charting(seasons=flag_seasons)
    pbp = nfl.load_pbp(seasons=flag_seasons).select("game_id", "play_id", "season", "week", "season_type", "posteam", "pass",
                                                    "pass_attempt", "qb_spike", "qb_kneel", "passer_id", "receiver_id",
                                                    "complete_pass")
    return build_rows(st, imp, ftn, pbp)


def power() -> None:
    rows = load()
    z = NormalDist().inv_cdf(1 - ALPHA / len(TESTS) / 2)
    n_cl_burn, n_cl_conf = 14, 36           # 2022 weeks 5-18 (14 weeks); 2024 and 2025 (18 weeks each)
    out = {"z": z, "clusters_burn": n_cl_burn, "clusters_confirm": n_cl_conf, "tests": {}}
    rng = np.random.default_rng(7)
    for name, (market, _, s1, s2) in TESTS.items():
        x = rows[name].filter(pl.col("season") == BURN)
        params = M.fit(x)
        x = M.project(x, params).filter(pl.col("week") >= 5)
        proj, y = x["proj"].to_numpy().astype(float), x["actual"].to_numpy().astype(float)
        res, cl = y - proj, x["week"].to_numpy()
        per = {"n_rows": x.height, "sd_residual": float(np.std(res)), "factors": {}}
        for col in ("F1", "F2"):
            f = x[col].to_numpy().astype(float)
            if np.all(f == 1.0):
                continue
            blk = {"sd_log_factor": float(np.std(np.log(f))), "by_c": {}}
            for c in (-1.5, -1.0, -0.75, -0.5, -0.25, 0.25, 0.5, 0.75, 1.0, 1.5):
                pw = []
                for _ in range(20):
                    truth = proj * f ** c
                    ys = truth + rng.permutation(res)
                    diff = (ys - truth) ** 2 - (ys - proj) ** 2
                    se = float(np.std(F.cluster_boot(diff, cl, n=1000, seed=int(rng.integers(1e9)))))
                    pw.append(NormalDist().cdf(float(np.mean((truth - proj) ** 2)) / (se * np.sqrt(n_cl_burn / n_cl_conf)) - z))
                blk["by_c"][str(c)] = {"power": float(np.mean(pw))}
            per["factors"][col] = blk
        out["tests"][name] = per
    (config.ROOT / "data" / "backtests" / "ftn_flags_power.json").write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


def main() -> None:
    rows = load()
    res, pv = {}, {}
    for name, (market, _, s1, s2) in TESTS.items():
        x = rows[name]
        tr = x.filter(pl.col("season").is_in(TRAIN))
        params = M.fit(tr)
        x = M.project(x, params)
        tr = x.filter(pl.col("season").is_in(TRAIN))
        cd = F.fit_cd(tr)[market]
        co = x.filter(pl.col("season").is_in(CONFIRM))
        adj = F.adjusted({market: cd})
        co = F.to_pressure_cols(co).with_columns(adj.alias("adj"))
        a, p, j = (co[k].to_numpy().astype(float) for k in ("actual", "proj", "adj"))
        cl = (co["season"] * 100 + co["week"]).to_numpy()
        diff = (j - a) ** 2 - (p - a) ** 2
        bs = F.cluster_boot(diff, cl)
        pv[name] = F.boot_p(bs)
        resid = (tr["actual"] - tr["proj"]).to_numpy().astype(float)
        corr = {c: float(np.corrcoef(np.log(tr[c].to_numpy().astype(float)), resid)[0, 1]) if np.std(tr[c].to_numpy()) > 0 else None
                for c in ("F1", "F2", "CR")}
        res[name] = {"market": market, "c": cd[0], "d": cd[1], "n": co.height, "mse_current": float(np.mean((p - a) ** 2)),
                     "mse_adjusted": float(np.mean((j - a) ** 2)), "diff": float(diff.mean()),
                     "ci95": [float(np.quantile(bs, 0.025)), float(np.quantile(bs, 0.975))], "p": pv[name],
                     "mae_current": float(np.mean(np.abs(p - a))), "mae_adjusted": float(np.mean(np.abs(j - a))),
                     "bias_current": float(np.mean(a - p)), "corr_logF_residual_train": corr, "params": params[market],
                     "diff_by_season": {str(s): float(diff[co["season"].to_numpy() == s].mean()) for s in CONFIRM}}
    rej = F.holm(pv, ALPHA)
    for name, r in res.items():
        r["holm_reject"] = rej[name]
        r["passes"] = bool((r["c"], r["d"]) != (0.0, 0.0) and r["diff"] < 0 and rej[name])
    out = {"train": TRAIN, "confirm": CONFIRM, "tests": res}
    (config.ROOT / "data" / "backtests" / "ftn_flags.json").write_text(json.dumps(out, indent=1, default=str))
    L = ["# FTN charting flags vs prop projections: confirm 2024-2025", "",
         "Pre-registration: docs/ftn_flags_preregistration.md. (a, b) and (c, d) fitted on 2022-2023. Metric: squared error of "
         "adjusted minus current projection (negative = flags help); week-clustered bootstrap, Holm over 4 tests at 0.05.", "",
         "| Test | Market | c (F1) | d (F2) | Rows | MSE current | MSE adjusted | Diff (95% interval) | p | Holm | Verdict | "
         "MAE current / adjusted | Current mean (actual - proj) |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, r in res.items():
        L.append(f"| {name} | {r['market']} | {r['c']:+.2f} | {r['d']:+.2f} | {r['n']:,} | {r['mse_current']:.4f} | "
                 f"{r['mse_adjusted']:.4f} | {r['diff']:+.5f} ({r['ci95'][0]:+.5f} to {r['ci95'][1]:+.5f}) | {r['p']:.4f} | "
                 f"{'reject' if r['holm_reject'] else 'keep'} | **{'PASS' if r['passes'] else 'FAIL'}** | "
                 f"{r['mae_current']:.4f} / {r['mae_adjusted']:.4f} | {r['bias_current']:+.4f} |")
    (config.ROOT / "docs" / "ftn_flags_report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
    power() if "--power" in sys.argv else main()
