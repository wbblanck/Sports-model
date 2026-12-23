"""Grade the tracked best-model-per-market forecasts (docs/props_tracking_rules.md). Accuracy only: no line, price or side is read.

  python scripts/props_track_grade.py --interim   descriptive look at the weeks saved so far (prints, writes nothing)
  python scripts/props_track_grade.py --run-once  the one graded run, after week 18 (refuses earlier, with uncommitted changes, or twice)

Per market, CRPS (lower is better) of the tracked model, of Engine B-1.1 and of the frozen baseline on the same player-games of 2026
weeks 14-18. Paired differences (tracked minus comparator), week-clustered bootstrap, Holm across markets inside each comparison, and
the smallest difference detectable at 80% power. A player who has no stat row and no offensive snap is void and dropped everywhere.
For pass_yds, rush_yds, rec and rec_yds the tracked model is Engine B-1.1, so only the baseline comparison exists. Five weeks is few clusters: read the intervals loosely.
"""
import datetime as dt
import json
import subprocess
import sys
from statistics import NormalDist

import numpy as np
import polars as pl

import engine_b_tune as T
import props_ml_explore as E
from nflbet.config import ROOT
from nflbet.engine import forecast as FO, scoring as S
from nflbet.engine.features import facts as FA

SEASON, WEEKS = 2026, (14, 15, 16, 17, 18)
LIVE = ROOT / "data" / "live"
SOURCES = {"pass_att": ("tabpfn_forecasts", "T-props-1"), "rush_att": ("tabpfn_forecasts", "T-props-1"),
           "pass_yds": (None, "B-1.1"), "rush_yds": (None, "B-1.1"), "rec_yds": (None, "B-1.1"), "rec": (None, "B-1.1")}
B11_ONLY = tuple(m for m, (f, _) in SOURCES.items() if f is None)   # tracked model is Engine B-1.1 itself
MARKETS = tuple(SOURCES)
RESULT, REPORT = ROOT / "data" / "backtests" / "props_track_grade.json", ROOT / "docs" / "props_tracking_result.md"


def week18_over(schedules: pl.DataFrame, now: dt.datetime) -> bool:
    """True from one day after the last week-18 kickoff on the nflverse schedule; False while it lists no week-18 game."""
    g = FA.games(schedules).filter((pl.col("season") == SEASON) & (pl.col("week") == WEEKS[-1]))
    return g.height > 0 and now - FO.kickoff_utc(g["kickoff"].max()) > dt.timedelta(days=1)


def unready(schedules: pl.DataFrame, stats: pl.DataFrame, snaps: pl.DataFrame) -> list[str]:
    """What the one graded run still lacks: engine forecasts for each week, stats and snap counts for each game. All of these can
    be made or published later; a TabPFN forecast cannot, so a week without one does not hold the run."""
    out = [f"no engine forecasts for week {w}" for w in WEEKS
           if not (LIVE / "engine_forecasts" / f"{SEASON}_w{w:02d}" / "forecasts.parquet").exists()]
    games = set(FA.games(schedules).filter((pl.col("season") == SEASON) & pl.col("week").is_in(WEEKS))["game_id"])
    for name, t in (("player stats", stats), ("snap counts", snaps)):
        gap = sorted(games - set(t["game_id"]))
        if gap:
            out.append(f"no {name} for {len(gap)} games, first {gap[0]}")
    return out


def hist_cdf(values: np.ndarray, counts: np.ndarray, kmax: int) -> np.ndarray:
    """CDF on 0..kmax from a histogram of simulated outcomes (value, count) for one player-game."""
    out = np.zeros(kmax + 1)
    inside = values <= kmax                       # runs above the grid sit beyond F(K), as in scoring.crps
    np.add.at(out, np.clip(values[inside], 0, None).astype(int), counts[inside])
    return np.cumsum(out) / counts.sum()


def week_of(game_id: str) -> int:
    return int(game_id.split("_")[1])


