"""Localize the touchdown gap (docs/gamesim_td_localize_preregistration.md): real vs engine by pre-snap yard line bin, with real
game-level standard errors, the exact touchdown-gap decomposition and the pre-declared flag rule. Descriptive; nothing is tuned.
Usage: PYTHONPATH=src python scripts/gamesim_td_localize.py [cache_dir] [n_games]. Writes data/backtests/gamesim_td_localize.json."""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, rules as RU, run as R

BT = config.ROOT / "data" / "backtests"
C = sys.argv[1] if len(sys.argv) > 1 else "/tmp/claude-0/-home-user/c497331a-1bfb-55f2-8348-ec943f86bf46/scratchpad/cache"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 100000
EDGES = E.LOC_EDGES
NB = len(EDGES) - 1
NAMES = ["1", "2", "3", "4-5", "6-10", "11-20", "21-30", "31-40", "41-50", "51-60", "61-70", "71-80", "81-90", "91-99"]
INSIDE = 5                                           # bins 0-4 are yards 1-10


def real_arrays(p: pl.DataFrame):
    """Per-game dense arrays (games x bins) of snaps, runs, touchdowns, gains 20+/40+; (games x bins x 4) of snaps and runs by down inside the 10;
    plus per-game offensive touchdowns with a lost fumble."""
    r = p.filter(pl.col("season_type") == "REG")
    gids = r["game_id"].unique().sort().to_list()
    gi = {g: i for i, g in enumerate(gids)}
    s = r.filter(pl.col("play_type").is_in(["pass", "run"]), pl.col("down").is_not_null(), pl.col("yardline_100").is_not_null(),
                 pl.col("yardline_100") >= 1, pl.col("yardline_100") < 100, pl.col("two_point_attempt").fill_null(0) == 0)
    bi = np.searchsorted(EDGES, s["yardline_100"].to_numpy().astype(float), side="right") - 1
    g = np.array([gi[x] for x in s["game_id"].to_list()])
    run = (s["play_type"] == "run").to_numpy()
    td = ((s["touchdown"].fill_null(0) == 1) & (s["td_team"] == s["posteam"])).to_numpy()
    gain = s["yards_gained"].fill_null(0).to_numpy()
    res = (s["play_type"] == "run") | (s["complete_pass"].fill_null(0) == 1)
    res = res.to_numpy()
    dn = np.clip(s["down"].to_numpy().astype(int), 1, 4) - 1
    a = {k: np.zeros((len(gids), NB)) for k in ("n", "run", "td", "g20", "g40")}
    for k, m in (("n", np.ones(len(g), bool)), ("run", run), ("td", td), ("g20", res & (gain >= 20)), ("g40", res & (gain >= 40))):
        np.add.at(a[k], (g[m], bi[m]), 1)
    d = {k: np.zeros((len(gids), INSIDE, 4)) for k in ("dn_n", "dn_run")}
    near = bi < INSIDE
    for k, m in (("dn_n", near), ("dn_run", near & run)):
        np.add.at(d[k], (g[m], bi[m], dn[m]), 1)
    fl = np.zeros(len(gids))
    f = td & (s["fumble_lost"].fill_null(0) == 1).to_numpy()
    np.add.at(fl, g[f], 1)
    return a, d, fl, len(gids)


def mean_se(x):
    return float(x.mean()), float(x.std(ddof=1) / np.sqrt(len(x)))


def ratio_se(num, den):
    rt = num.sum() / den.sum()
    return float(rt), float(np.std(num - rt * den, ddof=1) / den.mean() / np.sqrt(len(num)))


def sim_arrays(kicks, xps):
    tb = E.Tables(json.loads((BT / "gamesim_league_2025_26_full.json").read_text()))
    ext = RU.Ext(json.loads((BT / "gamesim_rules_2025_26_full.json").read_text()))
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    st = {}
    E.simulate(tb, z, z, ([kicks["y"].to_numpy().astype(float)], np.zeros(N, int)), np.full(N, float(xps["good"].mean())),
               np.full(N, 2025), 0.0, seed=9, stats=st, ext=ext)
    return st


