"""Touchdown-shortfall diagnosis (docs/gamesim_td_diagnosis_preregistration.md): real vs simulated possessions, possession-ending mix,
touchdown sources, drive start field position and goal-to-go conversion. Descriptive, fit sample, nothing is tuned.
Usage: PYTHONPATH=src python scripts/gamesim_td_diag.py [cache_dir] [n_games]. Writes data/backtests/gamesim_td_diag.json."""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, rules as RU, run as R

BT = config.ROOT / "data" / "backtests"
C = sys.argv[1] if len(sys.argv) > 1 else "/tmp/claude-0/-home-user/c497331a-1bfb-55f2-8348-ec943f86bf46/scratchpad/cache"
N = int(sys.argv[2]) if len(sys.argv) > 2 else 100000
BUCKETS = (("g13", 1, 3), ("g46", 4, 6), ("g710", 7, 10))
EXTRA = (("x1120", 11, 20), ("x2150", 21, 50), ("x5199", 51, 99))   # addendum: scrimmage touchdowns by snap yard line outside the 10


def real_stats(p: pl.DataFrame) -> dict:
    """Per-game real counts matching the engine's counters. p: regular-season rows of the sample."""
    ng = p["game_id"].n_unique()
    scr = p.filter(pl.col("down").is_not_null(), pl.col("yardline_100").is_not_null(), pl.col("play_type").is_in(["pass", "run", "no_play"]),
                   ~((pl.col("play_type") == "no_play") & (pl.col("penalty").fill_null(0) == 0)), pl.col("two_point_attempt").fill_null(0) == 0)
    snaps = scr.filter(pl.col("play_type") != "no_play")
    rp = p.filter(pl.col("play_type").is_in(["run", "pass"]))
    tdf = pl.col("touchdown").fill_null(0) == 1
    d = {}
    kr = int(p.filter(pl.col("play_type") == "kickoff", tdf).height)
    first = scr.sort("game_id", "play_id").group_by("game_id", "drive", maintain_order=True).agg(
        pl.col("yardline_100").first().alias("y"), pl.col("drive_start_transition").first().alias("t"))
    d["poss"] = (first.height + kr) / ng
    d["poss_all_drives"] = p.drop_nulls("drive").select("game_id", "drive").unique().height / ng
    d["td_scr"] = rp.filter(tdf, pl.col("td_team") == pl.col("posteam")).height / ng
    d["td_int"] = rp.filter(tdf, pl.col("interception").fill_null(0) == 1, pl.col("td_team") == pl.col("defteam")).height / ng
    d["td_fum"] = rp.filter(tdf, pl.col("fumble_lost").fill_null(0) == 1, pl.col("td_team") == pl.col("defteam")).height / ng
    d["td_kr"] = kr / ng
    d["td_pr"] = p.filter(pl.col("play_type") == "punt", tdf).height / ng
    d["td_all"] = p.filter(tdf).select("game_id", "play_id").unique().height / ng
    d["fg_good"] = p.filter(pl.col("field_goal_result") == "made").height / ng
    d["fg_miss"] = p.filter(pl.col("field_goal_result").is_in(["missed", "blocked"])).height / ng
    d["punts"] = p.filter(pl.col("play_type") == "punt").height / ng
    d["to_int"] = rp.filter(pl.col("interception").fill_null(0) == 1).height / ng
    d["to_fum"] = rp.filter(pl.col("fumble_lost").fill_null(0) == 1, ~tdf | (pl.col("td_team") == pl.col("posteam"))).height / ng
    d["to_downs"] = snaps.filter(pl.col("down") == 4, pl.col("first_down").fill_null(0) == 0, ~tdf, pl.col("interception").fill_null(0) == 0,
                                 pl.col("fumble_lost").fill_null(0) == 0).height / ng
    d["safeties"] = p.filter(pl.col("safety").fill_null(0) == 1).height / ng
    t = first["t"].fill_null("")
    kind = pl.when(t.str.starts_with("KICKOFF") | t.str.starts_with("OWN")).then(pl.lit("ko")).when(t.str.contains("PUNT")).then(pl.lit("punt")) \
             .when(t.str.contains("FG")).then(pl.lit("miss")).otherwise(pl.lit("to"))
    f2 = first.with_columns(kind.alias("k"))
    for k in ("ko", "punt", "miss", "to"):
        s = f2.filter(pl.col("k") == k)
        d[f"start_{k}_n"] = s.height / ng
        d[f"start_{k}_mean"] = float(s["y"].mean())
    for nm, lo, hi in BUCKETS + EXTRA:
        b = snaps.filter(pl.col("yardline_100") >= lo, pl.col("yardline_100") <= hi)
        d[nm + "_n"] = b.height / ng
        d[nm + "_td"] = b.filter(tdf, pl.col("td_team") == pl.col("posteam"), pl.col("play_type").is_in(["run", "pass"])).height / ng
        d[nm + "_run"] = b.filter(pl.col("play_type") == "run").height / ng
    f4 = p.filter(pl.col("down") == 4, pl.col("yardline_100") <= 10, pl.col("play_type").is_in(["run", "pass", "punt", "field_goal"]),
                  pl.col("two_point_attempt").fill_null(0) == 0)
    d["d4_n"] = f4.height / ng
    d["d4_go"] = f4.filter(pl.col("play_type").is_in(["run", "pass"])).height / ng
    d["d4_punt"] = f4.filter(pl.col("play_type") == "punt").height / ng
    d["d4_fg"] = f4.filter(pl.col("play_type") == "field_goal").height / ng
    return d, ng, first, snaps


