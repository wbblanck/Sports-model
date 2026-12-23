"""Does a model add to DraftKings' line? Rules: docs/props_line_plus_model_preregistration.md. The forecast stages turn every model's own
forecast into its chance of going over DraftKings' line; no 2024-2025 result reaches them (the shared code gets the line where it used to get the
outcome). Only `test` reads results, once.

    python scripts/line_plus_model.py lines                       DraftKings' 2024-2025 lines matched to the forecast rows
    python scripts/line_plus_model.py mh                          Market Hawk models, from their saved forecasts
    python scripts/line_plus_model.py mh35 <game inputs.parquet>  xgb_v3_huber_35 (needs xgboost 3.5.0 on the path)
    python scripts/line_plus_model.py proj                        the two projections
    python scripts/line_plus_model.py a10                         Engine A-1.0
    python scripts/line_plus_model.py b12 | bg12                  Engine B-1.2, alone and with ridge_v2's game forecasts
    python scripts/line_plus_model.py arms R-props-1|CatBoost     rebuilt on B-1.2's inputs
    python scripts/line_plus_model.py combine                     one table of chances, plus the average of the models
    python scripts/line_plus_model.py power none|average|B-1.2 [runs] [seed]   false passes and power on made-up results
    python scripts/line_plus_model.py test                        once
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time

import numpy as np
import polars as pl

import allmodels_explore as E1
import allmodels_lib as AM
import allmodels_test as A
import engine_test_new as TN
import engine_test_new_prices as EP
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, newtest as NT, scoring as S
from nflbet.quant import line_test as LT
from nflbet.quant.odds import DEVIG, devig_over, implied
from nflbet.sources import ids

SRC, OUT = ROOT / "data" / "cache" / "allmodels_test", ROOT / "data" / "cache" / "line_plus_model"
MARKETS = tuple(m for m in A.MARKETS if not m.startswith("long_"))          # no saved 2024-2025 lines for the three longest stats
SIX, HEADS = A.SIX, ("pass_cmp", "tds", "pass_td", "pass_int")
SEASONS, TUNE = A.TEST, A.TUNE
BUNDLE, BUNDLE_MIN = "average of the 42 models", 20
MODELS = (*A.MH, *A.PROJ, "A-1.0", "B-1.2", "B-1.2 + game forecasts", "CatBoost", "R-props-1")
LEVEL, EDGE, CLIP = 0.025, 0.03, 0.001
CHANCES_SHA256 = "e8a566dadfcb3a00bad4bae8177ba60db8d0ff3adcc6ac4d1f811d75eaca52e5"
REPORT, RESULT = ROOT / "docs" / "props_line_plus_model.md", ROOT / "data" / "backtests" / "props_line_plus_model.json"


# ------------------------------------------------------------------------------------------ lines

def stage_lines() -> None:
    EP.MARKETS.update({m: m for m in ("pass_att", "pass_yds", "pass_cmp", "rush_att", "rush_yds", "rec", "rec_yds")})
    rows = pl.concat([A.rows(m).select("season", "week", "game_id", "player_id").with_columns(pl.lit(m).alias("market")) for m in MARKETS])
    df, players, out = A.frame(), EP.N.read("players"), []
    for s in SEASONS:
        ln, dropped = EP.lines(s)
        j, why = EP.match(ln, df.filter(pl.col("season") == s), players)
        j = j.join(rows, on=["season", "week", "game_id", "player_id", "market"], how="inner").filter(pl.col("week") > 1)
        # The name rule falls back to last name + first initial; Jermar is not Justin Jefferson, so the first two letters must agree as well.
        first2 = lambda c: pl.col(c).map_elements(lambda n: ids.norm_name(n)[:2], return_dtype=pl.Utf8)
        j = j.join(players.select(pl.col("gsis_id").alias("player_id"), "display_name"), on="player_id", how="left")
        wrong = j.filter(first2("player") != first2("display_name"))
        j = j.filter(first2("player") == first2("display_name"))
        print("wrong player, dropped:", wrong.select("player", "display_name", "market").rows(), flush=True)
        print(s, f"{j.height:,} matched lines; left out before matching {dropped}; in matching {why}", flush=True)
        out.append(j.select("season", "week", "game_id", "player_id", "market", "line", "over", "under"))
    d = pl.concat(out)
    assert d.unique(["game_id", "player_id", "market"]).height == d.height, "two lines for one prop"
    d.write_parquet(OUT / "lines.parquet")


# ------------------------------------------------------------------------------------------ outcome -> line in the shared code

class Line(np.ndarray):
    """DraftKings' lines, handed to the shared scoring code in place of outcomes. nan where a row has no line."""


