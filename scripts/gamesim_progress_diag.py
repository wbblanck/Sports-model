"""Drive progress by yard line (docs/gamesim_progress_preregistration.md): drives reaching each 10-yard line, real vs engine (step-C configuration),
real game-level standard errors, exact log decomposition of the zone-entries gap and the pre-declared flag rule. Descriptive; nothing is tuned.
Usage: PYTHONPATH=src python scripts/gamesim_progress_diag.py [cache_dir] [n_games]. Writes data/backtests/gamesim_progress_diag.json."""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, fix as FX, rules as RU, run as R

BT = config.ROOT / "data" / "backtests"
C = sys.argv[1] if len(sys.argv) > 1 else "/tmp/claude-0/-home-user/c497331a-1bfb-55f2-8348-ec943f86bf46/scratchpad/cache"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 100000
LINES = list(range(100, 0, -10))                       # 100, 90, ..., 10
SAMPLES = {"2025": 2025, "2026wk1-12": 2026}


def real_reach(p: pl.DataFrame):
    """Per-game reaching counts (games x lines): drives whose closest state is at most L yards from the goal."""
    r = p.filter(pl.col("season_type") == "REG")
    gids = r["game_id"].unique().sort().to_list()
    gi = {g: i for i, g in enumerate(gids)}
    z = r.filter(pl.col("down").is_not_null(), pl.col("yardline_100") >= 1, pl.col("yardline_100") <= 99,
                 pl.col("play_type").is_in(["pass", "run", "field_goal", "punt", "no_play"]),
                 ~((pl.col("play_type") == "no_play") & (pl.col("penalty").fill_null(0) == 0)), pl.col("two_point_attempt").fill_null(0) == 0,
                 pl.col("drive").is_not_null())
    d = z.group_by("game_id", "drive").agg(pl.col("yardline_100").min().alias("m"))
    g = np.array([gi[x] for x in d["game_id"].to_list()])
    m = d["m"].to_numpy().astype(float)
    out = np.zeros((len(gids), len(LINES)))
    for j, ln in enumerate(LINES):
        np.add.at(out[:, j], g[m <= ln], 1)
    return out


def mean_se(x):
    return float(x.mean()), float(x.std(ddof=1) / np.sqrt(len(x)))


def ratio_se(num, den):
    rt = num.sum() / den.sum()
    return float(rt), float(np.std(num - rt * den, ddof=1) / den.mean() / np.sqrt(len(num)))


def sim_reach(kicks, xps):
    tb = E.Tables(json.loads((BT / "gamesim_league_2025_26_full.json").read_text()))
    F = json.loads((BT / "gamesim_fix_2025_26.json").read_text())
    ext = RU.Ext(json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text()), fix=FX.Fix(F, far=True, pshift=False, fumble=False))
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    st = {}
    E.simulate(tb, z, z, ([kicks["y"].to_numpy().astype(float)], np.zeros(N, int)), np.full(N, float(xps["good"].mean())), np.full(N, 2025), 0.0,
               seed=9, stats=st, ext=ext)
    d = st["dg"]
    return np.array([d[f"p_r{ln}"] for ln in LINES]), float(st["poss"]), float(d["z_entries"])


