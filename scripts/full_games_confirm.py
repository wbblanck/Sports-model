"""The confirm of docs/full_games_preregistration.md on 2024-2025: each model under its frozen rule against K0.

    python scripts/full_games_confirm.py engine B-1.1      (and B-1.2)
    python scripts/full_games_confirm.py quick             forecasts under K0 and D
    python scripts/full_games_confirm.py simproj           the props simulator and the weighted projection, K6
    python scripts/full_games_confirm.py tabpfn T-props-1  (and T-props-2) D vs K0, context rows and features both rebuilt
    python scripts/full_games_confirm.py arms R-props-1    (and CatBoost) D vs K0 on B-1.2's inputs
    python scripts/full_games_confirm.py report            every saved run: estimate, chance of helping, 95% range

Each run writes per-row scores to data/cache/full_games/confirm/ (model, market, player, season, week, position, k0, new)."""
from __future__ import annotations

import os
import sys

if len(sys.argv) > 2 and sys.argv[1] == "engine":
    os.environ["ENGINE_B_VERSION"] = sys.argv[2]
if len(sys.argv) > 2 and sys.argv[1] == "arms":
    os.environ["ENGINE_B_VERSION"] = "B-1.2"
if len(sys.argv) > 2 and sys.argv[1] == "tabpfn":
    os.environ["ENGINE_B_VERSION"] = {"T-props-1": "B-1.1", "T-props-2": "B-1.2"}[sys.argv[2]]

import numpy as np
import polars as pl

from nflbet.config import ROOT

OUT = ROOT / "data" / "cache" / "full_games" / "confirm"
CONFIRM = (2024, 2025)
COLS = ["model", "market", "player_id", "season", "week", "position", "k0", "new", "moved"]
BOOT = 4000


def save(name: str, d: pl.DataFrame) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    assert not (OUT / f"{name}.parquet").exists(), f"{name} was already run: the confirm is one look"
    d.select(COLS).write_parquet(OUT / f"{name}.parquet")
    print(name, "saved", d.height)


def engine(recipe: str) -> None:
    import full_games_explore as E
    a = E.score(recipe, "K0", (E.FIT, E.TUNE), CONFIRM)
    b = E.score(recipe, "D", (E.FIT, E.TUNE), CONFIRM)
    j = a.select("player_id", "game_id", "market", "season", "week", "position", pl.col("crps").alias("k0"), pl.col("mean").alias("m0")).join(
        b.select("player_id", "game_id", "market", pl.col("crps").alias("new"), pl.col("mean").alias("m1")), on=["player_id", "game_id", "market"], how="inner")
    assert j.height == a.height == b.height
    save(f"engine_{recipe}", j.with_columns(pl.lit(recipe).alias("model"), ((pl.col("m1") - pl.col("m0")).abs() > 0.05 * pl.col("m0")).alias("moved")))


def quick() -> None:
    import full_games_quick as Q
    import mh_training as T
    import mh_training_eval as EV
    Q.SEASONS = (2021, 2022, 2023, *CONFIRM)
    for rule in ("K0", "D"):
        Q.build_to(rule, CONFIRM[-1])
        Q.forecast(rule, T.HEAVY)
    out = []
    for m in EV.ORDER:
        per = {}
        for rule in ("K0", "D"):
            Q.point(rule)
            d = Q.forecasts(m)
            y, season = d["outcome"].to_numpy(), d["season"].to_numpy()
            per[rule] = (d, {n: EV.scores(m, d[n].to_numpy(), y, season, CONFIRM) for n in EV.MODELS})
        (d0, s0), (d1, s1) = per["K0"], per["D"]
        assert d0.select("player_id", "game_id").equals(d1.select("player_id", "game_id")), "not the same rows"
        te = np.isin(d0["season"].to_numpy(), CONFIRM)
        a, b = d0["ridge_v3"].to_numpy(), d1["ridge_v3"].to_numpy()
        moved = np.abs(b - a) > 0.05 * np.maximum(np.abs(a), 1.0)
        keys = d0.filter(pl.Series(te)).select("player_id", "season", "week", "position")
        for n in EV.MODELS:
            out.append(keys.with_columns(pl.lit(n).alias("model"), pl.lit(m).alias("market"), pl.Series("k0", s0[n][te]), pl.Series("new", s1[n][te]), pl.Series("moved", moved[te])))
    save("quick", pl.concat(out))


