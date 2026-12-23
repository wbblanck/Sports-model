"""Late-game timeout repair of docs/gamesim_five_piece_preregistration.md: how many timeouts step C uses from real late situations
(marks 300, 180, 120) to the end of the game, against what really happened.
  count <cache>   step C as it is, on the fit seasons 2019, 2021, 2022: timeouts after scrimmage snaps (toA, toB) and after kneel-downs (toK)
  fit <cache>     the registered fit of the multiplier (four rounds, held between 1 and 3) on the same seasons
  check <cache>   the registered one-time check on 2023 and 2024 (refuses to run twice)
Usage: PYTHONPATH=src python scripts/gamesim_timeout_fit.py count|fit|check <nflverse cache dir>"""
import json
import sys

import numpy as np
import polars as pl

from nflbet import config
from nflbet.gamesim import engine as E, fix as FX, rules as RU, run as R, state as ST, teams as TM

BT = config.ROOT / "data" / "backtests"
OUT = BT / "gamesim_timeout_repair.json"
FIT, CHECK = [2019, 2021, 2022], [2023, 2024]
SIMS, SEED, PER = 1000, 101, 50
EVENTS = {"timeouts": ("r_toA", "r_toB"), "kneels": ("r_kneel",), "spikes": ("r_spike",), "onside": ("r_ons",)}


def step_c(to_late=1.0):
    rules = json.loads((BT / "gamesim_rules_2025_26_fix.json").read_text())
    F = json.loads((BT / "gamesim_fix_2025_26.json").read_text())
    return RU.Ext(rules, fix=FX.Fix(F, far=True, pshift=False, fumble=False), to_late=to_late)


def load(d, seasons):
    """Everything that does not depend on the multiplier, one entry per season (inputs as in scripts/gamesim_state_run.py, arm R2)."""
    kk = json.loads((BT / "gamesim_constants.json").read_text())
    T = json.loads((BT / "gamesim_league.json").read_text())
    pbp = pl.concat([pl.read_parquet(f"{d}/pbp_{s}.parquet") for s in [*range(2015, max(seasons) + 1), 2025]], how="diagonal_relaxed")
    gs = TM.game_stats(pbp, T)
    lg = TM.league_rates(gs.filter(pl.col("season") == 2025))
    fac = TM.factors(gs, lg, kk["h"], kk["k"], kk["r"])
    kicks, xps = R.kick_pools(pbp)
    out = []
    for s in seasons:
        st = pl.read_parquet(BT / f"gamesim_state_states_{s}.parquet").filter(pl.col("mark").is_in(list(ST.LATE)))
        g, pools, pidx, xp = R.prep(st.select("season", "week", "game_id", "home_team", "away_team", "neutral"), fac, kicks, xps)
        out.append((s, st, g, pools, pidx, xp))
    return kk, E.Tables(json.loads((BT / "gamesim_league_2025_26_full.json").read_text())), out


def simulate(data, m, sims=SIMS):
    """Mean simulated events per late state for multiplier m."""
    kk, tb, parts = data
    ext, tot, n = step_c(m), {}, 0
    for s, st, g, pools, pidx, xp in parts:
        for ne in (False, True):
            ix = np.flatnonzero(st["neutral"].to_numpy() == ne)
            for c in range(0, len(ix), PER):
                i = ix[c:c + PER]
                rep = lambda a: np.repeat(np.asarray(a)[i], sims, axis=0)  # noqa: E731, B023
                off, dfn = R.chunk_inputs(g[i.tolist()], sims, None)
                start = {k: rep(st[k].to_numpy()) for k in ("sec", "pos", "recv1", "half2", "yl", "down", "togo", "rc")}
                start["score"] = rep(np.c_[st["sc_h"].to_numpy(), st["sc_a"].to_numpy()].astype(float))
                start["tos"] = rep(np.c_[st["tos_h"].to_numpy(), st["tos_a"].to_numpy()])
                stats = {}
                E.simulate(tb, off, dfn, (pools, rep(pidx)), rep(xp), rep(st["season"].to_numpy()), 0.0 if ne else kk["hfa"],
                           seed=SEED + s * 100000 + int(i[0]), ext=ext, stats=stats, start=start)
                for k in ("toA", "toB", "toK", "kneel", "spike", "ons"):
                    tot[k] = tot.get(k, 0.0) + stats["ext"].get(k, 0.0) * len(i)
                n += len(i)
    e = {k: v / n for k, v in tot.items()}
    return {"timeouts": e["toA"] + e["toB"] + e["toK"], "after_snaps": e["toA"] + e["toB"], "after_kneels": e["toK"],
            "kneels": e["kneel"], "spikes": e["spike"], "onside": e["ons"], "states": n}


def real(data):
    st = pl.concat([p[1] for p in data[2]], how="diagonal_relaxed")
    return {k: float(sum(st[c].fill_null(0).to_numpy() for c in cols).mean()) for k, cols in EVENTS.items()}


def fit(data, rounds=4):
    r, m, path = real(data), 1.0, []
    for _ in range(rounds):
        s = simulate(data, m)
        path.append({"m": m, **s})
        m = float(np.clip(m * r["timeouts"] / s["timeouts"], 1.0, 3.0))
    return m, path


if __name__ == "__main__":
    cmd, d = sys.argv[1:3]
    res = json.loads(OUT.read_text()) if OUT.exists() else {}
    if cmd == "check" and "check" in res:
        sys.exit("the check is spent (docs/gamesim_five_piece_preregistration.md)")
    data = load(d, CHECK if cmd == "check" else FIT)
    if cmd == "count":
        res["count"] = {"seasons": FIT, "real": real(data), "step_c": simulate(data, 1.0)}
    elif cmd == "fit":
        m, path = fit(data)
        res["fit"] = {"seasons": FIT, "real": real(data), "m": m, "path": path}
    else:
        r, base, new = real(data), simulate(data, 1.0), simulate(data, res["fit"]["m"])
        ok = abs(new["timeouts"] - r["timeouts"]) <= 0.10 and all(
            abs(new[k] - r[k]) <= abs(base[k] - r[k]) + 0.05 for k in ("kneels", "spikes", "onside"))
        res["check"] = {"seasons": CHECK, "m": res["fit"]["m"], "real": r, "step_c": base, "repaired": new, "keep": bool(ok)}
    OUT.write_text(json.dumps(res, indent=1))
    print(json.dumps(res.get(cmd), indent=1))
