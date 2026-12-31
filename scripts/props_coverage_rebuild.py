"""Coverage inside Engine A, the simulators and the props mix (docs/props_coverage_rebuild_preregistration.md). Research only.

  volumes <older|next> <without|with> <season> <cache> <ftn dir>   team attempts and carries, 4,000 runs
  engine_a <arm> <season> [seed]   arm: without, with, zero or shuffle1..5
  layers <arm> <season>        the player simulator and the player layer on both simulators' volumes
  full <cache>                 the player game simulator, from the runs of scripts/gamesim_shells.py
  count | score                -> data/backtests/props_coverage_rebuild.json
Chances: data/cache/coverage_rebuild/<arm>__<model>__<season>.parquet (market, game_id, player_id, line, p)."""
from __future__ import annotations

import json
import sys

import numpy as np
import polars as pl

import coverage_inputs as CI
import props_coverage as PC
from nflbet.config import ROOT
from nflbet.gamesim import shells as SH

OUT = ROOT / "data/cache/coverage_rebuild"
RESULT = ROOT / "data/backtests"
SIMS, DRAWS, SHUFFLES, SEEDS_A = 4000, 20_000, 5, 4
MK = ["rec", "rec_yds", "pass_yds"]
PASSING = ["pass_yds", "pass_att", "pass_cmp"]                       # the props mix fits one set of weights on all three
COLS = {"rec": "receptions", "rec_yds": "receiving_yards", "pass_yds": "passing_yards", "pass_att": "attempts", "pass_cmp": "completions"}
A, S1, OLD, NEXT, FULL = "Engine A-1.0", "player simulator", "player layer, older simulator", "player layer, next version", "player game simulator"
MIXES = {"props mix": OLD, "props mix v2": NEXT}
sig = PC.sig
lo = lambda p: np.log(p / (1 - p))  # noqa: E731


def coverage(arm: str) -> pl.DataFrame:
    x = PC.inputs()
    if arm.startswith("shuffle"):
        return CI.shuffled(x, 100 + int(arm[7:]))
    return x if arm == "with" else x.with_columns([pl.lit(0.0).alias(n) for n in CI.NAMES])


def table(arm: str) -> dict:
    """{(player_id, game_id): (share, catch, yards per catch: log changes; completion log-odds, yards per completion log)}"""
    x = coverage(arm).filter(pl.col("season").is_in([2024, 2025]))
    return {(a, b): v for a, b, *v in x.select("player_id", "game_id", "cv_share", "cv_catch", "cv_ypc", "cv_comp", "cv_off_ypc").iter_rows()}


