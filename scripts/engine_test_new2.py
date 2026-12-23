"""Test N2 (docs/engine_newmarkets_preregistration.md, addition 2026-12-22): the other models that forecast the two
combined yardage markets as they are, against Test N's frozen baseline.

  python scripts/engine_test_new2.py --dry-run <gamesim cache dir>    zero outcomes, scratch files; prints row counts
  python scripts/engine_test_new2.py --run-once <gamesim cache dir>   once; needs a clean working tree and no result

<gamesim cache dir> is filled by scripts/gamesim_cache.py. No price is read.
"""
import gzip
import json
import os
import pickle
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import polars as pl

import engine_test_new as TN
from nflbet.config import ROOT
from nflbet.engine import newtest as NT, scoring as S

MARKETS = TN.COMBOS
PARTS = {"pass_rush_yds": ("pass_yds", "rush_yds"), "rush_rec_yds": ("rush_yds", "rec_yds")}
MODELS = {"B-1.0": (2024, 2025), "B-1.2": (2024, 2025), "prop simulator": (2025,), "game simulator (team volume)": (2025,),
          "game simulator (player by player)": (2025,)}
RESULT, ROWS = TN.BT / "engine_test_new2.json", TN.BT / "engine_test_new2_rows.csv.gz"
REPORT = ROOT / "docs" / "engine" / "test_new_markets_2.md"


def b_child(version: str, out: str) -> int:
    """Runs in its own process: the version's saved parameters, its joint runs, the two parts summed, saved per row.
    B-1.0 runs on the current code with the process left at its default version: the saved parameters carry their own
    input switches (route share on), and its recorded Test S scores are reproduced that way."""
    import engine_b_tune as TB
    import engine_test_s_b as SB
    from nflbet.engine import forecast as FO
    from nflbet.engine.challenger import joint as J, model as CM
    assert CM.VERSION == ("B-1.2" if version == "B-1.2" else "B-1.1")
    name = f"engine_{version}_params.pkl.gz"
    shas = json.loads((TN.BT / "engine_params_sha256.json").read_text())
    assert shas[name] == TN.sha_file(TN.BT / name), f"{name} does not hash as recorded"
    with gzip.open(TN.BT / name, "rb") as f:
        P = pickle.load(f)["P"]                                  # the repo's own committed file, hash-checked above
    assert P.get("route_share", True) == (version == "B-1.0") and P.get("list_share", False) == (version == "B-1.2")
    record = "engine_b_frozen.json" if version == "B-1.0" else f"engine_b_frozen_{version}.json"
    fp, frozen = SB.fingerprint_of(P), json.loads((TN.BT / record).read_text())
    assert all(frozen[k] == fp[k] for k in ("params_sha256", "boosters_sha256", "baselines_sha256")), \
        f"{version} does not match its frozen record"
    df = TB.load(TN.TEST)
    masks = TB.masks(df)
    runs, _ = J.simulate(P, P["rho"], df, masks, SB.SIMS, np.random.default_rng(SB.SEED))
    res = {}
    for m in MARKETS:
        sub, arr = FO.combine(df, masks, runs, m)
        res[m] = {(g, p): arr[i] for i, (g, p) in enumerate(sub.select("game_id", "player_id").iter_rows())}
    with open(out, "wb") as f:
        pickle.dump(res, f, protocol=4)
    return 0


def b_forecasts(version: str) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "runs.pkl")
        env = {k: v for k, v in os.environ.items() if k != "ENGINE_B_VERSION"}
        if version == "B-1.2":
            env["ENGINE_B_VERSION"] = version
        subprocess.run([sys.executable, __file__, "--b-child", version, out], check=True, env=env, cwd=ROOT)
        with open(out, "rb") as f:
            return pickle.load(f)                                # written by the child above


def keyed(df: pl.DataFrame) -> dict:
    """(player_id, week) -> (game_id, player_id) for the 2025 rows."""
    d = df.filter(pl.col("season") == 2025)
    return {(p, w): (g, p) for g, p, w in d.select("game_id", "player_id", "week").iter_rows()}


