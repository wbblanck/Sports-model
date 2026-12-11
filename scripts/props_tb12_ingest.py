"""T-props-2 data step (docs/props_tabpfn_b12_preregistration.md): fetch nflverse for the seasons up to LAST (default 2023,
the fit and tune seasons) and build the B-1.2 feature table for those seasons. Nothing from 2024 or later is fetched or read.

  python scripts/props_tb12_ingest.py [last season, default 2023]
"""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
import json
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from nflbet.engine.data import nflverse as N  # noqa: E402

LAST = int(sys.argv[1]) if len(sys.argv) > 1 else 2023
SEASONS = list(range(2010, LAST + 1))
TABLES = ["player_stats", "snap_counts", "pbp", "participation", "rosters_weekly", "depth_charts", "injuries"]


def main() -> int:
    import nflreadpy as nfl
    N.DIR.mkdir(parents=True, exist_ok=True)
    man = json.loads(N.MANIFEST.read_text()) if N.MANIFEST.exists() else {}
    if man.get("schedules/all", {}).get("status") != "ok" or man["schedules/all"].get("through", 0) < LAST:
        s = nfl.load_schedules(seasons=SEASONS).filter(pl.col("season") <= LAST)
        assert s["season"].max() <= LAST
        p = N.path("schedules")
        p.parent.mkdir(parents=True, exist_ok=True)
        man["schedules/all"] = {**N._save(s, p), "file": str(p.relative_to(N.DIR)), "fetched_utc": "props_tb12_ingest", "through": LAST}
        N.MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True))
    man = N.ingest(SEASONS, tables=TABLES)
    bad = sorted(k for k, v in man.items() if v["status"] != "ok")
    print("unavailable:", bad)
    import engine_b12_features as BF
    df = BF.build(SEASONS)
    assert df["season"].max() <= LAST
    (N.DIR / "features").mkdir(parents=True, exist_ok=True)
    df.write_parquet(N.DIR / "features" / "player_game_b12.parquet")
    print(df.height, "rows;", int(df["played"].sum()), "played;", int(df["listed"].sum()), "listed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
