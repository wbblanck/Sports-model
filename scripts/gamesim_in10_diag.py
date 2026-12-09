"""Inside-the-10 snap shortfall (docs/gamesim_in10_preregistration.md): zone entries, snaps per entry, outcome mix and the exact decomposition of the
snap and touchdown gaps, real vs engine (step-C configuration: far pools on), with real game-level standard errors and the pre-declared flag rule.
Descriptive; nothing is tuned. Usage: PYTHONPATH=src python scripts/gamesim_in10_diag.py [cache_dir] [n_games].
Writes data/backtests/gamesim_in10_diag.json."""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, fix as FX, rules as RU, run as R

BT = config.ROOT / "data" / "backtests"
C = sys.argv[1] if len(sys.argv) > 1 else "/tmp/claude-0/-home-user/c497331a-1bfb-55f2-8348-ec943f86bf46/scratchpad/cache"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 100000
OUTS = ["td", "fg", "fgmiss", "to", "downs", "other"]
MAP = {"Touchdown": "td", "Field goal": "fg", "Missed field goal": "fgmiss", "Turnover": "to", "Opp touchdown": "to", "Turnover on downs": "downs"}
BINS = ["1-3", "4-6", "7-10"]
SAMPLES = {"2025": 2025, "2026wk1-12": 2026}


def real_zone(p: pl.DataFrame):
    """Per-game dense arrays (games x k) for the zone measures; k order below."""
    r = p.filter(pl.col("season_type") == "REG")
    gids = r["game_id"].unique().sort().to_list()
    gi = {g: i for i, g in enumerate(gids)}
    z = r.filter(pl.col("down").is_not_null(), pl.col("yardline_100") >= 1, pl.col("yardline_100") <= 10,
                 pl.col("play_type").is_in(["pass", "run", "field_goal", "punt", "no_play"]),
                 ~((pl.col("play_type") == "no_play") & (pl.col("penalty").fill_null(0) == 0)), pl.col("two_point_attempt").fill_null(0) == 0,
                 pl.col("drive").is_not_null()).sort("game_id", "play_id")
    d = z.group_by("game_id", "drive", maintain_order=True).agg(
        pl.col("yardline_100").first().alias("y0"), pl.len().alias("states"),
        pl.col("play_type").is_in(["pass", "run"]).sum().alias("snaps"), (pl.col("play_type") == "field_goal").sum().alias("fgtry"),
        (pl.col("play_type") == "no_play").sum().alias("pen"), pl.col("fixed_drive_result").first().alias("res"))
    d = d.with_columns(pl.col("res").replace_strict(MAP, default="other").alias("out"),
                       pl.when(pl.col("y0") <= 3).then(0).when(pl.col("y0") <= 6).then(1).otherwise(2).alias("eb"))
    g = np.array([gi[x] for x in d["game_id"].to_list()])
    G = len(gids)
    cols = {}

    def add(name, vals):
        a = np.zeros(G)
        np.add.at(a, g, vals)
        cols[name] = a

    one = np.ones(d.height)
    add("entries", one)
    for k in ("states", "snaps", "fgtry", "pen"):
        add(k, d[k].to_numpy().astype(float))
    for o in OUTS:
        add("o_" + o, (d["out"] == o).to_numpy().astype(float))
    for k, b in enumerate(BINS):
        add(f"e_{b}", (d["eb"] == k).to_numpy().astype(float))
        add(f"s_{b}", d["snaps"].to_numpy().astype(float) * (d["eb"] == k).to_numpy())
    return cols, G


def mean_se(x):
    return float(x.mean()), float(x.std(ddof=1) / np.sqrt(len(x)))


def ratio_se(num, den):
    rt = num.sum() / den.sum()
    return float(rt), float(np.std(num - rt * den, ddof=1) / den.mean() / np.sqrt(len(num)))


def sim_zone(kicks, xps):
    tb = E.Tables(json.loads((BT / "gamesim_league_2025_26_full.json").read_text()))
    F = json.loads((BT / "gamesim_fix_2025_26.json").read_text())
    ext = RU.Ext(json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text()), fix=FX.Fix(F, far=True, pshift=False, fumble=False))
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    st = {}
    E.simulate(tb, z, z, ([kicks["y"].to_numpy().astype(float)], np.zeros(N, int)), np.full(N, float(xps["good"].mean())), np.full(N, 2025), 0.0,
               seed=9, stats=st, ext=ext)
    d = st["dg"]
    s = {"entries": d["z_entries"], "states": d["z_states"], "snaps": d["z_snaps"], "fgtry": d["z_fgtry"], "pen": d["z_pen"],
         "o_td": d["z_td"], "o_fg": d["z_fg"], "o_fgmiss": d["z_fgmiss"], "o_to": d["z_toi"] + d.get("z_tof", 0.0), "o_downs": d.get("z_downs", 0.0)}
    s["o_other"] = s["entries"] - sum(s["o_" + o] for o in OUTS[:-1])
    for k, b in enumerate(BINS):
        s[f"e_{b}"], s[f"s_{b}"] = d[f"z_e{k}"], d[f"z_s{k}"]
    return s, float(st["dgb"]["n"][:5].sum()), float(st["dgb"]["td"][:5].sum())


