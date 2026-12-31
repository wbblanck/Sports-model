"""The test of docs/full_games_split_preregistration.md: rule K6 against today's averages in every simulator.

    PYTHONPATH=src:scripts python scripts/full_games_split.py selftest <cache>
    PYTHONPATH=src:scripts python scripts/full_games_split.py volumes older|next <season> <cache> <ftn> <win_totals.csv> <out>
    PYTHONPATH=src:scripts python scripts/full_games_split.py alone|split <season> <lines dir> <out>
    PYTHONPATH=src:scripts python scripts/full_games_split.py named older|next <season> <cache> <ftn> <win_totals.csv> <lines dir> <out>
    PYTHONPATH=src:scripts python scripts/full_games_split.py report <out>

Run scripts/full_games_split_prep.py first. <lines dir> = lines_<season>.parquet of scripts/sim_hit_rate.py."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

import full_games_explore as E
import full_games_sim as FS
import full_games_split_prep as PREP
import sim_events as SE
from nflbet import config
from nflbet.engine import scoring as S
from nflbet.engine.data import nflverse as N
from nflbet.gamesim import mix_live as ML, props as GP
from nflbet.gamesim.teams import FRANCHISE
from nflbet.props import sim as SIM

BT = config.ROOT / "data" / "backtests"
RULES = ("K0", "K6")
SEASONS = (2024, 2025, 2026)
SIMS_SPLIT, SIMS_NAMED = 10000, 2000
KEY = ["player_id", "season", "week"]
PASSING = ("pass_att", "pass_cmp", "pass_yds", "pass_td", "pass_int", "pass_rush_yds")
PROPS = ("pass_att", "pass_cmp", "pass_yds", "pass_td", "pass_int", "rush_att", "rush_yds", "pass_rush_yds", "tds")
MATES = ("rush_att", "rush_yds", "rec", "rec_yds", "tds")
fr = lambda t: FRANCHISE.get(t, t)  # noqa: E731


# ------------------------------------------------------------------------------------------- inputs

def expected() -> pl.DataFrame:
    return pl.read_parquet(N.DIR / "split_expected.parquet").select(KEY)


def rows_for(season: int, fit: int, seasons: list[int]) -> tuple[SIM.Simulator, dict]:
    """The simulator's player layer and {rule: {(player, week): input row}} for the season."""
    PREP.guard()
    sim = SIM.Simulator(fit_season=fit, seasons=seasons)
    pw, _ = E.inputs(PREP.SEASONS)
    out = {}
    for rule in RULES:
        x = FS.rates(sim.pg, sim.pos_mean, rule, pw, expected()).filter(pl.col("season") == season, pl.col("n_prior") >= SIM.MIN_GAMES)
        x = x.join(sim.sched, on=["season", "week", "team"], how="inner")
        out[rule] = {(r["player_id"], r["week"]): r for r in x.iter_rows(named=True)}
    assert set(out["K0"]) == set(out["K6"])
    return sim, out


def layer(season: int):
    """The game simulators' player layer: fitted on 2024, as live."""
    return rows_for(season, 2024, sorted({2023, 2024, season - 1, season}))


def moved(rows: dict) -> set:
    """(player, week) whose rates the rule changes at all."""
    cols = ("att_share", "car_share", "cmp", "ypcmp", "ypc", "tgt_share", "catch", "ypr")
    return {k for k, r in rows["K0"].items() if any(r[c] != rows["K6"][k][c] for c in cols)}


def actuals(season: int) -> dict:
    PREP.guard()
    import nflreadpy as nfl
    s = nfl.load_player_stats(seasons=[season]).filter(pl.col("season_type") == "REG").fill_null(0)
    out = {}
    for r in s.iter_rows(named=True):
        out[(r["player_id"], r["week"])] = {
            "pass_att": r["attempts"], "pass_cmp": r["completions"], "pass_yds": r["passing_yards"], "pass_td": r["passing_tds"],
            "pass_int": r["passing_interceptions"], "rush_att": r["carries"], "rush_yds": r["rushing_yards"], "rec": r["receptions"],
            "rec_yds": r["receiving_yards"], "pass_rush_yds": r["passing_yards"] + r["rushing_yards"], "tds": r["rushing_tds"] + r["receiving_tds"]}
    return out