def sim_stats(kicks, xps) -> dict:
    tb = E.Tables(json.loads((BT / "gamesim_league_2025_26_full.json").read_text()))
    ext = RU.Ext(json.loads((BT / "gamesim_rules_2025_26_full.json").read_text()))
    z = {f: np.zeros((N, 2)) for f in E.FACTORS}
    st = {}
    h, a = E.simulate(tb, z, z, ([kicks["y"].to_numpy().astype(float)], np.zeros(N, int)), np.full(N, float(xps["good"].mean())),
                      np.full(N, 2025), 0.0, seed=9, stats=st, ext=ext)
    g = st["dg"]
    s = {k: v for k, v in g.items() if not k.startswith("start_") and not k.endswith("_y")}
    s["poss"] = st["poss"]
    s["td_all"] = st["td"]
    s["pts_team"] = float((h + a).mean() / 2)
    for k in ("ko", "punt", "miss", "to"):
        s[f"start_{k}_n"] = g.get(f"start_{k}_n", 0.0)
        s[f"start_{k}_mean"] = g[f"start_{k}_y"] / max(g[f"start_{k}_n"], 1e-9)
    return s


def main():
    pbp25 = pl.read_parquet(f"{C}/pbp_2025.parquet")
    kicks, xps = R.kick_pools(pbp25)
    sim = sim_stats(kicks, xps)
    reg = lambda df: df.filter(pl.col("season_type") == "REG")  # noqa: E731
    samples = {"2025": reg(pbp25), "2026wk1-12": reg(pl.read_parquet(f"{C}/pbp_2026.parquet")).filter(pl.col("week") <= 12)}
    out = {"sim": sim, "n_games": N}
    rows = []
    for nm, p in samples.items():
        r, ng, first, snaps = real_stats(p)
        out[nm] = {"games": ng, **r}
        # touchdown rate per start-yard (real drives): linear slope of an offensive-touchdown-ended drive on start yard line, for H3
        tdd = snaps.filter((pl.col("touchdown").fill_null(0) == 1) & (pl.col("td_team") == pl.col("posteam"))).select("game_id", "drive").unique().with_columns(pl.lit(1).alias("td"))
        fd = first.join(tdd, on=["game_id", "drive"], how="left").with_columns(pl.col("td").fill_null(0))
        x, y = fd["y"].to_numpy().astype(float), fd["td"].to_numpy().astype(float)
        out[nm]["td_per_drive"] = float(y.mean())
        out[nm]["td_slope_per_yard"] = float(np.polyfit(x, y, 1)[0])
    json.dump(out, open(BT / "gamesim_td_diag.json", "w"), indent=1)
    keys = [k for k in out["2025"] if k in sim and k not in ("games",)]
    print("%-14s %9s %9s %9s %7s %9s %9s" % ("measure", "sim", "real25", "real26", "gap25", "gap26", "flag"))
    flagged = []
    for k in keys:
        a, b, s = out["2025"][k], out["2026wk1-12"][k], sim[k]
        ga, gb = s - a, s - b
        big = lambda g, r: abs(g) > 0.05 * abs(r) and (abs(g) >= 0.1 or k.startswith("start_") and k.endswith("_mean"))  # noqa: E731
        fl = big(ga, a) and big(gb, b) and np.sign(ga) == np.sign(gb)
        if fl:
            flagged.append(k)
        print("%-14s %9.3f %9.3f %9.3f %7.3f %9.3f %9s" % (k, s, a, b, ga, gb, "FLAG" if fl else ""))
    print("flagged:", flagged)
    # touchdowns the flagged gaps would account for (2025 real rates)
    r = out["2025"]
    gap_td = r["td_all"] - sim["td_all"]
    print("TD gap per game (real - sim), 2025: %.3f; 2026wk1-12: %.3f" % (gap_td, out["2026wk1-12"]["td_all"] - sim["td_all"]))
    # H1: possession gap x real touchdown (all sources, ending a possession as offense or defense) per possession
    h1 = (r["poss"] - sim["poss"]) * r["td_all"] / r["poss"]
    print("H1 possessions: %.3f fewer possessions x %.3f TD/possession = %.3f TD" % (r["poss"] - sim["poss"], r["td_all"] / r["poss"], h1))
    h2 = {k: r[k] - sim[k] for k in ("td_scr", "td_int", "td_fum", "td_kr", "td_pr")}
    print("H2 TD source gaps (real - sim):", {k: round(v, 3) for k, v in h2.items()})
    h3 = sum((sim[f"start_{k}_mean"] - r[f"start_{k}_mean"]) * r["td_slope_per_yard"] * sim[f"start_{k}_n"] for k in ("ko", "punt", "miss", "to"))
    print("H3 start field position: %.3f TD (sim starts farther => positive; slope %.5f TD per yard)" % (h3, r["td_slope_per_yard"]))
    h4 = sum((r[nm + "_td"] / r[nm + "_n"] - sim[nm + "_td"] / sim[nm + "_n"]) * sim[nm + "_n"] for nm, _, _ in BUCKETS)
    print("H4 goal-to-go: TD per snap gap x simulated snaps = %.3f TD" % h4)
    for nm, _, _ in BUCKETS:
        print(nm, "TD/snap real %.3f sim %.3f; snaps/g real %.2f sim %.2f; run share real %.2f sim %.2f" % (
            r[nm + "_td"] / r[nm + "_n"], sim[nm + "_td"] / sim[nm + "_n"], r[nm + "_n"], sim[nm + "_n"], r[nm + "_run"] / r[nm + "_n"], sim[nm + "_run"] / sim[nm + "_n"]))
    print("ADDENDUM (added after a 3,000-game smoke run showed the gap is in scrimmage touchdowns; not part of the flag rule): scrimmage snaps and touchdowns by snap yard line outside the 10")
    for nm, _, _ in EXTRA:
        print(nm, "TD/snap real %.4f sim %.4f; snaps/g real %.2f sim %.2f; TD/g real %.3f sim %.3f (gap %.3f); run share real %.2f sim %.2f" % (
            r[nm + "_td"] / r[nm + "_n"], sim[nm + "_td"] / sim[nm + "_n"], r[nm + "_n"], sim[nm + "_n"], r[nm + "_td"], sim[nm + "_td"], r[nm + "_td"] - sim[nm + "_td"], r[nm + "_run"] / r[nm + "_n"], sim[nm + "_run"] / sim[nm + "_n"]))
    print("4th down inside the 10 (per game): real n %.2f go %.2f fg %.2f punt %.2f | sim n %.2f go %.2f fg %.2f punt %.2f" % (
        r["d4_n"], r["d4_go"], r["d4_fg"], r["d4_punt"], sim["d4_n"], sim["d4_go"], sim["d4_fg"], sim["d4_punt"]))


if __name__ == "__main__":
    main()