def split(ts: np.ndarray, p: np.ndarray, y: np.ndarray, m: np.ndarray, team: tuple[float, float]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """One team's target shares, catch rates and yards per catch with piece 1 (log changes m [k, 3]) and then piece 2 (team).
    Piece 1 keeps the shares' sum, the team's completion rate and its yards per completion."""
    t2 = ts * np.exp(m[:, 0])
    t2 *= ts.sum() / t2.sum()
    z, goal, d = lo(p) + m[:, 1] / (1 - p), (ts * p).sum(), 0.0
    for _ in range(30):
        q = sig(z + d)
        d -= ((t2 * q).sum() - goal) / (t2 * q * (1 - q)).sum()
    q, y2 = sig(z + d), y * np.exp(m[:, 2])
    y2 = y2 * ((ts * p * y).sum() / (ts * p).sum()) / ((t2 * q * y2).sum() / (t2 * q).sum())
    return t2, sig(z + d + team[0]), y2 * np.exp(team[1])


# ---------------------------------------------------------------- Engine A

class Beta:
    """The run's random numbers, with the catch-rate posterior's mean moved (its first and only beta draw)."""

    def __init__(self, rng, shift):
        self._rng, self._shift = rng, shift

    def __getattr__(self, n):
        return getattr(self._rng, n)

    def beta(self, a, b, size=None):
        n, p = a + b, a / (a + b)
        q = sig(lo(p) + self._shift)
        return self._rng.beta(n * q, n * (1 - q), size=size)


def patch_a(tab: dict) -> None:
    from nflbet.engine.replication import efficiency as E, model as M, opportunity as O
    simulate, shares, factor = M.simulate, O.expected_shares, E.factor

    def moved(P, sums, rows, sims, rng, index=None, side=0, trace=None):
        none = (0.0,) * 5
        v = np.array([tab.get(k, none) for k in zip(rows["player_id"].to_list(), rows["game_id"].to_list())])
        if not v.any():
            return simulate(P, sums, rows, sims, rng, index, side, trace)
        pos, e, o = M._pos(rows), P["eff"], P["opp"]["targets"]
        ts = shares(rows[f"p_targets_{o['window']}"].to_numpy().astype(float), rows[f"p_team_targets_{o['window']}"].to_numpy().astype(float),
                    M._lookup(o["prior"], pos), o["m"], o["other"])
        rate, c = np.append(M._lookup(e["catch_rate"], pos), e["catch_rate"]["OTH"]), e["c"]["catch"]
        rh, th = np.append(M._hist(rows, "receptions"), 0.0), np.append(M._hist(rows, "targets"), 0.0)
        a, b = c * rate + rh, c * (1 - rate) + np.maximum(th - rh, 0)
        p, mu = a / (a + b), M._lookup(e["mu"]["rec"], np.append(pos, "OTH"))
        y = mu * np.append(factor(M._hist(rows, "receiving_yards"), M._hist(rows, "receptions"), mu[:-1], e["c"]["rec"]), 1.0)
        m = np.vstack([v[:, :3], np.zeros(3)])
        t2, p2, y2 = split(ts, p, y, m, tuple(np.median(v[:, 3:], axis=0)))
        calls = {"shares": 0, "factor": 0}

        def shares2(*a_):
            calls["shares"] += 1
            return t2 if calls["shares"] == 1 else shares(*a_)

        def factor2(*a_):
            calls["factor"] += 1
            return factor(*a_) * (y2 / y)[:-1] if calls["factor"] == 1 else factor(*a_)
        O.expected_shares, E.factor = shares2, factor2
        try:
            return simulate(P, sums, rows, sims, Beta(rng, lo(p2) - lo(p)), index, side, trace)
        finally:
            O.expected_shares, E.factor = shares, factor
            assert calls == {"shares": 2, "factor": 2}, calls
    M.simulate = moved


def engine_a(arm: str, season: int, seed: int = 0) -> None:
    """seed 0 = the saved chances' own random numbers; seeds 1-3 (Amendment 1) are saved as <arm>.s<seed> and averaged when read."""
    import allmodels_test as AT
    import edge_chances as EC
    first = np.random.default_rng
    if seed:
        np.random.default_rng = lambda s=None: first([s[0] + 10 * seed, s[1]] if isinstance(s, list) else s)
    EC.ERA = {**EC.ERA, "old": (season,)}
    if arm != "without":
        patch_a(table(arm))
    name = f"{arm}.s{seed}" if seed else arm
    AT.save = lambda _, parts: keep(name, A, season, pl.concat([p for p in parts if p.height and p["market"][0] in MK]))
    setup = EC.setup

    def again(era):
        r = setup(era)
        AT.save = lambda _, parts: keep(name, A, season, pl.concat([p for p in parts if p.height and p["market"][0] in MK]))
        return r
    EC.setup = again
    EC.a10("old")


def keep(arm: str, model: str, season: int, d: pl.DataFrame) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    d = d.select("market", "game_id", "player_id", "line", "p").sort("market", "game_id", "player_id", "line")
    assert d.height and d["p"].is_between(0, 1).all()
    d.write_parquet(OUT / f"{arm}__{model}__{season}.parquet")
    print(arm, model, season, d.height, flush=True)


# ---------------------------------------------------------------- the simulators

def volumes(which: str, arm: str, season: int, cache: str, ftn_dir: str) -> None:
    from nflbet.gamesim import engine as E, league as L, next_version as NV, package as PK, run as R, teams as TM, wintotal as WT  # noqa: F401
    pbp = pl.concat([pl.read_parquet(f"{cache}/pbp_{s}.parquet") for s in range(2015, season + 1)], how="diagonal_relaxed")
    sched, inj, snaps, players = (pl.read_parquet(f"{cache}/{n}.parquet") for n in ("schedules", "injuries", "snaps", "players"))
    games = sched.filter(pl.col("game_type") == "REG", pl.col("season") == season).select(
        "season", "week", "game_id", "home_team", "away_team", (pl.col("location") == "Neutral").alias("neutral")).sort("week", "game_id")
    qb, cov = NV.qb_injury_shift(pbp, sched, inj, snaps, players), {}
    if arm == "with":
        f = pl.read_parquet(PC.EDGE / "frame.parquet", columns=["player_id", "game_id", "season", "team"]).filter(pl.col("season") == season)
        for g, t, c, s, i, y in (f.join(PC.inputs().drop("season"), on=PC.K).group_by("game_id", "team").agg(
                pl.col("cv_comp", "cv_sack", "cv_int", "cv_off_ypc").median()).sort("game_id", "team").iter_rows()):
            cov[(g, SH.FRANCHISE.get(t, t))] = {"comp": c, "sack": s, "int": i, "ypc": y}
        print("offenses with a shift", sum(any(v.values()) for v in cov.values()), "of", 2 * games.height, flush=True)
    if which == "older":
        kk, tables = (json.loads((RESULT / f"gamesim_{n}.json").read_text()) for n in ("constants", "league"))
        fac = TM.factors(TM.game_stats(pbp, tables), kk["league"], kk["h"], kk["k"], kk["r"])
        out, _, att, car = R.simulate_games(games, fac, E.Tables(tables), *R.kick_pools(pbp), kk["hfa"], sims=SIMS, seed=202, shift=NV.add(qb, cov), want_counts=True)
    else:
        ftn = pl.concat([pl.read_parquet(f"{ftn_dir}/ftn_charting_{s}.parquet").drop("date_pulled", strict=False) for s in range(2022, season + 1)], how="diagonal_relaxed")
        inp = PK.build(pbp, season - 1, WT.z_values(WT.load_win_totals(f"{cache}/win_totals.csv"), "zp"))
        pa = NV.play_action_shift(pbp.filter(pl.col("season") >= 2022), ftn)
        out, _, att, car = NV.simulate(games, inp, NV.add(pa, cov), qb, sims=SIMS, seed=202, want_counts=True)
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / f"volumes_{which}_{arm}_{season}.npz", att=att.astype(np.int16), car=car.astype(np.int16), week=out["week"].to_numpy(),
                        home=out["home_team"].to_numpy().astype(str), away=out["away_team"].to_numpy().astype(str))
    print(which, arm, season, att.mean(), car.mean(), flush=True)


