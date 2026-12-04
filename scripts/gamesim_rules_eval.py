"""Descriptive in-sample check of the refit tables and rule extensions on the fit sample (2025 weeks 1-18, 2026 weeks 1-12):
league-average teams, no home field, simulated vs real per-game rates. docs/gamesim_rules_preregistration.md, check list.
Held-out 2026 weeks 14-18: rerun with --heldout after week 18 (not before).

Usage: python scripts/gamesim_rules_eval.py <cache dir> [sims per season]"""
from __future__ import annotations

import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, league as L, rules as RU, run as R
from nflbet.gamesim.teams import FRANCHISE  # noqa: F401

BT = config.ROOT / "data" / "backtests"


def load(d, s, last_week=12):
    p = pl.read_parquet(f"{d}/pbp_{s}.parquet")
    return p.filter(pl.col("week") <= last_week) if s == 2026 else p


def real(p):
    r = p.filter(pl.col("season_type") == "REG")
    ng = r["game_id"].n_unique()
    sc = L.scrimmage(r)
    f4 = r.filter(pl.col("down") == 4, pl.col("play_type").is_in(["pass", "run", "punt", "field_goal"]))
    g = r.group_by("game_id").agg(pl.col("total_home_score").max().alias("h"), pl.col("total_away_score").max().alias("a"), pl.col("qtr").max().alias("q"))
    gh, ga, q = g["h"].to_numpy(), g["a"].to_numpy(), g["q"].to_numpy()
    otm = np.abs(gh - ga)[(q >= 5) & (gh != ga)]
    ons = r.filter(pl.col("play_type") == "kickoff", pl.col("desc").str.contains("(?i)kicks onside"))
    return {"pts/team": (gh + ga).mean() / 2, "snaps": sc.height / ng, "punts": r.filter(pl.col("play_type") == "punt").height / ng,
            "fga": r.filter(pl.col("play_type") == "field_goal").height / ng,
            "4th go %": f4.filter(pl.col("play_type").is_in(["pass", "run"])).height / f4.height * 100,
            "2pt tries": r.filter(pl.col("two_point_attempt") == 1).height / ng,
            "safeties": r.filter(pl.col("safety") == 1).height / ng,
            "timeouts": r.filter(pl.col("timeout") == 1, pl.col("play_type") == "no_play").height / ng,
            "spikes": r.filter(pl.col("play_type") == "qb_spike").height / ng,
            "kneels": r.filter(pl.col("play_type") == "qb_kneel").height / ng,
            "onside tries": ons.height / ng, "onside recovered": ons.filter(pl.col("own_kickoff_recovery") == 1).height / ng,
            "OT %": (q >= 5).mean() * 100, "ties %": (gh == ga).mean() * 100,
            "OT decided margin 6 %": (otm == 6).mean() * 100 if len(otm) else float("nan"),
            "OT decided margin 7 %": (otm == 7).mean() * 100 if len(otm) else float("nan"), "_n_ot": int(len(otm))}


def simulate(tb, ext, p, s, N):
    kicks, xps = R.kick_pools(p)
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    st = {}
    h, a = E.simulate(tb, z, z, ([kicks["y"].to_numpy().astype(float)], np.zeros(N, int)), np.full(N, float(xps["good"].mean())),
                      np.full(N, s), 0.0, seed=21, stats=st, ext=ext)
    ex = st.get("ext", {})
    m = np.abs(h - a)[st["ot"]]
    m = m[m > 0]
    return {"pts/team": (h + a).mean() / 2, "snaps": st["snap"], "punts": st["punt"], "fga": st["fga"],
            "timeouts": ex.get("to", float("nan")), "spikes": ex.get("spike", float("nan")), "kneels": ex.get("kneel", float("nan")),
            "onside tries": ex.get("ons", float("nan")), "onside recovered": ex.get("ons_rec", float("nan")),
            "OT %": st["ot"].mean() * 100, "ties %": (h == a).mean() * 100,
            "OT decided margin 6 %": (m == 6).mean() * 100, "OT decided margin 7 %": (m == 7).mean() * 100}


def main(d, N=100000):
    old = E.Tables(json.loads((BT / "gamesim_league.json").read_text()))
    new = E.Tables(json.loads((BT / "gamesim_league_2025_26.json").read_text()))
    ext = RU.Ext(json.loads((BT / "gamesim_rules_2025_26.json").read_text()))
    full = E.Tables(json.loads((BT / "gamesim_league_2025_26_full.json").read_text()))
    ext_full = RU.Ext(json.loads((BT / "gamesim_rules_2025_26_full.json").read_text()))
    rows = []
    for s in (2025, 2026):
        p = load(d, s)
        rl = real(p)
        for name, tb, e in (("old tables", old, None), ("refit 2025-26", new, None), ("refit + rules", new, ext), ("full refit + rules", full, ext_full)):
            sm = simulate(tb, e, p, s, N)
            for k, v in sm.items():
                rows.append((s, k, name, v))
        for k, v in rl.items():
            rows.append((s, k, "real", v))
        print("done", s, flush=True)
    out = {}
    for s, k, name, v in rows:
        out.setdefault(f"{s}|{k}", {})[name] = float(v)
    json.dump(out, open(BT / "gamesim_rules_eval.json", "w"), indent=1)
    print(f"{'season | rate':36s}{'old':>9s}{'refit':>9s}{'refit+rules':>13s}{'full refit':>12s}{'real':>9s}")
    for key, v in out.items():
        if key.split("|")[1].startswith("_"):
            continue
        print(f"{key:36s}" + "".join(f"{v.get(n, float('nan')):>{w}.2f}" for n, w in (("old tables", 9), ("refit 2025-26", 9), ("refit + rules", 13), ("full refit + rules", 12), ("real", 9))))


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100000)