def over_from_cdf(cdf: np.ndarray, line: np.ndarray) -> np.ndarray:
    """P(X > line) for half-point lines from P(X <= k), k = 0, 1, ..."""
    line = np.asarray(line, float)
    k = np.nan_to_num(np.floor(line)).astype(int)
    return np.where(np.isnan(line), np.nan, 1 - cdf[np.arange(len(cdf)), np.clip(k, 0, cdf.shape[1] - 1)])


def over_from_runs(x: np.ndarray, line: np.ndarray) -> np.ndarray:
    line = np.asarray(line, float)
    return np.where(np.isnan(line), np.nan, (np.asarray(x) > line[:, None]).mean(axis=1))


def patch() -> None:
    """For this process: a score asked for with Line values returns P(over) instead; a score asked for with real outcomes is unchanged."""
    lines = pl.read_parquet(OUT / "lines.parquet")

    def truth(market, keys):
        j = keys.select("player_id", "game_id").join(lines.filter(pl.col("market") == market).select("player_id", "game_id", "line"),
                                                      on=["player_id", "game_id"], how="left", maintain_order="left")
        return j["line"].cast(pl.Float64).fill_null(float("nan")).to_numpy().copy().view(Line)

    def swap(orig, at, turn):
        def f(*a):
            return turn(*a) if isinstance(a[at], Line) else orig(*a)
        return f

    def scored(model, market, keys, per):
        assert len(per) == keys.height, (model, market)
        return keys.select("player_id", "game_id").with_columns(pl.lit(model).alias("model"), pl.lit(market).alias("market"),
                                                                pl.Series("p", np.asarray(per, float))).filter(pl.col("p").is_not_nan())

    def wrapper_score(market, w, mean, line):
        mean = np.asarray(mean, float)
        if market in AM.COUNT_KMAX:
            return over_from_cdf(S.nb_cdf(np.maximum(mean, 1e-3), w["size"], AM.COUNT_KMAX[market]), line)
        return over_from_runs(mean[:, None] + w["q"][np.searchsorted(w["edges"], mean, side="right")], line)

    A.truth, A.scored, A.OUT = truth, scored, OUT
    A.markets_now = lambda all_=MARKETS: tuple(m for m in all_ if m in MARKETS)
    A.cdf_score = swap(A.cdf_score, 2, lambda m, cdf, y: over_from_cdf(cdf, y))
    NT.score_samples = swap(NT.score_samples, 2, lambda m, x, y: over_from_runs(x, y))
    AM.score = swap(AM.score, 3, wrapper_score)
    S.crps_samples = swap(S.crps_samples, 1, over_from_runs)


# ------------------------------------------------------------------------------------------ forecasts

def stage_mh() -> None:
    parts = []
    for m in MARKETS:
        d, y = E1.rows_of(A.frame(), m)
        v = pl.read_parquet(SRC / "mh" / f"{m}.parquet")
        assert A.keys_equal(d, v), m
        parts += [A.wrapped(n, m, d, v[n].to_numpy(), y) for n in A.MH if n in v.columns]
        print(m, flush=True)
    A.save("mh", parts)


