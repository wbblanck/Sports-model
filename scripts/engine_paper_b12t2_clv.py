"""Closing-line value of the B-1.2 / T-props-2 paper fills (docs/engine/paper_rules_b12_t2.md, amendment 2026-12-11). Display only.

  python scripts/engine_paper_b12t2_clv.py     reads data/live/engine_paper_b12t2/*/fills.csv, writes .../clv.csv

CLV = Pinnacle's closing fair price (power de-vig) of the fill's side / the fill's all-in Novig cost - 1: exactly
`agreement.find_close` and `agreement.clv`, the same close rules as the Agreement tab (last quote at most 30 minutes before
kickoff, same line, hold under 10%). A fill with no such close has no CLV. The Agreement ledger itself is not touched.
"""
import sys
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agreement_live as AL                       # noqa: E402
from nflbet.config import ROOT                    # noqa: E402
from nflbet.props import agreement as AG          # noqa: E402
from nflbet.sources.ids import game_key           # noqa: E402

FOLDER = ROOT / "data" / "live" / "engine_paper_b12t2"


def main() -> int:
    files = sorted(FOLDER.glob("2026_w*/fills.csv"))
    fills = pl.concat([pl.read_csv(f, infer_schema_length=0) for f in files if f.stat().st_size], how="diagonal_relaxed") if files else pl.DataFrame()
    cols = ["engine", "week", "player_id", "market", "line", "side", "close_utc", "clv"]
    if not fills.height:
        pl.DataFrame(schema={c: pl.Utf8 for c in cols}).write_csv(FOLDER / "clv.csv")
        return 0
    pin = AL.pinnacle_table(AL.read(ROOT / "data" / "live" / "outliers" / "records_2026.csv"))
    rows = []
    for r in fills.iter_rows(named=True):
        _, _, a, h = r["game_id"].split("_")
        fetched = AG.utc(str(r["book_fetched_utc"]))
        ko = AG.iso(fetched + AG.dt.timedelta(minutes=float(r["minutes_before_start"])))
        game = game_key(AG.fix(a), AG.fix(h))
        close = AG.find_close(pin, game, ko, r["player"], r["market"], float(r["line"])) if pin.height else None
        rows.append({"engine": r["engine"], "week": r["week"], "player_id": r["player_id"], "market": r["market"], "line": r["line"],
                     "side": r["side"], "close_utc": close["close_utc"] if close else None,
                     "clv": AG.clv(r["side"], float(r["all_in"]), close)})
    pl.DataFrame(rows, schema={c: pl.Utf8 if c != "clv" else pl.Float64 for c in cols}).write_csv(FOLDER / "clv.csv")
    got = [x for x in rows if x["clv"] is not None]
    print(f"{len(rows)} fills, {len(got)} with a Pinnacle close")
    return 0


if __name__ == "__main__":
    sys.exit(main())
