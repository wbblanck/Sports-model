"""The check of docs/mix_v2_rules.md: the older simulator against the next version on team pass attempts and carries
(2022-2025) and inside the props blend (fit 2024, score 2025). Descriptive: all these seasons had been used before.
Writes data/backtests/mix_v2_check.json and the v2 blend weights, data/backtests/mix_v2_coefs.json.
Usage: PYTHONPATH=src:scripts python scripts/mix_v2_check.py <cache dir> <dir with ftn_charting_2022..2025> <win_totals.csv>"""
import json
import sys

import numpy as np
import polars as pl

import gamesim_calibration as CAL
import gamesim_props_dist as D
import gamesim_props_eval as G
from nflbet import config
from nflbet.gamesim import mix_live as ML, next_version as NV, package as PK, wintotal as WT
from nflbet.gamesim.teams import FRANCHISE
from nflbet.props import core as PC
from nflbet.props.sim import Simulator

BT = config.ROOT / "data" / "backtests"
STAT = {"att": "attempts", "car": "carries"}


def next_volumes(cache, ftn_dir, csv, seasons, sims, seed):
    """(games, att, car) of the next version for whole regular seasons, each built as scripts/gamesim_next_vs_older.py builds it."""
    pbp = pl.concat([pl.read_parquet(f"{cache}/pbp_{s}.parquet") for s in range(2015, max(seasons) + 1)], how="diagonal_relaxed")
    ftn = pl.concat([pl.read_parquet(f"{ftn_dir}/ftn_charting_{s}.parquet") for s in range(2022, max(seasons) + 1)], how="diagonal_relaxed")
    sched, inj, snaps, players = (pl.read_parquet(f"{cache}/{n}.parquet") for n in ("schedules", "injuries", "snaps", "players"))
    zv = WT.z_values(WT.load_win_totals(csv), "zp")
    qb = NV.qb_injury_shift(pbp, sched, inj, snaps, players)
    pa = NV.play_action_shift(pbp.filter(pl.col("season") >= 2022), ftn)
    outs, atts, cars = [], [], []
    for s in seasons:
        inp = PK.build(pbp.filter(pl.col("season") <= s), s - 1, zv)
        games = sched.filter(pl.col("game_type") == "REG", pl.col("season") == s).select(
            "season", "week", "game_id", "home_team", "away_team", (pl.col("location") == "Neutral").alias("neutral")).sort("week", "game_id")
        out, _, att, car = NV.simulate(games, inp, pa, qb, sims=sims, seed=seed, want_counts=True)
        outs.append(out.select("season", "week", "game_id", "home_team", "away_team"))
        atts.append(att), cars.append(car)
        print("next version", s, "done", flush=True)
    return pl.concat(outs), np.concatenate(atts), np.concatenate(cars)


def actual_volumes(seasons):
    """(season, week, team) -> (pass attempts, carries) from nflverse player stats, the totals props settle on."""
    import nflreadpy as nfl

    s = nfl.load_player_stats(seasons=list(seasons)).filter(pl.col("season_type") == "REG").with_columns(pl.col("team").replace(FRANCHISE))
    t = s.group_by("season", "week", "team").agg(pl.col("attempts").sum(), pl.col("carries").sum())
    return {(r["season"], r["week"], r["team"]): (r["attempts"], r["carries"]) for r in t.iter_rows(named=True)}


def crps(draws, actual):
    """Mean |draw - actual| minus half the mean |draw - other draw|, per row of draws (n, sims)."""
    x = np.sort(draws.astype(float), axis=1)
    m = x.shape[1]
    spread = (x * (2 * np.arange(1, m + 1) - m - 1)).sum(1) / (m * m)
    return np.abs(x - actual[:, None]).mean(1) - spread


def chance(d, cluster, reps=20000, seed=7):
    """Mean of paired differences (new minus old), a 95% range from resampling whole weeks, and the share of resamples
    in which the new one is better (below zero)."""
    ids, inv = np.unique(cluster, return_inverse=True)
    sums, cnt = np.bincount(inv, weights=d), np.bincount(inv).astype(float)
    pick = np.random.default_rng(seed).integers(0, len(ids), (reps, len(ids)))
    b = sums[pick].sum(1) / cnt[pick].sum(1)
    return {"difference": float(d.mean()), "range95": [float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))],
            "chance_new_better": float((b < 0).mean()), "se": float(b.std()), "n": int(len(d)), "weeks": int(len(ids))}


def volume_check(old, new, actual):
    """old, new: (games, att, car). Weeks 2-18. Per team-game: absolute miss of the mean, CRPS, and the mean minus actual."""
    out = {}
    for stat, col in (("att", 1), ("car", 2)):
        per = {}
        for arm, x in (("older", old), ("next", new)):
            games, draws = x[0], x[col]
            keys, rows = [], []
            for i, r in enumerate(games.iter_rows(named=True)):
                if r["week"] < 2:
                    continue
                for side, t in enumerate((r["home_team"], r["away_team"])):
                    k = (r["season"], r["week"], FRANCHISE.get(t, t))
                    if k in actual:
                        keys.append(k)
                        rows.append(draws[i, :, side])
            order = sorted(range(len(keys)), key=keys.__getitem__)
            keys = [keys[i] for i in order]
            rows = np.stack([rows[i] for i in order])
            y = np.array([actual[k][col - 1] for k in keys], float)
            per[arm] = {"keys": keys, "miss": np.abs(rows.mean(1) - y), "crps": crps(rows, y), "bias": rows.mean(1) - y}
        assert per["older"]["keys"] == per["next"]["keys"]
        cl = np.array([s * 100 + w for s, w, _ in per["older"]["keys"]])
        out[stat] = {m: {"older": float(per["older"][m].mean()), "next": float(per["next"][m].mean())} for m in ("miss", "crps", "bias")}
        for m in ("miss", "crps"):
            out[stat][m]["next_minus_older"] = chance(per["next"][m] - per["older"][m], cl)
    return out


