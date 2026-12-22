"""Fit the rule-extension tables (timeouts, spikes, onside kicks, seconds per snap) on 2025 + 2026 weeks 1-12
(docs/gamesim_rules_preregistration.md). Writes data/backtests/gamesim_rules_2025_26.json.

Usage: python scripts/gamesim_rules_fit.py <cache dir with pbp_<season>.parquet>"""
from __future__ import annotations

import json
import sys

import numpy as np

from nflbet import config
from nflbet.gamesim import rules as RU
sys.path.insert(0, str(config.ROOT / "scripts"))
from gamesim_refit import load  # noqa: E402

OUT = config.ROOT / "data" / "backtests" / "gamesim_rules_2025_26.json"


def main(d):
    T = RU.fit(load(d, [2025, 2026]))
    OUT.write_text(json.dumps(T))
    print("secs_ext [running, stopped, followed by timeout] x sit:\n", np.round(T["secs_ext"], 1))
    print("P(timeout by trailing team) tb x class(offense trailing, offense leading, tied) with 2 timeouts left:")
    print(np.round(np.array(T["to_A"])[0][:, :, 2], 3))
    print("P(timeout by leading team) same:")
    print(np.round(np.array(T["to_B"])[0][:, :, 2], 3))
    print("spike P, down 1, offense has timeouts 0/1 by tb:\n", np.round(np.array(T["spike"])[:, 0, :], 3))
    print("spike secs", round(T["spike_secs"], 2))
    print("onside P (kicker margin bucket x Q4 time bucket):\n", np.round(T["ons_p"], 3), "\nattempts", T["ons_n"], "success", round(T["ons_succ"], 3))
    print("onside pools sizes", len(T["ons_succ_pool"]), len(T["ons_fail_pool"]))


if __name__ == "__main__":
    main(sys.argv[1])