def stage_a10() -> None:
    """Engine A-1.0: the six, completions and the event layer from the same seeded runs as its own tests."""
    import engine_a_events as AE
    P = TN.load_params()
    a, ev = P["engine_A-1.0_params.pkl.gz"], P["engine_A-1.0_events_params.pkl.gz"]
    sums, ptab = TN.EVT.tables(a["pools"], ev["flags"], seed=0)
    hist, df = AE.hist_table(list(SEASONS)), TN.frame(SEASONS).with_row_index("_i")
    plain = {**{m: BL.MARKETS[m][0] for m in SIX}, "pass_cmp": "completions"}
    event = {"tds": "tds", "pass_td": "passing_tds", "pass_int": "passing_interceptions", "pass_rush_yds": "pass_rush_yds", "rush_rec_yds": "rush_rec_yds"}
    want = {m: df.join(A.rows(m).select("player_id", "game_id").with_columns(pl.lit(True).alias("w")), on=["player_id", "game_id"], how="left",
                       maintain_order="left")["w"].fill_null(False).to_numpy() for m in MARKETS}
    at, runs, y6 = {m: [] for m in MARKETS}, {m: [] for m in MARKETS}, A.frame()
    for (gid,), game in df.group_by(["game_id"], maintain_order=True):
        sides = [r for _, r in game.group_by(["team"], maintain_order=True)]
        seed = int.from_bytes(str(gid).encode(), "little") % (2 ** 32)
        rng, ev_rng = np.random.default_rng([0, seed]), np.random.default_rng([1, seed])
        index = TN.VENV.draw_index(a["P"]["env"], TN.SIMS, rng)
        for side, r in enumerate(sides):
            _, box, e = TN.EVT.simulate(a["P"], ev["EV"], sums, ptab, r.drop("_i"), hist, TN.SIMS, rng, ev_rng, index, side)
            i = r["_i"].to_numpy()
            for m in MARKETS:
                keep = want[m][i]
                if keep.any():
                    at[m].append(i[keep])
                    runs[m].append(np.asarray(box[plain[m]] if m in plain else e["samples"][event[m]])[keep].astype(np.float32))
    record = json.loads((A.BT / "engine_test_s_A-1.0.json").read_text())["markets"]
    parts = []
    for m in MARKETS:
        d, x = df[np.concatenate(at[m]).tolist()], np.concatenate(runs[m])
        if m in SIX:                                                       # known answer: CRPS as recorded in Test S, other random draws
            y = d.select("player_id", "game_id").join(y6.select("player_id", "game_id", BL.MARKETS[m][0]), on=["player_id", "game_id"], how="left",
                                                      maintain_order="left")[BL.MARKETS[m][0]].to_numpy().astype(float)
            got = float(S.crps_samples(x, y).mean())
            print(f"A-1.0 {m}: {got:.4f}, recorded {record[m]['engine_crps']:.4f}", flush=True)
            assert abs(got - record[m]["engine_crps"]) < 0.02 * record[m]["engine_crps"], m
        parts.append(A.scored("A-1.0", m, d, NT.score_samples(m, x, A.truth(m, d))))
    A.save("a10", parts)


def b12_child() -> bool:
    """Engine B-1.2's code is chosen by an environment variable read at import."""
    if os.environ.get("ENGINE_B_VERSION") == "B-1.2":
        return False
    subprocess.run([sys.executable, *sys.argv], check=True, env={**os.environ, "ENGINE_B_VERSION": "B-1.2"})
    return True


def joint_runs(P: dict, rho, df: pl.DataFrame, model: str, check: dict | None) -> list:
    import engine_b_tune as T
    import engine_test_s_b as SB
    from nflbet.engine import forecast as FO
    from nflbet.engine.challenger import joint as J
    masks = T.masks(df)
    runs, _ = J.simulate(P, rho, df, masks, SB.SIMS, np.random.default_rng(SB.SEED))
    parts = []
    for m in SIX:
        d = df.filter(pl.Series(masks[m]))
        if check:
            got = float(S.crps_samples(runs[m], d[BL.MARKETS[m][0]].to_numpy().astype(float)).mean())
            print(f"{model} {m}: {got:.4f}, recorded {check[m]['crps']['B-1.2']:.4f}", flush=True)
            assert d.height == check[m]["n"] and abs(got - check[m]["crps"]["B-1.2"]) < 1e-3 * max(1, got), m
        parts.append(A.scored(model, m, d, S.crps_samples(runs[m], A.truth(m, d))))
    for m in TN.COMBOS:
        sub, arr = FO.combine(df, masks, runs, m)
        parts.append(A.scored(model, m, sub, NT.score_samples(m, arr, A.truth(m, sub))))
    return parts