def blend(vol, sim, size):
    """Fit the weights on 2024 and score 2025 for one version's volumes, exactly as gamesim_calibration.m1 does."""
    games, att, car = vol
    idx = {}
    for i, (s, w, h, a) in enumerate(zip(games["season"], games["week"], games["home_team"], games["away_team"])):
        idx[(s, w, FRANCHISE.get(h, h))], idx[(s, w, FRANCHISE.get(a, a))] = (i, 0), (i, 1)
    dk24, p24 = CAL.season_data(None, 2024, sim, idx, att, car, size)
    dk25, p25 = CAL.season_data(None, 2025, sim, idx, att, car, size)
    g24, ldk24, ls24, y24 = CAL.design(dk24, p24)
    g25, ldk25, ls25, y25 = CAL.design(dk25, p25)
    coefs, p = {}, np.empty(len(y25))
    for g in CAL.GROUPS:
        m, n = g24 == g, g25 == g
        coefs[g] = CAL.fit_logit(np.c_[np.ones(m.sum()), ldk24[m], ls24[m]], y24[m]).tolist()
        a, b, c = coefs[g]
        p[n] = 1 / (1 + np.exp(-(a + b * ldk25[n] + c * ls25[n])))
    d = dk25.select("player_id", "week", "market", "line", "p_over", "over_odds", "under_odds").with_columns(
        pl.Series("p_mix", p), pl.Series("y", y25), pl.Series("grp", g25))
    return coefs, d, int(len(y24))


def props_check(old, new):
    size = json.loads((BT / "gamesim_props_dist.json").read_text())["chosen"]
    sim = Simulator(fit_season=2024, seasons=[2023, 2024, 2025])
    co, do, no = blend(old, sim, size)
    cn, dn, nn = blend(new, sim, size)
    key = ["player_id", "week", "market", "line"]
    j = do.join(dn.select(*key, pl.col("p_mix").alias("p_new")), on=key, how="inner")
    y, wk = j["y"].to_numpy(), j["week"].to_numpy()
    ll = {"v1": D.ll_each(j["p_mix"].to_numpy(), y), "v2": D.ll_each(j["p_new"].to_numpy(), y), "dk": D.ll_each(j["p_over"].to_numpy(), y)}
    out = {"fit_props": {"v1": no, "v2": nn}, "test_props": j.height, "only_in_one": [do.height - j.height, dn.height - j.height],
           "log_loss": {k: float(v.mean()) for k, v in ll.items()},
           "v2_minus_v1": chance(ll["v2"] - ll["v1"], wk), "v2_minus_dk": chance(ll["v2"] - ll["dk"], wk),
           "v1_minus_dk": chance(ll["v1"] - ll["dk"], wk), "groups": {}, "picks55": {}, "coefs": {"v1": co, "v2": cn}}
    for g in CAL.GROUPS:
        m = (j["grp"] == g).to_numpy()
        out["groups"][g] = chance((ll["v2"] - ll["v1"])[m], wk[m])
    for arm, col in (("v1", "p_mix"), ("v2", "p_new")):
        p = j[col].to_numpy()
        side = np.maximum(p, 1 - p) >= ML.THRESH
        hit = np.where(p >= 0.5, y == 1, y == 0)[side]
        odds = np.where(p >= 0.5, j["over_odds"].to_numpy().astype(float), j["under_odds"].to_numpy().astype(float))[side]
        pnl = PC.profit(odds, hit.astype(float))
        out["picks55"][arm] = {"n": int(side.sum()), "hit": float(hit.mean()), "roi_dk": float(pnl.mean())}
    return out


def main(cache, ftn_dir, csv):
    actual = actual_volumes(range(2022, 2026))
    seasons = [2022, 2023, 2024, 2025]
    G.SIMS = 1000
    o, a, c = G.game_volumes(cache, seasons)
    n = next_volumes(cache, ftn_dir, csv, seasons, sims=1000, seed=101)
    rep = {"volumes": volume_check((o, a, c), n, actual)}
    print(json.dumps(rep["volumes"], indent=1), flush=True)
    G.SIMS = 10000
    old = G.game_volumes(cache, [2024, 2025])
    new = next_volumes(cache, ftn_dir, csv, [2024, 2025], sims=ML.SIMS, seed=202)
    rep["props"] = props_check(old, new)
    frozen = ML.coefs()
    rep["v1_weights_reproduced_to"] = float(max(abs(x - z) for g in frozen for x, z in zip(rep["props"]["coefs"]["v1"][g], frozen[g])))
    (BT / "mix_v2_check.json").write_text(json.dumps(rep, indent=1))
    (BT / "mix_v2_coefs.json").write_text(json.dumps({"coefs": rep["props"]["coefs"]["v2"], "n24": rep["props"]["fit_props"]["v2"]}, indent=1))
    print(json.dumps(rep["props"], indent=1))


if __name__ == "__main__":
    main(*sys.argv[1:4])
