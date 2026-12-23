"""Second p-values for the smallest p-values in the joint Holm family (docs/nfelo_joint_holm_preregistration.md, J3).

    PYTHONPATH=src python3 scripts/nfelo_joint_holm_checks.py

Writes data/backtests/nfelo_joint_holm_checks.json. Which rows: every statistic whose entered p is 0.001 or less. Method:
a t-test with (clusters - 1) degrees of freedom, on the clusters the registered bootstrap resampled. Where per-game or
per-state differences are committed the standard error is cluster-robust; otherwise it is backed out of the published 95%
bootstrap interval or bootstrap SD (approximate). These are checks made after the results were known. They read only
committed files, rerun no test and replace no registered p-value."""
import json
from pathlib import Path

import numpy as np
import polars as pl
from scipy import stats

from nflbet.gamesim import state as ST
from nflbet.quant import joint_holm as J

BT = Path(__file__).resolve().parents[1] / "data" / "backtests"
OUT = BT / "nfelo_joint_holm_checks.json"
SEASONS = (2019, 2021, 2023, 2024)
CUT = 0.001


def cluster_t(diff, cl) -> dict:
    """Two-sided t-test of mean(diff) = 0 with a cluster-robust standard error and G - 1 degrees of freedom."""
    diff = np.asarray(diff, float)
    ids, inv = np.unique(np.asarray(cl), return_inverse=True)
    g, mu = len(ids), diff.mean()
    s = np.bincount(inv, weights=diff - mu)
    se = np.sqrt(g / (g - 1) * (s ** 2).sum()) / len(diff)
    return {"effect": float(mu), "se": float(se), "clusters": g, "p": float(2 * stats.t.sf(abs(mu / se), g - 1))}


def from_se(effect: float, se: float, g: int, sign: int = 1) -> dict:
    """One-sided t p-value for sign x effect > 0 from a published effect and standard error."""
    return {"effect": float(effect), "se": float(se), "clusters": g, "p": float(stats.t.sf(sign * effect / se, g - 1))}


def interval_se(lo: float, hi: float) -> float:
    return (hi - lo) / (2 * stats.norm.ppf(0.975))


def feats_cover_time(s: pl.DataFrame) -> np.ndarray:
    """Ref-1 (cover) features with the spread scaled to the share of the game played: d - spread x (1 - tau)."""
    X = ST.feats_cover(s)
    X[:, 1] += s["spread_line"].to_numpy().astype(float) * np.sqrt(ST._tau(s["sec"].to_numpy()))
    return X


def _states(years) -> pl.DataFrame:
    return pl.concat([pl.read_parquet(BT / f"gamesim_state_states_{y}.parquet") for y in years], how="diagonal_relaxed")


def state_checks() -> tuple[dict, dict]:
    cols = ["game_id", "mark", "p_win", "p_cover", "s_spike", "s_toA", "s_toB"]
    sim = pl.concat([pl.read_parquet(BT / f"gamesim_state_sim_R1_{y}.parquet").select(cols) for y in SEASONS])
    c = _states(SEASONS).join(sim, on=["game_id", "mark"], how="left", validate="1:1")
    fit = _states((2016, 2017, 2018))
    ref = np.array(json.loads((BT / "gamesim_state_refs.json").read_text())["cover"])
    game = c["game_id"].to_numpy()
    cover = ST.cover_outcome(c["result"].to_numpy(), c["spread_line"].to_numpy())
    keep = ~np.isnan(cover)
    y = cover[keep]
    r1 = ST.log_loss(c["p_cover"].to_numpy()[keep], y)
    old = ST.log_loss(ST.predict(ST.feats_cover(c), ref)[keep], y)
    fy = ST.cover_outcome(fit["result"].to_numpy(), fit["spread_line"].to_numpy())
    fk = ~np.isnan(fy)
    refit = ST.fit_logit(ST.feats_cover(fit)[fk], fy[fk])
    new = ST.log_loss(ST.predict(feats_cover_time(c), ST.fit_logit(feats_cover_time(fit)[fk], fy[fk]))[keep], y)
    win = ST.win_outcome(c["result"].to_numpy())
    h5 = ST.log_loss(c["p_win"].to_numpy(), win) - ST.log_loss(c["vegas_home_wp"].to_numpy().astype(float), win)
    late = c["mark"].is_in(list(ST.LATE)).to_numpy()
    spike = (c["s_spike"] - c["r_spike"]).to_numpy()[late]
    to = (c["s_toA"] + c["s_toB"] - c["r_toA"] - c["r_toB"]).to_numpy()[late]
    out = {"T18.H4": cluster_t(r1 - old, game[keep]), "T18.H5": cluster_t(h5, game),
           "T18.B-spikes": cluster_t(spike, game[late]), "T18.B-timeouts": cluster_t(to, game[late])}
    lk = late[keep]
    ref_check = {"registered_ref_refit_max_abs_diff": float(np.abs(refit - ref).max()),
                 "R1_minus_registered_ref": cluster_t(r1 - old, game[keep]),
                 "R1_minus_time_scaled_ref": cluster_t(r1 - new, game[keep]),
                 "R1_minus_registered_ref_late_marks": cluster_t((r1 - old)[lk], game[keep][lk]),
                 "R1_minus_time_scaled_ref_late_marks": cluster_t((r1 - new)[lk], game[keep][lk]),
                 "R1_minus_time_scaled_ref_early_marks": cluster_t((r1 - new)[~lk], game[keep][~lk])}
    for d in out.values():
        d["basis"] = "committed per-state files, clustered by game"
    return out, ref_check


