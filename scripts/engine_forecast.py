"""Test M forecasts (docs/engine_preregistration.md, amendment of 2026-11-17): both frozen engines' distributions for
every regular-season game of one 2026 week, built only from what was known before each kickoff. Reads no price.

  python scripts/engine_forecast.py 2026 11              forecast week 11; writes data/live/engine_forecasts/2026_w11/
  python scripts/engine_forecast.py 2026 10 --dry-run    the same machinery on a week outside the sample; writes to
                                                         the scratch folder given by ENGINE_FORECAST_DRY (default /tmp)

What is written (engine.forecast explains each input rule):
- inputs/*.parquet: the 2026 nflverse rows used (fetched now, every fact of the target week and later removed), so
  the forecast can be re-run from committed files;
- forecasts.parquet: per engine, game, player and market, the runs as a histogram (value, count);
- with --live-b12 (paper runs from week 16, docs/engine/paper_rules.md amendment 2026-12-22): Engine B-1.2's passing
  attempts and passing yards as engine "B12", beside "B" (B-1.1). Test M never passes it;
- manifest.json: frozen-record checks for both engines, the fit/tune feature hash (reported), the injury snapshot and
  roster week used for each game, row counts, the code commit and the time of the run.
Refuses (exit 1) if the saved parameter files do not hash as recorded or do not reproduce either frozen record.
"""
import datetime as dt
import gzip
import hashlib
import json
import os
import pickle
import subprocess
import sys
from pathlib import Path

import numpy as np
import polars as pl

import engine_feature_check as FC
import engine_test_s as SA
import engine_test_s_b as SB
from nflbet.config import ROOT
from nflbet.engine import accounting, baselines as BL, forecast as FO, paper as PP
from nflbet.engine.challenger import design as D, joint as J
from nflbet.engine.data import nflverse as N, player_week as PW
from nflbet.engine.features import build as B, facts as F
from nflbet.engine import registry
from nflbet.engine.replication import environment as VENV, events as EVT, model as MA
from nflbet.sources import injuries as INJ

OUT, INJURIES = ROOT / "data" / "live" / "engine_forecasts", ROOT / "data" / "live" / "injuries"
SIMS = 4000                     # as in both engines' Test S


def sha(df: pl.DataFrame) -> str:
    return hashlib.sha256(df.write_csv(float_precision=6).encode()).hexdigest()


def fetch_current(season: int, week: int, inputs: Path) -> dict:
    """The season's nflverse tables as they stand now, cut to games before the target week, saved under inputs/.
    If inputs/ already holds them (a re-run), they are read from there instead."""
    names = ("stats", "snaps", "pbp", "sched", "rosters", "depth")
    if all((inputs / f"{n}.parquet").exists() for n in names):
        return {n: pl.read_parquet(inputs / f"{n}.parquet") for n in names}
    import nflreadpy as nr
    sched = nr.load_schedules([season])
    early = sched.filter((pl.col("game_type") == "REG") & (pl.col("week") < week))["game_id"].to_list()
    d = {"stats": nr.load_player_stats([season]).filter(pl.col("season_type").eq("REG") & (pl.col("week") < week)),
         "snaps": nr.load_snap_counts([season]).filter(pl.col("game_id").is_in(early)),
         "pbp": nr.load_pbp([season]).filter(pl.col("game_id").is_in(early))
                  .select("game_id", "play_id", "posteam", "play_type", "qb_scramble", "two_point_attempt", "qb_dropback"),
         # scores of the target week and later are removed: a game's own result is not known before it
         "sched": sched.with_columns([pl.when(pl.col("week") < week).then(pl.col(c)).otherwise(None).alias(c)
                                      for c in ("home_score", "away_score", "result", "total")]),
         "rosters": nr.load_rosters_weekly([season]).filter(pl.col("week") < week)
                      .select("gsis_id", "season", "week", "team", "position", "status", "game_type"),
         "depth": nr.load_depth_charts([season]).filter(pl.col("pos_abb").is_in(FO.SKILL))}
    inputs.mkdir(parents=True, exist_ok=True)
    for n, df in d.items():
        df.write_parquet(inputs / f"{n}.parquet")
    return d


