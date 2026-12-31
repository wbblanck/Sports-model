"""Power (forecasts only) and the single scoring of docs/qb_rates_preregistration.md. Called by scripts/qb_rates_test.py."""
from __future__ import annotations

import json
import math
import pickle
from pathlib import Path

import numpy as np
from scipy.stats import norm

from nflbet import config
from nflbet.gamesim import qb_rates as Q
from nflbet.quant.odds import american_to_decimal

from qb_rates_test import QB_STATS, SCORED, VERSIONS, out_file, units

BT = config.ROOT / "data" / "backtests"
SIMS_NAMES = {"old": "Older simulator, named players", "next": "Next version, named players"}
JUDGED = ("pass_int", "pass_yds", "pass_cmp")
OTHER_QB = ("pass_att", "pass_td", "rush_yds", "pass_rush_yds")
CONTROLS = ("today", "pulled", "league")
I = {k: i for i, k in enumerate(QB_STATS)}


def load(work: Path) -> tuple[dict, dict]:
    with open(work / "prep.pkl", "rb") as fh:
        D = pickle.load(fh)
    runs: dict = {}
    for u in units():
        with open(out_file(work, u), "rb") as fh:
            out = pickle.load(fh)
        cell = runs.setdefault((u[0], u[1]), {"qb": {}, "rec": {}, "games": {}})
        for k in cell:
            cell[k].update(out[k])
    return D, runs


def scored_keys(D: dict, runs: dict) -> tuple[list, dict]:
    """Team-games scored by every version of both simulators, and why the rest were dropped."""
    from qb_rates_test import FRAN

    have = set.intersection(*[set(v["qb"]) for v in runs.values()])
    drops = {"threw no pass": 0, "starter has too little history": 0, "opponent has no quarterback to simulate": 0}
    keys = []
    for g in D["games"].iter_rows(named=True):
        for t in (g["home_team"], g["away_team"]):
            key = (g["season"], g["week"], FRAN.get(t, t))
            a = D["actual"].get((D["starter"][key], key[0], key[1]))
            if a is None or a["pass_att"] < 1:
                drops["threw no pass"] += 1
            elif key in have:
                keys.append(key)
            elif D["ros"].get(key, {}).get("qb") != D["starter"][key]:
                drops["starter has too little history"] += 1
            else:
                drops["opponent has no quarterback to simulate"] += 1
    return keys, drops


# ------------------------------------------------------------------------------------------- power (no outcomes)

class Dist:
    """One forecast distribution, ready to score many values at once."""

    def __init__(self, samples: np.ndarray):
        s = np.sort(samples.astype(float))
        self.s, self.n = s, len(s)
        self.cum = np.r_[0.0, np.cumsum(s)]
        self.spread = float(((2 * np.arange(self.n) - self.n + 1) * s).sum() / (self.n * self.n))

    def crps(self, y: np.ndarray) -> np.ndarray:
        k = np.searchsorted(self.s, y, side="right")
        return (y * (2 * k - self.n) - 2 * self.cum[k] + self.cum[-1]) / self.n - self.spread


def power(work: Path, reps: int = 2000) -> None:
    D, runs = load(work)
    keys, drops = scored_keys(D, runs)
    weeks = sorted({k[:2] for k in keys})
    wk = np.array([weeks.index(k[:2]) for k in keys])
    n_w = np.bincount(wk).astype(float)
    W, N = len(weeks), len(keys)
    out = {"games": N, "dropped": drops, "reps": reps, "sims": {}}
    for sim in SIMS_NAMES:
        out["sims"][sim] = {}
        for label, share in (("fixed copy", 1.0), ("three parts fixed, one part control", 0.75), ("half and half", 0.5), ("control", 0.0)):
            rng = np.random.default_rng([20261231, int(share * 100), sim == "next"])
            sums = {(m, v): np.zeros((W, reps)) for m in JUDGED for v in VERSIONS}
            for j, key in enumerate(keys):
                x = {v: runs[(sim, v)]["qb"][key]["samples"] for v in VERSIONS}
                n = x["fixed"].shape[1]
                idx = rng.integers(0, n, reps)
                from_fixed = rng.random(reps) < share
                for m in JUDGED:
                    y = np.where(from_fixed, x["fixed"][I[m]][idx], x["pulled"][I[m]][idx]).astype(float)
                    for v in VERSIONS:
                        if m == "pass_int":
                            p = min(max(float((x[v][I[m]] >= 1).mean()), 0.5 / n), 1 - 0.5 / n)
                            loss = np.where(y >= 1, -math.log(p), -math.log(1 - p))
                        else:
                            loss = Dist(x[v][I[m]]).crps(y)
                        sums[(m, v)][wk[j]] += loss
            res, all_three = {}, np.ones(reps, bool)
            for m in JUDGED:
                tot = {v: sums[(m, v)].sum(0) / N for v in VERSIONS}
                wins = np.logical_and.reduce([tot["fixed"] < tot[c] for c in CONTROLS])
                d = sums[(m, "fixed")] - sums[(m, "today")]                      # (weeks, reps)
                mean = d.sum(0) / N
                se = np.sqrt(W / (W - 1) * ((d - n_w[:, None] * mean) ** 2).sum(0)) / N
                holm = norm.cdf(mean / np.where(se > 0, se, np.inf)) < 0.05 / 6
                res[m] = {"beats_all_three": float(wins.mean()), "holm_first_step": float(holm.mean())}
                all_three &= wins
            res["all three props"] = float(all_three.mean())
            out["sims"][sim][label] = res
            print(sim, label, {m: (res[m]["beats_all_three"], res[m]["holm_first_step"]) for m in JUDGED}, "all", res["all three props"], flush=True)
    (BT / "qb_rates_power.json").write_text(json.dumps(out, indent=1) + "\n")
    print("games", N, "dropped", drops)


