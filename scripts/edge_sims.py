"""Chances from the S1 player simulator, its recalibrated version, the game simulator's player layer and the props mix, and the projection's mean, for
every line of the edge audit (docs/edge_audit/model_inventory.md).

    python scripts/edge_sims.py volumes <nflverse dir> <season>   game simulator G3, 10,000 runs of every game of the season -> attempts and carries
    python scripts/edge_sims.py chances <season>                  -> data/cache/edge_audit/sims/<season>.parquet: model, market, game_id, player_id, line, p
                                                                     and sims/proj_<season>.parquet: the projection's mean

Each season uses pieces fitted on the season before it. That is how the frozen versions stood for 2025 (fit on 2024); for 2023, 2024 and 2026 it is the same
recipe moved to that season. Both simulators need a player's own stat row, so a player who did not play has no chance here (his bets would be void)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from nflbet.config import ROOT  # noqa: E402
from nflbet.gamesim import mix_live as ML, props as GP  # noqa: E402
from nflbet.gamesim.teams import FRANCHISE  # noqa: E402
from nflbet.props import projection as R  # noqa: E402
from nflbet.props.sim import Simulator, inputs  # noqa: E402

CACHE = ROOT / "data" / "cache" / "edge_audit"
OUT = CACHE / "sims"


def volumes(d: str, season: int) -> None:
    import gamesim_props_eval as G
    out, att, car = G.game_volumes(d, [season])
    OUT.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(OUT / f"volumes_{season}.npz", att=att.astype(np.int16), car=car.astype(np.int16), week=out["week"].to_numpy(),
                        home=out["home_team"].to_numpy(), away=out["away_team"].to_numpy())


def chances(season: int) -> None:
    lines = pl.read_parquet(CACHE / "lines.parquet").filter(pl.col("season") == season)
    want = {}
    for r in lines.iter_rows(named=True):
        want.setdefault((r["player_id"], r["week"]), []).append((r["market"], r["line"], r["game_id"]))
    sim = Simulator(fit_season=season - 1, seasons=[season - 1, season])
    runs = sim.run(season, keep=set(want))
    cal = json.loads((ROOT / "data/backtests/sim_calibration.json").read_text())["constants"]
    rows = []
    for key, x in want.items():
        for m, ln, g in x:
            if key in runs and m in runs[key]:
                p = float(np.mean(runs[key][m] > ln))
                rows.append(("player_sim", m, g, key[0], ln, p))
                if m in cal:
                    a, b = cal[m]
                    q = min(max(p, 0.01), 0.99)
                    rows.append(("player_sim_recalibrated", m, g, key[0], ln, float(1 / (1 + np.exp(-(a + b * np.log(q / (1 - q))))))))
    z = np.load(OUT / f"volumes_{season}.npz", allow_pickle=True)
    idx = {}
    for i, (w, h, a) in enumerate(zip(z["week"], z["home"], z["away"])):
        idx[(int(w), FRANCHISE.get(h, h))], idx[(int(w), FRANCHISE.get(a, a))] = (i, 0), (i, 1)
    att, car, size, rng = z["att"], z["car"], ML.nb_size(), np.random.default_rng(31)
    for r in inputs(sim.pg, sim.sched, season, sim.pos_mean, sim.dfac).iter_rows(named=True):
        x, gi = want.get((r["player_id"], r["week"])), idx.get((r["week"], FRANCHISE.get(r["team"], r["team"])))
        if x and gi:
            s = GP.simulate_row_vol(r, att[gi[0], :, gi[1]].astype(np.int64), car[gi[0], :, gi[1]].astype(np.int64), sim.pools, rng, "nb", size)
            rows += [("game_sim_props", m, g, r["player_id"], ln, float(GP.p_over(s[m], ln))) for m, ln, g in x if m in s and GP.p_over(s[m], ln) is not None]
    d = pl.DataFrame(rows, schema=["model", "market", "game_id", "player_id", "line", "p"], orient="row")
    d.write_parquet(OUT / f"{season}.parquet")
    print(d.group_by("model").len())
    R.FIT_SEASON = season - 1
    p = R.projections(season)
    p.select("season", "week", "player_id", "market", "proj").write_parquet(OUT / f"proj_{season}.parquet")
    print("projection means", p.height)


if __name__ == "__main__":
    volumes(sys.argv[2], int(sys.argv[3])) if sys.argv[1] == "volumes" else chances(int(sys.argv[2]))