def load_saved(weeks) -> dict:
    """Saved forecasts, baselines and engine histograms per market for the weeks that exist. Frames: key columns game_id, player_id."""
    out = {m: {"fc": [], "bl": [], "eng": []} for m in MARKETS}
    for w in weeks:
        for m, (folder, _) in SOURCES.items():
            if folder:
                d = LIVE / folder / f"{SEASON}_w{w:02d}"
                if (d / "forecasts.parquet").exists():
                    f = pl.read_parquet(d / "forecasts.parquet").filter(pl.col("market") == m)
                    out[m]["fc"].append(f.select("game_id", "player_id", "cdf"))
        d = LIVE / "tabpfn_forecasts" / f"{SEASON}_w{w:02d}"
        if (d / "baselines.parquet").exists():
            b = pl.read_parquet(d / "baselines.parquet")
            for m in MARKETS:
                out[m]["bl"].append(b.filter(pl.col("market") == m).select("game_id", "player_id", "size", "base_mean"))
        d = LIVE / "engine_forecasts" / f"{SEASON}_w{w:02d}"
        if (d / "forecasts.parquet").exists():
            e = pl.read_parquet(d / "forecasts.parquet").filter(pl.col("engine") == "B")
            for m in MARKETS:
                out[m]["eng"].append(e.filter(pl.col("market") == m).select("game_id", "player_id", "value", "count"))
    return out


def score_market(market: str, fc: pl.DataFrame, bl: pl.DataFrame, eng: pl.DataFrame, pw: pl.DataFrame):
    """Per-player-game CRPS for the tracked model (None for rec: it is B-1.1), B-1.1 and the baseline, on the rows all of them cover.
    Returns (frame with game_id, player_id, week, y, crps_model, crps_b11, crps_base, counts of dropped rows)."""
    kmax = T.KMAX[market]
    col = FO.MARKETS[market]
    keys = ["game_id", "player_id"]
    played = pw.select(*keys, col).rename({col: "y"})
    hist = eng.group_by(keys, maintain_order=True).agg(pl.col("value"), pl.col("count"))
    drops = {"B-1.1 player-games": hist.height, "baseline rows": bl.height, "tracked-model rows": fc.height if market not in B11_ONLY else hist.height}
    if bl.height == 0:
        return None, drops | {"no baseline rows saved": 1}
    base = hist.join(bl, on=keys, how="inner")
    if market not in B11_ONLY:
        base = base.join(fc, on=keys, how="inner")
    drops["covered by all"] = n0 = base.height
    base = base.join(played, on=keys, how="inner")
    drops["void (did not play)"] = n0 - base.height
    if base.height == 0:
        return None, drops
    y = base["y"].to_numpy().astype(float)
    cdf_b = np.vstack([hist_cdf(np.asarray(v), np.asarray(c), kmax) for v, c in zip(base["value"], base["count"])])
    cdf_base = S.nb_cdf(base["base_mean"].to_numpy(), base["size"].to_numpy(), kmax)
    res = base.select(*keys).with_columns(pl.Series("week", [week_of(g) for g in base["game_id"]]), pl.Series("y", y),
                                          pl.Series("b11", S.crps(cdf_b, y)), pl.Series("base", S.crps(cdf_base, y)))
    model = res["b11"].to_numpy() if market in B11_ONLY else S.crps(np.array(base["cdf"].to_list(), float), y)
    return res.with_columns(pl.Series("model", model)), drops


def compare(frames: dict, level_markets: dict | None = None) -> dict:
    """Bootstrap, Holm and power per comparison. frames: market -> scored frame."""
    out = {}
    z = NormalDist().inv_cdf
    for comp in ("b11", "base"):
        ms = [m for m in frames if frames[m] is not None and (comp == "base" or m not in B11_ONLY)]
        tests = {m: E.boot(frames[m]["model"].to_numpy() - frames[m][comp].to_numpy(), frames[m]["week"].to_numpy()) for m in ms}
        rej = E.holm({m: tests[m]["p"] for m in ms}, 0.05) if ms else {}
        alpha1 = 0.05 / max(len(ms), 1)
        for m in ms:
            t = tests[m]
            t["reject"] = bool(rej[m] and t["mean"] < 0)
            t["mde_80"] = float((z(1 - alpha1 / 2) + z(0.8)) * t["se"])
            t["weeks"] = int(frames[m]["week"].n_unique())
        out[comp] = tests
    return out


