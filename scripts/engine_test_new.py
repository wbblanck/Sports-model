"""Test N (docs/engine_newmarkets_preregistration.md): forecast accuracy of the eight new prop markets on 2024-2025.

  python scripts/engine_test_new.py --baselines   fit the simple baselines on 2018-2021, choose one per test on
                                                  2022-2023, run the engines there and report the smallest detectable
                                                  difference (no 2024-2025 row is read)
  python scripts/engine_test_new.py --dry-run     the whole test on 2022-2023; writes nothing
  python scripts/engine_test_new.py --run-once    the test on 2024-2025; refuses if a result exists, the working tree
                                                  has uncommitted changes, or a frozen file does not hash as recorded

No price is read.
"""
import gzip
import hashlib
import json
import pickle
import subprocess
import sys

import numpy as np
import polars as pl

import engine_a_tune as TA
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, newtest as NT, outcomes as OC, registry, scoring as S
from nflbet.engine.data import nflverse as N, player_week as PW
from nflbet.engine.features.build import _windows
from nflbet.engine.replication import environment as VENV, events as EVT, model as MA

FIT, TUNE, TEST = (2018, 2019, 2020, 2021), (2022, 2023), (2024, 2025)
SIMS, ALPHA = 4000, 0.05
BT = ROOT / "data" / "backtests"
FROZEN = BT / "engine_test_new_frozen.json"
RESULT, ROWS = BT / "engine_test_new.json", BT / "engine_test_new_rows.csv.gz"
REPORT = ROOT / "docs" / "engine" / "test_new_markets.md"
BASE_MD = ROOT / "docs" / "engine" / "test_new_markets_baselines.md"
PARAMS = ("engine_A-1.0_params.pkl.gz", "engine_A-1.0_events_params.pkl.gz", "engine_B-1.1_params.pkl.gz")

MARKETS = ("tds", "pass_td", "pass_int", "long_rec", "long_rush", "long_cmp", "pass_rush_yds", "rush_rec_yds")
COMBOS = ("pass_rush_yds", "rush_rec_yds")
TESTS = [("A", m) for m in MARKETS] + [("B", m) for m in COMBOS]          # the Holm family: 10
LABEL = {"tds": "anytime TD", "pass_td": "passing TDs", "pass_int": "interceptions thrown", "long_rec": "longest reception",
         "long_rush": "longest rush", "long_cmp": "longest completion", "pass_rush_yds": "passing + rushing yards",
         "rush_rec_yds": "rushing + receiving yards"}
ENGINE = {"A": "Engine A-1.0 (events-0.1)", "B": "Engine B-1.1"}
# Which usage rule makes a row eligible (baselines.eligible, earlier games only). A: any of the rules listed.
# B: every part of the combined market, because B-1.1 forecasts a part only for the rows it was tested on.
RULES = {"tds": ("rec", "rush_att"), "pass_td": ("pass_att",), "pass_int": ("pass_att",), "long_rec": ("rec",),
         "long_rush": ("rush_att",), "long_cmp": ("pass_att",), "pass_rush_yds": ("pass_att",), "rush_rec_yds": ("rec", "rush_att")}
B_RULES = {"pass_rush_yds": ("pass_yds", "rush_yds"), "rush_rec_yds": ("rush_yds", "rec_yds")}
BAND_VOL = {"pass_att": ("attempts", 15.0), "rush_att": ("carries", 5.0), "rec": ("targets", 3.0)}
STATS = ["passing_yards", "rushing_yards", "receiving_yards", "passing_tds", "passing_interceptions",
         "rushing_tds", "receiving_tds", "special_teams_tds", "fumble_recovery_tds"]


def frame(seasons) -> pl.DataFrame:
    """Feature rows of the seasons with each market's outcome (y_<market>) and the player's history of it before the
    game (h_...). The season before the first is loaded for the history only. Longest play with no play = 0."""
    all_s = list(range(min(seasons) - 1, max(seasons) + 1))
    feats = pl.read_parquet(N.DIR / "features" / "player_game.parquet").filter(pl.col("season").is_in(all_s))
    pw, _ = PW.build(N.read("player_stats", all_s), N.read("snap_counts", all_s), N.read("players"))
    df = (feats.join(pw.select("player_id", "game_id", *STATS), on=["player_id", "game_id"], how="left")
          .join(OC.longest(N.read("pbp", all_s)), on=["player_id", "game_id"], how="left")
          .with_columns([pl.col(c).fill_null(0) for c in [*STATS, *OC.LONGEST]]))
    df = df.with_columns([sum(pl.col(c) for c in OC.SUMS[m]).alias(f"y_{m}") if m in OC.SUMS else pl.col(m).alias(f"y_{m}") for m in MARKETS])
    w = _windows(df.select("player_id", "game_id", "season", "kickoff", "played", *[f"y_{m}" for m in MARKETS]),
                 ["player_id"], [f"y_{m}" for m in MARKETS], "h_")
    keep = ["h_n_std", "h_n_prev", "h_n_w8"] + [f"h_y_{m}_{k}" for m in MARKETS for k in ("std", "prev", "w8")]
    return (df.join(w.select("player_id", "game_id", *keep), on=["player_id", "game_id"], how="left")
            .filter(pl.col("season").is_in(list(seasons))).sort("game_id", "team", "player_id"))