def moved_rows(rows: list[dict], season: int, tab: dict, game: dict) -> dict:
    """{(player_id, week): the simulator's input row with both pieces}."""
    teams: dict = {}
    for r in rows:
        teams.setdefault((r["week"], r["team"]), []).append(r)
    out = {}
    for (w, t), rs in teams.items():
        g = game.get((w, SH.FRANCHISE.get(t, t)))
        v = np.array([tab.get((r["player_id"], g), (0.0,) * 5) for r in rs])
        rs = [dict(r) for r in rs]
        if v.any():
            team = tuple(np.median(v[v.any(1)][:, 3:], axis=0))
            on = [i for i, r in enumerate(rs) if (r["tgt_share"] or 0) > 0]
            if on:
                p = np.clip([rs[i]["catch"] for i in on], 0.05, 0.99)
                t2, p2, y2 = split(np.array([rs[i]["tgt_share"] for i in on]), p, np.array([rs[i]["ypr"] for i in on], float), v[on][:, :3], team)
                for i, a, b, c in zip(on, t2, p2, y2):
                    rs[i].update(tgt_share=float(a), catch=float(b), ypr=float(c))
            for r in rs:
                if r["pos"] == "QB":
                    r.update(cmp=float(sig(lo(np.clip(r["cmp"], 0.3, 0.85)) + team[0])), ypcmp=r["ypcmp"] * float(np.exp(team[1])))
        out.update({(r["player_id"], w): r for r in rs})
    return out