def event_rates(season: int) -> dict:
    stats = SE.td_stats(sorted({2023, 2024, season}))
    k = json.loads(SE.CONFIG.read_text())["chosen_k"]
    by = {v: SE.rates(stats, 2024, v) for v in set(k.values())}
    return {key[::2]: {n: by[v][key][n] for n, v in k.items()} for key in by[k["rush"]] if key[1] == season}


def lines_of(lines_dir: str, season: int) -> dict:
    out: dict = {}
    for r in pl.read_parquet(f"{lines_dir}/lines_{season}.parquet").iter_rows(named=True):
        out.setdefault((r["player_id"], r["week"]), []).append(r)
    return out


class Book:
    """Scores and chances at the lines, both rules, one row per simulator, player, week and prop."""

    def __init__(self, season, exp, lines):
        self.season, self.exp, self.lines, self.real = season, exp, lines, actuals(season)
        self.rows, self.bets = [], []

    def add(self, sim, key, pos, got: dict, props, moved_, swapped=False):
        """got = {rule: {prop: runs}}."""
        real = self.real.get(key)
        if real is None:
            return
        for m in props:
            if not all(m in got[r] for r in RULES):
                continue
            c = {r: float(S.crps_samples(got[r][m][None, :], np.array([real[m]]))[0]) for r in RULES}
            u = {r: float(got[r][m].mean()) for r in RULES}
            self.rows.append({"sim": sim, "season": self.season, "week": key[1], "player_id": key[0], "pos": pos, "starter": key in self.exp,
                              "moved": moved_, "swapped": swapped, "market": m, "real": float(real[m]), "k0": c["K0"], "new": c["K6"],
                              "mean0": u["K0"], "mean1": u["K6"]})
        if pos != "QB":
            return
        for r in self.lines.get(key, []):
            m, ln = r["market"], r["line"]
            if r["p_over"] is None or not all(m in got[x] for x in RULES):
                continue
            p = {x: GP.p_over(got[x][m], ln) for x in RULES}
            if None not in p.values():
                self.bets.append({"sim": sim, "season": self.season, "week": key[1], "player_id": key[0], "starter": key in self.exp, "moved": moved_,
                                  "swapped": swapped, "market": m, "line": ln, "p_dk": r["p_over"], "over_hit": bool(r["over_hit"]), "real": float(real.get(m, np.nan)),
                                  "p0": p["K0"], "p1": p["K6"], "mean0": float(got["K0"][m].mean()), "mean1": float(got["K6"][m].mean())})

    def save(self, out, name):
        Path(out).mkdir(parents=True, exist_ok=True)
        pl.DataFrame(self.rows, infer_schema_length=None).write_parquet(Path(out) / f"rows_{name}.parquet")
        pl.DataFrame(self.bets, infer_schema_length=None).write_parquet(Path(out) / f"bets_{name}.parquet")
        print(name, "rows", len(self.rows), "bets", len(self.bets), flush=True)


def seed(season, week, pid, n):
    return np.random.default_rng([season, week, int(pid[-5:]), n])


def finish(smp, r, rate, pools, rng):
    ev = SE.add_events(smp, r, rate, pools, rng)
    smp = {**smp, "tds": ev["tds"]}
    if "pass_yds" in smp:
        smp.update(pass_td=ev["pass_td"], pass_int=ev["pass_int"], pass_rush_yds=smp["pass_yds"] + smp["rush_yds"])
    return smp


# ------------------------------------------------------------------------------------------- the simulators

def volumes(which, season, cache, ftn, csv, out):
    season = int(season)
    if which == "older":
        import gamesim_props_eval as G
        g, att, car = G.game_volumes(cache, [season])
    else:
        import mix_v2_check as V2
        g, att, car = V2.next_volumes(cache, ftn, csv, [season], SIMS_SPLIT, 101)
    keep = np.flatnonzero((g["week"] <= (PREP.LAST_2026 if season == 2026 else 18)).to_numpy())
    Path(out).mkdir(parents=True, exist_ok=True)
    np.savez_compressed(Path(out) / f"vol_{which}_{season}.npz", att=att[keep].astype(np.int16), car=car[keep].astype(np.int16),
                        week=g["week"].to_numpy()[keep], home=g["home_team"].to_numpy()[keep].astype(str), away=g["away_team"].to_numpy()[keep].astype(str))
    print("volumes", which, season, len(keep), "games, mean attempts", round(float(att[keep].mean()), 2), flush=True)


