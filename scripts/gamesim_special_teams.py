"""Team special-teams numbers (docs/gamesim_special_teams_preregistration.md). Modes:
  confirm <cache dir>   2022-2025 (Part A, run once with the frozen settings; refuses to run if its output exists); writes gamesim_special_teams_confirm.json
  extras <cache dir>    the descriptive arms (player level, look-ahead sensitivity, short-punt filter) on the explore seasons, code check only
  explore <cache dir>   2016-2021 play-by-play, evaluation 2017-2021 (2016 = history and fixed constants); selects (h, k, r) per target, repeatability, power;
                        writes data/backtests/gamesim_special_teams_explore.json and gamesim_special_teams_settings.json
  report_b explore|confirm   Part B statistics from the files written by gamesim_special_teams_b.py
Usage: PYTHONPATH=src python scripts/gamesim_special_teams.py explore <cache dir>"""
import hashlib
import json
import sys
from statistics import NormalDist

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import special_teams as ST
from nflbet.gamesim.teams import FRANCHISE

BT = config.ROOT / "data" / "backtests"
EXPLORE, CONFIRM = [2017, 2018, 2019, 2020, 2021], [2022, 2023, 2024, 2025]
FAMILY = 5


def load(d, first, last):
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(first, last + 1)], how="diagonal_relaxed")
    g = pbp.filter(pl.col("season_type") == "REG").select("season", "week", "game_id", "home_team", "away_team").unique()
    games = pl.concat([g.select("season", "week", "game_id", pl.col("home_team").replace(FRANCHISE).alias("team"), pl.col("away_team").replace(FRANCHISE).alias("opp")),
                       g.select("season", "week", "game_id", pl.col("away_team").replace(FRANCHISE).alias("team"), pl.col("home_team").replace(FRANCHISE).alias("opp"))]).sort("season", "week", "game_id", "team")
    return pbp, games


def repeat(ev, kind, games, k=8.0):
    """Split-half and season-to-season repeatability of the unweighted shrunk numbers (descriptive)."""
    const = ST.constants(ev, kind, games)
    out = {}
    for role in ("own", "opp"):
        st = ST._stats(ev, kind, role)
        def est(team, gids):
            hist = [st.get((g, team), (0, 0.0, 0.0)) for g in gids]
            return ST.estimate(hist, kind, 1e9, k, 0.0, const)
        odd, evn, nxt = [], [], []
        for s in EXPLORE:
            gs = games.filter(pl.col("season") == s)
            teams = sorted(gs["team"].unique().to_list())
            def gids(t, cond):
                r = gs.filter(pl.col("team") == t, cond)
                return r["game_id"].to_list()
            o = [est(t, gids(t, pl.col("week") % 2 == 1)) for t in teams]
            e = [est(t, gids(t, pl.col("week") % 2 == 0)) for t in teams]
            odd.append(np.corrcoef(o, e)[0, 1])
            if s + 1 <= 2021:
                g2 = games.filter(pl.col("season") == s + 1)
                full = [est(t, gids(t, pl.col("week") > 0)) for t in teams]
                nx = [est(t, g2.filter(pl.col("team") == t, pl.col("week") <= 9)["game_id"].to_list()) for t in teams]
                nxt.append(np.corrcoef(full, nx)[0, 1])
        out[role] = {"odd_even_by_season": [float(x) for x in odd], "odd_even_mean": float(np.mean(odd)),
                     "season_to_next_first_half_by_season": [float(x) for x in nxt], "season_to_next_mean": float(np.mean(nxt))}
    return out