def new_heads(model: str, P: dict, df: pl.DataFrame, record: dict, check: bool) -> list:
    """The new heads at the family chosen on 2022-2023. `check`: reproduce the recorded 2022-2023 score first."""
    import engine_b_events_explore as EV
    parts = []
    for m in HEADS:
        chosen = record[m]["chosen"]
        if check:
            tune, yt = E1.rows_of(df.filter(pl.col("season").is_in(TUNE)), m)
            _, cdf = A.head_cdf_or_runs(P, df, m, chosen, tune)
            got = float(EV.count_score(m, np.diff(cdf, prepend=0, axis=1), yt).mean())
            assert abs(got - record[m]["score"]) < 0.001 * record[m]["score"], f"{model} {m}: {got}, recorded {record[m]['score']}"
        d, _ = E1.rows_of(df.filter(pl.col("season").is_in(SEASONS)), m)
        parts.append(A.scored(model, m, d, A.dist_score(m, *A.head_cdf_or_runs(P, df, m, chosen, d), A.truth(m, d))))
        print(f"{model} {m}", flush=True)
    return parts


def stage_b12() -> None:
    if b12_child():
        return
    import engine_b_events_explore as EV
    import engine_b_tune as T
    P = EV.load_params("B-1.2")
    record = json.loads((A.BT / "props_tabpfn_T-props-2_confirm.json").read_text())["markets"]
    A.save("b12", joint_runs(P, P["rho"], T.load(SEASONS), "B-1.2", record)
           + new_heads("B-1.2", P, A.engine_frame("B-1.2"), json.loads(EV.OUT_JSON.read_text())["B-1.2"], True))


def stage_bg12() -> None:
    """Engine B plus game forecasts, fitted as before (stage_bg of allmodels_test) but on B-1.2's inputs: nothing about who played."""
    if b12_child():
        return
    import engine_b_events_explore as EV
    import engine_b_tune as T
    import engine_bg_events_explore as BG
    from nflbet.engine.challenger import model as M
    fc = pl.read_csv(A.BT / "game_ridge_v2_forecasts_2018_2025.csv")
    BG.with_game_columns()
    P = M.fit(BG.attach(T.load(T.FIT), fc))
    assert P["list_share"] and M.VERSION == "B-1.2"
    df = BG.attach(A.engine_frame("B-1.2"), fc)
    name = "B-1.2 + game forecasts"
    parts = new_heads(name, P, df, json.loads(BG.OUT_JSON.read_text())["B-G"], False)
    P = M.fit_tails(P, BG.attach(T.load(TUNE), fc))
    A.save("bg12", joint_runs(P, EV.load_params("B-1.2")["rho"], BG.attach(T.load(SEASONS), fc), name, None) + parts)


def arm_frames(m: str, six: dict, new: pl.DataFrame, list_share: bool):
    """Fit, 2022-2023 and 2024-2025 rows, inputs, outcome column and grid of one market, as in stage_arms of allmodels_test."""
    import arms_events_explore as AE
    import engine_b_tune as T
    from nflbet.engine.challenger import design as D, model as M
    if m in SIX:
        prep = lambda f: f.filter(pl.Series(M.sample(f, m, list_share)))
        return (*(prep(six[k]) for k in ("fit", "tune", "test")), lambda f: D.matrix(f, M.VOLUME[m], False, list_share)[0], BL.MARKETS[m][0], T.KMAX[m])
    part = lambda s: E1.rows_of(new.filter(pl.col("season").is_in(s)), m)[0]
    return new.filter(pl.Series(AE.fit_rows(new, m, list_share))), part(TUNE), part(SEASONS), lambda f: AE.inputs(f, m, list_share), AE.outcome(m), AE.KMAX[m]