def simproj() -> None:
    import full_games_explore as E
    import full_games_p1 as P1
    import full_games_sim as FS
    from nflbet.engine import scoring as S
    from nflbet.engine.data import nflverse as N
    from nflbet.engine.features import full_games as FG
    from nflbet.props import player_proj as P, sim as SIM
    rows = pl.read_parquet(OUT / "engine_B-1.1.parquet").select("market", "player_id", "season", "week", "position")
    ys = E.score_rows(CONFIRM)
    pw, _ = E.inputs(range(2010, max(CONFIRM) + 1))
    listed = pl.read_parquet(N.DIR / "features" / E.TABLE["B-1.2"]).filter(pl.col("listed") == 1)
    expected = FG.expected_qbs(listed).join(listed.select("player_id", "game_id", "season", "week"), on=["player_id", "game_id"]).select("player_id", "season", "week")
    rows = rows.join(ys, on=["market", "player_id", "season", "week"], how="left")
    assert rows["y"].null_count() == 0
    res = []
    for season in CONFIRM:
        sim = SIM.Simulator(fit_season=season - 1, seasons=[season - 1, season])
        by = {}
        for rule in ("K0", "K6"):
            x = FS.rates(sim.pg, sim.pos_mean, rule, pw, expected).filter(pl.col("season") == season).join(sim.sched, on=["season", "week", "team"], how="inner")
            by[rule] = {(r["player_id"], r["week"]): r for r in x.iter_rows(named=True)}
        for i, m in enumerate(FS.MARKETS):
            for r in rows.filter(pl.col("market") == m, pl.col("season") == season).iter_rows(named=True):
                k = (r["player_id"], r["week"])
                got = {}
                for rule in ("K0", "K6"):
                    if k in by[rule]:
                        rng = np.random.default_rng([season, i, r["week"], int(r["player_id"][-5:])])
                        d = SIM.simulate_row(by[rule][k], sim.vol, sim.pools, rng).get(m)
                        if d is not None:
                            got[rule] = (float(S.crps_samples(d[None, :], np.array([r["y"]]))[0]), float(d.mean()))
                if len(got) == 2:
                    res.append(("props simulator", m, r["player_id"], season, r["week"], r["position"], got["K0"][0], got["K6"][0],
                                abs(got["K6"][1] - got["K0"][1]) > 0.05 * got["K0"][1]))
    save("sim", pl.DataFrame(res, schema=COLS, orient="row"))
    hist = range(min(CONFIRM) - 3, max(CONFIRM) + 1)
    i32 = [pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32)]
    st, imp = P.stats(list(hist)).with_columns(i32), P.implied_points(list(hist)).with_columns(i32)
    params = P.fit(P.long(P.features(st, imp)).filter(pl.col("season") == min(CONFIRM) - 1))
    key = ["market", "player_id", "season", "week"]
    r32 = rows.with_columns(i32)
    exp32 = expected.with_columns(i32)
    a, b = (P1.projections(st, imp, params, rule, pw, exp32).join(r32.select(*key, "position"), on=key, how="inner") for rule in ("K0", "K6"))
    j = a.select(*key, "position", ((pl.col("proj") - pl.col("actual")) ** 2).alias("k0"), pl.col("proj").alias("m0")).join(
        b.select(*key, ((pl.col("proj") - pl.col("actual")) ** 2).alias("new"), pl.col("proj").alias("m1")), on=key)
    save("projection", j.with_columns(pl.lit("weighted projection").alias("model"), ((pl.col("m1") - pl.col("m0")).abs() > 0.05 * pl.col("m0")).alias("moved")))


