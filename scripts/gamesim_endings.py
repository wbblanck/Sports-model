"""How simulated games end against real games (docs/gamesim_endings_declaration.md). Descriptive; nothing is chosen.
Usage: PYTHONPATH=src python scripts/gamesim_endings.py <cache dir>   writes data/backtests/gamesim_endings.json"""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import endings as EN, engine as E, fix as FX, rules as RU, run as R, teams as TM

BT = config.ROOT / "data" / "backtests"
SIMS, SEED, PER = 400, 101, 150          # PER: real games per engine call
SAMPLES = {"2022-2025": [(s, 18) for s in range(2022, 2026)], "2025 + 2026 weeks 1-12": [(2025, 18), (2026, 12)]}


def cell(cols):
    return pl.any_horizontal(*[(pl.col("season") == s) & (pl.col("week") <= w) for s, w in cols])


def main(d):
    keys = sorted({k for v in SAMPLES.values() for k in v})
    sched = pl.read_parquet(f"{d}/schedules.parquet").filter(pl.col("game_type") == "REG", pl.col("result").is_not_null(), cell(keys))
    games = sched.select("season", "week", "game_id", "home_team", "away_team", "result",
                         (pl.col("location") == "Neutral").alias("neutral")).sort("season", "week", "game_id") \
        .with_row_index("gid")
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in range(2015, 2027)], how="diagonal_relaxed")
    missing = games.join(pbp.select("game_id").unique(), on="game_id", how="anti").height
    assert missing == 0, f"{missing} games without play-by-play"

    # ---- real
    real = EN.real_snaps(pbp.join(games.select("game_id"), on="game_id", how="semi"))
    real = real.join(games.select(pl.col("game_id").alias("game"), pl.col("gid")), on="game").drop("game").rename({"gid": "game"})
    rg = EN.per_game(real, games.select(pl.col("gid").alias("game"), pl.col("result").alias("margin")))

    # ---- simulator: row 5 of docs/gamesim_close_compare.md
    kk = json.loads((BT / "gamesim_constants.json").read_text())
    tb = E.Tables(json.loads((BT / "gamesim_league_2025_26_full.json").read_text()))
    T0 = json.loads((BT / "gamesim_league.json").read_text())
    fac = TM.factors(TM.game_stats(pbp, T0), kk["league"], kk["h"], kk["k"], kk["r"])
    rules = json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text())
    ext = RU.Ext(rules, fix=FX.Fix(json.loads((BT / "gamesim_fix_2025_26.json").read_text()), far=True, pshift=False, fumble=False))
    kicks, xps = R.kick_pools(pbp)
    g, pools, pidx, xp = R.prep(games, fac, kicks, xps)
    lacking = games.height * 2 - sum(g.join(fac.select("game_id", pl.col("team").alias(c)), on=["game_id", c], how="semi").height
                                     for c in ("home_team", "away_team"))
    assert lacking == 0, f"{lacking} team-games without team numbers"
    h = np.where(g["neutral"].to_numpy(), 0.0, kk["hfa"])
    parts = []
    for c0 in range(0, g.height, PER):
        sl = slice(c0, min(g.height, c0 + PER))
        gg = g[sl]
        off, dfn = R.chunk_inputs(gg, SIMS, None)
        ids = (np.repeat(gg["gid"].to_numpy(), SIMS) * SIMS + np.tile(np.arange(SIMS), gg.height)).astype(np.int64)
        hv = np.repeat(h[sl], SIMS)
        kid, x, season = np.repeat(pidx[sl], SIMS), np.repeat(xp[sl], SIMS), np.repeat(gg["season"].to_numpy(), SIMS)
        for v in np.unique(hv):
            m = hv == v
            trace = []
            hh, aa = E.simulate(tb, {f: a[m] for f, a in off.items()}, {f: a[m] for f, a in dfn.items()}, (pools, kid[m]),
                                x[m], season[m], float(v), seed=SEED + c0 + int(v * 1000), ext=ext, trace=trace)
            s = EN.sim_snaps(trace, ids[m])
            parts.append(EN.per_game(s, pl.DataFrame({"game": ids[m], "margin": hh - aa})))
        print("simulated", sl.stop, "of", g.height, "games", flush=True)
    sg = pl.concat(parts).with_columns((pl.col("game") // SIMS).cast(pl.Int64).alias("gid"))
    sg.write_parquet(Path(tempfile.gettempdir()) / "gamesim_endings_sim.parquet")

    out = {"sims_per_game": SIMS, "seed": SEED,
           "cache_sha256": hashlib.sha256((Path(d) / "SHA256SUMS.txt").read_bytes()).hexdigest(), "samples": {}}
    for name, cols in SAMPLES.items():
        ids = games.filter(cell(cols))["gid"].cast(pl.Int64)
        r = rg.filter(pl.col("game").cast(pl.Int64).is_in(ids.implode()))
        s = sg.filter(pl.col("gid").is_in(ids.implode()))
        rm, sm, ci = EN.measure(r), EN.measure(s), EN.interval(r)
        denom = {k: int(r[b].sum()) for k, (_, b) in EN.MEASURES.items()}
        out["samples"][name] = {"games": r.height, "measures": {
            k: {"real": rm[k], "low": ci[k][0], "high": ci[k][1], "sim": sm[k], "real_denominator": denom[k],
                "sim_outside_interval": bool(sm[k] < ci[k][0] or sm[k] > ci[k][1])} for k in EN.MEASURES}}
        print("\n==", name, r.height, "games")
        for k, v in out["samples"][name]["measures"].items():
            sec = k.startswith("Seconds")
            f = (lambda z: f"{z:6.1f}") if sec else (lambda z: f"{100 * z:5.1f}%")
            print(f"{k:58s} real {f(v['real'])} ({f(v['low'])} to {f(v['high'])})  sim {f(v['sim'])}  n={v['real_denominator']}"
                  + ("  *" if v["sim_outside_interval"] else ""))
    (BT / "gamesim_endings.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