def stage_arms(model: str) -> None:
    """R-props-1 or CatBoost, own settings, on B-1.2's inputs. A B-1.1 process (this code, old input) must first give the recorded 2022-2023 score."""
    import arms_events_explore as AE
    import engine_b_tune as T
    if os.environ.get("ENGINE_B_VERSION") != "B-1.2":
        six, new = {"fit": T.load(T.FIT), "tune": T.load(TUNE), "test": T.load(SEASONS)}, A.engine_frame("B-1.1")
        for m in ("rush_att", "pass_int"):
            fit, tune, _, X, col, kmax = arm_frames(m, six, new, False)
            cdf = AE.forecast(model, X(fit), fit[col].to_numpy().astype(float), fit["season"].to_numpy(), X(tune), kmax)
            got = float(A.cdf_score(m, cdf, tune[col].to_numpy().astype(float)).mean())
            if m not in SIX:
                want = json.loads((A.EXPLORE / "arms" / f"{model}_{m}.json").read_text())["score"]
            elif model == "CatBoost":
                want = json.loads((A.BT / "props_bakeoff.json").read_text())["markets"][m]["crps"]["C-props-1"]
            else:
                want = json.loads((A.BT / "props_ridge_tabpfn_explore.json").read_text())["markets"][m]["crps"]["R-props-1"]
            print(f"{model} {m} with the old input: {got:.4f}, recorded {want:.4f}", flush=True)
            assert abs(got - want) < 0.002 * want
        b12_child()
        return
    six, new, parts = {"fit": T.load(T.FIT), "tune": T.load(TUNE), "test": T.load(SEASONS)}, A.engine_frame("B-1.2"), []
    for m in MARKETS:
        t0 = time.time()
        fit, _, d, X, col, kmax = arm_frames(m, six, new, True)
        cdf = AE.forecast(model, X(fit), fit[col].to_numpy().astype(float), fit["season"].to_numpy(), X(d), kmax)
        parts.append(A.scored(model, m, d, A.cdf_score(m, cdf, A.truth(m, d))))
        print(f"{model} {m}: {fit.height} fit rows, {d.height} rows ({time.time() - t0:.0f} s)", flush=True)
    A.save(f"arms_{model}", parts)


# ------------------------------------------------------------------------------------------ the test

def stage_combine() -> None:
    """lines.parquet plus one column of chances per model (null where it has no forecast) and the plain average on the log-odds scale."""
    d = pl.read_parquet(OUT / "lines.parquet").sort("season", "week", "game_id", "player_id", "market")
    p = pl.concat([pl.read_parquet(f) for f in sorted((OUT / "scores").glob("*.parquet"))])
    assert set(p["model"].unique()) == set(MODELS) and len(MODELS) == 42, set(MODELS) ^ set(p["model"].unique())
    assert p.unique(["model", "market", "game_id", "player_id"]).height == p.height and p["p"].is_between(0, 1).all()
    d = d.join(p.pivot(on="model", index=["market", "game_id", "player_id"], values="p"), on=["market", "game_id", "player_id"], how="left", maintain_order="left")
    x = LT.logit(np.clip(d.select(MODELS).to_numpy().astype(float), CLIP, 1 - CLIP))
    n = np.isfinite(x).sum(1)
    avg = np.where(n >= BUNDLE_MIN, LT.expit(np.nansum(x, 1) / np.maximum(n, 1)), np.nan)
    d = d.with_columns(pl.Series(BUNDLE, avg).fill_nan(None))
    d.write_parquet(OUT / "chances.parquet")
    print(d.height, "props; without a forecast:", {m: d[m].null_count() for m in (BUNDLE, *MODELS) if d[m].null_count()})