def alone(season, lines_dir, out):
    """The standalone prop simulator, fitted on the season before, as scripts/edge_sims.py and the first confirm."""
    season = int(season)
    sim, rows = rows_for(season, season - 1, [season - 1, season])
    exp = {(p, w) for p, s, w in expected().iter_rows() if s == season}
    book, rate, mv = Book(season, exp, lines_of(lines_dir, season)), event_rates(season), moved(rows)
    for key, r0 in rows["K0"].items():
        if r0["pos"] != "QB" or not (key in exp or key in book.lines):
            continue
        got = {}
        for rule in RULES:
            r = rows[rule][key]
            got[rule] = finish(SIM.simulate_row(r, sim.vol, sim.pools, seed(season, key[1], key[0], 0), SIMS_SPLIT), r, rate[key], sim.pools, seed(season, key[1], key[0], 1))
        book.add("standalone", key, "QB", got, PROPS, key in mv)
    book.save(out, f"standalone_{season}")


def split(season, lines_dir, out):
    season = int(season)
    sim, rows = layer(season)
    exp = {(p, w) for p, s, w in expected().iter_rows() if s == season}
    rate, mv, size = event_rates(season), moved(rows), ML.nb_size()
    for which in ("older", "next"):
        if not (Path(out) / f"vol_{which}_{season}.npz").exists() or (Path(out) / f"rows_{which}_split_{season}.parquet").exists():
            print(which, season, "skipped: no volumes yet, or done already", flush=True)
            continue
        z = np.load(Path(out) / f"vol_{which}_{season}.npz")
        idx = {}
        for i, (w, h, a) in enumerate(zip(z["week"], z["home"], z["away"])):
            idx[(int(w), fr(str(h)))], idx[(int(w), fr(str(a)))] = (i, 0), (i, 1)
        att, car, book = z["att"], z["car"], Book(season, exp, lines_of(lines_dir, season))
        for key, r0 in rows["K0"].items():
            gi = idx.get((key[1], fr(r0["team"])))
            if r0["pos"] != "QB" or gi is None or not (key in exp or key in book.lines):
                continue
            got = {}
            for rule in RULES:
                r = rows[rule][key]
                s = GP.simulate_row_vol(r, att[gi[0], :, gi[1]], car[gi[0], :, gi[1]], sim.pools, seed(season, key[1], key[0], 0), "nb", size)
                got[rule] = finish(s, r, rate[key], sim.pools, seed(season, key[1], key[0], 1))
            book.add(f"{which}, split", key, "QB", got, PROPS, key in mv)
        book.save(out, f"{which}_split_{season}")