# ------------------------------------------------------------------------------------------- the score (once)

def compare(diff: np.ndarray, groups: list, rng) -> dict:
    """diff: per game, version minus other. Resample whole groups."""
    ids = {g: i for i, g in enumerate(sorted(set(groups)))}
    at = np.array([ids[g] for g in groups])
    s, n = np.bincount(at, weights=diff), np.bincount(at).astype(float)
    pick = rng.integers(0, len(ids), (10000, len(ids)))
    boot = s[pick].sum(1) / n[pick].sum(1)
    helps = float((boot < 0).mean() + 0.5 * (boot == 0).mean())
    return {"diff": float(diff.mean()), "chance_helps": helps, "low": float(np.quantile(boot, 0.025)), "high": float(np.quantile(boot, 0.975)),
            "n": int(len(diff))}


def holm(ps: dict) -> dict:
    out, open_ = {}, True
    for i, (k, p) in enumerate(sorted(ps.items(), key=lambda x: x[1])):
        open_ = open_ and p <= 0.05 / (len(ps) - i)
        out[k] = open_
    return out


def score(work: Path) -> None:
    D, runs = load(work)
    keys, drops = scored_keys(D, runs)
    actual = [D["actual"][(D["starter"][k], k[0], k[1])] for k in keys]
    for a in actual:
        a["pass_rush_yds"] = a["pass_yds"] + a["rush_yds"]
    weeks = [k[:2] for k in keys]
    qbs = [D["starter"][k] for k in keys]
    rng = np.random.default_rng(7)
    out = {"games": len(keys), "dropped": drops, "sims": {}}
    ps = {}
    for sim, name in SIMS_NAMES.items():
        res = {"judged": {}, "other": {}}
        for m in JUDGED + OTHER_QB:
            loss = {}
            for v in VERSIONS:
                x = [runs[(sim, v)]["qb"][k]["samples"][I[m]] for k in keys]
                f = Q.int_log_loss if m == "pass_int" else Q.crps
                loss[v] = np.array([f(s, a[m]) for s, a in zip(x, actual)])
            cell = {"error": {v: float(loss[v].mean()) for v in VERSIONS},
                    "against": {c: compare(loss["fixed"] - loss[c], weeks, rng) for c in CONTROLS},
                    "by_quarterback": compare(loss["fixed"] - loss["today"], qbs, rng),
                    "by_season": {str(s): float((loss["fixed"] - loss["today"])[[k[0] == s for k in keys]].mean()) for s in SCORED}}
            cell["lower_than_all"] = all(cell["against"][c]["diff"] < 0 for c in CONTROLS)
            res["judged" if m in JUDGED else "other"][m] = cell
            if m in JUDGED:
                ps[(sim, m)] = 1 - cell["against"]["today"]["chance_helps"]
        # receivers: everyone on the roster with a box-score line
        rec_keys = [k for k in set.intersection(*[set(runs[(sim, v)]["rec"]) for v in VERSIONS]) if (k[2], k[0], k[1]) in D["actual"]]
        rec_keys.sort()
        for m in ("rec", "rec_yds"):
            loss = {v: np.array([Q.crps(np.repeat(*runs[(sim, v)]["rec"][k][m]), D["actual"][(k[2], k[0], k[1])][m]) for k in rec_keys])
                    for v in VERSIONS}
            w = [k[:2] for k in rec_keys]
            res["other"][m] = {"error": {v: float(loss[v].mean()) for v in VERSIONS},
                               "against": {c: compare(loss["fixed"] - loss[c], w, rng) for c in CONTROLS}}
        # game forecasts
        g = {r["game_id"]: (r["result"], r["total"]) for r in D["games"].iter_rows(named=True)}
        ids = sorted(set.intersection(*[set(runs[(sim, v)]["games"]) for v in VERSIONS]))
        res["games"] = {"n": len(ids)}
        for i, what in enumerate(("margin", "total")):
            res["games"][what] = {v: float(np.mean([abs(runs[(sim, v)]["games"][x][i] - g[x][i]) for x in ids])) for v in VERSIONS}
        res["int_calls"] = int_calls(D, runs, sim)
        res["passes"] = all(res["judged"][m]["lower_than_all"] for m in JUDGED)
        out["sims"][sim] = res
    for (sim, m), ok in holm(ps).items():
        out["sims"][sim]["judged"][m]["holm"] = ok
    (BT / "qb_rates_results.json").write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


def int_calls(D: dict, runs: dict, sim: str) -> dict:
    """60%+ interception calls at DraftKings' line, 2024 and 2025."""
    lines = D["lines"].filter(D["lines"]["market"] == "pass_int")
    out = {}
    for v in ("today", "fixed"):
        by_player = {(x["player_id"], k[0], k[1]): x["samples"][I["pass_int"]] for k, x in runs[(sim, v)]["qb"].items()}
        for r in lines.iter_rows(named=True):
            s = by_player.get((r["player_id"], r["season"], r["week"]))
            if s is None or r["season"] not in (2024, 2025):
                continue
            p = float((s > r["line"]).mean())
            if max(p, 1 - p) < 0.60:
                continue
            over = p > 0.5
            odds = r["over_odds"] if over else r["under_odds"]
            right = over == r["over_hit"]
            c = out.setdefault(v, {}).setdefault(str(r["season"]), {"calls": 0, "right": 0, "units": 0.0})
            c["calls"] += 1
            c["right"] += int(right)
            c["units"] += (american_to_decimal(odds) - 1) if right else -1.0
    return out