def explore(d):
    pbp, games = load(d, 2016, 2021)
    evs = {k: ST.with_expectation(v, k) for k, v in ST.events(pbp).items()}
    counts = {k: {int(s): int(n) for s, n in zip(*np.unique(v["season"].to_numpy(), return_counts=True))} for k, v in evs.items()}
    print("event counts by season", counts, flush=True)
    z = NormalDist()
    res, settings = {}, {}
    for kind in ST.TARGETS:
        ev = evs[kind]
        const = ST.constants(ev, kind, games)
        sel = ST.select_settings(ev, kind, games, const, EXPLORE)
        cfg = (sel["h"], sel["k"], sel["r"])
        settings[kind] = list(cfg)
        base = ST.event_loss(ev, kind, None)
        f = ST.factors(games, ev, kind, *map(float, cfg), const)
        fb = ST.factors(games, ev, kind, *ST.BASE, const)
        chosen = ST.pct_change(ev, ST.event_loss(ev, kind, f), base, EXPLORE)
        fixed = ST.pct_change(ev, ST.event_loss(ev, kind, fb), base, EXPLORE)
        own = ST.pct_change(ev, ST.event_loss(ev, kind, f, own_only=True), base, EXPLORE)
        opp = ST.pct_change(ev, ST.event_loss(ev, kind, f, opp_only=True), base, EXPLORE)
        n_ex = chosen["n_clusters"]
        se_cf = chosen["boot_sd"] * (n_ex / (len(CONFIRM) * 17)) ** 0.5
        mde = (z.inv_cdf(1 - 0.05 / FAMILY) + z.inv_cdf(0.8)) * se_cf
        res[kind] = {"constants": const, "selected": {"h": sel["h"], "k": sel["k"], "r": sel["r"]}, "explore_loss_selected": sel["loss"],
                     "chosen_vs_league": chosen, "fixed_8_8_0.7_vs_league": fixed, "own_side_only": own, "opp_side_only": opp,
                     "power": {"explore_boot_sd_pct": chosen["boot_sd"], "confirm_se_pct_est": se_cf, "min_detectable_pct_80": mde, "one_sided_level": 0.05 / FAMILY},
                     "repeatability": repeat(ev, kind, games), "grid_loss": sel["grid"]}
        print(kind, "selected", cfg, "chosen %.4f%% interval %s | fixed %.4f%% | own %.4f%% opp %.4f%% | MDE %.3f%%" % (
            chosen["pct"], [round(x, 4) for x in chosen["interval"]], fixed["pct"], own["pct"], opp["pct"], mde), flush=True)
    sett = {"source": "explore 2017-2021 (A4 procedure), data/backtests/gamesim_special_teams_explore.json", "settings": settings}
    sett["sha256_of_settings"] = hashlib.sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()
    (BT / "gamesim_special_teams_explore.json").write_text(json.dumps({"event_counts": counts, "results": res}, indent=1))
    (BT / "gamesim_special_teams_settings.json").write_text(json.dumps(sett, indent=1))


def walk(ev, kind):
    e = ST.expectation_walk(ev, kind)
    ev = ev.with_columns(pl.Series("e", e))
    if kind == "FG":
        return ev.with_columns((pl.col("x") - pl.col("e")).alias("res"), (pl.col("e") * (1 - pl.col("e"))).alias("var"))
    return ev.with_columns((pl.col("x") - pl.col("e")).alias("res"))


def descriptives(evs, games, sett, seasons, extra_seasons=()):
    """Everything in Part A besides the primary: fixed settings, own / opp only, by season, player level (FG, PUNT), look-ahead sensitivity,
    short-punt filter. All descriptive; `seasons` is the evaluation set."""
    out = {}
    for kind in ST.TARGETS:
        ev = evs[kind]
        const = ST.constants(ev, kind, games)
        cfg = tuple(map(float, sett[kind]))
        base = ST.event_loss(ev, kind, None)
        f = ST.factors(games, ev, kind, *cfg, const)
        fb = ST.factors(games, ev, kind, *ST.BASE, const)
        r = {"primary_chosen_vs_league": ST.pct_change(ev, ST.event_loss(ev, kind, f), base, seasons),
             "fixed_8_8_0.7": ST.pct_change(ev, ST.event_loss(ev, kind, fb), base, seasons),
             "own_only": ST.pct_change(ev, ST.event_loss(ev, kind, f, own_only=True), base, seasons),
             "opp_only": ST.pct_change(ev, ST.event_loss(ev, kind, f, opp_only=True), base, seasons),
             "by_season": {int(s): ST.pct_change(ev, ST.event_loss(ev, kind, f), base, [s]) for s in seasons}}
        evw = walk(ev, kind)
        fw = ST.factors(games, evw, kind, *cfg, ST.constants(evw, kind, games))
        r["lookahead_walk_forward"] = ST.pct_change(evw, ST.event_loss(evw, kind, fw), ST.event_loss(evw, kind, None), seasons)
        if kind in ("FG", "PUNT"):
            a, b = ST.event_numbers(ev, f)
            pn = ST.player_numbers(ev, kind, *cfg, const, f)
            r["player_level_own_with_team_opp"] = ST.pct_change(ev, ST.loss_c(ev, kind, pn + b), base, seasons)
            r["team_level_own_with_team_opp_(same events)"] = ST.pct_change(ev, ST.loss_c(ev, kind, a + b), base, seasons)
        if kind == "PUNT":
            keep = (ev["py"].to_numpy() + ev["x"].to_numpy() - 100) >= 10        # net distance (yards) of at least 10; below that removed from both losses
            nw = ST.event_loss(ev, kind, f)
            r["short_punts_removed"] = ST.pct_change(ev.filter(pl.Series(keep)), nw[keep], base[keep], seasons)
        out[kind] = r
    return out


