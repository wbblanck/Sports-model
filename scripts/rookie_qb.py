"""Rookie QB starting value (docs/rookie_qb_preregistration.md). Three stages, each run by hand after Will's go:
  python scripts/rookie_qb.py fetch SNAPDIR   stage 0: fetch 1999-2014 play-by-play, draft picks and schedules; write SHA-256 list
  python scripts/rookie_qb.py fit SNAPDIR     stage 1: fit on 2000-2015 first starts, print counts / noise ceiling / power, write frozen constants
  python scripts/rookie_qb.py score SNAPDIR   stage 2: score 2016-2025 once with the committed frozen constants (refuses if not committed)
Nothing here has been run on real data. 2015-2025 play-by-play comes from the existing frozen cache, hash-checked."""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from nflbet.gamesim.teams import FRANCHISE  # noqa: E402
from nflbet.quant import rookie_qb as R  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CACHE = Path("/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10")
HASHES = ROOT / "data/backtests/rookie_qb_data_sha256.txt"
FROZEN = ROOT / "data/backtests/rookie_qb_frozen.json"
FIT, HELD = (2000, 2015), (2016, 2025)
DRAFT_COLS = {"gsis_id", "season", "pick", "position"}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fetch(snap: Path):
    import nflreadpy as nfl
    snap.mkdir(parents=True, exist_ok=True)
    for s in range(1999, 2015):
        nfl.load_pbp(seasons=[s]).write_parquet(snap / f"pbp_{s}.parquet")
    d = nfl.load_draft_picks()
    assert DRAFT_COLS <= set(d.columns), f"draft picks schema changed: {d.columns}"
    d.write_parquet(snap / "draft.parquet")
    nfl.load_schedules(seasons=list(range(1999, 2026))).write_parquet(snap / "schedules.parquet")
    lines = [f"{sha(p)}  {p.name}" for p in sorted(snap.glob("*.parquet"))]
    check = {l.split()[1]: l.split()[0] for l in (CACHE / "SHA256SUMS.txt").read_text().splitlines() if l.strip()}
    lines += [f"{check[f'pbp_{s}.parquet']}  pbp_{s}.parquet (cache)" for s in range(2015, 2026)]
    HASHES.write_text("\n".join(lines) + "\n")
    print(f"wrote {len(lines)} hashes to {HASHES}; no row was read")


def load(snap: Path):
    want = {l.split(None, 1)[1]: l.split()[0] for l in HASHES.read_text().splitlines() if l.strip()}
    frames = []
    for s in range(1999, 2026):
        p = snap / f"pbp_{s}.parquet" if s < 2015 else CACHE / f"pbp_{s}.parquet"
        key = p.name if s < 2015 else f"{p.name} (cache)"
        if sha(p) != want[key]:
            raise SystemExit(f"hash mismatch: {p}")
        frames.append(pl.read_parquet(p, columns=["season", "week", "season_type", "game_id", "play_id", "posteam",
                                                  "qb_dropback", "qb_epa", "passer_player_id", "rusher_player_id"]))
    for f in ("draft.parquet", "schedules.parquet"):
        if sha(snap / f) != want[f]:
            raise SystemExit(f"hash mismatch: {f}")
    pbp = pl.concat(frames, how="diagonal_relaxed")
    db = pbp.filter(pl.col("season_type") == "REG", pl.col("qb_dropback") == 1, pl.col("qb_epa").is_not_null()) \
        .with_columns(pl.coalesce("passer_player_id", "rusher_player_id").alias("qb"),
                      pl.col("posteam").replace(FRANCHISE).alias("team"), pl.col("qb_epa").alias("epa")) \
        .filter(pl.col("qb").is_not_null()).select("qb", "team", "game_id", "season", "week", "play_id", "epa")
    db = R.center(db)
    sched = pl.read_parquet(snap / "schedules.parquet").with_columns(
        pl.col("home_team").replace(FRANCHISE), pl.col("away_team").replace(FRANCHISE))
    starts, nullseasons = R.starters(sched, db)
    return db, starts, pl.read_parquet(snap / "draft.parquet"), nullseasons