def main():
    pbp25 = pl.read_parquet(f"{C}/pbp_2025.parquet")
    kicks, xps = R.kick_pools(pbp25)
    sim, poss, zent = sim_reach(kicks, xps)
    zone = json.loads((BT / "gamesim_in10_diag.json").read_text())
    out = {"n_games": N, "lines": LINES, "sim_reach": sim.tolist(), "sim_poss_counter": poss}
    print(f"engine: drives with a state per game {sim[0]:.3f} (poss counter {poss:.3f}, which omits the opening drive); reaching the 10: {sim[-1]:.3f} (zone entries {zent:.3f})")
    flags, logs = {}, {}
    for nm, sea in SAMPLES.items():
        p = pl.read_parquet(f"{C}/pbp_{sea}.parquet")
        p = p.filter(pl.col("week") <= 12) if sea == 2026 else p
        reach = real_reach(p)
        G = reach.shape[0]
        assert abs(reach[:, -1].mean() - zone[nm]["rows"]["entries per game"]["real"]) < 1e-9, "real R_10 disagrees with the zone entries"
        print(f"\n=== {nm}: {G} games")
        print("%-8s %9s %9s %7s %6s | %8s %8s %7s %6s | %9s" % ("line", "R real", "R engine", "SE", "z", "P real", "P engine", "SE", "z", "log term"))
        o = {"games": G, "lines": {}}
        terms = {}
        for j, ln in enumerate(LINES):
            rv, rse = mean_se(reach[:, j]); sv = sim[j]
            row = {"R_real": rv, "R_engine": float(sv), "R_se": rse, "R_z": float((sv - rv) / rse)}
            if j < len(LINES) - 1:
                pr, pse = ratio_se(reach[:, j + 1], reach[:, j]); ps = sim[j + 1] / sim[j]
                row.update({"P_real": pr, "P_engine": float(ps), "P_se": pse, "P_z": float((ps - pr) / pse), "log_term": float(np.log(pr / ps))})
                terms[f"P_{ln}"] = np.log(pr / ps)
            else:
                row.update({"P_real": None})
            if j == 0:
                terms["R_100"] = np.log(rv / sv)
            o["lines"][str(ln)] = row
            print("%-8s %9.3f %9.3f %7.3f %6.1f | %8s %8s %7s %6s | %9s" % (
                ln, rv, sv, rse, row["R_z"], *(("%.4f" % row["P_real"], "%.4f" % row["P_engine"], "%.4f" % pse, "%.1f" % row["P_z"], "%.4f" % row["log_term"]) if row["P_real"] is not None else ("", "", "", "", ""))))
        tot = sum(terms.values())
        Er, Es = reach[:, -1].mean(), sim[-1]
        o["log_terms"] = {k: float(v) for k, v in terms.items()}
        o["entries_gap"] = float(Er - Es)
        o["total_log_gap"] = float(tot)
        o["shares"] = {k: float(v / tot) for k, v in terms.items()}
        print("entries real %.3f engine %.3f gap %.3f; total log gap %.4f (check: ln(Er/Es) = %.4f)" % (Er, Es, Er - Es, tot, np.log(Er / Es)))
        print("shares of the gap:", {k: round(v, 2) for k, v in o["shares"].items()})
        out[nm] = o
        flags[nm] = {k: None for k in terms}
    both = {}
    for k in out["2025"]["log_terms"]:
        def flag(nm):
            o = out[nm]["lines"]
            if k == "R_100":
                v = o["100"]
                return (abs(v["R_z"]) >= 2, np.sign(v["R_z"]))
            v = o[k.split("_")[1]]
            return (abs(v["P_z"]) >= 2, np.sign(v["P_z"]))
        a, b = flag("2025"), flag("2026wk1-12")
        both[k] = bool(a[0] and b[0] and a[1] == b[1])
    out["flagged_both"] = both
    print("\nFlagged in both samples (|z| >= 2, same sign):", [k for k, v in both.items() if v])
    verdict = {}
    groups = {"flagged": [k for k, v in both.items() if v], "11-40 stretch": ["P_40", "P_30", "P_20"], "start+opening 50": ["R_100", "P_100", "P_90", "P_80", "P_70", "P_60", "P_50"]}
    for gname, ks in groups.items():
        verdict[gname] = {nm: float(sum(out[nm]["shares"][k] for k in ks)) for nm in SAMPLES}
        print(f"share of the log gap held by {gname} {ks}:", {nm: round(v, 2) for nm, v in verdict[gname].items()})
    out["verdict"] = {"shares_by_group": verdict, "localizes_flagged": bool(groups["flagged"] and all(verdict["flagged"][nm] >= 0.7 for nm in SAMPLES)),
                      "prediction_11_40_over_half_both": bool(all(verdict["11-40 stretch"][nm] > 0.5 for nm in SAMPLES))}
    print("localizes (flagged factors hold at least 70% in both samples):", out["verdict"]["localizes_flagged"])
    print("prediction (11-40 stretch holds more than half in both samples):", "consistent" if out["verdict"]["prediction_11_40_over_half_both"] else "not consistent")
    json.dump(out, open(BT / "gamesim_progress_diag.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