def sample(df: pl.DataFrame, engine: str, market: str) -> np.ndarray:
    """Boolean mask of the test's rows: the position takes the market (config/markets.yaml), the player is eligible on
    usage in earlier games and he played."""
    pos = df["position"].is_in(list(registry.load()[market].positions)).to_numpy()
    if engine == "A":
        use = np.logical_or.reduce([BL.eligible(df, r).to_numpy() for r in RULES[market]])
    else:
        use = np.logical_and.reduce([BL.eligible(df, r).to_numpy() for r in B_RULES[market]])
    return pos & use & df["played"].to_numpy()


def bands(df: pl.DataFrame, market: str) -> np.ndarray:
    """Volume band from the last 3 games, as multiples of the eligibility minimum (summed over the market's rules)."""
    n = df["p_n_w3"].clip(lower_bound=1).to_numpy()
    v = sum(df[f"p_{BAND_VOL[r][0]}_w3"].fill_null(0).to_numpy() / n / BAND_VOL[r][1] for r in RULES[market])
    return np.digitize(v, BL.BANDS[1:-1])


def history(df: pl.DataFrame, market: str) -> dict:
    h = {k: df[f"h_y_{market}_{k}"].fill_null(0).to_numpy() for k in ("std", "prev", "w8")}
    h.update({f"n_{k}": df[f"h_n_{k}"].fill_null(0).to_numpy() for k in ("std", "prev", "w8")})
    return h


def candidate_means(rows: pl.DataFrame, market: str, c: dict) -> tuple[dict, list, list]:
    """(candidate -> mean per row, band keys, decile keys)."""
    pos = rows["position"].to_list()
    bk = [f"{p}|{int(b)}" for p, b in zip(pos, bands(rows, market))]
    b5 = np.array([c["cell_mean"].get(k, c["mu"]) for k in bk])
    mean = NT.means(history(rows, market), c["mu"], b5)
    dk = [f"{p}|{int(d)}" for p, d in zip(pos, np.searchsorted(c["deciles"], mean["B3"], side="right"))]
    return mean, bk, dk


def fit_constants(fit: pl.DataFrame, market: str) -> dict:
    """Constants of every candidate from the fit-season rows of one test's sample."""
    y = fit[f"y_{market}"].to_numpy()
    pos = fit["position"].to_list()
    bk = [f"{p}|{int(b)}" for p, b in zip(pos, bands(fit, market))]
    arr = np.asarray(bk)
    c = {"mu": float(y.mean()), "cell_mean": {str(k): float(y[arr == k].mean()) for k in np.unique(arr)}, "deciles": []}
    mean, _, _ = candidate_means(fit, market, c)
    c["deciles"] = [float(q) for q in np.unique(np.quantile(mean["B3"], np.arange(1, 10) / 10))]
    mean, bk, dk = candidate_means(fit, market, c)
    c["size"] = {} if market in NT.COUNTS else {n: S.fit_nb_size(m, y) for n, m in mean.items()}
    c["E5"] = NT.empirical(y, bk, pos, NT.KMAX[market])
    c["E3"] = NT.empirical(y, dk, pos, NT.KMAX[market])
    return c


def baseline_cdf(rows: pl.DataFrame, market: str, name: str, c: dict) -> np.ndarray:
    mean, bk, dk = candidate_means(rows, market, c)
    if name in ("E3", "E5"):
        return NT.empirical_cdf(c[name], dk if name == "E3" else bk, rows["position"].to_list())
    return NT.parametric_cdf(market, mean[name], c["size"].get(name))