def raw_inputs(season: int, cur: dict) -> dict:
    """Warehouse seasons (2010 through last season) plus the current season's rows, in engine_feature_check's shape."""
    past = FC.load(list(range(2010, season)))
    sched_cols = past["sched"].columns
    old = N.read("schedules").filter(pl.col("season") < season)
    return {"stats": pl.concat([past["stats"], cur["stats"]], how="diagonal_relaxed"),
            "snaps": pl.concat([past["snaps"], cur["snaps"]], how="diagonal_relaxed"),
            "pbp": pl.concat([past["pbp"], cur["pbp"]], how="diagonal_relaxed"),
            "part": past["part"],                                        # nflverse publishes no 2026 participation
            "sched": pl.concat([old, cur["sched"]], how="diagonal_relaxed"),
            "sched_cols": sched_cols,
            "rosters": pl.concat([past["rosters"], cur["rosters"]], how="diagonal_relaxed"),
            "depth_weekly": past["depth_weekly"],
            "depth_dated": pl.concat([past["depth_dated"], cur["depth"]], how="diagonal_relaxed")}


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    dry = "--dry-run" in sys.argv
    if len(args) != 2:
        print(__doc__)
        return 2
    season, week = int(args[0]), int(args[1])
    opt = dict(a[2:].split("=", 1) for a in sys.argv[1:] if a.startswith("--") and "=" in a)
    out = (Path(os.environ.get("ENGINE_FORECAST_DRY", "/tmp")) / "engine_forecast_dry" if dry else OUT) / f"{season}_w{week:02d}"
    # Paper fills only (docs/engine/paper_rules.md): --book-cutoffs=<json game_id -> UTC time> forecasts just those
    # games, each with the latest injury snapshot at or before its time, into --out=<dir>, reading the week's saved
    # inputs from --inputs=<dir>. Test M's own forecasts never pass these options.
    cutoffs = {g: dt.datetime.fromisoformat(t) for g, t in json.loads(Path(opt["book-cutoffs"]).read_text()).items()} \
        if "book-cutoffs" in opt else None
    if cutoffs is not None:
        out = Path(opt["out"])
    cur = fetch_current(season, week, Path(opt["inputs"]) if "inputs" in opt else out / "inputs")
    raw = raw_inputs(season, cur)
    players, sched = N.read("players"), raw["sched"]
    games_ = F.games(sched)
    if week < SB.M.FIRST_WEEK and SB.M.LIST_SHARE:      # amendment 2026-12-09 (2): B-1.2 is not forecast for week 1
        print(f"Engine B {SB.M.VERSION} is not forecast for week {week} (first week {SB.M.FIRST_WEEK})")
        return 1
    targets = FO.target_games(games_, season, week)
    if targets.height == 0:
        print(f"no regular-season games in {season} week {week}")
        return 1

    # Injury snapshot per game: the latest saved before kickoff (within 72 hours).
    snaps = sorted(p.name for p in INJURIES.glob("*.json.gz"))
    ids = players.select(pl.col("espn_id").cast(pl.Utf8), pl.col("gsis_id").alias("player_id")).drop_nulls().unique("espn_id")
    used, absent = {}, {}
    if cutoffs is not None:
        targets = targets.filter(pl.col("game_id").is_in(list(cutoffs)))
    for gid, ko in targets.select("game_id", "kickoff").unique(maintain_order=True).iter_rows():
        name = FO.snapshot_before(snaps, ko) if cutoffs is None else FO.snapshot_at_or_before(snaps, ko, cutoffs[gid])
        used[gid] = {"kickoff_et": ko, "injury_snapshot": name}
        if name is not None:
            absent[gid] = FO.absent_ids(INJ.parse(json.load(gzip.open(INJURIES / name, "rt"))), ids)
            used[gid]["absent_listed"] = len(absent[gid])
    no_snap = [g for g, u in used.items() if u["injury_snapshot"] is None]
    targets = targets.filter(~pl.col("game_id").is_in(no_snap))           # no snapshot before kickoff: not forecast

    # Feature table with the target games as unplayed team-games and their projected active lists.
    pw, _ = PW.build(raw["stats"], raw["snaps"], players)
    tg = F.team_game(raw["stats"], raw["pbp"], games_, F.scores(sched)).with_columns(pl.lit(True).alias("played"))
    tg_all = pl.concat([tg, targets], how="diagonal_relaxed")
    act_proj = FO.projected_active(raw["rosters"].filter(pl.col("season") == season), absent, targets,
                                   FO.chart_teams(cur["depth"], targets))
    active = pl.concat([F.active(raw["rosters"], tg), act_proj], how="diagonal_relaxed")
    feats = B.build(pw, tg_all, F.on_field(raw["part"], raw["pbp"]), active, F.depth_rank(raw["depth_weekly"], raw["depth_dated"], tg_all))
    rows = feats.filter(pl.col("game_id").is_in(targets["game_id"].unique().to_list())).sort("game_id", "team", "player_id")
    assert rows.height == act_proj.height and not rows["played"].any()
    if SB.M.LIST_SHARE:           # B-1.2: the list share is built on the whole list before any row is dropped (design.list_share)
        rows = D.list_share(rows.with_columns(pl.lit(1.0).alias("listed")))

    live_b12 = "--live-b12" in sys.argv
    if live_b12 and SB.M.VERSION != "B-1.1":
        print("REFUSED: --live-b12 adds B-1.2 beside B-1.1, so this process must run B-1.1")
        return 1
    rows12 = D.list_share(rows.with_columns(pl.lit(1.0).alias("listed"))) if live_b12 else None

    # Frozen engines: the parameters saved at the freeze (scripts/engine_save_params.py), loaded only if the files
    # hash as recorded, then checked against the frozen records. The 2018-2023 feature hash is reported, not gating:
    # nflverse revises its players and schedule tables, so a later warehouse rebuild can differ (amendment 2026-11-18).
    shas = json.loads((ROOT / "data" / "backtests" / "engine_params_sha256.json").read_text())
    loaded = {}
    b_file = f"engine_{SB.M.VERSION}_params.pkl.gz"          # B-1.1 from amendment 2026-11-18 (3)
    b12_file = "engine_B-1.2_params.pkl.gz"
    for name in ("engine_A-1.0_params.pkl.gz", b_file, *((b12_file,) if live_b12 else ())):
        path = ROOT / "data" / "backtests" / name
        if name not in shas or not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != shas[name]:
            print(f"REFUSED: {name} does not hash as recorded")
            return 1
        with gzip.open(path, "rb") as f:
            loaded[name] = pickle.load(f)          # the repo's own committed file, hash-checked above
    a = loaded["engine_A-1.0_params.pkl.gz"]
    PA, tab, PB = a["P"], a["tab"], loaded[b_file]["P"]
    events = "--events" in sys.argv       # paper fills only (docs/engine/paper_rules_events.md): Engine A's event layer + B's combos
    if events:
        ename = "engine_A-1.0_events_params.pkl.gz"
        epath = ROOT / "data" / "backtests" / ename
        if ename not in shas or not epath.exists() or hashlib.sha256(epath.read_bytes()).hexdigest() != shas[ename]:
            print(f"REFUSED: {ename} does not hash as recorded")
            return 1
        with gzip.open(epath, "rb") as f:
            evp = pickle.load(f)          # the repo's own committed file, hash-checked above
        EVp = evp["EV"]
        esums, eptab = EVT.tables(a["pools"], evp["flags"], seed=0)
        ehist = EVT.history(feats, pw)
        eposition = {m: list(registry.load()[m].positions) for m in FO.EVENT_MARKETS}
        events_same = True
    fa, fb = SA.fingerprint_of(PA, a["pools"]), SB.fingerprint_of(PB)
    froz_a, froz_b = json.loads(SA.FROZEN.read_text()), json.loads(SB.FROZEN.read_text())
    checks = {"engine_a_frozen_matches": all(froz_a[k] == fa[k] for k in fa),
              "engine_b_frozen_matches": all(froz_b[k] == fb[k] for k in fb)}
    if live_b12:
        PB12 = loaded[b12_file]["P"]
        f12 = {**SB.fingerprint_of(PB12), "version": PB12["version"]}
        froz12 = json.loads((ROOT / "data" / "backtests" / "engine_b_frozen_B-1.2.json").read_text())
        checks["engine_b12_frozen_matches"] = all(froz12[k] == f12[k] for k in f12)
    feature_hash_same = B.snapshot_hash(feats.filter(pl.col("season").is_in([*SA.T.FIT, *SA.T.TUNE]))) == froz_a["features_sha256_fit_tune"]

    hists, broke = [], {}
    for (gid,), game in rows.group_by(["game_id"], maintain_order=True):
        sides = [r for _, r in game.group_by(["team"], maintain_order=True)]
        seed = int.from_bytes(str(gid).encode(), "little") % (2 ** 32)
        if "--no-a" in sys.argv:
            a_runs = []
        elif events:
            rng_a, ev_rng = np.random.default_rng([0, seed]), np.random.default_rng([1, seed])
            index = VENV.draw_index(PA["env"], SIMS, rng_a)
            res = [EVT.simulate(PA, EVp, esums, eptab, rows_, ehist, SIMS, rng_a, ev_rng, index, side) for side, rows_ in enumerate(sides[:2])]
            if len(hists) < 40:                    # the six A-1.0 markets must not move with the layer on: same seed, no layer
                plain = MA.simulate_game(PA, tab, sides, SIMS, np.random.default_rng([0, seed]))
                events_same &= all((r[1][c] == q[1][c]).all() for r, q in zip(res, plain) for c in FO.MARKETS.values())
            a_runs = [(side_rows, r[0], r[1], r[2]["samples"]) for side_rows, r in zip(sides, res)]
        else:
            a_runs = [(side_rows, box, s, None) for side_rows, (box, s) in zip(sides, MA.simulate_game(PA, tab, sides, SIMS, np.random.default_rng([0, seed])))]
        for side_rows, box, s, evs in a_runs:
            for k, v in accounting.violations(box).items():
                broke[k] = broke.get(k, 0) + v
            for market, col in FO.MARKETS.items():
                hists.append(FO.histogram("A", side_rows, market, s[col]))
            for mk in (FO.EVENT_MARKETS if evs is not None else ()):
                keep = side_rows["position"].is_in(eposition[mk]).to_numpy()
                if keep.any():
                    hists.append(FO.histogram("A", side_rows.filter(pl.Series(keep)), mk, evs[FO.EVENT_COLUMN[mk]][keep]))
        # B-1.1 forecasts a market only for the rows it was fitted and tested on (Test S eligibility, from earlier
        # games only); elsewhere its fitted models extrapolate (amendment 2026-11-18 (3)). B-1.0 forecast every row.
        rows_b = {m: (BL.eligible(game, m).to_numpy() if SB.M.VERSION != "B-1.0" else np.ones(game.height, dtype=bool))
                  for m in FO.MARKETS}
        runs, _ = J.simulate(PB, PB["rho"], game, rows_b, SIMS, np.random.default_rng([SB.SEED, seed]))
        for market in FO.MARKETS:
            if rows_b[market].any():
                hists.append(FO.histogram("B", game.filter(pl.Series(rows_b[market])), market, runs[market]))
        if live_b12:             # the whole B-1.2 run with its own seed line, as in its own process; two markets are kept
            game12 = rows12.filter(pl.col("game_id") == gid)
            r12 = {m: BL.eligible(game12, m).to_numpy() for m in FO.MARKETS}
            runs12, _ = J.simulate(PB12, PB12["rho"], game12, r12, SIMS, np.random.default_rng([SB.SEED, seed]))
            for market in PP.LIVE_B12_MARKETS:
                if r12[market].any():
                    hists.append(FO.histogram("B12", game12.filter(pl.Series(r12[market])), market, runs12[market]))
        for market in (FO.COMBOS if events else ()):
            sub, arr = FO.combine(game, rows_b, runs, market)
            keep = sub["position"].is_in(eposition[market]).to_numpy() if sub.height else np.zeros(0, dtype=bool)
            if keep.any():
                hists.append(FO.histogram("B", sub.filter(pl.Series(keep)), market, arr[keep]))
    if events:
        checks["events_six_markets_unchanged"] = bool(events_same)
    fc = pl.concat(hists)
    if "--t2" in sys.argv:       # paper fills for T-props-2 (docs/engine/paper_rules_b12_t2.md): its CDFs on the B-1.2 rows
        import engine_b_tune as TUNE
        from nflbet.engine.challenger import model as CM
        from nflbet.propsml import arms as ARMS, b12 as B12
        import props_tb12_freeze as FZ2
        rec, got = json.loads(FZ2.REC.read_text()), FZ2.record_of(FZ2.NPZ)
        if bad := sorted(k for k in got if got[k] != rec.get(k)):
            print(f"REFUSED: the T-props-2 frozen record does not match ({', '.join(bad)}); nothing is written")
            return 1
        t2 = ARMS.FrozenT(ROOT / "data" / "backtests" / "props_tabpfn_T-props-2_context.npz")
        parts = []
        for market in FO.MARKETS:
            sub = rows.filter(pl.Series(BL.eligible(rows, market).to_numpy()))
            if sub.height == 0:
                continue
            X, _ = D.matrix(sub, CM.VOLUME[market], False, True)
            F_ = t2.cdf(market, X, TUNE.KMAX[market])
            parts.append(pl.DataFrame({"game_id": sub["game_id"], "player_id": sub["player_id"],
                                       "market": [market] * sub.height,
                                       "cdf": [[round(float(x), 6) for x in r] for r in F_]}))
        t2_out = pl.concat(parts)

    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    man = {"season": season, "week": week, "run_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
           "commit": head, "sims": SIMS, "engines": {"A": MA.VERSION, "B": SB.M.VERSION, **({"B12": PB12["version"]} if live_b12 else {})}, **checks,
           "fit_tune_features_match_reported": feature_hash_same,
           "accounting_violations": broke, "games": used, "games_without_snapshot": no_snap,
           "player_games": rows.height, "target_rows_sha256": sha(rows),
           "inputs_sha256": {n: sha(df) for n, df in cur.items()}}
    out.mkdir(parents=True, exist_ok=True)
    fc.write_parquet(out / "forecasts.parquet")
    if "--t2" in sys.argv:
        t2_out.write_parquet(out / "forecasts_t2.parquet")
    (out / "manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: v for k, v in man.items() if k != "games"}, indent=1))
    ok = all(checks.values()) and not broke
    if not ok:
        print("REFUSED: a frozen-record or feature check failed; this forecast does not count")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