def engine_a() -> None:
    """Engine A-1.0, fitted and simulated as Test S does it, with the chart rank of D against the rank as built."""
    import engine_a_tune as T
    import engine_test_s as A
    from nflbet.engine import baselines as BL, scoring as S
    from nflbet.engine.data import nflverse as N
    from nflbet.engine.features import full_games as FG
    from nflbet.engine.replication import model as M
    listed = pl.read_parquet(N.DIR / "features" / "player_game_b12.parquet").filter(pl.col("listed") == 1)
    listed = FG.listed_rank(listed, listed)
    built = T.load
    scored = {}
    for rule in ("K0", "D"):
        T.load = built if rule == "K0" else (lambda seasons: (lambda df, teams, pbp: (FG.listed_rank(df, listed), teams, pbp))(*built(seasons)))
        P, tab, _ = T.fitted()
        frame = T.load(list(CONFIRM))[0].sort("game_id", "team", "player_id")
        ys = [c for c, _, _ in BL.MARKETS.values()]
        runs = {c: np.zeros((frame.height, A.SIMS), dtype=np.int32) for c in ys}
        at = 0
        for (gid,), game in frame.group_by(["game_id"], maintain_order=True):
            sides = [rows for _, rows in game.group_by(["team"], maintain_order=True)]
            seed = int.from_bytes(str(gid).encode(), "little") % (2 ** 32)
            for rows, (_, sample) in zip(sides, M.simulate_game(P, tab, sides, A.SIMS, np.random.default_rng([0, seed]))):
                for c in ys:
                    runs[c][at:at + rows.height] = sample[c]
                at += rows.height
        out = []
        for market, (ycol, _, _) in BL.MARKETS.items():
            m = BL.eligible(frame, market).to_numpy() & frame["played"].to_numpy()
            rows, x = frame.filter(pl.Series(m)), runs[ycol][m]
            out.append(rows.select("player_id", "game_id", "season", "week", "position").with_columns(
                pl.lit(market).alias("market"), pl.Series("crps", S.crps_samples(x, frame[ycol].to_numpy()[m])), pl.Series("mean", x.mean(axis=1))))
        scored[rule] = pl.concat(out)
        print(rule, "simulated", flush=True)
    a, b = scored["K0"], scored["D"]
    j = a.rename({"crps": "k0", "mean": "m0"}).join(b.select("player_id", "game_id", "market", pl.col("crps").alias("new"), pl.col("mean").alias("m1")),
                                                    on=["player_id", "game_id", "market"])
    assert j.height == a.height == b.height
    save("engine_A-1.0", j.with_columns(pl.lit("A-1.0").alias("model"), ((pl.col("m1") - pl.col("m0")).abs() > 0.05 * pl.col("m0")).alias("moved")))


def tabpfn(name: str) -> None:
    """TabPFN D vs K0. Both arms are rebuilt from the same data: the context is the frozen version's fit rows (same seeded
    subsample) with that arm's features. Only the markets with quarterbacks can differ (rec and rec_yds have none)."""
    import engine_b_tune as T
    import full_games_explore as E
    from nflbet.engine import scoring as S
    from nflbet.propsml import arms as A, b12 as B
    import props_ml_explore as P1X
    recipe, prep = {"T-props-1": ("B-1.1", P1X.prep), "T-props-2": ("B-1.2", B.prep)}[name]
    pw, tg = E.inputs(range(2010, max(CONFIRM) + 1))
    fit = {r: E.frame(recipe, r, E.FIT, pw, tg) for r in ("K0", "D")}
    ev = {r: E.frame(recipe, r, CONFIRM, pw, tg) for r in ("K0", "D")}
    frozen = np.load(ROOT / "data" / "backtests" / f"props_tabpfn_{name}_context.npz")
    out = []
    for market in ("pass_att", "pass_yds", "rush_att", "rush_yds"):
        got = {}
        for r in ("K0", "D"):
            _, X, y = prep(fit[r], market)
            ix = A.context_rows(len(y))
            rows, Xe, ye = prep(ev[r], market)
            if r == "K0":
                same = X[ix].shape == frozen[f"{market}|X"].shape and float(np.abs(X[ix] - frozen[f"{market}|X"]).max())
                print(f"{market}: rebuilt K0 context against the frozen one, largest difference {same}", flush=True)
                keys = rows.select("player_id", "game_id")
            else:
                assert keys.equals(rows.select("player_id", "game_id")), "not the same rows"
                print(f"{market}: {int((np.abs(X[ix] - got['K0'][2]) > 0).any(1).sum())} context rows and {int((np.abs(Xe - got['K0'][3]) > 0).any(1).sum())} scored rows differ", flush=True)
            t = A.TabPFNDist()
            t.model.memory_saving_mode = False
            t.ctx = None
            t.model.fit(X[ix], y[ix])
            cdf = t.cdf(Xe, T.KMAX[market], chunk=6000)
            got[r] = (S.crps(cdf, ye), cdf.shape[1] - 1 - cdf[:, :-1].sum(axis=1), X[ix], Xe)
            print(market, r, float(got[r][0].mean()), flush=True)
        m0, m1 = got["K0"][1], got["D"][1]
        out.append(rows.select("player_id", "season", "week", "position").with_columns(
            pl.lit(name).alias("model"), pl.lit(market).alias("market"), pl.Series("k0", got["K0"][0]), pl.Series("new", got["D"][0]),
            pl.Series("moved", np.abs(m1 - m0) > 0.05 * m0)))
    save(f"tabpfn_{name}", pl.concat(out))