def tempo_checks() -> dict:
    key = ["season", "week", "game_id", "snaps", "total"]
    a, b = (pl.read_parquet(BT / f"gamesim_tempo_back_{k}.parquet").select(*key, "sim_snaps", "sim_total") for k in ("V1c", "B0c"))
    d = a.join(b, on=key, suffix="_b", validate="1:1")
    assert d.height == a.height == b.height
    wk = (d["season"].cast(pl.Int64) * 100 + d["week"]).to_numpy()
    out = {}
    for sid, act in (("S1", "snaps"), ("S2", "total")):
        y = d[act].cast(pl.Float64).to_numpy()
        diff = np.abs(d[f"sim_{act}"].to_numpy() - y) - np.abs(d[f"sim_{act}_b"].to_numpy() - y)
        out[f"T7.V1c-{sid}"] = cluster_t(diff, wk) | {"basis": "committed per-game files, clustered by season-week"}
    return out


def published_checks() -> dict:
    load = lambda f: json.loads((BT / f).read_text())
    o2 = load("gamesim_open_heldout.json")["2026h"]["G3"]["O2_spread"]
    qb = load("nfeloqb_term.json")["samples"]
    t1 = load("starter_prob_confirm.json")["prim"]["T1"]
    punt = load("gamesim_special_teams_confirm.json")["results"]["PUNT"]
    ivl = "approximate: published 95% bootstrap interval"
    out = {"T3.O2-spread": from_se(o2["est"], interval_se(o2["lo"], o2["hi"]), 13) | {"basis": ivl + ", 13 weeks"}}
    # clusters: 4 seasons x 16 weeks (2-17), and 1 season x 17 weeks (2-18), as the registered samples are defined
    for sid, name, g in (("T13.E3(A)", "A 2005-2008 wk2-17", 64), ("T13.E3(B)", "B 2025 wk2-18", 17)):
        s, lo, hi = qb[name]["slope_E3"]
        out[sid] = from_se(s, interval_se(lo, hi), g) | {"basis": f"{ivl}, {g} weeks"}
    out["T14.T1"] = from_se(t1["mean"], (t1["mean"] - t1["lo95"]) / stats.norm.ppf(0.95), t1["n"]) | {
        "basis": "approximate: published 5th bootstrap percentile, games resampled one by one"}
    out["T5.PUNT"] = from_se(punt["pct"], punt["boot_sd"], punt["n_clusters"], sign=-1) | {
        "basis": "approximate: published bootstrap SD, 68 weeks"}
    return out


def main() -> None:
    state, ref_check = state_checks()
    checks = state | tempo_checks() | published_checks()
    want = [r["id"] for r in J.load_ledger() if J.entering_p(r) <= CUT]
    assert set(want) == set(checks), set(want) ^ set(checks)
    OUT.write_text(json.dumps({"rule": f"every statistic with entered p <= {CUT}", "checks": {k: checks[k] for k in want},
                               "h4_reference": ref_check}, indent=1) + "\n")
    for k in want:
        print(k, checks[k])
    print(ref_check)


if __name__ == "__main__":
    main()
