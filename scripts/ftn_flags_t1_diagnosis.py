"""Why did FTN test T1 pass with the wrong sign? Exploratory diagnosis on the TRAINING seasons only (2022-2023).

    python scripts/ftn_flags_t1_diagnosis.py

Loads player stats from 2021 (history) and flags and play-by-play of 2022-2023. It requests no 2024-2026 outcome or flag.
Part 1 audits the IW factor for look-ahead. Part 2 asks whether IW carries information beyond what the projection already
sees (past interceptions). Exploratory: every finding here is a hypothesis until confirmed on an unseen season."""
from __future__ import annotations

import importlib.util
import itertools
from pathlib import Path

import numpy as np
import polars as pl

from nflbet.props import ftn_flags as F
from nflbet.props import player_proj as M

ROOT = Path(__file__).resolve().parents[1]
GRID = np.round(np.arange(-1.5, 1.51, 0.25), 2)
PARAMS = {"pass_int": {"a": 0.0, "b": 0.25}}          # frozen (a, b) of T1, fitted on 2022-2023


def load():
    import nflreadpy as nfl

    spec = importlib.util.spec_from_file_location("ftn_flags_eval", ROOT / "scripts" / "ftn_flags_eval.py")
    ev = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ev)
    st, imp = M.stats([2021, 2022, 2023], ev.STAT_X), M.implied_points([2021, 2022, 2023])
    ftn = nfl.load_ftn_charting(seasons=[2022, 2023])
    pbp = nfl.load_pbp(seasons=[2022, 2023]).select("game_id", "play_id", "season", "week", "season_type", "posteam", "pass",
                                                    "pass_attempt", "qb_spike", "qb_kneel", "passer_id", "receiver_id",
                                                    "complete_pass", "interception")
    return ev.build_rows(st, imp, ftn, pbp.drop("interception"))["T1"], ftn, pbp


def plays_with_int(ftn, pbp):
    p = (pbp.filter(pl.col("season_type") == "REG", pl.col("pass") == 1, pl.col("pass_attempt") == 1,
                    pl.col("qb_spike").fill_null(0) == 0, pl.col("qb_kneel").fill_null(0) == 0)
         .with_columns(pl.col("play_id").cast(pl.Int64))
         .join(ftn.select(pl.col("nflverse_game_id").alias("game_id"), pl.col("nflverse_play_id").cast(pl.Int64).alias("play_id"),
                          pl.col("is_interception_worthy").cast(pl.Float64).alias("iw")), on=["game_id", "play_id"])
         .filter(pl.col("iw").is_not_null())
         .with_columns(pl.col("interception").cast(pl.Float64).alias("int"), pl.col("season").cast(pl.Int64),
                       pl.col("week").cast(pl.Int64)))
    return p.with_columns((pl.col("iw") * (1 - pl.col("int"))).alias("nm"))


def audit(p: pl.DataFrame) -> None:
    g = F._units(p, "passer_id", "iw")
    fac = F.factors(g)
    print("league rates used for the factors:", F.league_rates(g))
    keys = fac.filter(pl.col("n") >= 3).sample(60, seed=1).select("unit", "season", "week").rows()
    res = {2022: [0, 0], 2023: [0, 0]}
    for u, s, w in keys:                       # perturb the game's own flag count: its own factor must not move
        g2 = g.with_columns(pl.when((pl.col("unit") == u) & (pl.col("t") == s * 100 + w)).then(pl.col("num") * 7 + 3)
                            .otherwise(pl.col("num")).alias("num"))
        pick = lambda f: f.filter((pl.col("unit") == u) & (pl.col("season") == s) & (pl.col("week") == w))["F"][0]  # noqa: E731
        res[s][0] += 1
        res[s][1] += abs(pick(fac) - pick(F.factors(g2))) > 1e-9
    print("own-game perturbation, [sampled, factor moved] by season:", res)
    q = p.select("interception", "iw")
    print("same-play overlap: P(IW | interception) = %.3f, P(interception | IW) = %.3f, P(interception | not IW) = %.4f" % (
        q.filter(pl.col("interception") == 1)["iw"].mean(), q.filter(pl.col("iw") == 1)["interception"].mean(),
        q.filter(pl.col("iw") == 0)["interception"].mean()))