def sha_file(p) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def load_params() -> dict:
    """The saved frozen parameters, refused unless each file hashes as recorded."""
    shas = json.loads((BT / "engine_params_sha256.json").read_text())
    out = {}
    for name in PARAMS:
        path = BT / name
        if shas.get(name) != sha_file(path):
            raise SystemExit(f"REFUSED: {name} does not hash as recorded")
        with gzip.open(path, "rb") as f:
            out[name] = pickle.load(f)          # the repo's own committed file, hash-checked above
    return out


def run_a(P: dict, df: pl.DataFrame, seasons, masks: dict | None = None, collect=None) -> tuple[dict, dict, bool]:
    """Engine A with the event layer over every game, seeded as the trackers' forecasts (engine_forecast.py).
    Returns ({market: {idx, score, summaries}}, accounting violations, six markets unchanged). masks: market -> rows to
    keep (the test's sample by default); collect(market, row indices, runs) sees every kept row's runs."""
    import engine_a_events as AE
    a, ev = P["engine_A-1.0_params.pkl.gz"], P["engine_A-1.0_events_params.pkl.gz"]
    PA, tab, EVp = a["P"], a["tab"], ev["EV"]
    sums, ptab = EVT.tables(a["pools"], ev["flags"], seed=0)
    hist = AE.hist_table(list(seasons))
    column = {"tds": "tds", "pass_td": "passing_tds", "pass_int": "passing_interceptions", "long_rec": "long_rec",
              "long_rush": "long_rush", "long_cmp": "long_cmp", "pass_rush_yds": "pass_rush_yds", "rush_rec_yds": "rush_rec_yds"}
    masks = masks or {m: sample(df, "A", m) for m in MARKETS}
    out = {m: {k: [] for k in ("idx", "score", "mean", "p1", "p2", "c50", "c80", "c90")} for m in masks}
    broke, same = {}, True
    df = df.with_row_index("_i")
    for gi, ((gid,), game) in enumerate(df.group_by(["game_id"], maintain_order=True)):
        sides = [r for _, r in game.group_by(["team"], maintain_order=True)]
        seed = int.from_bytes(str(gid).encode(), "little") % (2 ** 32)
        rng, ev_rng = np.random.default_rng([0, seed]), np.random.default_rng([1, seed])
        index = VENV.draw_index(PA["env"], SIMS, rng)
        res = [EVT.simulate(PA, EVp, sums, ptab, rows.drop("_i"), hist, SIMS, rng, ev_rng, index, side) for side, rows in enumerate(sides[:2])]
        if gi < 40:
            plain = MA.simulate_game(PA, tab, [r.drop("_i") for r in sides], SIMS, np.random.default_rng([0, seed]))
            same &= all((x[1][c] == y[1][c]).all() for x, y in zip(res, plain) for c in x[1])
        for rows, (_, _, e) in zip(sides, res):
            for k, v in EVT.violations(e["box"]).items():
                broke[k] = broke.get(k, 0) + v
            i = rows["_i"].to_numpy()
            for m in masks:
                keep = masks[m][i]
                if keep.any():
                    x = e["samples"][column[m]][keep]
                    add(out[m], m, i[keep], x, df[f"y_{m}"].to_numpy()[i[keep]])
                    if collect:
                        collect(m, i[keep], x)
    return {m: {k: np.concatenate(v) for k, v in d.items()} for m, d in out.items()}, broke, bool(same)


def add(store: dict, market: str, idx, x: np.ndarray, y: np.ndarray) -> None:
    """One game's rows of one market: score and the reported-only summaries."""
    store["idx"].append(idx)
    store["score"].append(NT.score_samples(market, x, y))
    store["mean"].append(x.mean(axis=1))
    store["p1"].append((x > 0).mean(axis=1))
    store["p2"].append((x > 1).mean(axis=1))
    for lv in (0.5, 0.8, 0.9):
        lo = np.quantile(x, (1 - lv) / 2, axis=1, method="inverted_cdf")
        hi = np.quantile(x, 1 - (1 - lv) / 2, axis=1, method="inverted_cdf")
        store[f"c{int(lv * 100)}"].append((y >= lo) & (y <= hi))


