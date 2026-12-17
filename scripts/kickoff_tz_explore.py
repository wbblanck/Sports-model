"""P2 explore step of docs/kickoff_timezone_preregistration.md: fit (c, t) on explore residuals 2017-2021 weeks 2-18 and freeze.
Usage: python -I scripts/kickoff_tz_explore.py <gamesim_inputs_fair_explore.parquet> <schedules.parquet> <out.json>
The fair file is data/backtests/gamesim_inputs_fair_explore.parquet on branch claude/project-thread-x3edr9 (read, not copied into this branch).
Confirm seasons are not read by this script."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import kickoff_tz as K

SCHED = ["game_id", "season", "week", "weekday", "gameday", "gametime", "home_team", "away_team", "location"]


def main(fair_path, sched_path, out_path):
    if Path(out_path).exists():
        sys.exit("explore output exists")
    f = pd.read_parquet(fair_path)
    s = pd.read_parquet(sched_path, columns=SCHED)
    x = f.merge(s[["game_id", "weekday", "gameday", "gametime", "location"]], on="game_id", how="left")
    assert len(x) == len(f) and x.season.between(2017, 2021).all() and x.week.between(2, 18).all()
    x = K.add_x(x)
    nn = (~x.neutral.to_numpy()).astype(float)
    assert ((x.location == "Home").to_numpy() == (nn == 1)).all(), "neutral flag disagrees with schedule location"
    resid = x.result.to_numpy() - x.fair.to_numpy()
    cl = (x.season * 100 + x.week).to_numpy()
    out = {"n_games": len(x), "n_nonneutral": int(nn.sum()), "n_missing_clock": int(x.hours.isna().sum()), "n_season_weeks": int(len(np.unique(cl)))}
    X = x.X.to_numpy()
    out["x_counts"] = {"nonzero": int((X != 0).sum()), "abs>=1": int((np.abs(X) >= 1).sum()), "abs>=2": int((np.abs(X) >= 2).sum()), "abs>=3": int((np.abs(X) >= 3).sum())}
    out["x_counts_by_season"] = {int(k): int(v) for k, v in pd.Series(np.abs(X) >= 1).groupby(x.season.to_numpy()).sum().items()}
    c, t, se = K.fit_ct(resid, nn, X)
    out["primary"] = {"c": c, "t": t, "se_t": se, "ref_hour": K.REF_HOUR}
    d = np.abs(resid - (c * nn + t * X)) - np.abs(resid - c * nn)                   # in-sample, descriptive
    m, lo, hi = K.cluster_boot(d, cl)
    out["in_sample_mae_change_vs_c_only"] = {"mean": m, "lo95": lo, "hi95": hi}
    d_raw = np.abs(resid - (c * nn + t * X)) - np.abs(resid)
    out["in_sample_mae_change_vs_raw_fair"] = float(d_raw.mean())
    z = 1.959964
    se_ex = (hi - lo) / (2 * z)
    se_cf = se_ex * (out["n_season_weeks"] / 68) ** 0.5
    out["power"] = {"se_mae_change_explore": se_ex, "se_mae_change_confirm_est": se_cf, "min_detectable_mae_change_80pct": (1.959964 + 0.841621) * se_cf}
    ex = {}
    for ref in (12.0, 16.0, 18.0):
        Xr = K.add_x(x, ref).X.to_numpy()
        cr, tr, ser = K.fit_ct(resid, nn, Xr)
        ex[str(ref)] = {"c": cr, "t": tr, "se_t": ser}
    out["descriptive_reference_hours"] = ex
    # separate home and visitor distances
    def dist(team_col, ref=K.REF_HOUR):
        return np.array([abs(K.body_hour(g, h, tm) - ref) if (l == "Home" and h == h) else 0.0 for g, h, tm, l in zip(x.gameday, x.hours, x[team_col], x.location)])
    A = np.column_stack([nn, dist("away_team"), dist("home_team")])
    b, *_ = np.linalg.lstsq(A, resid, rcond=None)
    out["descriptive_separate_distances"] = {"c": float(b[0]), "t_visitor": float(b[1]), "t_home": float(b[2])}
    # buckets of X
    bk = pd.cut(x.X, [-9, -2.5, -0.5, 0.5, 2.5, 9], labels=["<=-2.5", "(-2.5,-0.5]", "0", "[0.5,2.5)", ">=2.5"])
    g = pd.DataFrame({"resid": resid, "b": bk, "nn": nn})[nn == 1].groupby("b", observed=True).resid.agg(["count", "mean"])
    out["descriptive_resid_by_X_bucket_nonneutral"] = {str(i): {"n": int(r["count"]), "mean": float(r["mean"])} for i, r in g.iterrows()}
    Path(out_path).write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