class Props:
    """The props of the test, without results."""

    def __init__(self):
        d = self.d = pl.read_parquet(OUT / "chances.parquet")
        self.stat, self.season = d["market"].to_numpy(), d["season"].to_numpy()
        self.week = self.season * 100 + d["week"].to_numpy()
        self.weeks = np.unique(self.week)
        self.over = np.array([implied(o) for o in d["over"]])                                 # break-even chances
        self.under = np.array([np.nan if u is None else implied(u) for u in d["under"]])
        self.price = {m: np.array([o if np.isnan(u) else devig_over(o, u, m) for o, u in zip(self.over, self.under)]) for m in DEVIG}
        self.view = {m: LT.logit(np.clip(d[m].cast(pl.Float64).fill_null(float("nan")).to_numpy(), CLIP, 1 - CLIP)) for m in (BUNDLE, *MODELS)}

    def results(self) -> np.ndarray:
        """1 when the player went over. The only place where 2024-2025 results are read."""
        r = pl.concat([pl.read_parquet(SRC / "rows" / f"{m}.parquet").select("game_id", "player_id", "outcome").with_columns(
            pl.lit(m).alias("market"), pl.col("outcome").cast(pl.Float64)) for m in MARKETS])
        j = self.d.select("market", "game_id", "player_id", "line").join(r, on=["market", "game_id", "player_id"], how="left", maintain_order="left")
        assert j["outcome"].null_count() == 0
        return (j["outcome"] > j["line"]).to_numpy().astype(float)

    def scores(self, y: np.ndarray, models: tuple) -> np.ndarray:
        """[models, house-cut methods, weeks]; models with the same missing props are done together."""
        out, have = np.empty((len(models), len(DEVIG), len(self.weeks))), {}
        for i, m in enumerate(models):
            have.setdefault(np.isfinite(self.view[m]).tobytes(), []).append(i)
        for idx in have.values():
            ok = np.isfinite(self.view[models[idx[0]]])
            V = np.column_stack([self.view[models[i]][ok] for i in idx])
            for k, how in enumerate(DEVIG):
                out[idx, k] = LT.week_scores(LT.controls(self.price[how][ok], self.stat[ok]), V, y[ok], self.week[ok], self.weeks)
        return out


def decide(S: np.ndarray, draws: int = 100_000, seed: int = 0) -> tuple[float, np.ndarray, float]:
    """S[0] is the average of the models, S[1:] the 42. Half of LEVEL each; the average's half passes on to the 42 if it passes.
    Returns the average's p, the 42 adjusted p-values, and the level the 42 are held to."""
    first = float(LT.p_value(S[0]).max())
    return first, LT.stepdown(S[1:], draws, seed), LEVEL if first <= LEVEL / 2 else LEVEL / 2