def arms(model: str) -> None:
    """R-props-1 or CatBoost, own settings, on B-1.2's inputs: the four markets with those inputs that quarterbacks are in."""
    import arms_events_explore as AE
    import engine_b_tune as T
    import full_games_explore as E
    from nflbet.engine import baselines as BL, scoring as S
    from nflbet.engine.challenger import design as D, model as M
    pw, tg = E.inputs(range(2010, max(CONFIRM) + 1))
    fit = {r: E.frame("B-1.2", r, E.FIT, pw, tg) for r in ("K0", "D")}
    ev = {r: E.frame("B-1.2", r, CONFIRM, pw, tg) for r in ("K0", "D")}
    out = []
    for market in ("pass_att", "pass_yds", "rush_att", "rush_yds"):
        col, got = BL.MARKETS[market][0], {}
        for r in ("K0", "D"):
            a, b = (f.filter(pl.Series(M.sample(f, market, True))) for f in (fit[r], ev[r]))
            X = lambda f: D.matrix(f, M.VOLUME[market], False, True)[0]
            cdf = AE.forecast(model, X(a), a[col].to_numpy().astype(float), a["season"].to_numpy(), X(b), T.KMAX[market])
            y = b[col].to_numpy().astype(float)
            got[r] = (b, S.crps(cdf, y), cdf.shape[1] - 1 - cdf[:, :-1].sum(axis=1))
            print(market, r, float(got[r][1].mean()), flush=True)
        (b0, s0, m0), (b1, s1, m1) = got["K0"], got["D"]
        assert b0.select("player_id", "game_id").equals(b1.select("player_id", "game_id")), "not the same rows"
        out.append(b0.select("player_id", "season", "week", "position").with_columns(
            pl.lit(model).alias("model"), pl.lit(market).alias("market"), pl.Series("k0", s0), pl.Series("new", s1), pl.Series("moved", np.abs(m1 - m0) > 0.05 * m0)))
    save(f"arms_{model}", pl.concat(out))


def summary(d: pl.DataFrame, seed: int = 0) -> dict:
    """Score = mean over (model, market) of new mean / K0 mean, minus 1, in percent; weeks resampled together."""
    d = d.with_columns((pl.col("season") * 100 + pl.col("week")).alias("w"))
    g = d.group_by("model", "market", "w").agg(pl.col("k0").sum(), pl.col("new").sum())
    cells = g.select("model", "market").unique().sort("model", "market").with_row_index("c")
    weeks = g.select("w").unique().sort("w").with_row_index("i")
    g = g.join(cells, on=["model", "market"]).join(weeks, on="w")
    a, b = np.zeros((cells.height, weeks.height)), np.zeros((cells.height, weeks.height))
    a[g["c"].to_numpy(), g["i"].to_numpy()] = g["k0"].to_numpy()
    b[g["c"].to_numpy(), g["i"].to_numpy()] = g["new"].to_numpy()
    point = (b.sum(1) / a.sum(1)).mean() - 1
    rng = np.random.default_rng(seed)
    draws = np.empty(BOOT)
    for k in range(BOOT):
        c = np.bincount(rng.integers(0, weeks.height, weeks.height), minlength=weeks.height)
        base = a @ c
        draws[k] = ((b @ c)[base > 0] / base[base > 0]).mean() - 1      # a small subset's cell can draw no rows: it drops out
    lo, hi = np.quantile(draws, [0.025, 0.975])
    two = min(1.0, 2 * min((np.sum(draws <= 0) + 1) / (BOOT + 1), (np.sum(draws >= 0) + 1) / (BOOT + 1)))
    return {"change %": round(100 * float(point), 2), "chance it helps": round(float((draws < 0).mean()), 3), "low": round(100 * float(lo), 2),
            "high": round(100 * float(hi), 2), "p": round(float(two), 4)}


