"""The three simulators on anytime touchdown, passing touchdowns, interceptions and the longest plays
(docs/props_all_models_preregistration.md).

Player-by-player game simulator: its own plays, which now record each player's touchdowns, interceptions and longest gains
(nflbet.gamesim.engine; the other outputs are unchanged). Prop simulator and team-volume game simulator: they draw each
player's carries, catches, completions and attempts; here touchdowns and interceptions are added as binomial draws from the
player's rate over his last 8 games, shrunk toward the position's rate with k opportunities, and the longest gain is the
largest of the per-play yards, drawn from the same pools and scale as the simulator's yards.

The simulators are fitted on 2024, so nothing is explored on 2022-2023. k is chosen here on 2024; 2025 is the test season.

    PYTHONPATH=src:scripts python scripts/sim_events.py       chooses k on 2024, writes data/backtests/sim_events_config.json
"""
from __future__ import annotations

import json
import sys

import numpy as np
import polars as pl

from nflbet.config import ROOT
from nflbet.engine import scoring as S
from nflbet.props import sim as PS

CONFIG = ROOT / "data" / "backtests" / "sim_events_config.json"
GRID = (10, 25, 50, 100, 200, 400, 800, 1600, 3200)
RATES = {"rush": ("rushing_tds", "carries"), "rec": ("receiving_tds", "receptions"),
         "pass": ("passing_tds", "completions"), "int": ("passing_interceptions", "attempts")}
EVENTS = ("tds", "pass_td", "pass_int", "long_rec", "long_rush", "long_cmp")


def td_stats(seasons) -> pl.DataFrame:
    """Regular-season player-games with touchdowns, interceptions and the opportunities behind them."""
    import nflreadpy as nfl
    s = nfl.load_player_stats(seasons=list(seasons)).filter(pl.col("season_type") == "REG")
    s = s.with_columns(pl.col("position").replace_strict(PS.POS, default=None).alias("pos")).filter(pl.col("pos").is_not_null())
    cols = [c for pair in RATES.values() for c in pair]
    return s.select("player_id", "season", "week", "pos", *[pl.col(c).fill_null(0).cast(pl.Float64) for c in cols])


def rates(stats: pl.DataFrame, fit_season: int, k: float) -> dict:
    """{(player_id, season, week): {rush, rec, pass, int}} from the player's up to 8 games before that one."""
    fit = stats.filter(pl.col("season") == fit_season)
    base = {}
    for pos, g in fit.group_by("pos"):
        base[pos[0]] = {n: float(g[a].sum() / max(g[b].sum(), 1.0)) for n, (a, b) in RATES.items()}
    x = stats.sort("player_id", "season", "week")
    cols = [c for pair in RATES.values() for c in pair]
    x = x.with_columns([pl.col(c).shift(1).rolling_sum(PS.ROLL, min_samples=1).over("player_id").fill_null(0).alias(f"r_{c}")
                        for c in cols])
    out = {}
    for r in x.iter_rows(named=True):
        b = base[r["pos"]]
        out[(r["player_id"], r["season"], r["week"])] = {n: (r[f"r_{a}"] + k * b[n]) / (r[f"r_{c}"] + k)
                                                         for n, (a, c) in RATES.items()}
    return out


def longest(rng: np.random.Generator, counts: np.ndarray, pool: np.ndarray | None, mean: float) -> np.ndarray:
    """Per run, the largest of `counts` per-play yards drawn from the pool scaled to the player's yards per play (as the
    simulator's yard totals are); 0 with no play, and never below 0 (a run of losses is graded as its best play)."""
    out = np.zeros(len(counts))
    n = np.minimum(counts.astype(int), PS.MAX_DRAWS)
    if pool is None or n.max(initial=0) == 0:
        return out
    draws = rng.choice(pool, size=(len(n), int(n.max()))) * (mean / max(np.mean(pool), 1e-6))
    draws[np.arange(draws.shape[1])[None, :] >= n[:, None]] = -np.inf
    best = draws.max(axis=1)
    return np.where(n > 0, np.maximum(np.rint(best), 0), 0.0)


