"""Every model's chance of going over every saved line, for the edge audit (docs/edge_audit/methodology_v1.md).

The models, their settings and their fits are the ones of scripts/line_plus_model.py; this file only asks them about more lines
(every line two or more venues posted, plus DraftKings' own) and more seasons. No result of a scored season is used for a chance
of that season, except where the model's own note in docs/edge_audit/model_inventory.csv says so.

    python scripts/edge_chances.py lines                       data/cache/edge_audit/lines.parquet, from quotes.parquet
    python scripts/edge_chances.py <old|2026> <stage> [arg]    stages: mh, mh35, proj, a10, b12, b11, bg12, arms <name>
    python scripts/edge_chances.py combine <old|2026>          -> chances_<era>.parquet

old = 2023, 2024, 2025. 2026 = weeks 1-15. For 2026 the Market Hawk models are fitted on 2012-2025, like every earlier season.
"""
from __future__ import annotations

import os
import sys
import time

import numpy as np
import polars as pl

from nflbet.config import ROOT

ERA = {"old": (2023, 2024, 2025), "2026": (2026,)}
HERE = ROOT / "data" / "cache" / "edge_audit"
INPUTS = {"old": ROOT / "data" / "cache" / "allmodels" / "mh_game_inputs_2025.parquet", "2026": HERE / "mh_game_inputs_2026.parquet"}
K = 24                                    # most lines kept per prop


def make_lines() -> None:
    """Lines two or more venues posted at any time, plus every sportsbook's own line (the rules that shop for the better number bet
    lines only one book posts). Half-point lines only."""
    q = pl.read_parquet(HERE / "quotes.parquet").filter(pl.col("line") % 1 == 0.5)
    key = ["season", "week", "game_id", "player_id", "market"]
    n = q.group_by(*key, "line").agg(pl.col("venue").n_unique().alias("venues"), (~pl.col("venue").is_in(["Kalshi", "ProphetX", "BettorEdge", "Novig"])).any().alias("dk"))
    n = n.filter((pl.col("venues") >= 2) | pl.col("dk"))
    n = n.with_columns(pl.col("venues").rank("ordinal", descending=True).over(key).alias("r"))
    print("lines dropped beyond", K, "per prop:", n.filter(pl.col("r") > K).height)
    n = n.filter(pl.col("r") <= K).drop("r").sort(*key, "line")
    n.write_parquet(HERE / "lines.parquet")
    print(n.group_by("season").agg(pl.len(), pl.struct(key).n_unique().alias("props")).sort("season"))


