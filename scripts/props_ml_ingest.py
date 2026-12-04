"""Ridge/TabPFN exploration, data step (docs/props_ridge_tabpfn_preregistration.md): fetch nflverse 2010-2023 only and
build the engine feature table for those seasons.
  python scripts/props_ml_ingest.py [last season, default 2023] The schedules table is fetched per season up to 2023 (the engine
ingest asks for every season, which would pull 2024-2025 final scores). Reads no price."""
import json
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from nflbet.engine.data import nflverse as N  # noqa: E402
from nflbet.engine.features import build as B, facts as F  # noqa: E402

LAST = int(sys.argv[1]) if len(sys.argv) > 1 else 2023
SEASONS = list(range(2010, LAST + 1))
TABLES = ["player_stats", "snap_counts", "pbp", "participation", "rosters_weekly", "depth_charts"]


def main() -> int:
    import nflreadpy as nfl
    N.DIR.mkdir(parents=True, exist_ok=True)
    man = json.loads(N.MANIFEST.read_text()) if N.MANIFEST.exists() else {}
    if man.get("schedules/all", {}).get("status") != "ok" or man["schedules/all"].get("through", 0) < LAST:
        s = nfl.load_schedules(seasons=SEASONS).filter(pl.col("season") <= LAST)
        assert s["season"].max() <= LAST
        p = N.path("schedules")
        p.parent.mkdir(parents=True, exist_ok=True)
        man["schedules/all"] = {**N._save(s, p), "file": str(p.relative_to(N.DIR)), "fetched_utc": "props_ml_ingest", "through": LAST}
        N.MANIFEST.write_text(json.dumps(man, indent=1, sort_keys=True))
    man = N.ingest(SEASONS, tables=TABLES)
    bad = sorted(k for k, v in man.items() if v["status"] != "ok" and int(k.split("/")[1] if k.split("/")[1].isdigit() else 0) <= LAST)
    print("unavailable:", bad)
    import engine_feature_check as FC
    players, games = N.read("players"), F.games(N.read("schedules"))
    raw = FC.load(SEASONS)
    base, _ = FC.features(raw, players, games)
    assert base["season"].max() <= LAST
    (N.DIR / "features").mkdir(parents=True, exist_ok=True)
    base.write_parquet(N.DIR / "features" / "player_game.parquet")
    print(base.height, "rows", B.snapshot_hash(base)[:16])
    return 0


if __name__ == "__main__":
    sys.exit(main())