def named(which, season, cache, ftn, csv, lines_dir, out):
    import gamesim_players as GPL
    from nflbet.gamesim import next_version as NV, package as PK, players as PL, wintotal as WT
    season = int(season)
    sim, rows = layer(season)
    exp = {(p, w) for p, s, w in expected().iter_rows() if s == season}
    book, mv = Book(season, exp, lines_of(lines_dir, season)), moved(rows)
    G = GPL.setup(cache, [season])
    c = float(json.loads((BT / "gamesim_players_c.json").read_text())["chosen"])
    ros = {rule: PL.rosters(pl.DataFrame(list(rows[rule].values()), infer_schema_length=None), G["f_scr"]) for rule in RULES}
    touched = {(season, w, fr(rows["K0"][(p, w)]["team"])) for p, w in mv}
    last = PREP.LAST_2026 if season == 2026 else 18
    games = G["games"].filter(pl.col("week") <= last).sort("week", "game_id")
    if which == "next":
        ss = range(2015, season + 1)
        pbp = pl.concat([pl.read_parquet(f"{cache}/pbp_{s}.parquet") for s in ss], how="diagonal_relaxed")
        f = pl.concat([pl.read_parquet(f"{ftn}/ftn_charting_{s}.parquet") for s in range(2022, season + 1)], how="diagonal_relaxed")
        inj, snaps, players = (pl.read_parquet(f"{cache}/{n}.parquet") for n in ("injuries", "snaps", "players"))
        qb = NV.qb_injury_shift(pbp, G["sched"], inj, snaps, players)
        pa = NV.play_action_shift(pbp.filter(pl.col("season") >= 2022), f)
        inp = PK.build(pbp, season - 1, WT.z_values(WT.load_win_totals(csv), "zp"))

    def play(rule, g, n):
        """(runs, (home roster, away roster)) of one game."""
        r0 = g.row(0, named=True)
        pair = tuple(ros[rule][(season, r0["week"], fr(r0[t]))] for t in ("home_team", "away_team"))
        if which == "older":
            _, res, pairs, _, _ = PL.simulate(g, G["fac"], G["tb"], G["kicks"], G["xps"], G["k"]["hfa"], ros[rule], SIMS_NAMED, c, seed=50500 + n, shift=G["shift"])
            return res[0], pairs[0]
        roster = PL.draw([pair], SIMS_NAMED, c, np.random.default_rng(303 + n))
        NV.simulate(g, inp, pa, qb, sims=SIMS_NAMED, seed=303 + n, roster=roster)
        return roster["out"], pair

    team_rows: dict = {}
    for (p, w), r in rows["K0"].items():
        team_rows.setdefault((season, w, fr(r["team"])), []).append((p, w, r["pos"]))
    for n in range(games.height):
        g = games[n]
        r0 = g.row(0, named=True)
        teams = [(season, r0["week"], fr(r0[t])) for t in ("home_team", "away_team")]
        if any(t not in ros["K0"] for t in teams):
            continue
        base = play("K0", g, n)
        runs = {"K0": base, "K6": play("K6", g, n) if any(t in touched for t in teams) else base}
        for side, t in enumerate(teams):
            for p, w, pos in team_rows[t]:
                if not (((p, w) in exp) or (pos == "QB" and (p, w) in book.lines) or t in touched):
                    continue
                got = {}
                for rule in RULES:
                    res, pair = runs[rule]
                    smp = PL.player_samples(res, pair, side, p)
                    if not smp and pos != "QB":
                        break
                    if not smp:                                                      # neither the passer nor given a carry: no line in any run
                        smp = {m: np.zeros(SIMS_NAMED) for m in ("rush_att", "rush_yds", "rec", "rec_yds")}
                    smp.update({k: v for k, v in SE.play_events(res, pair, side, p).items() if k in ("tds", "pass_td", "pass_int")})
                    if pos == "QB" and "pass_yds" not in smp:                        # another quarterback throws in every run
                        smp.update({m: np.zeros(SIMS_NAMED) for m in ("pass_att", "pass_cmp", "pass_yds", "pass_td", "pass_int")})
                    smp.setdefault("tds", np.zeros(SIMS_NAMED))
                    if pos == "QB":
                        smp["pass_rush_yds"] = smp["pass_yds"] + smp["rush_yds"]
                    got[rule] = smp
                if len(got) == 2:
                    swapped = ros["K0"][t]["qb"] != ros["K6"][t]["qb"]
                    book.add(f"{which}, named", (p, w), pos, got, PROPS if pos == "QB" else MATES, t in touched, swapped)
        if n % 50 == 0:
            print(which, season, n, "of", games.height, flush=True)
    book.save(out, f"{which}_named_{season}")


# ------------------------------------------------------------------------------------------- the known answers

