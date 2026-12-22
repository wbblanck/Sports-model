"""Part A of docs/props_repeatability_preregistration.md: attempt-level repeatability of QB interceptions.

    python scripts/int_repeatability_eval.py --power   # step 1: power analysis on 2022 (planted models, simulated outcomes)
    python scripts/int_repeatability_eval.py           # step 2: fit 2022-2023, confirm 2024-2025, run once

Writes data/backtests/int_repeatability_power.json or int_repeatability.json and docs/int_repeatability_report.md. 2026 is never loaded."""
from __future__ import annotations

import json
import sys
from statistics import NormalDist

import numpy as np
import polars as pl

from nflbet import config
from nflbet.props import repeatability as Rp

FIT, CONFIRM = (2022, 2023), (2024, 2025)
ALPHA = 0.05
BT = config.ROOT / "data" / "backtests"


def load(seasons: list[int] | None = None) -> pl.DataFrame:
    import nflreadpy as nfl

    seasons = [*FIT, *CONFIRM] if seasons is None else seasons
    ftn = nfl.load_ftn_charting(seasons=seasons)
    pbp = nfl.load_pbp(seasons=seasons).select("game_id", "play_id", "season", "week", "season_type", "pass", "pass_attempt",
                                               "qb_spike", "qb_kneel", "passer_id", "interception")
    return Rp.attempts(ftn, pbp)


def power(att: pl.DataFrame | None = None) -> dict:
    att = load([2022]) if att is None else att           # the power step loads 2022 only
    d = Rp.with_priors(att).filter(pl.col("season") == 2022)
    z = NormalDist().inv_cdf(1 - ALPHA / 3 / 2)
    cl = Rp.cluster_ids(d)
    n_burn = len(np.unique(cl))
    n_conf = 2 * n_burn                                   # assumption: two confirm seasons, as many QB-seasons per season as 2022
    rng = np.random.default_rng(7)
    m = mw = 400.0
    plants = {"A": [("M1", 1e12, 1e12, 0.0, 400.0)], "B": [(f"omega {o}", m, mw, o, o) for o in (0.25, 0.5, 1.0)],
              "C": [("M2 true", 1e12, mw, 1.0, 1.0)]}
    out = {"z": z, "clusters_2022": n_burn, "clusters_confirm_assumed": n_conf, "rows_2022": d.height, "tests": {}}
    for test, specs in plants.items():
        out["tests"][test] = {}
        for label, _, _, _, _ in specs:
            pw = []
            for _ in range(20):
                if test == "A":
                    truth = Rp.predict(d, 400.0, 1e12, 0.0)["M1"]; chal, null = truth, Rp.predict(d, 1e12, 1e12, 0.0)["M0"]
                elif test == "B":
                    o = float(label.split()[1]); truth = Rp.predict(d, m, mw, o)["M3"]; chal, null = truth, Rp.predict(d, m, mw, 0.0)["M1"]
                else:
                    truth = Rp.predict(d, 1e12, mw, 1.0)["M2"]; chal, null = truth, Rp.predict(d, m, mw, 0.0)["M1"]
                y = (rng.random(len(truth)) < truth).astype(float)
                dv = Rp.loss(chal, y) - Rp.loss(null, y)
                se = float(np.std(Rp.cluster_boot(dv, cl, n=1000, seed=int(rng.integers(1e9))))) * np.sqrt(n_burn / n_conf)
                pw.append(NormalDist().cdf(-float(dv.mean()) / se - z))
            out["tests"][test][label] = float(np.mean(pw))
    return out


def main() -> None:
    att = load()
    r = Rp.evaluate(att, FIT, CONFIRM, ALPHA)
    (BT / "int_repeatability.json").write_text(json.dumps(r, indent=1, default=str))
    names = {"A": "past interception rate beats the league rate", "B": "adding interception-worthy rate beats interception rate alone",
             "C": "interception-worthy rate alone beats interception rate alone"}
    L = ["# Attempt-level repeatability of QB interceptions: confirm 2024-2025", "",
         "Pre-registration: docs/props_repeatability_preregistration.md. Fit 2022-2023: " + json.dumps(r["fit"]) +
         ". Metric: log loss, challenger minus null (negative = challenger better); QB-season-clustered bootstrap, Holm over 3 at 0.05.", "",
         "| Test | Claim | Diff (95% interval) | p | Holm | Verdict |", "|---|---|---|---|---|---|"]
    for k, t in r["tests"].items():
        L.append(f"| {k} | {names[k]} | {t['diff']:+.6f} ({t['ci95'][0]:+.6f} to {t['ci95'][1]:+.6f}) | {t['p']:.4f} | "
                 f"{'reject' if t['holm_reject'] else 'keep'} | **{'PASS' if t['passes'] else 'FAIL'}** |")
    (config.ROOT / "docs" / "int_repeatability_report.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))
    print(json.dumps(r, indent=1, default=str))


if __name__ == "__main__":
    if "--power" in sys.argv:
        out = power()
        (BT / "int_repeatability_power.json").write_text(json.dumps(out, indent=1))
        print(json.dumps(out, indent=1))
    else:
        main()