def sum_parts(market: str, s: dict) -> np.ndarray | None:
    a, b = PARTS[market]
    return None if a not in s or b not in s else np.asarray(s[a], float) + np.asarray(s[b], float)


def prop_sim(rows: dict) -> dict:
    """The stand-alone prop simulator: fit on 2024, 2025 rows. It returns the combined markets itself."""
    from nflbet.props.sim import Simulator
    key = keyed(rows["all"])
    sim = Simulator(fit_season=2024, seasons=[2023, 2024, 2025])
    runs = sim.run(2025, keep=set(key))
    return {m: {key[k]: v[m] for k, v in runs.items() if m in v} for m in MARKETS}


def volume_sim(rows: dict, cache: str) -> dict:
    """The team-volume game simulator with negative binomial player counts, as in scripts/gamesim_props_dist.py."""
    import gamesim_props_dist as D
    from nflbet.gamesim import props as GP
    from nflbet.gamesim.teams import FRANCHISE
    from nflbet.props.sim import Simulator, inputs
    size = json.loads((TN.BT / "gamesim_props_dist.json").read_text())["chosen"]
    out, att, car = D.volumes(cache)
    idx = {}
    for i, (s, w, h, a) in enumerate(zip(out["season"], out["week"], out["home_team"], out["away_team"])):
        idx[(s, w, h)], idx[(s, w, a)] = (i, 0), (i, 1)
    sim = Simulator(fit_season=2024, seasons=[2023, 2024, 2025])
    key = keyed(rows["all"])
    rng = np.random.default_rng(31)
    res = {m: {} for m in MARKETS}
    for r in inputs(sim.pg, sim.sched, 2025, sim.pos_mean, sim.dfac).iter_rows(named=True):
        k = (r["player_id"], r["week"])
        gi = idx.get((2025, r["week"], FRANCHISE.get(r["team"], r["team"])))
        if k not in key or gi is None:
            continue
        smp = GP.simulate_row_vol(r, att[gi[0], :, gi[1]], car[gi[0], :, gi[1]], sim.pools, rng, "nb", size)
        for m in MARKETS:
            v = sum_parts(m, smp)
            if v is not None:
                res[m][key[k]] = v
    return res


def player_sim(rows: dict, cache: str) -> dict:
    """The player-by-player game simulator at its chosen concentration, 10,000 runs, as in its 2025 test."""
    import gamesim_players as GPL
    from nflbet.gamesim import players as PL
    from nflbet.gamesim.teams import FRANCHISE
    c = json.loads((TN.BT / "gamesim_players_c.json").read_text())["chosen"]
    St = GPL.setup(cache, [2025])
    g, res, pairs, _, _ = GPL.run(St, 2025, 10000, float(c), seed=505)
    idx = {}
    for i, (w, h, a) in enumerate(zip(g["week"], g["home_team"], g["away_team"])):
        idx[(w, h)], idx[(w, a)] = (i, 0), (i, 1)
    team = {(r["player_id"], r["week"]): FRANCHISE.get(r["team"], r["team"]) for r in St["rows"].iter_rows(named=True)}
    key = keyed(rows["all"])
    out = {m: {} for m in MARKETS}
    for k, rk in key.items():
        gi = idx.get((k[1], team.get(k)))
        if gi is None:
            continue
        smp = PL.player_samples(res[gi[0]], pairs[gi[0]], gi[1], k[0])
        for m in MARKETS:
            v = sum_parts(m, smp)
            if v is not None:
                out[m][rk] = v
    return out


def test_rows(df: pl.DataFrame) -> dict:
    """Test N's Engine B rows per market."""
    return {m: df.filter(pl.Series(TN.sample(df, "B", m))) for m in MARKETS}


