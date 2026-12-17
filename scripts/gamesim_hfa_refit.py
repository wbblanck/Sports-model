"""Home-field constant refit on a window (docs/gamesim_hfa_refit_preregistration.md). Same recipe as
scripts/gamesim_hfa.py (bisection, 200,000 equal-team games per step, target = raw mean home margin of the
non-neutral games in the window); only the window changes. Reads the frozen snapshot only, seasons <= 2025.

Usage: python scripts/gamesim_hfa_refit.py ka <cache dir>    known-answer checks (no fit is written)
       python scripts/gamesim_hfa_refit.py fit <cache dir>   fit all windows, write data/backtests/gamesim_hfa_recent.json"""
from __future__ import annotations

import hashlib
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, run as R

N = 200_000
STEPS = 7
HI = 0.06
OLD_WINDOW = (2016, 2020)
# (label, first season, last season, role)
WINDOWS = [("S2022", 2017, 2021, "test B"), ("S2023", 2018, 2022, "test B"), ("S2024", 2019, 2023, "test B"),
           ("S2025", 2020, 2024, "test B"), ("NEW", 2021, 2025, "carry-forward"),
           ("d_2016_2019", 2016, 2019, "descriptive"), ("d_2016_2025", 2016, 2025, "descriptive"),
           ("d_3yr", 2023, 2025, "descriptive"), ("d_7yr", 2019, 2025, "descriptive")]


def games(d: str, first: int, last: int) -> pl.DataFrame:
    """Regular-season games with a result, seasons first..last only (never reads 2026 rows), as A.games does."""
    s = pl.read_parquet(f"{d}/schedules.parquet").filter(pl.col("season").is_between(first, last))
    s = s.filter(pl.col("game_type") == "REG", pl.col("result").is_not_null())
    return s.select("season", "week", "game_id", "home_team", "away_team", "result", "spread_line", "home_spread_odds",
                    "away_spread_odds", (pl.col("location") == "Neutral").alias("neutral"), "roof", "temp", "wind")


def window_target(d: str, first: int, last: int) -> dict:
    g = games(d, first, last).filter(~pl.col("neutral"))
    r = g["result"].to_numpy().astype(float)
    return {"n": int(len(r)), "mean": float(r.mean()), "sd": float(r.std(ddof=1)), "se": float(r.std(ddof=1) / np.sqrt(len(r)))}


def margin(tb, ks, xpr, h, seed, n=N):
    z = {f: np.zeros((n, 2)) for f in E.FACTORS}
    hh, aa = E.simulate(tb, z, z, ([ks], np.zeros(n, int)), np.full(n, xpr), np.full(n, 2019), h, seed=seed)
    return float((hh - aa).mean())


def bisect(tb, ks, xpr, target, seed0=300, n=N):
    lo, hi, log = 0.0, HI, []
    for i in range(STEPS):
        mid = (lo + hi) / 2
        m = margin(tb, ks, xpr, mid, seed0 + i, n)
        log.append((round(mid, 5), round(m, 3)))
        lo, hi = (mid, hi) if m < target else (lo, mid)
    return (lo + hi) / 2, log


def pools(d: str, first: int, last: int):
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(first, last + 1)], how="diagonal_relaxed")
    kicks, xps = R.kick_pools(pbp)
    return kicks["y"].to_numpy().astype(float), float(xps["good"].mean())


def tables():
    return E.Tables(json.loads((config.ROOT / "data" / "backtests" / "gamesim_league.json").read_text()))


def known_answers(d: str) -> bool:
    tb = tables()
    ks, xpr = pools(d, *OLD_WINDOW)
    ok = True
    for planted in (0.030, 0.060):
        m = margin(tb, ks, xpr, planted, 777)
        h, log = bisect(tb, ks, xpr, m, seed0=500)
        good = abs(h - planted) <= 0.002
        ok &= good
        print(f"KA1 planted {planted}: target margin {m:.3f} -> h {h:.4f} ({'PASS' if good else 'FAIL'}) {log}")
    t = window_target(d, *OLD_WINDOW)
    h, log = bisect(tb, ks, xpr, t["mean"])
    old = json.loads((config.ROOT / "data" / "backtests" / "gamesim_constants.json").read_text())["hfa"]
    good = abs(h - old) <= 0.002
    ok &= good
    print(f"KA2 2016-2020: n {t['n']}, mean margin {t['mean']:.3f}, h {h:.4f} vs committed {old:.4f} ({'PASS' if good else 'FAIL'}) {log}")
    h0, log = bisect(tb, ks, xpr, 0.0, seed0=900)
    good = h0 < 0.002
    ok &= good
    print(f"KA3 target 0: h {h0:.4f} ({'PASS' if good else 'FAIL'}) {log}")
    return ok


def fit_all(d: str) -> dict:
    tb = tables()
    out = {"recipe": {"n_games_per_step": N, "steps": STEPS, "bracket": [0.0, HI], "season_label": 2019, "seed0": 300},
           "snapshot_sha256sums": hashlib.sha256(open(f"{d}/SHA256SUMS.txt", "rb").read()).hexdigest(), "windows": {}}
    for label, a, b, role in WINDOWS:
        ks, xpr = pools(d, a, b)
        t = window_target(d, a, b)
        h, log = bisect(tb, ks, xpr, t["mean"])
        out["windows"][label] = {"first": a, "last": b, "role": role, "target_margin": t["mean"], "n": t["n"], "sd": t["sd"],
                                 "se_of_mean": t["se"], "hfa": h, "steps": log}
        print(f"{label} {a}-{b}: n {t['n']}, mean {t['mean']:.3f}, sd {t['sd']:.2f}, se {t['se']:.3f} -> h {h:.4f}", flush=True)
    ks, xpr = pools(d, 2021, 2025)
    t = window_target(d, 2021, 2025)
    h2, _ = bisect(tb, ks, xpr, t["mean"], seed0=3000)
    out["noise_check_NEW_second_seed"] = {"hfa": h2, "diff": h2 - out["windows"]["NEW"]["hfa"]}
    print("noise check (NEW, second seed): ", out["noise_check_NEW_second_seed"])
    return out


if __name__ == "__main__":
    mode, d = sys.argv[1], sys.argv[2]
    if mode == "ka":
        sys.exit(0 if known_answers(d) else 1)
    res = fit_all(d)
    (config.ROOT / "data" / "backtests" / "gamesim_hfa_recent.json").write_text(json.dumps(res, indent=1))