def selftest(cache):
    PREP.guard()
    pw, _ = E.inputs(PREP.SEASONS)
    sim = SIM.Simulator(fit_season=2024, seasons=[2023, 2024])
    own = SIM.rates(sim.pg, sim.pos_mean)
    assert own.sort(KEY).equals(FS.rates(sim.pg, sim.pos_mean, "K0", pw, expected()).select(own.columns).sort(KEY)), "1: no rule is not the simulator's own rates"
    # 2. a made-up quarterback: 3 full games of 30 of 30 team throws, 2 relief games of 3 of 33, then the game to forecast
    pg = pl.DataFrame([{"player_id": "X", "season": 2024, "week": w, "team": "AAA", "opp": "BBB", "pos": "QB", "targets": 0.0, "receptions": 0.0, "receiving_yards": 0.0,
                        "carries": c, "rushing_yards": 4.0 * c, "attempts": a, "completions": a / 1.5, "passing_yards": 7.0 * a, "team_att": t, "team_car": 25.0, "team_tgt": t,
                        "t": 202400 + w} for w, a, t, c in ((1, 30.0, 30.0, 5.0), (2, 30.0, 30.0, 5.0), (3, 3.0, 33.0, 0.0), (4, 30.0, 30.0, 5.0), (5, 3.0, 33.0, 0.0), (6, 30.0, 30.0, 5.0))],
                      schema_overrides={"season": sim.pg.schema["season"], "week": sim.pg.schema["week"], "t": sim.pg.schema["t"]})
    snap = pl.DataFrame({"player_id": ["X"] * 6, "season": [2024] * 6, "week": [1, 2, 3, 4, 5, 6], "offense_pct": [1.0, 0.9, 0.1, 1.0, 0.49, 1.0]})
    ex = pl.DataFrame({"player_id": ["X"], "season": [2024], "week": [6]}).with_columns(pl.col("season").cast(pg.schema["season"]), pl.col("week").cast(pg.schema["week"]))
    snap = snap.with_columns(pl.col("season").cast(pg.schema["season"]), pl.col("week").cast(pg.schema["week"]))
    r0, r6 = (FS.rates(pg, sim.pos_mean, r, snap, ex).filter(pl.col("week") == 6).row(0, named=True) for r in RULES)
    assert abs(r0["att_share"] - 96 / 156) < 1e-12 and abs(r0["car_share"] - 15 / 125) < 1e-12, r0
    assert abs(r6["att_share"] - 1.0) < 1e-12 and abs(r6["car_share"] - 15 / 75) < 1e-12, r6
    w5 = FS.rates(pg, sim.pos_mean, "K6", snap, ex).filter(pl.col("week") == 5).row(0, named=True)
    assert abs(w5["att_share"] - 93 / 123) < 1e-12, "a week he is not expected to start must not change"
    # 3 and 4. same rule on both sides; a share cut to half, on 2024's unmoved starters
    s, rows = layer(2024)
    mv, real, exp = moved(rows), actuals(2024), {(p, w) for p, y, w in expected().iter_rows() if y == 2024}
    err = {"same": [], "a": [], "half": []}
    for key in sorted(k for k in exp if k in rows["K0"] and k not in mv and k in real)[:250]:
        r = rows["K0"][key]
        for name, q in (("a", r), ("same", rows["K6"][key]), ("half", {**r, "att_share": r["att_share"] / 2})):
            x = SIM.simulate_row(q, s.vol, s.pools, seed(2024, key[1], key[0], 0), 1000)["pass_att"]
            err[name].append(float(S.crps_samples(x[None, :], np.array([real[key]["pass_att"]], float))[0]))
    a, same, half = (float(np.mean(err[n])) for n in ("a", "same", "half"))
    assert err["a"] == err["same"], "3: the same rates did not give the same error"
    assert half > a, "4: halving the share did not raise the error"
    print("1 own rates equal; 2 hand case right; 3 identical forecasts, difference 0; 4 error on passing attempts", round(a, 3), "share halved", round(half, 3))


# ------------------------------------------------------------------------------------------- report

def boot(num, den, weeks, reps=4000):
    """Percent change sum(num)/sum(den) and its range, whole weeks resampled. num = new - old, den = old."""
    ids, inv = np.unique(weeks, return_inverse=True)
    a, b = np.bincount(inv, weights=num), np.bincount(inv, weights=den)
    pick = np.random.default_rng(0).integers(0, len(ids), (reps, len(ids)))
    return float(num.sum() / den.sum()), a[pick].sum(1) / b[pick].sum(1)