def posted() -> pl.DataFrame:
    """(player_id, season, week, market) with a screened DraftKings line in 2024-2025 (data/props/an_props_*.csv)."""
    import engine_test_new_prices as EP
    import full_games_explore as E
    from nflbet.engine.data import nflverse as N
    EP.MARKETS.update({m: m for m in ("pass_att", "pass_yds", "pass_cmp", "rush_att", "rush_yds", "rec", "rec_yds")})
    rows = pl.read_parquet(N.DIR / "features" / E.TABLE["B-1.1"]).filter(pl.col("season").is_in(list(CONFIRM))).select("game_id", "player_id", "season", "week")
    ln = pl.concat([EP.lines(s)[0] for s in CONFIRM])
    j, drop = EP.match(ln, rows, N.read("players"))
    print("DraftKings lines matched:", j.height, "left out:", drop)
    return j.select("player_id", pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32), "market").unique()


def report() -> None:
    pl.Config.set_tbl_rows(80)
    pl.Config.set_tbl_width_chars(200)
    out, weekly = [], []
    dk = posted()
    first = OUT.parent / "first_run" / "confirm"
    again = ("engine_A-1.0", "engine_B-1.1", "quick", "tabpfn_T-props-1")          # run again after the correction
    old = [first / f"{n}.parquet" for n in again if (first / f"{n}.parquet").exists()]
    for p in [*sorted(OUT.glob("*.parquet")), *old]:
        run = f"first_run {p.stem}" if p in old else p.stem
        d = pl.read_parquet(p).with_columns(pl.col("season").cast(pl.Int32), pl.col("week").cast(pl.Int32))
        parts = [("all rows", d), ("changed rows", d.filter("moved")),
                 ("posted DraftKings line", d.join(dk, on=["player_id", "season", "week", "market"], how="semi"))]
        parts += [(m, d.filter(pl.col("market") == m)) for m in d["market"].unique().sort()]
        parts += [(q, d.filter(pl.col("position") == q)) for q in ("QB", "RB", "WR", "TE")]
        for label, x in parts:
            if x.height:
                out.append({"run": run, "rows": label, "n": x.height // x["model"].n_unique(), **summary(x)})
                weekly.append(x.group_by("model", "market", "season", "week").agg(pl.col("k0").sum(), pl.col("new").sum(), pl.len().alias("n"))
                              .with_columns(pl.lit(run).alias("run"), pl.lit(label).alias("rows")))
    t = pl.DataFrame(out)
    t.write_csv(OUT / "report.csv")
    print(t)
    # committed copies: the summary, and weekly sums from which every all-row and subset figure can be recomputed
    BT = ROOT / "data" / "backtests"
    t.write_csv(BT / "full_games_confirm.csv")
    pl.concat(weekly).filter(pl.col("rows").is_in(["all rows", "changed rows", "posted DraftKings line"])).sort("run", "rows", "model", "market", "season", "week").write_parquet(
        BT / "full_games_confirm_weeks.parquet", compression="zstd", compression_level=19)
    # Holm over the runs, all rows
    a = t.filter(pl.col("rows") == "all rows", ~pl.col("run").str.starts_with("first_run")).sort("p")
    k, top = a.height, 0.0
    for i, r in enumerate(a.iter_rows(named=True)):
        top = max(top, min(1.0, (k - i) * r["p"]))
        print(f"Holm: {r['run']:<16} change {r['change %']:+.2f}%  p {r['p']:.4f}  adjusted {top:.4f}")


def main() -> int:
    stage = sys.argv[1]
    if stage == "engine":
        engine(sys.argv[2])
    elif stage == "engine_a":
        engine_a()
    elif stage == "quick":
        quick()
    elif stage == "arms":
        arms(sys.argv[2])
    elif stage == "tabpfn":
        tabpfn(sys.argv[2])
    elif stage == "simproj":
        simproj()
    elif stage == "report":
        report()
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