def run_b(P: dict, df: pl.DataFrame, seasons, masks_out: dict | None = None, collect=None) -> dict:
    """Engine B-1.1's joint runs, drawn as in its Test S, summed run by run for the two combined markets."""
    import engine_b_tune as TB
    import engine_test_s_b as SB
    from nflbet.engine import forecast as FO
    from nflbet.engine.challenger import joint as J
    from nflbet.engine.challenger import model as CM
    assert CM.VERSION == "B-1.1", f"ENGINE_B_VERSION is {CM.VERSION}; this test is of B-1.1"
    PB = P["engine_B-1.1_params.pkl.gz"]["P"]
    bdf = TB.load(seasons)
    masks = TB.masks(bdf)
    runs, _ = J.simulate(PB, PB["rho"], bdf, masks, SB.SIMS, np.random.default_rng(SB.SEED))
    key = df.select("player_id", "game_id").with_row_index("_i")
    out = {}
    for m in COMBOS:
        sub, arr = FO.combine(bdf, masks, runs, m)
        j = sub.select("player_id", "game_id").with_row_index("_r").join(key, on=["player_id", "game_id"], how="inner").sort("_i")
        want = sample(df, "B", m) if masks_out is None else masks_out[m]
        keep = want[j["_i"].to_numpy()]
        i, r = j["_i"].to_numpy()[keep], j["_r"].to_numpy()[keep]
        if masks_out is None:
            assert len(i) == int(want.sum()), f"Engine B has no runs for some {m} rows of the sample"
        if collect:
            collect(m, i, arr[r])
        d = {k: [] for k in ("idx", "score", "mean", "p1", "p2", "c50", "c80", "c90")}
        add(d, m, i, arr[r], df[f"y_{m}"].to_numpy()[i])
        out[m] = {k: np.concatenate(v) for k, v in d.items()}
    return out


def run_engines(seasons, df: pl.DataFrame) -> tuple[dict, dict, bool]:
    P = load_params()
    a, broke, same = run_a(P, df, seasons)
    b = run_b(P, df, seasons)
    res = {("A", m): a[m] for m in MARKETS}
    res.update({("B", m): b[m] for m in COMBOS})
    return res, broke, same


def baselines() -> int:
    fit, tune = frame(FIT), frame(TUNE)
    assert max(tune["season"]) <= 2023
    out, table = {}, []
    for eng, m in TESTS:
        c = fit_constants(fit.filter(pl.Series(sample(fit, eng, m))), m)
        rows = tune.filter(pl.Series(sample(tune, eng, m)))
        y = rows[f"y_{m}"].to_numpy()
        scores = {n: float(NT.score_cdf(m, baseline_cdf(rows, m, n, c), y).mean()) for n in NT.CANDIDATES}
        chosen = min(NT.CANDIDATES, key=lambda n: scores[n])
        out[f"{eng}|{m}"] = {"chosen": chosen, "tune_scores": scores, "tune_rows": len(y), "constants": c}
        table.append(f"| {ENGINE[eng]} | {LABEL[m]} | {len(y):,} | " + " | ".join(f"{scores[n]:.4f}" for n in NT.CANDIDATES) + f" | **{chosen}** |")
    res, broke, same = run_engines(TUNE, tune)
    week = (tune["season"] * 100 + tune["week"]).to_numpy()
    power = []
    strict = ALPHA / len(TESTS)
    for eng, m in TESTS:
        r, b = res[(eng, m)], out[f"{eng}|{m}"]
        rows = tune[r["idx"].tolist()]
        bs = NT.score_cdf(m, baseline_cdf(rows, m, b["chosen"], b["constants"]), rows[f"y_{m}"].to_numpy())
        diff, w = r["score"] - bs, week[r["idx"]]
        lo, hi = NT.mde(diff, w, strict), NT.mde(diff, w, ALPHA)
        b.update({"tune_engine": float(r["score"].mean()), "tune_diff": float(diff.mean()), "mde_strict": lo, "mde_05": hi})
        power.append(f"| {ENGINE[eng]} | {LABEL[m]} | {len(diff):,} | {'log loss' if m in NT.BINARY else 'CRPS'} | {bs.mean():.4f} | "
                     f"{r['score'].mean():.4f} | {diff.mean():+.4f} | {lo:.4f} ({lo / bs.mean():.1%}) | {hi:.4f} ({hi / bs.mean():.1%}) |")
    L = ["# Test N: baselines chosen on 2022-2023, and power", "",
         "Written by `scripts/engine_test_new.py --baselines`. Constants fitted on 2018-2021. No 2024-2025 row and no price",
         f"was read. Engine accounting violations on 2022-2023: {broke or 'none'}; six original Engine A markets unchanged with the",
         f"event layer on: {'yes' if same else 'NO'}.", "",
         "## Every candidate tried (mean score on 2022-2023, lower is better; the lowest is frozen)", "",
         "| Engine | Market | Rows | " + " | ".join(NT.CANDIDATES) + " | Chosen |", "|" + "---|" * (len(NT.CANDIDATES) + 4), *table, "",
         "## Power (engine against the chosen baseline on 2022-2023; descriptive, not the test)", "",
         "Smallest true difference detected 8 times in 10, from the week-clustered standard error on 2022-2023 (36 weeks, as",
         f"2024-2025 has). Strict = the first Holm step, {ALPHA} / {len(TESTS)} = {strict:.4f}; 0.05 = the last step.", "",
         "| Engine | Market | Rows | Score | Baseline | Engine | Engine minus baseline | Detectable, strict | Detectable, 0.05 |",
         "|---|---|---|---|---|---|---|---|---|", *power]
    (BT / "engine_test_new_baselines.json").write_text(json.dumps(out, indent=1) + "\n")
    BASE_MD.write_text("\n".join(L) + "\n")
    FROZEN.write_text(json.dumps({"baselines_sha256": sha_file(BT / "engine_test_new_baselines.json"),
                                  "params_sha256": {n: sha_file(BT / n) for n in PARAMS}, "sims": SIMS, "alpha": ALPHA,
                                  "tests": [f"{e}|{m}" for e, m in TESTS], "tune_seasons": list(TUNE), "test_seasons": list(TEST)},
                                 indent=1) + "\n")
    print("\n".join(L))
    return 0 if (not broke and same) else 1