def main():
    pbp25 = pl.read_parquet(f"{C}/pbp_2025.parquet")
    kicks, xps = R.kick_pools(pbp25)
    s, n15, td15 = sim_zone(kicks, xps)
    loc = json.loads((BT / "gamesim_td_localize.json").read_text())
    out = {"n_games": N, "sim": s}
    flags = {}
    for nm, sea in SAMPLES.items():
        p = pl.read_parquet(f"{C}/pbp_{sea}.parquet")
        p = p.filter(pl.col("week") <= 12) if sea == 2026 else p
        cols, G = real_zone(p)
        refsnaps = sum(loc[nm]["bins"][b]["n_real"] for b in ("1", "2", "3", "4-5", "6-10"))
        assert abs(cols["snaps"].mean() - refsnaps) < 0.01, ("zone snaps disagree with step A", cols["snaps"].mean(), refsnaps)
        print(f"\n=== {nm}: {G} games; real zone snaps {cols['snaps'].mean():.3f} per game (step A {refsnaps:.3f}); engine {s['snaps']:.3f} (step-A bins {n15:.3f})")
        o = {"games": G, "rows": {}}
        Er, Es = cols["entries"].mean(), s["entries"]
        rows = [("entries per game", "entries", None), ("zone states / entry", "states", "entries"), ("snaps / entry", "snaps", "entries"),
                ("FG tries / entry", "fgtry", "entries"), ("penalty steps / entry", "pen", "entries")] + \
               [(f"share {x}", "o_" + x, "entries") for x in OUTS] + [(f"entries {b}", f"e_{b}", None) for b in BINS] + \
               [(f"snaps / entry, entry {b}", f"s_{b}", f"e_{b}") for b in BINS]
        print("%-26s %9s %9s %7s %6s" % ("measure", "real", "engine", "SE", "z"))
        for lab, num, den in rows:
            if den is None:
                rv, se = mean_se(cols[num]); sv = s[num]
            else:
                rv, se = ratio_se(cols[num], cols[den]); sv = s[num] / s[den]
            z = (sv - rv) / se if se > 0 else 0.0
            o["rows"][lab] = {"real": rv, "engine": float(sv), "se": se, "z": float(z)}
            print("%-26s %9.4f %9.4f %7.4f %6.1f" % (lab, rv, sv, se, z))
        Sr, Ss = cols["snaps"].mean(), s["snaps"]
        Tr, Ts = cols["o_td"].mean(), s["o_td"]
        dec = {"snaps_gap": float(Sr - Ss), "snaps_entries_part": float((Er - Es) * Sr / Er), "snaps_length_part": float((Sr / Er - Ss / Es) * Es),
               "td_gap": float(Tr - Ts), "td_entries_part": float((Er - Es) * Tr / Er), "td_length_part": float((Tr / Er - Ts / Es) * Es)}
        o["decomposition"] = dec
        print("snaps per game inside the 10: real %.3f engine %.3f gap %.3f = entries part %.3f + length part %.3f" % (Sr, Ss, dec["snaps_gap"], dec["snaps_entries_part"], dec["snaps_length_part"]))
        print("touchdowns from zone drives per game: real %.3f engine %.3f gap %.3f = entries part %.3f + length part %.3f (step A, TD on snaps 1-10: engine %.3f)" % (
            Tr, Ts, dec["td_gap"], dec["td_entries_part"], dec["td_length_part"], td15))
        out[nm] = o
        flags[nm] = {k: (abs(v["z"]) >= 2, np.sign(v["z"])) for k, v in o["rows"].items()}
    both = {k: bool(flags["2025"][k][0] and flags["2026wk1-12"][k][0] and flags["2025"][k][1] == flags["2026wk1-12"][k][1]) for k in flags["2025"]}
    out["flagged_both"] = both
    print("\nFlagged in both samples (|z| >= 2, same sign):", [k for k, v in both.items() if v])
    e_fl = both["entries per game"]
    l_fl = any(both[k] for k in ("zone states / entry", "snaps / entry", "FG tries / entry", "penalty steps / entry") + tuple(f"share {x}" for x in OUTS))
    verdict = {}
    for nm in SAMPLES:
        d = out[nm]["decomposition"]
        verdict[nm] = {"entries_part_snaps": d["snaps_entries_part"], "length_part_snaps": d["snaps_length_part"], "entries_part_td": d["td_entries_part"], "length_part_td": d["td_length_part"],
                       "snaps_gap": d["snaps_gap"], "td_gap": d["td_gap"]}
    cautious = {}
    for kind, (flag, key_s, key_t) in {"entries": (e_fl, "entries_part_snaps", "entries_part_td"), "length": (l_fl, "length_part_snaps", "length_part_td")}.items():
        cautious[kind] = {
            "snaps_explains": bool(flag and all(verdict[nm][key_s] >= 0.25 and verdict[nm][key_s] >= 0.7 * verdict[nm]["snaps_gap"] for nm in SAMPLES)),
            "td_explains": bool(flag and all(verdict[nm][key_t] >= 0.10 and verdict[nm][key_t] >= 0.7 * verdict[nm]["td_gap"] for nm in SAMPLES))}
    out["verdict"] = {"parts": verdict, "cautious": cautious, "length_larger_snaps_both": bool(all(verdict[nm]["length_part_snaps"] > verdict[nm]["entries_part_snaps"] for nm in SAMPLES))}
    print("parts:", json.dumps({k: {a: round(b, 3) for a, b in v.items()} for k, v in verdict.items()}))
    print("cautious reading (flag + at least 0.25 snaps / 0.10 TD + 70% of the gap, both samples):", json.dumps(cautious))
    print("prediction (length part is the larger snap part in both samples):", "consistent" if out["verdict"]["length_larger_snaps_both"] else "not consistent")
    json.dump(out, open(BT / "gamesim_in10_diag.json", "w"), indent=1, default=float)


if __name__ == "__main__":
    main()
