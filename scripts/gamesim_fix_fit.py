"""Fit the touchdown-shortfall fix tables on 2025 + 2026 weeks 1-12 (docs/gamesim_fix_preregistration.md).
Usage: PYTHONPATH=src python scripts/gamesim_fix_fit.py <cache dir>. Writes data/backtests/gamesim_fix_2025_26.json."""
import json
import sys

import numpy as np

from nflbet import config
from nflbet.gamesim import fix as FX

sys.path.insert(0, str(config.ROOT / "scripts"))
from gamesim_refit import load  # noqa: E402

BT = config.ROOT / "data" / "backtests"


def main(d):
    T = json.loads((BT / "gamesim_league_2025_26_full.json").read_text())
    F = FX.fit(load(d, [2025, 2026]), T)
    for k in ("comp", "scr", "run"):
        sizes = [len(x) for x in F["far"][k]]
        print(k, "far pool sizes (bins 21-30 ... 91-99):", sizes, "TD share:", [round(float(np.mean(np.array(x) > 900)), 4) for x in F["far"][k]])
        assert min(sizes) > 0, "empty far pool"
    print("pshift (down 1-3 x yard lines 1-10):")
    for row in F["pshift"]:
        print(" ", [round(v, 2) for v in row])
    (BT / "gamesim_fix_2025_26.json").write_text(json.dumps(F))
    print("wrote", BT / "gamesim_fix_2025_26.json")


if __name__ == "__main__":
    main(sys.argv[1])