def main():
    pbp25 = pl.read_parquet(f"{C}/pbp_2025.parquet")
    kicks, xps = R.kick_pools(pbp25)
    st = sim_arrays(kicks, xps)
    sb, sd = st["dgb"], st["dg"]
    base = json.loads((BT / "gamesim_td_diag.json").read_text())
    samples = {"2025": pbp25, "2026wk1-12": pl.read_parquet(f"{C}/pbp_2026.parquet").filter(pl.col("week") <= 12)}
    out = {"n_games": N, "edges": EDGES.tolist(), "names": NAMES, "sim": {k: v.tolist() for k, v in sb.items()},
           "sim_counters": {k: float(v) for k, v in sd.items() if k in ("td_drawn", "td_fum_cancel", "td_scr", "td_out", "n_out")}}
    flags = {}
    for nm, p in samples.items():
        a, d, fl, G = real_arrays(p)
        tdg = base[nm]["td_scr"]
        print(f"\n=== {nm}: {G} games; real scrimmage TD/game {a['td'].sum(1).mean():.3f} (diag file {tdg:.3f}), engine {sb['td'].sum() + sd.get('td_out', 0):.3f}")
        assert abs(a["td"].sum(1).mean() - tdg) < 0.02, "real touchdown count disagrees with gamesim_td_diag.json"
        o = {"games": G, "bins": {}}
        gap_total = a["td"].sum(1).mean() - (sb["td"].sum() + sd.get("td_out", 0))
        print("%-6s | %7s %7s %5s | %6s %6s %5s | %7s %7s %5s | %6s %6s | %6s %6s | %7s %7s %6s" % (
            "bin", "n real", "n sim", "z", "run r", "run s", "z", "td/n r", "td/n s", "z", "g20 r", "g20 s", "g40 r", "g40 s", "dTD n", "dTD r", "flag"))
        sums = {"snap": 0.0, "rate": 0.0}
        fl_td = {"inside": 0.0, "outside": 0.0}
        for b in range(NB):
            n_r, n_se = mean_se(a["n"][:, b]); n_s = sb["n"][b]
            rr, rr_se = ratio_se(a["run"][:, b], a["n"][:, b]); rs = sb["run"][b] / n_s
            tr, tr_se = ratio_se(a["td"][:, b], a["n"][:, b]); ts = sb["td"][b] / n_s
            g20r, g20se = mean_se(a["g20"][:, b]); g20s = sb["g20"][b]
            g40r, g40se = mean_se(a["g40"][:, b]); g40s = sb["g40"][b]
            zf = lambda d_, se_: float(d_ / se_) if se_ > 0 else 0.0   # no real variation (e.g. no real touchdown in the bin): no information  # noqa: E731
            zs = {"n": zf(n_s - n_r, n_se), "run": zf(rs - rr, rr_se), "td": zf(ts - tr, tr_se), "g20": zf(g20s - g20r, g20se), "g40": zf(g40s - g40r, g40se)}
            dn_ = (n_r - n_s) * tr
            dr_ = (tr - ts) * n_s
            o["bins"][NAMES[b]] = {"n_real": n_r, "n_sim": float(n_s), "run_real": rr, "run_sim": float(rs), "td_rate_real": tr, "td_rate_sim": float(ts),
                                   "td_real": float(a["td"][:, b].mean()), "td_sim": float(sb["td"][b]), "g20_real": g20r, "g20_sim": float(g20s),
                                   "g40_real": g40r, "g40_sim": float(g40s), "z": zs, "td_gap_snaps": dn_, "td_gap_rate": dr_}
            sums["snap"] += dn_; sums["rate"] += dr_
            print("%-6s | %7.3f %7.3f %5.1f | %6.3f %6.3f %5.1f | %7.4f %7.4f %5.1f | %6.3f %6.3f | %6.3f %6.3f | %7.3f %7.3f" % (
                NAMES[b], n_r, n_s, zs["n"], rr, rs, zs["run"], tr, ts, zs["td"], g20r, g20s, g40r, g40s, dn_, dr_))
        print("TD gap per game (real - engine): bins sum %.3f (snap part %.3f, rate part %.3f); direct %.3f" % (
            sums["snap"] + sums["rate"], sums["snap"], sums["rate"], gap_total))
        o["td_gap"] = {"direct": float(gap_total), "snap_part": sums["snap"], "rate_part": sums["rate"]}
        print("gains 20+ per game: real %.3f engine %.3f; 40+: real %.3f engine %.3f" % (
            a["g20"].sum(1).mean(), sb["g20"].sum(), a["g40"].sum(1).mean(), sb["g40"].sum()))
        o["gains"] = {"g20_real": float(a["g20"].sum(1).mean()), "g20_sim": float(sb["g20"].sum()),
                      "g40_real": float(a["g40"].sum(1).mean()), "g40_sim": float(sb["g40"].sum())}
        print("inside the 10 by down: run share real / engine (snaps per game real / engine)")
        dd = {}
        for b in range(INSIDE):
            row = []
            for k in range(4):
                nr_ = a_n = d["dn_n"][:, b, k]
                rr_ = d["dn_run"][:, b, k]
                rs_ = sb["dn_run"][b, k] / max(sb["dn_n"][b, k], 1e-12)
                row.append("d%d %.2f/%.2f (%.2f/%.2f)" % (k + 1, rr_.sum() / max(nr_.sum(), 1), rs_, nr_.mean(), sb["dn_n"][b, k]))
                dd[f"{NAMES[b]}|d{k + 1}"] = {"run_real": float(rr_.sum() / max(nr_.sum(), 1)), "run_sim": float(rs_), "n_real": float(nr_.mean()), "n_sim": float(sb["dn_n"][b, k])}
            print("%-5s %s" % (NAMES[b], "  ".join(row)))
        o["by_down"] = dd
        print("L3 fumble cancellation: engine drawn TD %.3f, cancelled %.3f per game; real offensive TD with a lost fumble %.3f per game" % (
            sd["td_drawn"], sd["td_fum_cancel"], fl.mean()))
        o["l3"] = {"drawn": float(sd["td_drawn"]), "cancelled": float(sd["td_fum_cancel"]), "real_td_with_fumble_lost": float(fl.mean())}
        ratio = {NAMES[b]: (o["bins"][NAMES[b]]["td_rate_sim"] / o["bins"][NAMES[b]]["td_rate_real"]) if o["bins"][NAMES[b]]["td_rate_real"] > 0 else None
                 for b in range(NB)}
        print("L2 engine/real TD-per-snap ratio (None: no real touchdown in the bin):", {k: (None if v is None else round(v, 2)) for k, v in ratio.items()})
        o["l2_ratio"] = ratio
        chk = [b for b in ("81-90", "91-99") if ratio[b] is not None]           # amendment 2: undefined ratios are left out
        o["l2_consistent"] = bool(chk and all(ratio[b] <= ratio["51-60"] - 0.15 for b in chk))
        print("L2 prediction (ratios at 81-90 and 91-99 at least 0.15 below 51-60):", "consistent" if o["l2_consistent"] else "not consistent")
        out[nm] = o
        flags[nm] = {b: {m: abs(o["bins"][b]["z"][m]) >= 2 for m in ("n", "run", "td", "g20", "g40")} for b in NAMES}
        flags_sign = {b: {m: np.sign(o["bins"][b]["z"][m]) for m in ("n", "run", "td", "g20", "g40")} for b in NAMES}
        out[nm]["_sign"] = {b: {m: float(v) for m, v in r_.items()} for b, r_ in flags_sign.items()}
    both = {}
    for b in NAMES:
        both[b] = {m: bool(flags["2025"][b][m] and flags["2026wk1-12"][b][m]
                           and out["2025"]["_sign"][b][m] == out["2026wk1-12"]["_sign"][b][m]) for m in ("n", "run", "td", "g20", "g40")}
    out["flagged_both"] = both
    print("\nFlagged in both samples (|z| >= 2, same sign):")
    for b in NAMES:
        f = [m for m, v in both[b].items() if v]
        if f:
            print("  ", b, f)
    # touchdown gap held by flagged bins (snap part counts if the snap-count or run-share is flagged, rate part if the rate is flagged)
    tot = {}
    for nm in samples:
        res_ = {"gap": out[nm]["td_gap"]["direct"], "l3_cancel": out[nm]["l3"]["cancelled"]}
        for kind in ("literal", "part_specific"):       # literal: any measure flags the bin -> both parts; part_specific: snap part if n flagged, rate part if td flagged
            inside = outside = 0.0
            for i, b in enumerate(NAMES):
                x = out[nm]["bins"][b]
                if kind == "literal":
                    part = (x["td_gap_snaps"] + x["td_gap_rate"]) if any(both[b].values()) else 0.0
                else:
                    part = (x["td_gap_snaps"] if both[b]["n"] else 0.0) + (x["td_gap_rate"] if both[b]["td"] else 0.0)
                if i < INSIDE:
                    inside += part
                else:
                    outside += part
            res_[kind] = {"inside_10": inside, "outside_10": outside, "total": inside + outside}
            print(nm, kind, "TD gap in flagged bins: inside %.3f outside %.3f total %.3f of gap %.3f; L3 cancelled %.3f" % (
                inside, outside, inside + outside, res_["gap"], res_["l3_cancel"]))
        tot[nm] = res_
    out["flagged_td"] = tot
    out["sim_counters"]["td_out"] = float(sd.get("td_out", 0.0))
    json.dump(out, open(BT / "gamesim_td_localize.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