def build(db, starts, draft, rng, horizon=R.HORIZON, min_n=R.MIN_N, drafted_only=True):
    return R.first_time_starters(db, starts, draft, rng[0], rng[1], horizon, min_n, drafted_only)


def stage_fit(snap: Path):
    db, starts, draft, nulls = load(snap)
    fit, counts = build(db, starts, draft, FIT)
    held_n = build(db, starts, draft, HELD)[0].height     # count only; no outcome is printed
    corr = float(np.corrcoef(fit["lnpick"].to_numpy(), fit["t"].to_numpy())[0, 1])
    sd = R.loso_pair_sd(fit)
    heldw = build(db, starts, draft, HELD)[0]["w"].to_numpy()
    out = {"fit_counts": counts, "null_id_seasons": nulls, "held_out_n": held_n, "corr_lnpick_t": corr,
           "noise_ceiling": R.noise_ceiling(fit), "loso_pair_sd": sd, "min_detectable": {k: R.min_detectable(v, heldw) for k, v in sd.items()},
           "coef": R.fit_all(fit), "fit_n": fit.height}
    FROZEN.write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps(out, indent=1, default=float))
    print("Commit", FROZEN, "before running the score stage.")


def committed(path: Path) -> bool:
    tracked = subprocess.run(["git", "ls-files", "--error-unmatch", str(path)], cwd=ROOT, capture_output=True).returncode == 0
    clean = subprocess.run(["git", "diff", "--quiet", "--", str(path)], cwd=ROOT).returncode == 0
    return tracked and clean


def desc(held, frozen):
    e = R.sq_err(held, frozen)
    y, w = held["y"].to_numpy(), held["w"].to_numpy()
    rk = lambda v: np.argsort(np.argsort(v)).astype(float)
    out = {}
    for a in R.ARMS:
        pred = R.predict(held, a, np.array(frozen[a]))
        c = np.cov(rk(pred), rk(y), aweights=w)
        out[a] = {"rmse": float(np.sqrt(R.wmean(e[a], w))), "mae": R.wmean(np.abs(y - pred), w),
                  "w_spearman": float(c[0, 1] / np.sqrt(c[0, 0] * c[1, 1])) if c[0, 0] > 0 else None}
    return out


def stage_score(snap: Path):
    if not committed(FROZEN):
        raise SystemExit("frozen constants are not committed; commit them first")
    frozen = json.loads(FROZEN.read_text())["coef"]
    db, starts, draft, nulls = load(snap)
    held, counts = build(db, starts, draft, HELD)
    res = R.holm_family(held, frozen)
    report = {"counts": counts, "result": res, "descriptive": desc(held, frozen),
              "rookie_season_only": desc(held.filter(pl.col("draft_season") == pl.col("season")), frozen)
              if held.filter(pl.col("draft_season") == pl.col("season")).height >= 5 else "fewer than 5",
              "disagreement_rate": R.first_dropback_disagreement(db, starts).height / starts.height}
    # Descriptive extras at the 300-dropback horizon and for undrafted starters (R and T only) are refit on the fit seasons.
    fit3, _ = build(db, starts, draft, FIT, 300, 100)
    held3, _ = build(db, starts, draft, HELD, 300, 100)
    report["h300"] = R.holm_family(held3, R.fit_all(fit3))
    (ROOT / "data/backtests/rookie_qb.json").write_text(json.dumps(report, indent=1, default=float))
    print(json.dumps(report, indent=1, default=float))


if __name__ == "__main__":
    cmd, snap = sys.argv[1], Path(sys.argv[2])
    {"fetch": fetch, "fit": stage_fit, "score": stage_score}[cmd](snap)