def add_events(smp: dict, row: dict, rate: dict, pools: dict, rng: np.random.Generator) -> dict:
    """The event markets for one player-game from a volume simulator's runs `smp` (rec, rush_att, and pass_att, pass_cmp
    for a quarterback) and the simulator's input row."""
    rec, car, pos = smp["rec"].astype(int), smp["rush_att"].astype(int), row["pos"]
    out = {"tds": (rng.binomial(car, rate["rush"]) + rng.binomial(rec, rate["rec"])).astype(float),
           "long_rec": longest(rng, rec, pools.get(("rec", pos)), row["ypr"]),
           "long_rush": longest(rng, car, pools.get(("rush", pos)), row["ypc"])}
    if "pass_att" in smp:
        att, cmp_ = smp["pass_att"].astype(int), smp["pass_cmp"].astype(int)
        out["pass_td"] = rng.binomial(cmp_, rate["pass"]).astype(float)
        out["pass_int"] = rng.binomial(att, rate["int"]).astype(float)
        out["long_cmp"] = longest(rng, cmp_, pools["cmp"], row["ypcmp"])
    return out


def play_events(res_g: dict, pair: tuple, side: int, pid: str) -> dict:
    """The event markets for one player from the player-by-player simulator's runs of one game."""
    r = pair[side]
    z = np.zeros(next(iter(res_g.values())).shape[0])
    if pid not in r["rec_ids"] and pid not in r["rus_ids"] and pid != r["qb"]:
        return {}
    out = {"tds": z, "long_rec": z, "long_rush": z}
    if pid in r["rec_ids"]:
        k = r["rec_ids"].index(pid)
        out.update(tds=res_g["rtd"][:, side, k].astype(float), long_rec=res_g["rlng"][:, side, k].astype(float))
    if pid in r["rus_ids"]:
        k = r["rus_ids"].index(pid)
        out.update(tds=out["tds"] + res_g["utd"][:, side, k], long_rush=np.maximum(res_g["ulng"][:, side, k], 0).astype(float))
    if pid == r["qb"]:
        out.update(pass_td=res_g["ptd"][:, side].astype(float), pass_int=res_g["int"][:, side].astype(float),
                   long_cmp=np.maximum(res_g["clng"][:, side], 0).astype(float))
    return out


def main() -> int:
    sim = PS.Simulator(fit_season=2024, seasons=[2023, 2024])
    stats = td_stats([2023, 2024])
    truth = {(r["player_id"], r["season"], r["week"]): r for r in stats.iter_rows(named=True)}
    rows = [r for r in PS.inputs(sim.pg, sim.sched, 2024, sim.pos_mean, sim.dfac).iter_rows(named=True)
            if (r["player_id"], 2024, r["week"]) in truth]
    rng = np.random.default_rng(20261222)
    runs = [PS.simulate_row(r, sim.vol, sim.pools, rng) for r in rows]
    y = [truth[(r["player_id"], 2024, r["week"])] for r in rows]
    qb = [i for i, r in enumerate(rows) if "pass_att" in runs[i] and y[i]["attempts"] > 0]
    res = {}
    for k in GRID:
        rate = rates(stats, 2024, k)
        rng = np.random.default_rng([20261222, 1])
        ll, ptd, itc = [], [], []
        for i, (r, smp) in enumerate(zip(rows, runs)):
            ev = add_events(smp, r, rate[(r["player_id"], 2024, r["week"])], sim.pools, rng)
            p = min(max(float((ev["tds"] > 0).mean()), 1e-4), 1 - 1e-4)
            hit = y[i]["rushing_tds"] + y[i]["receiving_tds"] > 0
            ll.append(-np.log(p if hit else 1 - p))
            if i in qb:
                for store, m, col in ((ptd, "pass_td", "passing_tds"), (itc, "pass_int", "passing_interceptions")):
                    store.append(float(S.crps_samples(ev[m][None, :], np.array([y[i][col]]))[0]))
        res[k] = {"tds": float(np.mean(ll)), "pass_td": float(np.mean(ptd)), "pass_int": float(np.mean(itc))}
        print(k, res[k], flush=True)
    chosen = {name: min(GRID, key=lambda k: res[k][m]) for name, m in
              (("rush", "tds"), ("rec", "tds"), ("pass", "pass_td"), ("int", "pass_int"))}
    CONFIG.write_text(json.dumps({"season": 2024, "rows": len(rows), "qb_rows": len(qb), "chosen_k": chosen,
                                  "tried": {str(k): v for k, v in res.items()}}, indent=1) + "\n")
    print(chosen)
    return 0


if __name__ == "__main__":
    sys.exit(main())