def setup(era: str):
    """line_plus_model with the audit's lines: a score asked for with lines returns the chance of going over each of them."""
    import allmodels_explore as E1
    import allmodels_lib as AM
    import allmodels_test as A
    import line_plus_model as L
    from nflbet.engine import newtest as NT, scoring as S
    seasons = ERA[era]
    A.FULL = E1.SEASONS = tuple(range(2012, 2027))
    A.TEST = L.SEASONS = seasons
    A.OUT = L.OUT = HERE / era
    (A.OUT / "scores").mkdir(parents=True, exist_ok=True)
    L.MARKETS, L.HEADS = A.MARKETS, A.HEAD_MARKETS
    wide = (pl.read_parquet(HERE / "lines.parquet").filter(pl.col("season").is_in(seasons)).sort("line")
            .group_by("market", "game_id", "player_id").agg(pl.col("line")))

    def truth(market, keys):
        j = keys.select("player_id", "game_id").join(wide.filter(pl.col("market") == market), on=["player_id", "game_id"], how="left", maintain_order="left")
        x = np.full((keys.height, K), np.nan)
        for i, v in enumerate(j["line"].to_list()):
            if v:
                x[i, :len(v)] = v
        return x.view(L.Line)

    def from_cdf(cdf, line):
        line = np.asarray(line, float)
        k = np.clip(np.nan_to_num(np.floor(line)).astype(int), 0, cdf.shape[1] - 1)
        return np.where(np.isnan(line), np.nan, 1 - np.take_along_axis(np.asarray(cdf), k, axis=1))

    def from_runs(x, line):
        line, x = np.asarray(line, float), np.asarray(x)
        out = np.full(line.shape, np.nan)
        for k in range(line.shape[1]):
            ok = ~np.isnan(line[:, k])
            if ok.any():
                out[ok, k] = (x[ok] > line[ok, k][:, None]).mean(axis=1)
        return out

    def scored(model, market, keys, per):
        lines = np.asarray(truth(market, keys), float)
        i, k = np.nonzero(np.isfinite(lines) & np.isfinite(per))
        return pl.DataFrame({"player_id": keys["player_id"].gather(i), "game_id": keys["game_id"].gather(i), "line": lines[i, k],
                             "p": np.asarray(per, float)[i, k]}).with_columns(pl.lit(model).alias("model"), pl.lit(market).alias("market"))

    def swap(orig, at, turn):
        return lambda *a: turn(*a) if isinstance(a[at], L.Line) else orig(*a)

    def wrapper(market, w, mean, line):
        mean = np.asarray(mean, float)
        if market in AM.COUNT_KMAX:
            return from_cdf(S.nb_cdf(np.maximum(mean, 1e-3), w["size"], AM.COUNT_KMAX[market]), line)
        return from_runs(mean[:, None] + w["q"][np.searchsorted(w["edges"], mean, side="right")], line)

    def engine_frame(version):
        import engine_b_events_explore as EV
        f = HERE / f"engine_frame_{version}_{os.environ.get('ENGINE_B_VERSION', 'none')}.parquet"
        EV.SCORED = (2022, 2023, 2024, 2025, 2026)
        if not f.exists():
            EV.frame(version).write_parquet(f)
        return pl.read_parquet(f)

    def frame():                                                     # 2012-2026, the same for both eras; building it needs 10 GB, so it is kept
        f = HERE / "frame.parquet"
        if A._frame is None:
            if not f.exists():
                built().write_parquet(f)
            A._frame = pl.read_parquet(f)
        return A._frame

    built, raw = A.frame, A.TN.frame
    A.frame = frame
    A.TN.frame = lambda seasons: frame() if tuple(seasons) == A.FULL and (HERE / "frame.parquet").exists() else raw(seasons)
    A.engine_frame = engine_frame
    A.truth, A.scored, L.over_from_cdf, L.over_from_runs = truth, scored, from_cdf, from_runs
    A.cdf_score = swap(A.cdf_score, 2, lambda m, cdf, y: from_cdf(cdf, y))
    NT.score_samples = swap(NT.score_samples, 2, lambda m, x, y: from_runs(x, y))
    AM.score = swap(AM.score, 3, wrapper)
    S.crps_samples = swap(S.crps_samples, 1, from_runs)
    A.save = lambda name, parts: (pl.concat(parts).write_parquet(A.OUT / "scores" / f"{name}.parquet"),
                                  print(f"saved {name}: {sum(p.height for p in parts):,} chances", flush=True))
    if os.environ.get("EDGE_MARKETS"):                                # one part of a stage, to run markets side by side
        A.MARKETS = tuple(os.environ["EDGE_MARKETS"].split(","))
        keep = A.save
        A.save = lambda name, parts: keep(f"{name}__{A.MARKETS[0]}", parts)
    A.rows = lambda m: E1.rows_of(A.frame().filter(pl.col("season").is_in(seasons)), m)[0].select("player_id", "game_id", "season", "week", "position")
    return A, L, E1, AM