def layers(arm: str, season: int) -> None:
    from nflbet.gamesim import mix_live as ML, props as GP
    from nflbet.props import sim as S
    lines = pl.read_parquet(PC.EDGE / "lines.parquet").filter(pl.col("season") == season, pl.col("market").is_in([*MK, *PASSING]))
    want: dict = {}
    for r in lines.iter_rows(named=True):
        want.setdefault((r["player_id"], r["week"]), []).append((r["market"], r["line"], r["game_id"]))
    sim, size = S.Simulator(fit_season=season - 1, seasons=[season - 1, season]), ML.nb_size()
    rows = list(S.inputs(sim.pg, sim.sched, season, sim.pos_mean, sim.dfac).iter_rows(named=True))
    game = {}
    for g in pl.read_parquet(PC.EDGE / "frame.parquet", columns=["season", "week", "team", "game_id"]).filter(pl.col("season") == season).unique().iter_rows(named=True):
        game[(g["week"], SH.FRANCHISE.get(g["team"], g["team"]))] = g["game_id"]
    moved = moved_rows(rows, season, table(arm), game) if arm != "without" else {(r["player_id"], r["week"]): r for r in rows}
    vol = {}
    for name, which in ((OLD, "older"), (NEXT, "next")):
        f = OUT / f"volumes_{which}_{'with' if arm == 'with' else 'without'}_{season}.npz"
        if arm.startswith("shuffle") and name == NEXT:
            continue
        z = dict(np.load(f))                                              # read once: every look into the file unpacks it again
        vol[name] = {(int(w), SH.FRANCHISE.get(str(t), str(t))): (z["att"][i, :, s], z["car"][i, :, s]) for i, w in enumerate(z["week"])
                     for s, t in ((0, z["home"][i]), (1, z["away"][i]))}
    res: dict = {n: [] for n in (S1, *vol)}
    for key, x in want.items():
        r = moved.get(key)
        if r is None:
            continue
        seed = [31, key[1], int(key[0].split("-")[1])]
        s = S.simulate_row(r, sim.vol, sim.pools, np.random.default_rng(seed), n=DRAWS)
        res[S1] += [(m, g, key[0], ln, float(np.mean(s[m] > ln))) for m, ln, g in x if m in s]
        for name, v in vol.items():
            at = v.get((key[1], SH.FRANCHISE.get(r["team"], r["team"])))
            if at is None:
                continue
            att, car = (np.tile(a.astype(np.int64), DRAWS // SIMS) for a in at)
            s = GP.simulate_row_vol(r, att, car, sim.pools, np.random.default_rng(seed), "nb", size)
            res[name] += [(m, g, key[0], ln, q) for m, ln, g in x if m in s and (q := GP.p_over(s[m], ln)) is not None]
    for name, v in res.items():
        keep(arm, name, season, pl.DataFrame(v, schema=["market", "game_id", "player_id", "line", "p"], orient="row"))


def full(cache: str) -> None:
    """The player game simulator without coverage and with both pieces; two seeds averaged."""
    for season in (2024, 2025):
        d = pl.concat([pl.read_parquet(f"{cache}/shells_props_{season}_{i}.parquet") for i in (1, 2)]).filter(pl.col("market").is_in(MK))
        d = d.group_by("player_id", "week", "market", "line").agg(pl.col("p_off", "p_PT").mean(), pl.len()).filter(pl.col("p_off").is_not_nan(), pl.col("p_PT").is_not_nan())
        assert d["len"].max() == 2
        w = pl.read_parquet(PC.EDGE / "lines.parquet").filter(pl.col("season") == season).select("player_id", "week", "market", "line", "game_id").unique()
        d = d.join(w, on=["player_id", "week", "market", "line"], how="inner")
        for arm, c in (("without", "p_off"), ("with", "p_PT")):
            keep(arm, FULL, season, d.with_columns(pl.col(c).alias("p")))


# ---------------------------------------------------------------- scores

def read(arm: str, model: str) -> pl.DataFrame | None:
    if model == A and arm in ("without", "with"):
        d = pl.concat([pl.read_parquet(OUT / f"{arm}{x}__{A}__{s}.parquet") for x in ("", *(f".s{i}" for i in range(1, SEEDS_A))) for s in (2024, 2025)])
        d = d.group_by("market", *PC.K, "line").agg(pl.col("p").mean(), pl.len())
        assert (d["len"] == SEEDS_A).all()
        return d.drop("len").sort("market", *PC.K, "line")
    f = [OUT / f"{arm}__{model}__{s}.parquet" for s in (2024, 2025)]
    return pl.concat([pl.read_parquet(x) for x in f]).sort("market", *PC.K, "line") if all(x.exists() for x in f) else None


def both(model: str, arm: str = "with") -> pl.DataFrame:
    a, b, key = read("without", model), read(arm, model), ["market", *PC.K, "line"]
    j = a.join(b.rename({"p": "q"}), on=key, how="inner")
    assert a.height == b.height == j.height, model
    return j


def actual(market: str) -> pl.DataFrame:
    return (pl.scan_parquet(PC.EDGE / "frame.parquet").filter(pl.col("season").is_in([2024, 2025]), pl.col("played"))
            .select(*PC.K, pl.col(COLS[market]).fill_null(0).cast(pl.Float64).alias("y")).collect())


def mixed(layer: str, arm: str = "with", want: bool = False):
    """The props mix on a player layer: weights fitted on 2024 in each arm, chances for 2025."""
    from gamesim_calibration import fit_logit
    from nflbet.gamesim import mix_live as ML
    d = both(layer, arm)
    nv = pl.concat([PC.offers(m).filter(pl.col("line") == pl.col("dk_line")).select("market", *PC.K, "line", "nv_dk").drop_nulls().unique(["market", *PC.K, "line"], keep="first",
                    maintain_order=True) for m in COLS])
    d = d.join(nv, on=["market", *PC.K, "line"], how="inner").filter(pl.col("nv_dk").is_between(0.35, 0.65)).sort("market", *PC.K, "line")
    out, fits = [], {}
    for name, ms in (("receiving", ["rec", "rec_yds"]), ("passing", PASSING)):
        g = d.filter(pl.col("market").is_in(ms))
        y = pl.concat([actual(m).with_columns(pl.lit(m).alias("market")) for m in ms])
        t = g.filter(pl.col("game_id").str.starts_with("2024")).join(y, on=["market", *PC.K], how="inner").filter(pl.col("y") != pl.col("line")).sort("market", *PC.K)
        n, over = g.filter(pl.col("game_id").str.starts_with("2025")), (t["y"] > t["line"]).to_numpy().astype(float)
        for c in ("p", "q"):
            X = np.c_[np.ones(t.height), ML._lg(t["nv_dk"]), ML._lg(t[c])]
            w = fit_logit(X, over)
            fits[f"{name} {'without' if c == 'p' else 'with'}"] = [*w.tolist(), t.height]
            n = n.with_columns(pl.Series(c, sig(np.c_[np.ones(n.height), ML._lg(n["nv_dk"]), ML._lg(n[c])] @ w)))
        out.append(n.drop("nv_dk"))
    return (pl.concat(out), fits) if want else pl.concat(out)


def tables() -> tuple[dict, dict]:
    t, fits = {m: both(m) for m in (A, S1, OLD, NEXT, FULL)}, {}
    for name, layer in MIXES.items():
        t[name], fits[name] = mixed(layer, want=True)
    return t, fits


def at_dk(d: pl.DataFrame, t: pl.DataFrame, market: str, c: str) -> np.ndarray:
    return d.join(t.filter(pl.col("market") == market), on=[*PC.K, "line"], how="left", maintain_order="left")[c].cast(pl.Float64).fill_null(float("nan")).to_numpy()


def count() -> None:
    t, fits = tables()
    out = {"mix weights (intercept, DraftKings, simulator, 2024 lines)": fits}
    for m in MK:
        d = PC.dk_lines(PC.offers(m))
        for n, x in t.items():
            a, b = at_dk(d, x, m, "p"), at_dk(d, x, m, "q")
            ok = np.isfinite(a) & np.isfinite(b)
            c = int(((a[ok] > 0.5) != (b[ok] > 0.5)).sum())
            out[f"{m} | {n}"] = {"lines": int(ok.sum()), "picks_changed": c, "visible_change_points": round(280 * c ** 0.5 / int(ok.sum()), 2),
                                 "typical_move_points": round(100 * float(np.abs(a[ok] - b[ok]).mean()), 2)}
    print(json.dumps(out, indent=1))
    (RESULT / "props_coverage_rebuild_freeze.json").write_text(json.dumps(out, indent=1))


def score() -> None:
    t, fits = tables()
    res, ps = {"mix weights": fits}, []
    for m in MK:
        o, y = PC.offers(m), PC.outcomes(m)
        d = PC.dk_lines(o).join(y, on=PC.K, how="inner").filter(pl.col("y") != pl.col("line")).sort("season", "week", *PC.K)
        over, r = (d["y"] > d["line"]).to_numpy(), {}
        for n, x in t.items():
            v = PC.sides(d, over, at_dk(d, x, m, "p"), at_dk(d, x, m, "q"))
            for s in (2024, 2025):
                k = (d["season"] == s).to_numpy()
                a, b = at_dk(d, x, m, "p")[k], at_dk(d, x, m, "q")[k]
                ok = np.isfinite(a) & np.isfinite(b)
                v[str(s)] = [int(ok.sum()), int((((b > .5) == over[k]).astype(int) - ((a > .5) == over[k]))[ok].sum())]     # lines, net wins
            q = o.join(x.filter(pl.col("market") == m).select(*PC.K, "line", _a="p", _b="q"), on=[*PC.K, "line"], how="left", maintain_order="left").with_columns(
                pl.col("_a", "_b").cast(pl.Float64).fill_null(float("nan")))
            for view, f in (("price_and_model", PC.f1), ("moved_line", PC.moved_line)):
                v[view] = {"without": PC.settle(f(q, "_a"), y), "with": PC.settle(f(q, "_b"), y)}
            v["shuffled"] = []
            for i in range(1, SHUFFLES + 1):
                if read(f"shuffle{i}", n) is not None:
                    z = both(n, f"shuffle{i}")
                    v["shuffled"].append(PC.sides(d, over, at_dk(d, z, m, "p"), at_dk(d, z, m, "q"))["diff"])
            r[n], _ = v, ps.append((v["p"], m, n))
        res[m] = r
    held = 0.0
    for i, (p, m, n) in enumerate(sorted(ps)):
        held = max(held, min(1.0, p * (len(ps) - i)))
        res[m][n]["p_holm"] = held
    (RESULT / "props_coverage_rebuild.json").write_text(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    step, *a = sys.argv[1:]
    {"volumes": lambda: volumes(a[0], a[1], int(a[2]), *a[3:]), "engine_a": lambda: engine_a(a[0], *map(int, a[1:])), "layers": lambda: layers(a[0], int(a[1])),
     "full": lambda: full(a[0]), "count": count, "score": score}[step]()