def run(weeks, players) -> tuple[dict, dict]:
    import nflreadpy as nr
    from nflbet.engine.data import player_week as PW
    pw, _ = PW.graded(nr.load_player_stats([SEASON]), nr.load_snap_counts([SEASON]), players)
    saved = load_saved(weeks)
    frames, drops, summary = {}, {}, {}
    for m in MARKETS:
        c = {k: (pl.concat(v) if v else pl.DataFrame()) for k, v in saved[m].items()}
        if not c["eng"].height or (m not in B11_ONLY and not c["fc"].height):
            frames[m], drops[m] = None, {"no saved forecasts": 1}
            continue
        frames[m], drops[m] = score_market(m, c["fc"], c["bl"], c["eng"], pw)
        if frames[m] is not None:
            f = frames[m]
            summary[m] = {"n": f.height, "weeks": int(f["week"].n_unique()), "model": SOURCES[m][1], "crps": {k: float(f[k].mean()) for k in ("model", "b11", "base")}}
    return {"markets": summary, "drops": drops, "tests": compare(frames)}, frames


def table(res: dict) -> list[str]:
    L = ["| Market | Tracked model | Player-games | Weeks | Tracked CRPS | B-1.1 CRPS | Baseline CRPS | Tracked minus B-1.1 (95%) | Holm | Detectable (80%) | Tracked minus baseline (95%) | Holm | Detectable (80%) |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for m, r in res["markets"].items():
        cells = [m, r["model"], f'{r["n"]:,}', str(r["weeks"]), f'{r["crps"]["model"]:.3f}', f'{r["crps"]["b11"]:.3f}', f'{r["crps"]["base"]:.3f}']
        for comp in ("b11", "base"):
            t = res["tests"][comp].get(m)
            cells += ["same model", "-", "-"] if t is None else [f'{t["mean"]:+.3f} ({t["lo"]:+.3f} to {t["hi"]:+.3f})', "reject" if t["reject"] else "no", f'{t["mde_80"]:.3f}']
        L.append("| " + " | ".join(cells) + " |")
    return L


def main() -> int:
    from nflbet.engine.data import nflverse as N
    if "--interim" in sys.argv:
        res, _ = run(WEEKS, N.read("players"))
        print("INTERIM, descriptive only (not the graded run)")
        print("\n".join(table(res)))
        print(json.dumps(res["drops"], indent=1))
        return 0
    if "--run-once" not in sys.argv:
        print(__doc__)
        return 2
    dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    import nflreadpy as nr
    schedules = nr.load_schedules([SEASON])
    late = week18_over(schedules, dt.datetime.now(dt.timezone.utc))
    if RESULT.exists() or dirty or not late:
        print(f"REFUSED: result exists={RESULT.exists()}, uncommitted changes={bool(dirty)}, last week-18 kickoff over a day ago={late}")
        return 1
    lacking = unready(schedules, nr.load_player_stats([SEASON]), nr.load_snap_counts([SEASON]))
    if lacking:
        print("REFUSED: " + "; ".join(lacking))
        return 1
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    res, _ = run(WEEKS, N.read("players"))
    RESULT.write_text(json.dumps({"commit": head, "weeks": list(WEEKS), **res}, indent=1, default=float) + "\n")
    L = ["# Tracked best-model-per-market forecasts, graded once", "",
         f"Rules: docs/props_tracking_rules.md. Written by `scripts/props_track_grade.py` at commit `{head[:10]}`. Sample: 2026 weeks 14-18. Accuracy only (CRPS, lower is better); no price was read.",
         "Holm is across the markets inside each comparison; 'Detectable' is the smallest paired difference this sample could have shown at 80% power. Five weeks is few clusters, so a 'no' means 'cannot tell'.", ""]
    L += table(res)
    L += ["", "Rows dropped (counts):", "```", json.dumps(res["drops"], indent=1), "```"]
    REPORT.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