def mh(era: str, only35: bool) -> None:
    """Forecasts of 2012-2025 are the saved ones (rows must match); 2026 is forecast here from a fit on 2012-2025."""
    A, L, E1, AM = setup(era)
    import allmodels_explore2 as E2
    import allmodels_explore3 as E3
    names = ("xgb_v3_huber_35",) if only35 else tuple(n for n in A.MH if n != "xgb_v3_huber_35")
    main = ("oa", "mkt", "oa_mkt", "xgb_huber_oa", "blend_oa", "lgbm", "r_lgbm")
    games, parts = pl.read_parquet(INPUTS[era]), []
    for m in A.MARKETS:
        t0 = time.time()
        d, y = E1.rows_of(A.frame().filter(pl.col("season") <= max(A.TEST)), m)
        d = d.with_row_index("_r")
        saved = pl.read_parquet((ROOT / "data/cache/allmodels" if only35 else L.SRC / "mh") / f"{m}.parquet")
        j = d.select("_r", "player_id", "game_id", "season").join(saved.select("player_id", "game_id", *[n for n in names if n in saved.columns]),
                                                                on=["player_id", "game_id"], how="left", maintain_order="left")
        season = d["season"].to_numpy()
        preds = {n: j[n].to_numpy().astype(float).copy() if n in j.columns else np.full(d.height, np.nan) for n in names}
        X = E1.blocks(d, m, games.filter(pl.col("season") <= max(A.TEST))) if (era == "2026" or only35) else None
        todo = [s for s in ((2024, 2025, 2026) if only35 else (2026,)) if s <= max(A.TEST)]
        for s in todo:
            te, tr = season == s, season < s
            if only35:
                preds[names[0]][te] = AM.xgb(X["v3"][tr], y[tr], X["v3"][te], **E3.HUBER)
                continue
            if s == 2026:                                             # known answer: this code on 2023 gives the saved forecasts
                for n, v in E1.forecast(d, y, X, 2023).items():
                    if v is not None and n in preds:
                        ok = np.isfinite(preds[n][season == 2023])
                        gap = float(np.abs(v[ok] - preds[n][season == 2023][ok]).max())
                        if gap > 1e-2:
                            print(f"  CHECK {m} {n}: 2023 differs from the saved forecast by up to {gap:.4f}", flush=True)
            for n, v in E1.forecast(d, y, X, s).items():
                if v is not None and n in preds:
                    preds[n][te] = v
            E1.FORECAST, keep = (s,), E1.FORECAST
            try:
                extra = E3.forecasts(d, y, X, E3.MAIN)
            finally:
                E1.FORECAST = keep
            for n in main:
                preds[n][te] = extra[n][te]
            preds["bias2"][te] = E1.bias2(d, y, preds["ridge_v3"], s)
            for n, v in A.ratings(m, d.drop("_r"), y).items():
                preds[n][te] = v[te]
            for n, parts_ in E2.BLENDS.items():
                preds[n][te] = np.mean([preds[p][te] for p in parts_], axis=0)
            F = np.column_stack([preds[p] for p in E2.STACK])
            past = (season >= 2019) & (season < s) & np.isfinite(F).all(1)
            preds["stack_v2"][te] = F[te] @ AM.simplex_weights(F[past], y[past])
        lost = 0
        for n, v in preds.items():
            for s in A.TEST:
                past = (season >= 2019) & (season < s) & np.isfinite(v)
                now = (season == s) & np.isfinite(v)
                lost += int(((season == s) & ~np.isfinite(v)).sum())
                keys = d.filter(pl.Series(now))
                parts.append(A.scored(n, m, keys, AM.score(m, AM.fit_wrapper(m, v[past], y[past]), v[now], A.truth(m, keys))))
        print(f"{m}: {len(preds)} models, {lost} model-rows without a forecast ({time.time() - t0:.0f} s)", flush=True)
    A.save("mh35" if only35 else "mh", parts)


def proj(era: str) -> None:
    A, L, E1, AM = setup(era)
    A.tune_score = lambda *a: float("nan")
    import allmodels_projection as AP
    import json
    rec = json.loads(AP.OUT_JSON.read_text())
    A.json = type("J", (), {"loads": staticmethod(lambda s: {m: {n: float("nan") for n in A.PROJ} for m in rec})})
    A.abs = lambda x: 0.0                                             # the 2022-23 known answer was checked when the models were frozen
    E1.FORECAST = tuple(s for s in range(2019, max(A.TEST)) if s not in A.TEST)      # past misses for the wrapper
    A.stage_proj()