def test(mode: str) -> int:
    frozen = json.loads(FROZEN.read_text())
    base_file = BT / "engine_test_new_baselines.json"
    same_files = frozen["baselines_sha256"] == sha_file(base_file) and frozen["params_sha256"] == {n: sha_file(BT / n) for n in PARAMS}
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    if mode == "--run-once":
        dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
        if RESULT.exists() or not same_files or dirty:
            print(f"REFUSED: result exists={RESULT.exists()}, frozen files match={same_files}, uncommitted changes={bool(dirty)}")
            return 1
    seasons = TUNE if mode == "--dry-run" else TEST
    base = json.loads(base_file.read_text())
    df = frame(seasons)
    res, broke, same = run_engines(seasons, df)
    if broke or not same:
        print(f"REFUSED: accounting violations {broke}, six markets unchanged {same}. No result written.")
        return 1
    week = (df["season"] * 100 + df["week"]).to_numpy()
    out, per_row, tests = {}, [], {}
    for eng, m in TESTS:
        key = f"{eng}|{m}"
        r, b = res[(eng, m)], base[key]
        rows = df[r["idx"].tolist()]
        y = rows[f"y_{m}"].to_numpy()
        cdf = baseline_cdf(rows, m, b["chosen"], b["constants"])
        bs, w = NT.score_cdf(m, cdf, y), week[r["idx"]]
        diff = r["score"] - bs
        d, lo, hi = S.paired_bootstrap(diff, w)
        p = NT.p_value(diff, w)
        tests[key] = (p, d)
        o = {"n": len(y), "weeks": int(len(np.unique(w))), "baseline": b["chosen"], "baseline_score": float(bs.mean()),
             "engine_score": float(r["score"].mean()), "diff": d, "interval95": [lo, hi], "p": p,
             "seasons": {str(s): float(diff[rows["season"].to_numpy() == s].mean()) for s in seasons},
             "mean_engine": float(r["mean"].mean()), "mean_actual": float(y.mean()),
             "coverage": {lv: float(r[f"c{lv}"].mean()) for lv in ("50", "80", "90")}}
        if m in NT.BINARY:
            hit = (y > 0).astype(float)
            o.update({"p_engine": float(r["p1"].mean()), "p_baseline": float((1 - cdf[:, 0]).mean()), "actual": float(hit.mean()),
                      "brier_engine": float(((r["p1"] - hit) ** 2).mean()), "brier_baseline": float(((1 - cdf[:, 0] - hit) ** 2).mean()),
                      "p2_engine": float(r["p2"].mean()), "actual_2plus": float((y > 1).mean()),
                      "by_probability": [[float(a), float(z), int(k.sum()), float(r["p1"][k].mean()), float(hit[k].mean())]
                                         for a, z in ((0, .1), (.1, .2), (.2, .3), (.3, .4), (.4, .5), (.5, .6), (.6, 1.01))
                                         if (k := (r["p1"] >= a) & (r["p1"] < z)).any()],
                      "by_position": {pos: [int(k.sum()), float(diff[k].mean())] for pos in ("QB", "RB", "WR", "TE")
                                      if (k := rows["position"].to_numpy() == pos).any()}})
        out[key] = o
        per_row.append(rows.select("player_id", "game_id", "season", "week", "position").with_columns(
            pl.lit(eng).alias("engine"), pl.lit(m).alias("market"), pl.Series("outcome", y).cast(pl.Float64), pl.Series("engine_score", r["score"]),
            pl.Series("baseline_score", bs)))
    for key, (level, verdict) in NT.verdicts(tests, ALPHA).items():
        out[key].update({"holm_level": level, "verdict": verdict})
    title = f"# Test N: new prop markets on {seasons[0]}-{seasons[-1]}" + (" (DRY RUN on the tune seasons)" if mode == "--dry-run" else "")
    L = [title, "", "Pre-registration: docs/engine_newmarkets_preregistration.md. Written by `scripts/engine_test_new.py`.",
         f"Code at commit `{head[:10]}`; frozen files match: {same_files}. {SIMS:,} runs per game. Outcomes only: no price was read.",
         "Lower scores are better; a negative difference favours the engine. Holm over "
         f"{len(TESTS)} tests at {ALPHA}. p: week-clustered bootstrap.", "",
         "| Engine | Market | Rows | Score | Engine | Baseline (which) | Engine minus baseline (95% interval) | p | Holm level | Verdict |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for eng, m in TESTS:
        o = out[f"{eng}|{m}"]
        L.append(f"| {ENGINE[eng]} | {LABEL[m]} | {o['n']:,} | {'log loss' if m in NT.BINARY else 'CRPS'} | {o['engine_score']:.4f} | "
                 f"{o['baseline_score']:.4f} ({o['baseline']}) | {o['diff']:+.4f} ({o['interval95'][0]:+.4f} to {o['interval95'][1]:+.4f}) | "
                 f"{o['p']:.4f} | {o['holm_level']:.4f} | **{o['verdict']}** |")
    L += ["", "PASS: Holm rejects and the engine's score is lower. WORSE: Holm rejects and it is higher. NOT SHOWN: neither.", "",
          "## Reported, not tested", "",
          "| Engine | Market | " + " | ".join(f"Difference {s}" for s in seasons) + " | Mean forecast | Mean actual | Central 50% / 80% / 90% covers |",
          "|---|---|---|---|---|---|---|"]
    for eng, m in TESTS:
        o = out[f"{eng}|{m}"]
        cov = " / ".join(f"{o['coverage'][lv]:.1%}" for lv in ("50", "80", "90")) if m not in NT.BINARY else "not for a yes/no market"
        L.append(f"| {ENGINE[eng]} | {LABEL[m]} | " + " | ".join(f"{o['seasons'][str(s)]:+.4f}" for s in seasons)
                 + f" | {o['mean_engine']:.3f} | {o['mean_actual']:.3f} | {cov} |")
    a = out["A|tds"]
    L += ["", f"Anytime TD: engine's average probability {a['p_engine']:.1%}, baseline's {a['p_baseline']:.1%}, actual {a['actual']:.1%}. "
          f"Brier score {a['brier_engine']:.4f} against {a['brier_baseline']:.4f}. 2 or more TDs: engine {a['p2_engine']:.1%}, actual {a['actual_2plus']:.1%}.",
          "", "| Engine's probability | Rows | Engine average | Actual |", "|---|---|---|---|"]
    L += [f"| {x:.0%} to {min(z, 1):.0%} | {n:,} | {pm:.1%} | {act:.1%} |" for x, z, n, pm, act in a["by_probability"]]
    L += ["", "Anytime TD by position (rows, engine minus baseline): "
          + "; ".join(f"{k} {n:,}, {v:+.4f}" for k, (n, v) in a["by_position"].items()) + "."]
    print("\n".join(L))
    table = pl.concat(per_row).write_csv().encode()              # built on a dry run too, so a fault shows before the run
    result = json.dumps({"commit": head, "seasons": list(seasons), "frozen": frozen, "tests": out}, indent=1) + "\n"
    if mode == "--run-once":
        with gzip.GzipFile(ROWS, "wb", mtime=0) as f:
            f.write(table)
        REPORT.write_text("\n".join(L) + "\n")
        RESULT.write_text(result)                                # last: its presence is what refuses a second run
    return 0


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "--baselines":
        if RESULT.exists():
            print("REFUSED: the test has run; its baselines are not rewritten")
            return 1
        return baselines()
    if mode in ("--dry-run", "--run-once"):
        return test(mode)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