def side_bets(p: np.ndarray, over: np.ndarray, under: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Expected return per unit of the better side at DraftKings' price, and whether that side is the over. Anytime touchdown has only the yes."""
    a, b = p / over - 1, np.where(np.isnan(under), -1.0, (1 - p) / np.where(np.isnan(under), 1, under) - 1)
    return np.maximum(a, b), a >= b


def describe(P: Props, y: np.ndarray, m: str) -> dict:
    """Reported beside the verdict, not judged. House cut removed in proportion unless said."""
    ok = np.isfinite(P.view[m])
    v, yy, st, price = P.view[m][ok], y[ok], P.stat[ok], P.price["proportional"][ok]
    Z = LT.controls(price, st)
    out = {"props": int(ok.sum()), "c": {h: LT.weight(LT.controls(P.price[h][ok], st), v, yy) for h in DEVIG}}
    if m != "constant_v1":
        out["c_beside_constant_v1"] = LT.weight(np.column_stack([Z, P.view["constant_v1"][ok]]), v, yy)
    out["c_by_stat"] = {}
    for s in MARKETS:
        i = st == s
        out["c_by_stat"][s] = LT.weight(np.column_stack([np.ones(i.sum()), LT.logit(price[i])]), v[i], yy[i]) if np.ptp(v[i]) > 1e-9 else None
    F = np.column_stack([Z, v])
    for name, X in (("worth", F), ("worth_price_only", Z)):
        ev, _ = side_bets(LT.expit(X @ LT.fit(X, yy)), P.over[ok], P.under[ok])
        out[name] = {"share": float((ev > 0).mean()), "average": float(ev[ev > 0].mean()) if (ev > 0).any() else None}
    a, b = P.season[ok] == 2024, P.season[ok] == 2025
    with_, without = LT.expit(F[b] @ LT.fit(F[a], yy[a])), LT.expit(Z[b] @ LT.fit(Z[a], yy[a]))
    out["logloss_2025"] = float((NT.log_loss(with_, yy[b]) - NT.log_loss(without, yy[b])).mean())
    for name, p in (("replay_2025", with_), ("replay_2025_price_only", without)):
        ev, over = side_bets(p, P.over[ok][b], P.under[ok][b])
        k = ev >= EDGE
        won = (yy[b] == 1) == over
        profit = np.where(won, 1 / np.where(over, P.over[ok][b], P.under[ok][b]) - 1, -1.0)
        out[name] = {"bets": int(k.sum()), "won": float(won[k].mean()) if k.any() else None, "return": float(profit[k].mean()) if k.any() else None}
    return out


def stage_test() -> None:
    assert hashlib.sha256((OUT / "chances.parquet").read_bytes()).hexdigest() == CHANCES_SHA256, "not the frozen chances"
    assert not RESULT.exists(), "judged once"
    dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    assert not dirty, dirty
    P = Props()
    y, names = P.results(), (BUNDLE, *MODELS)
    S = P.scores(y, names)
    first, rest, level = decide(S)
    raw = LT.p_value(S)
    res = {"commit": subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip(), "props": len(y), "weeks": len(P.weeks),
           "level_average": LEVEL / 2, "level_models": level, "models": {}}
    for i, m in enumerate(names):
        p = first if i == 0 else float(rest[i - 1])
        res["models"][m] = {"p": p, "adds": bool(p <= (LEVEL / 2 if i == 0 else level)), "p_by_method": dict(zip(DEVIG, raw[i].tolist())), **describe(P, y, m)}
    RESULT.write_text(json.dumps(res, indent=1) + "\n")
    REPORT.write_text(markdown(res))
    print(markdown(res))


def markdown(r: dict) -> str:
    pct = lambda x: "" if x is None else f"{x:+.1%}"
    M = r["models"]
    order = [BUNDLE, *sorted((m for m in M if m != BUNDLE), key=lambda m: (M[m]["p"], max(M[m]["p_by_method"].values())))]
    L = ["# Does any model add to DraftKings' line? 2024-2025", "", "Rules: docs/props_line_plus_model_preregistration.md. Run once by scripts/line_plus_model.py. "
         "2024-2025 is not fresh: a pass is a candidate to confirm on 2027 games, not a proven edge.", "",
         f"{r['props']:,} props, {r['weeks']} weeks. The average is held to {r['level_average']}, the 42 models (p adjusted for all 42) to {r['level_models']}.", "",
         "Weight c: 0 = nothing beyond the line. \"Worth betting\": props where the fitted chance beats DraftKings' price, and their average edge, fitted on these same results "
         "(so flattering: with made-up results in which no model adds anything it was about 14%), beside the same without the model. Money replay: weights from 2024, sides with a 3% edge or more in 2025; \"price only\" is the same without the model.", "",
         "| Model | Props | c | c beside constant_v1 | p | Verdict | Worth betting | Average edge | Price only: worth betting | 2025 log loss change | Replay bets | Return | Price only: bets | Return |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in order:
        x = M[m]
        beside = x.get("c_beside_constant_v1")
        L.append(f"| {m} | {x['props']:,} | {x['c']['proportional']:+.3f} | {'' if beside is None else format(beside, '+.3f')} | {x['p']:.4f} | {'**ADDS TO THE LINE**' if x['adds'] else 'NOT SHOWN'} | "
                 f"{x['worth']['share']:.1%} | {pct(x['worth']['average'])} | {x['worth_price_only']['share']:.1%} | {x['logloss_2025']:+.5f} | {x['replay_2025']['bets']:,} | {pct(x['replay_2025']['return'])} | "
                 f"{x['replay_2025_price_only']['bets']:,} | {pct(x['replay_2025_price_only']['return'])} |")
    L += ["", "## Weight and unadjusted p by house-cut method", "", "| Model | " + " | ".join(DEVIG) + " |", "|---|" + "---|" * len(DEVIG)]
    L += [f"| {m} | " + " | ".join(f"{M[m]['c'][h]:+.3f} ({M[m]['p_by_method'][h]:.4f})" for h in DEVIG) + " |" for m in order]
    L += ["", "## Weight by stat (not judged)", "", "| Model | " + " | ".join(MARKETS) + " |", "|---|" + "---|" * len(MARKETS)]
    L += [f"| {m} | " + " | ".join("" if M[m]["c_by_stat"][s] is None else f"{M[m]['c_by_stat'][s]:+.2f}" for s in MARKETS) + " |" for m in order]
    return "\n".join(L) + "\n"


def stage_power(which: str = "none", sims: str = "150", seed: str = "0") -> None:
    """Made-up results on the real prices and chances, with a player-blind lean of 0.1 log-odds on every stat. No result is read.
    which: none (nothing adds), average or B-1.2."""
    P, names, rng = Props(), (BUNDLE, *MODELS), np.random.default_rng([ord(which[0]), int(seed)])
    base = LT.logit(P.price["proportional"])
    lean = dict(zip(MARKETS, 0.1 * np.where(np.arange(len(MARKETS)) % 2 == 0, 1, -1)))
    tilt = np.array([lean[s] for s in P.stat])
    clean = {}
    for m in names:
        v, ok = P.view[m], np.isfinite(P.view[m])
        Z = LT.controls(P.price["proportional"][ok], P.stat[ok])
        clean[m] = np.zeros(len(v))
        clean[m][ok] = v[ok] - Z @ np.linalg.lstsq(Z, v[ok], rcond=None)[0]
    m, n = {"none": None, "average": BUNDLE, "B-1.2": "B-1.2"}[which], int(sims)
    print("spread of the view beyond the line:", {x: round(float(clean[x].std()), 3) for x in (BUNDLE, "B-1.2")})
    for c in (0.0,) if m is None else (0.05, 0.1, 0.15, 0.2):
        any_, own, avg = 0, 0, 0
        for i in range(n):
            y = (rng.random(len(base)) < LT.expit(base + tilt + (0 if m is None else c * clean[m]))).astype(float)
            first, rest, level = decide(P.scores(y, names), 4000, i)
            any_ += first <= LEVEL / 2 or rest.min() <= level
            avg += first <= LEVEL / 2
            own += m in MODELS and rest[MODELS.index(m)] <= level
        print(f"{which}, c = {c}: any pass {any_ / n:.1%}, the average {avg / n:.0%}" + (f", {m} itself {own / n:.0%}" if m in MODELS else "") + f" ({n} runs)", flush=True)


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    (OUT / "scores").mkdir(parents=True, exist_ok=True)
    if not (OUT / "rows").exists():
        (OUT / "rows").symlink_to(SRC / "rows")
    mode, rest = sys.argv[1], sys.argv[2:]
    if mode not in ("lines", "combine", "power", "test"):
        patch()
    {"lines": stage_lines, "mh": stage_mh, "mh35": A.stage_mh35, "proj": A.stage_proj, "a10": stage_a10, "b12": stage_b12, "bg12": stage_bg12,
     "arms": stage_arms, "combine": stage_combine, "power": stage_power, "test": stage_test}[mode](*rest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