def mechanism(t1: pl.DataFrame, p: pl.DataFrame) -> None:
    x = t1
    for name, col in (("INTF", "int"), ("NMF", "nm")):
        x = F.attach(x, F.factors(F._units(p, "passer_id", col)), "player_id", name)
    x = M.project(x, PARAMS)
    y, pr, sea = x["actual"].to_numpy().astype(float), x["proj"].to_numpy().astype(float), x["season"].to_numpy()
    L = {"IW": np.log(x["F1"].to_numpy().astype(float)), "INT": np.log(x["INTF"].to_numpy().astype(float)),
         "NM": np.log(x["NMF"].to_numpy().astype(float))}
    resid = y - pr
    print("\nrows %d; projection MSE %.4f; actual sd %.3f vs projection sd %.3f" % (len(y), np.mean(resid ** 2), y.std(), pr.std()))
    print("slope of actual on projection (1 = calibrated): %.3f" % np.polyfit(pr, y, 1)[0])
    b = np.digitize(pr, np.quantile(pr, [1 / 3, 2 / 3]))
    for i in range(3):
        print("  projection tercile %d: mean projection %.3f, mean actual %.3f" % (i + 1, pr[b == i].mean(), y[b == i].mean()))
    print("corr with the projection's residual: log IW %.3f, log past-interception factor %.3f, log near-miss factor %.3f" % (
        *(np.corrcoef(L[k], resid)[0, 1] for k in ("IW", "INT", "NM")),))
    print("corr(log IW, log past-interception factor) = %.3f; corr(log IW, log near-miss factor) = %.3f" % (
        np.corrcoef(L["IW"], L["INT"])[0, 1], np.corrcoef(L["IW"], L["NM"])[0, 1]))

    def fit(cols, mask):
        best = None
        for ks in itertools.product(GRID, repeat=len(cols)):
            m = float(np.mean((pr[mask] * np.exp(sum(k * L[c][mask] for k, c in zip(ks, cols))) - y[mask]) ** 2))
            if best is None or (m, sum(map(abs, ks))) < (best[0], sum(map(abs, best[1]))):
                best = (m, ks)
        return best[1]

    def gain(cols, ks, mask):
        z = pr[mask] * np.exp(sum(k * L[c][mask] for k, c in zip(ks, cols)))
        return float(np.mean((z - y[mask]) ** 2) - np.mean((pr[mask] - y[mask]) ** 2))

    allm = np.ones(len(y), bool)
    print("\nMSE change vs the projection, power-factor models (negative = better); cross-validated by season:")
    for name, cols in {"IW (the registered factor)": ["IW"], "past interceptions only (no FTN)": ["INT"],
                       "near-miss throws only": ["NM"], "past interceptions + IW": ["INT", "IW"]}.items():
        ks = fit(cols, allm)
        cv = [gain(cols, fit(cols, sea == a), sea == b2) for a, b2 in ((2022, 2023), (2023, 2022))]
        print("  %-34s coefs %-14s in-sample %+.5f  cv %+.5f" % (name, tuple(map(float, ks)), gain(cols, ks, allm), np.mean(cv)))
    for s in (2022, 2023):
        print("  IW coefficient fitted on %d alone: %+.2f" % (s, fit(["IW"], sea == s)[0]))

    mean_all = y.mean()                                        # shrink toward the mean: (1 - w) x projection + w x mean
    ws = np.round(np.arange(0, 1.001, 0.05), 2)
    pick_w = lambda m, mu: min(ws, key=lambda w: (np.mean(((1 - w) * pr[m] + w * mu - y[m]) ** 2), w))  # noqa: E731
    w = pick_w(allm, mean_all)
    cv = []
    for a, b2 in ((2022, 2023), (2023, 2022)):
        mu, wa, te = y[sea == a].mean(), pick_w(sea == a, y[sea == a].mean()), sea == b2
        cv.append(np.mean(((1 - wa) * pr[te] + wa * mu - y[te]) ** 2) - np.mean((pr[te] - y[te]) ** 2))
    sh = (1 - w) * pr + w * mean_all
    print("\nlinear shrink toward the mean: weight on the mean %.2f; MSE %.4f vs %.4f; cv change %+.5f" % (
        w, np.mean((sh - y) ** 2), np.mean(resid ** 2), np.mean(cv)))
    best = min((float(np.mean((sh * np.exp(c * L["IW"]) - y) ** 2)), abs(c), c) for c in GRID)
    print("IW fitted on top of the shrunk projection: c = %+.2f, MSE change %+.5f" % (best[2], best[0] - np.mean((sh - y) ** 2)))


def main() -> None:
    t1, ftn, pbp = load()
    p = plays_with_int(ftn, pbp)
    print("== Part 1: look-ahead audit ==")
    audit(p)
    print("\n== Part 2: what IW adds beyond past interceptions (2022-2023) ==")
    mechanism(t1, p)


if __name__ == "__main__":
    main()