def line(est, d):
    two = min(1.0, 2 * min((np.sum(d <= 0) + 1) / (len(d) + 1), (np.sum(d >= 0) + 1) / (len(d) + 1)))
    helps = float((d < 0).mean() + (d == 0).mean() / 2)
    return {"change": round(100 * est, 2), "helps": round(100 * helps, 1), "low": round(100 * float(np.quantile(d, .025)), 2), "high": round(100 * float(np.quantile(d, .975)), 2), "p": round(float(two), 4)}


def ll(p, y):
    p = np.clip(p, 0.02, 0.98)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def report(out):
    out = Path(out)
    cast = [pl.col("season").cast(pl.Int64), pl.col("week").cast(pl.Int64)]
    d = pl.concat([pl.read_parquet(f).with_columns(cast) for f in sorted(out.glob("rows_*.parquet"))]).with_columns((pl.col("season") * 100 + pl.col("week")).alias("t"))
    b = pl.concat([pl.read_parquet(f).with_columns(cast) for f in sorted(out.glob("bets_*.parquet"))]).with_columns((pl.col("season") * 100 + pl.col("week")).alias("t"))
    periods = {"2026": pl.col("season") == 2026, "2024-2025": pl.col("season") < 2026}
    res: dict = {"props": [], "mean": [], "mates": [], "mix": [], "refit": [], "lines": []}
    for per, f in periods.items():
        s = d.filter(f, pl.col("starter"))
        for (sim,), g in s.group_by("sim", maintain_order=True):
            draws, ests = [], []
            for m in PROPS:
                x = g.filter(pl.col("market") == m).sort("t", "player_id")
                k0, k1, t = x["k0"].to_numpy(), x["new"].to_numpy(), x["t"].to_numpy()
                est, dr = boot(k1 - k0, k0, t)
                draws.append(dr), ests.append(est)
                mv = x.filter(pl.col("moved"))
                res["props"].append({"period": per, "sim": sim, "prop": m, "n": x.height, "moved": mv.height, **line(est, dr),
                                     "miss0": round((x["mean0"] - x["real"]).abs().mean(), 3), "miss1": round((x["mean1"] - x["real"]).abs().mean(), 3),
                                     "mv_fc0": round(mv["mean0"].mean(), 2), "mv_fc1": round(mv["mean1"].mean(), 2), "mv_real": round(mv["real"].mean(), 2),
                                     "mv_change": round(100 * (mv["new"].sum() / mv["k0"].sum() - 1), 2)})
            res["mean"].append({"period": per, "sim": sim, **line(float(np.mean(ests)), np.mean(draws, axis=0))})
        for (sim, m), x in d.filter(f, ~pl.col("starter")).group_by("sim", "market", maintain_order=True):
            if "named" in sim and x["k0"].sum() > 0:
                est, dr = boot((x["new"] - x["k0"]).to_numpy(), x["k0"].to_numpy(), x["t"].to_numpy())
                res["mates"].append({"period": per, "sim": sim, "prop": m, "n": x.height, **line(est, dr)})
    # chances at DraftKings' lines
    cal = json.loads((BT / "sim_calibration.json").read_text())["constants"]
    cf = {"older, split": ("Props mix v1", ML.coefs()), "next, split": ("Props mix v2", json.loads((BT / "mix_v2_coefs.json").read_text())["coefs"])}
    b = b.with_columns(pl.col("over_hit").cast(pl.Float64).alias("y"))

    joint: dict = {}

    def price(name, per, m, x, p0, p1, to):
        y, t = x["y"].to_numpy(), x["t"].to_numpy()
        a, c = ll(p0, y), ll(p1, y)
        est, dr = boot(c - a, np.ones(len(a)), t)
        if to == "mix" and per == "2026" and m in ("pass_att", "pass_cmp", "pass_yds"):
            joint.setdefault(name, []).append((est, dr))
        res[to].append({"period": per, "model": name, "prop": m, "n": x.height, "moved": int(x["moved"].sum()), "ll_now": round(float(a.mean()), 4), "ll_fix": round(float(c.mean()), 4),
                        "dk": round(float(ll(x["p_dk"].to_numpy(), y).mean()), 4), **{k: (round(v / 100, 5) if k in ("change", "low", "high") else v) for k, v in line(est, dr).items()}})
    for per, f in periods.items():
        for (sim,), g in b.filter(f).group_by("sim", maintain_order=True):
            for m in ML.MARKETS + ["pass_td", "pass_int", "pass_rush_yds"]:
                x = g.filter(pl.col("market") == m).sort("t", "player_id")
                if not x.height:
                    continue
                p0, p1 = x["p0"].to_numpy(), x["p1"].to_numpy()
                price(sim, per, m, x, p0, p1, "lines")
                if sim == "standalone" and m in cal:
                    q = lambda p, m=m: 1 / (1 + np.exp(-(cal[m][0] + cal[m][1] * np.log(np.clip(p, .01, .99) / (1 - np.clip(p, .01, .99))))))  # noqa: E731
                    price("player_sim_recalibrated", per, m, x, q(p0), q(p1), "mix")
                if sim in cf and m in ML.GROUPS:
                    mix = lambda p, m=m, c=cf[sim][1]: ML.mix([m] * len(p), x["p_dk"].to_numpy(), p, c)  # noqa: E731
                    price(cf[sim][0], per, m, x, mix(p0), mix(p1), "mix")
    import gamesim_calibration as CAL
    for sim, (name, frozen) in cf.items():
        g = b.filter(pl.col("sim") == sim, pl.col("market").is_in([m for m, v in ML.GROUPS.items() if v == "passing"])).sort("t", "player_id", "market")
        fit = g.filter(pl.col("season") == 2024)
        w = {r: CAL.fit_logit(np.c_[np.ones(fit.height), ML._lg(fit["p_dk"].to_numpy()), ML._lg(fit[r].to_numpy())], fit["y"].to_numpy()).tolist() for r in ("p0", "p1")}
        for yr in (2025, 2026):
            for m in ("pass_att", "pass_cmp", "pass_yds"):
                x = g.filter(pl.col("season") == yr, pl.col("market") == m)
                if x.height:
                    p = {r: ML.mix([m] * x.height, x["p_dk"].to_numpy(), x[r].to_numpy(), {**frozen, "passing": w[r]}) for r in w}
                    price(name + ", weights refitted", str(yr), m, x, p["p0"], p["p1"], "refit")
        res.setdefault("weights", {})[name] = {"frozen": frozen["passing"], "refit now": w["p0"], "refit with fix": w["p1"]}
    res["swapped"] = d.filter("swapped", pl.col("starter"), pl.col("market") == "pass_yds").group_by("sim", "season").len().sort("sim", "season").to_dicts()
    # Holm over the 8 rows on 2026: the average change over a simulator's nine prop types, or over a line row's three passing props
    ps = {x["sim"]: x["p"] for x in res["mean"] if x["period"] == "2026"}
    ps |= {n: line(float(np.mean([e for e, _ in v])), np.mean([z for _, z in v], axis=0))["p"] for n, v in joint.items()}
    top, res["holm"] = 0.0, []
    for i, (n, q) in enumerate(sorted(ps.items(), key=lambda z: z[1])):
        top = max(top, min(1.0, (len(ps) - i) * q))
        res["holm"].append({"row": n, "p": q, "adjusted": round(top, 4)})
    (out / "report.json").write_text(json.dumps(res, indent=1) + "\n")
    with pl.Config(tbl_rows=200, tbl_cols=30, tbl_width_chars=250, tbl_hide_dataframe_shape=True, tbl_hide_column_data_types=True):
        for k, v in res.items():
            print("\n" + k)
            print(pl.DataFrame(v) if isinstance(v, list) else json.dumps(v))


def done(a: list[str]) -> bool:
    """A finished piece is not run again."""
    name = {"volumes": lambda: f"vol_{a[1]}_{a[2]}.npz", "named": lambda: f"rows_{a[1]}_named_{a[2]}.parquet"}.get(a[0])
    return bool(name) and (Path(a[-1]) / name()).exists()


if __name__ == "__main__":
    if done(sys.argv[1:]):
        sys.exit(0)
    {"selftest": selftest, "volumes": volumes, "alone": alone, "split": split, "named": named, "report": report}[sys.argv[1]](*sys.argv[2:])