def score_model(df_rows: pl.DataFrame, market: str, name: str, runs: dict, base: dict, fake: bool) -> pl.DataFrame:
    """One model's rows of one market: its CRPS and the baseline's. fake: outcomes replaced by 0 (dry run)."""
    seasons = MODELS[name]
    d = df_rows.filter(pl.col("season").is_in(list(seasons)))
    have = [(g, p) in runs for g, p in d.select("game_id", "player_id").iter_rows()]
    d = d.filter(pl.Series(have, dtype=pl.Boolean))
    b = base[f"B|{market}"]
    y = np.zeros(d.height, int) if fake else d[f"y_{market}"].to_numpy()
    mine = np.array([NT.score_samples(market, runs[(g, p)][None, :], y[i:i + 1])[0]
                     for i, (g, p) in enumerate(d.select("game_id", "player_id").iter_rows())])
    theirs = NT.score_cdf(market, TN.baseline_cdf(d, market, b["chosen"], b["constants"]), y)
    return d.select("player_id", "game_id", "season", "week", "position").with_columns(
        pl.lit(name).alias("model"), pl.lit(market).alias("market"), pl.Series("outcome", y).cast(pl.Float64),
        pl.Series("engine_score", mine), pl.Series("baseline_score", theirs))


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "--b-child":
        return b_child(sys.argv[2], sys.argv[3])
    if mode not in ("--dry-run", "--run-once") or len(sys.argv) < 3:
        print(__doc__)
        return 2
    cache, fake = sys.argv[2], mode == "--dry-run"
    frozen = json.loads(TN.FROZEN.read_text())
    base_file = TN.BT / "engine_test_new_baselines.json"
    same = frozen["baselines_sha256"] == TN.sha_file(base_file)
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    if not fake:
        dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
        if RESULT.exists() or not same or dirty:
            print(f"REFUSED: result exists={RESULT.exists()}, baselines match={same}, uncommitted changes={bool(dirty)}")
            return 1
    base = json.loads(base_file.read_text())
    df = TN.frame(TN.TEST)
    rows = test_rows(df)
    keys = {"all": pl.concat([rows[m] for m in MARKETS]).unique(["player_id", "game_id"], maintain_order=True)}
    makers = {"B-1.0": lambda: b_forecasts("B-1.0"), "B-1.2": lambda: b_forecasts("B-1.2"), "prop simulator": lambda: prop_sim(keys),
              "game simulator (team volume)": lambda: volume_sim(keys, cache),
              "game simulator (player by player)": lambda: player_sim(keys, cache)}
    assert list(makers) == list(MODELS)
    runs = {}
    for name, make in makers.items():
        t0 = time.time()
        runs[name] = make()
        print(f"{name}: forecasts made in {time.time() - t0:.0f} s", flush=True)
    tables, out, tests = {}, {}, {}
    for name, seasons in MODELS.items():
        for m in MARKETS:
            t = score_model(rows[m], m, name, runs[name][m], base, fake)
            tables[(name, m)] = t
            want = rows[m].filter(pl.col("season").is_in(list(seasons))).height
            key = f"{name}|{m}"
            out[key] = {"rows": t.height, "rows_wanted": want, "seasons": list(seasons)}
            print(f"{key}: forecasts for {t.height} of {want} rows")
            diff = (t["engine_score"] - t["baseline_score"]).to_numpy()
            week = (t["season"] * 100 + t["week"]).to_numpy()
            d, lo, hi = S.paired_bootstrap(diff, week)
            p = NT.p_value(diff, week)
            tests[key] = (p, d)
            out[key].update({"weeks": int(len(np.unique(week))), "model_score": float(t["engine_score"].mean()),
                             "baseline_score": float(t["baseline_score"].mean()), "diff": d, "interval95": [lo, hi], "p": p})
    table = pl.concat(list(tables.values()))
    result, rows_file, report = RESULT, ROWS, REPORT
    if fake:                                  # same code on zero outcomes, written to a scratch folder, not printed
        scratch = Path(tempfile.mkdtemp(prefix="n2dry_"))
        result, rows_file, report = scratch / RESULT.name, scratch / ROWS.name, scratch / REPORT.name
    for key, (level, verdict) in NT.verdicts(tests, TN.ALPHA).items():
        out[key].update({"holm_level": level, "verdict": verdict})
    first = json.loads(TN.RESULT.read_text())["tests"]
    together = NT.verdicts({**{f"N|{k}": (v["p"], v["diff"]) for k, v in first.items()}, **tests}, TN.ALPHA)
    changed = [k for k, (_, v) in together.items()
               if v != (first[k[2:]]["verdict"] if k.startswith("N|") else out[k]["verdict"])]

    # Every model side by side on the 2025 rows all of them forecast, with A-1.0 and B-1.1 from Test N's rows file.
    old = pl.read_csv(TN.ROWS).filter(pl.col("season") == 2025, pl.col("market").is_in(list(MARKETS)))
    side = {}
    for m in MARKETS:
        have = {f"Engine {e}-{v}": old.filter(pl.col("market") == m, pl.col("engine") == e).select("player_id", "game_id", pl.col("engine_score").alias("s"))
                for e, v in (("A", "1.0"), ("B", "1.1"))}
        for name in MODELS:
            have[name] = tables[(name, m)].filter(pl.col("season") == 2025).select("player_id", "game_id", pl.col("engine_score").alias("s"))
        common = rows[m].filter(pl.col("season") == 2025).select("player_id", "game_id")
        for t in have.values():
            common = common.join(t.select("player_id", "game_id"), on=["player_id", "game_id"], how="semi")
        bl = tables[("B-1.0", m)].join(common, on=["player_id", "game_id"], how="semi")["baseline_score"].mean()
        side[m] = {"rows": common.height, "baseline": float(bl),
                   **{n: float(t.join(common, on=["player_id", "game_id"], how="semi")["s"].mean()) for n, t in have.items()}}

    L = ["# Test N2: the other models that forecast the two combined yardage markets", "",
         "Pre-registration: docs/engine_newmarkets_preregistration.md, addition 2026-12-22. Written by `scripts/engine_test_new2.py`.",
         f"Code at commit `{head[:10]}`. **A second look at these seasons** (Test N came first). Outcomes only: no price was read.",
         "CRPS, lower is better; a negative difference favours the model. Holm over these 10 tests at 0.05.", "",
         "| Model | Market | Seasons | Rows (of wanted) | Model | Baseline | Model minus baseline (95% interval) | p | Holm level | Verdict |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for name, seasons in MODELS.items():
        for m in MARKETS:
            o = out[f"{name}|{m}"]
            L.append(f"| {name} | {TN.LABEL[m]} | {'-'.join(map(str, seasons))} | {o['rows']:,} of {o['rows_wanted']:,} | {o['model_score']:.4f} | "
                     f"{o['baseline_score']:.4f} | {o['diff']:+.4f} ({o['interval95'][0]:+.4f} to {o['interval95'][1]:+.4f}) | {o['p']:.4f} | "
                     f"{o['holm_level']:.4f} | **{o['verdict']}** |")
    L += ["", "PASS: Holm rejects and the model's score is lower. WORSE: Holm rejects and it is higher. NOT SHOWN: neither.",
          "Verdicts that change with Holm over all 20 tests of Test N and N2: " + (", ".join(changed) if changed else "none") + ".", "",
          "## Every model on the same 2025 rows (reported, not tested)", "",
          "| Model | " + " | ".join(f"{TN.LABEL[m]} ({side[m]['rows']:,} rows)" for m in MARKETS) + " |", "|---|---|---|"]
    for n in ["baseline", "Engine A-1.0", "Engine B-1.1", *MODELS]:
        L.append(f"| {n} | " + " | ".join(f"{side[m][n]:.4f}" for m in MARKETS) + " |")
    with gzip.GzipFile(rows_file, "wb", mtime=0) as f:
        f.write(table.write_csv().encode())
    report.write_text("\n".join(L) + "\n")
    result.write_text(json.dumps({"commit": head, "tests": out, "side_by_side_2025": side, "changed_over_20": changed}, indent=1) + "\n")
    print(f"dry run: report path ran through; scratch files in {result.parent}" if fake else "\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