def b11(era: str) -> None:
    """Engine B-1.1 as it runs live: frozen parameters, but usage shares over the players listed before the game, not over who played."""
    A, L, E1, AM = setup(era)
    import engine_b_events_explore as EV
    import engine_b_tune as T
    P = {**EV.load_params("B-1.1"), "list_share": True}
    A.save("b11", L.joint_runs(P, P["rho"], T.load(A.TEST), "B-1.1 (as run live)", None))


def b12(era: str) -> None:
    A, L, E1, AM = setup(era)
    import json
    import engine_b_events_explore as EV
    import engine_b_tune as T
    P = EV.load_params("B-1.2")
    A.save("b12", L.joint_runs(P, P["rho"], T.load(A.TEST), "B-1.2", None)
           + L.new_heads("B-1.2", P, A.engine_frame("B-1.2"), json.loads(EV.OUT_JSON.read_text())["B-1.2"], False))


def a10(era: str) -> None:
    """Engine A-1.0: line_plus_model.stage_a10 with the three longest-play markets added; one process per season."""
    A, L, E1, AM = setup(era)
    import engine_a_events as AE
    import engine_test_new as TN
    from nflbet.engine import forecast as FO, newtest as NT
    P = TN.load_params()
    a, ev = P["engine_A-1.0_params.pkl.gz"], P["engine_A-1.0_events_params.pkl.gz"]
    sums, ptab = TN.EVT.tables(a["pools"], ev["flags"], seed=0)
    hist, df = AE.hist_table(list(A.TEST)), TN.frame(A.TEST).with_row_index("_i")
    plain = {**{m: A.BL.MARKETS[m][0] for m in A.SIX}, "pass_cmp": "completions"}
    want = {m: df.join(A.rows(m).select("player_id", "game_id").with_columns(pl.lit(True).alias("w")), on=["player_id", "game_id"], how="left",
                       maintain_order="left")["w"].fill_null(False).to_numpy() for m in A.MARKETS}
    at, runs = {m: [] for m in A.MARKETS}, {m: [] for m in A.MARKETS}
    for (gid,), game in df.group_by(["game_id"], maintain_order=True):
        seed = int.from_bytes(str(gid).encode(), "little") % (2 ** 32)
        rng, ev_rng = np.random.default_rng([0, seed]), np.random.default_rng([1, seed])
        index = TN.VENV.draw_index(a["P"]["env"], TN.SIMS, rng)
        for side, r in enumerate(r for _, r in game.group_by(["team"], maintain_order=True)):
            _, box, e = TN.EVT.simulate(a["P"], ev["EV"], sums, ptab, r.drop("_i"), hist, TN.SIMS, rng, ev_rng, index, side)
            i = r["_i"].to_numpy()
            for m in A.MARKETS:
                keep = want[m][i]
                if keep.any():
                    at[m].append(i[keep])
                    runs[m].append(np.asarray(box[plain[m]] if m in plain else e["samples"][FO.EVENT_COLUMN[m]])[keep].astype(np.float32))
    parts = []
    for m in A.MARKETS:
        d = df[np.concatenate(at[m]).tolist()]
        parts.append(A.scored("A-1.0", m, d, NT.score_samples(m, np.concatenate(runs[m]), A.truth(m, d))))
    A.save("a10" + (f"_{A.TEST[0]}" if era == "old" else ""), parts)


def bg12(era: str) -> None:
    """Engine B-1.2 plus Market Hawk's game forecasts: line_plus_model.stage_bg12 with the forecasts run through 2026."""
    A, L, E1, AM = setup(era)
    import json
    import engine_b_events_explore as EV
    import engine_b_tune as T
    import engine_bg_events_explore as BG
    from nflbet.engine.challenger import model as M
    fc = pl.read_csv(HERE / "game_ridge_v2_forecasts_2018_2026.csv")
    BG.with_game_columns()
    P = M.fit(BG.attach(T.load(T.FIT), fc))
    name = "B-1.2 + game forecasts"
    parts = L.new_heads(name, P, BG.attach(A.engine_frame("B-1.2"), fc), json.loads(BG.OUT_JSON.read_text())["B-G"], False)
    P = M.fit_tails(P, BG.attach(T.load(A.TUNE), fc))
    A.save("bg12", L.joint_runs(P, EV.load_params("B-1.2")["rho"], BG.attach(T.load(A.TEST), fc), name, None) + parts)