def part_a_confirm(d, out_name, seasons, first, last, desc_only=False):
    out_f = BT / out_name
    if out_f.exists() and not desc_only:
        sys.exit("confirm output exists: the confirm run is spent (docs/gamesim_special_teams_preregistration.md)")
    pbp, games = load(d, first, last)
    evs = {k: ST.with_expectation(v, k) for k, v in ST.events(pbp).items()}
    sett = json.loads((BT / "gamesim_special_teams_settings.json").read_text())["settings"]
    res = {}
    family = {}
    for kind in ST.TARGETS:
        ev = evs[kind]
        const = ST.constants(ev, kind, games)
        f = ST.factors(games, ev, kind, *map(float, sett[kind]), const)
        r = ST.pct_change(ev, ST.event_loss(ev, kind, f), ST.event_loss(ev, kind, None), seasons)
        res[kind] = r
        family[kind] = r["p_one_sided"]
        print(kind, "%.4f%%" % r["pct"], [round(x, 4) for x in r["interval"]], "p", r["p_one_sided"], flush=True)
    res["desc"] = descriptives(evs, games, sett, seasons)
    out_f.write_text(json.dumps({"seasons": seasons, "settings": sett, "primary_p": family, "results": res}, indent=1, default=float))


def report_b(mode):
    """Part B statistics from the simulated files. explore: base vs bundle, power only. confirm: every configuration, primaries, Holm verdict."""
    z = NormalDist()
    seasons = EXPLORE if mode == "explore" else CONFIRM
    base = pl.read_parquet(BT / f"gamesim_st_{mode}_base.parquet").sort("game_id")
    cl = (base["season"].to_numpy() * 100 + base["week"].to_numpy()).astype(int)
    res = {}
    cfgs = ["bundle"] if mode == "explore" else ["bundle", "fg", "punt", "ko"]
    for c in cfgs:
        x = pl.read_parquet(BT / f"gamesim_st_{mode}_{c}.parquet").sort("game_id")
        assert (x["game_id"] == base["game_id"]).all()
        act, bf, nf = base["result"].to_numpy().astype(float), base["fair"].to_numpy(), x["fair"].to_numpy()
        r = {"margin_mae": ST.mae_difference(act, bf, nf, cl), "slope": ST.slope(act, bf, nf, cl),
             "total_mae": ST.mae_difference(base["total"].to_numpy().astype(float), base["sim_total"].to_numpy(), x["sim_total"].to_numpy(), cl),
             "mean_points_per_team": {"base": float(base["sim_total"].mean() / 2), "new": float(x["sim_total"].mean() / 2), "actual": float(base["total"].mean() / 2)},
             "mae_margin": {"base": float(np.abs(bf - act).mean()), "new": float(np.abs(nf - act).mean()), "closing_spread": float(np.abs(base["spread_line"].to_numpy() - act).mean())},
             "by_season": {int(s_): {"margin_mae": ST.mae_difference(act[base["season"].to_numpy() == s_], bf[base["season"].to_numpy() == s_], nf[base["season"].to_numpy() == s_], cl[base["season"].to_numpy() == s_])["diff"]}
                           for s_ in seasons}}
        res[c] = r
    if mode == "explore":
        n_ex = res["bundle"]["margin_mae"]["n_clusters"]
        k = z.inv_cdf(1 - 0.05 / FAMILY) + z.inv_cdf(0.8)
        sc = (n_ex / (len(CONFIRM) * 17)) ** 0.5
        res["power"] = {"margin_mae_points": k * res["bundle"]["margin_mae"]["boot_sd"] * sc, "slope_b": k * res["bundle"]["slope"]["boot_sd"] * sc,
                        "one_sided_level": 0.05 / FAMILY, "explore_clusters": n_ex, "confirm_clusters": len(CONFIRM) * 17}
        (BT / "gamesim_special_teams_b_explore.json").write_text(json.dumps(res, indent=1))
        print(json.dumps(res["power"]), res["bundle"]["margin_mae"]["diff"], res["bundle"]["slope"]["b"])
        return
    from nflbet.props.pressure import holm
    a = json.loads((BT / "gamesim_special_teams_confirm.json").read_text())["primary_p"]
    p = {"FG": a["FG"], "PUNT": a["PUNT"], "KO": a["KO"], "margin_mae": res["bundle"]["margin_mae"]["p_one_sided"], "slope": res["bundle"]["slope"]["p_one_sided"]}
    res["holm_0.05"] = {"p": p, "rejected": holm(p, 0.05)}
    (BT / "gamesim_special_teams_b_confirm.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res["holm_0.05"]))


if __name__ == "__main__":
    mode, d = sys.argv[1], sys.argv[2]
    if mode == "explore":
        explore(d)
    elif mode == "extras":
        part_a_confirm(d, "gamesim_special_teams_extras_explore.json", EXPLORE, 2016, 2021, desc_only=True)
    elif mode == "desc2026":
        part_a_confirm(d, "gamesim_special_teams_desc2026.json", [2026], 2016, 2026, desc_only=True)
    elif mode == "report_b":
        report_b(d)
    elif mode == "confirm":
        part_a_confirm(d, "gamesim_special_teams_confirm.json", CONFIRM, 2016, 2025)