PLAYED = ("tds", "long_rec", "long_rush", "long_cmp")                 # no second venue's price on file, so never scored here
FORTY_TWO_MIN, EVERY_MIN = 20, 30


def combine(era: str, part2: bool = False) -> None:
    """chances_<era>.parquet: the saved chances, the two simulators and two plain averages on the log-odds scale: of the 42 quick models, as in the
    line-plus-model test, and of every model. Files slow_* are part 2 of the audit: they go to chances_<era>_part2.parquet and into neither average."""
    import line_plus_model as L
    sims = [pl.read_parquet(HERE / "sims" / f"{y}.parquet") for y in ERA[era]]
    cols = ["model", "market", "game_id", "player_id", "line", "p"]
    files = [f for f in sorted((HERE / era / "scores").glob("*.parquet")) if f.name.startswith("slow_") == part2]
    d = pl.concat([pl.read_parquet(f).select(cols) for f in files] + [s.select(cols) for s in sims if not part2])
    d = d.filter(~pl.col("market").is_in(PLAYED), pl.col("p").is_finite())
    assert d.unique(cols[:5]).height == d.height and d["p"].is_between(0, 1).all()
    if part2:
        d.write_parquet(HERE / f"chances_{era}_part2.parquet")
        print(era, "part 2:", sorted(d["model"].unique()))
        return
    x = d.with_columns(pl.col("p").clip(L.CLIP, 1 - L.CLIP).alias("q")).with_columns((pl.col("q") / (1 - pl.col("q"))).log().alias("z"))
    for name, who, least in ((L.BUNDLE, L.MODELS, FORTY_TWO_MIN), ("average of every model", d["model"].unique().to_list(), EVERY_MIN)):
        g = x.filter(pl.col("model").is_in(list(who))).group_by(cols[1:5]).agg(pl.len(), pl.col("z").mean()).filter(pl.col("len") >= least)
        d = pl.concat([d, g.select(pl.lit(name).alias("model"), *cols[1:5], (1 / (1 + (-pl.col("z")).exp())).alias("p"))])
    d.write_parquet(HERE / f"chances_{era}.parquet")
    missing = sorted(set(L.MODELS) - set(d["model"].unique()))
    print(era, d["model"].n_unique(), "models; of the 42, missing:", missing)
    print(d.group_by("model").agg(pl.len(), pl.col("market").n_unique().alias("stats"), pl.col("game_id").str.slice(0, 4).n_unique().alias("seasons")).sort("model").write_csv())


def main() -> int:
    a = sys.argv[1:]
    if a == ["lines"]:
        make_lines()
        return 0
    if a[0] == "combine":
        combine(a[1], a[2:] == ["part2"])
        return 0
    era, stage = a[0], a[1]
    if stage in ("b12", "b11", "bg12", "arms") and os.environ.get("ENGINE_B_VERSION") != "B-1.2":
        os.environ["ENGINE_B_VERSION"] = "B-1.2"
        os.execv(sys.executable, [sys.executable, *sys.argv])
    if stage in ("mh", "mh35"):
        mh(era, stage == "mh35")
    elif stage == "proj":
        proj(era)
    elif stage == "b11":
        b11(era)
    elif stage == "a10":
        if len(a) > 2:                                                # one season of `old`, to run the three side by side
            ERA[era] = (int(a[2]),)
        a10(era)
    elif stage in ("b12", "bg12"):
        {"b12": b12, "bg12": bg12}[stage](era)
    else:
        A, L, E1, AM = setup(era)
        L.stage_arms(a[2])
    return 0


if __name__ == "__main__":
    sys.exit(main())
