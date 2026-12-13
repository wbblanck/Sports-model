"""Today's open Agreement-ledger sides that sit in the groups listed for Will on 2026-12-12 (20+ graded picks, ROI over 5%, in-sample).
Filter of the existing Agreement record only: no new side, no price fetched. python scripts/agreement_slate.py YYYY-MM-DD OUT.csv"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np, pandas as pd
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src"))
import agreement_combos as AC, agreement_combos_mainlines as M

# (scope, market or None, 'exact'|'at_least', flags, picks, record, ROI %) from the 2026-12-12 tables
G = [("all", None, "at_least", "ABO", 20, "13-7", 38.3), ("all", None, "at_least", "BT", 34, "18-16", 6.5),
     ("all", "rec", "exact", "AB", 369, "180-189", 16.9), ("all", "rec", "at_least", "AB", 396, "195-201", 15.7),
     ("all", "rec", "at_least", "B", 668, "316-352", 10.4), ("all", "rec", "at_least", "MB", 40, "25-15", 9.2),
     ("all", "rush_att", "at_least", "M", 47, "30-17", 16.3), ("all", "rush_att", "at_least", "T", 28, "16-12", 14.0),
     ("all", "rush_att", "at_least", "BT", 24, "13-11", 10.3), ("all", "rush_att", "at_least", "AT", 22, "12-10", 9.1),
     ("all", "rush_att", "at_least", "ABT", 21, "11-10", 5.4), ("all", "rush_yds", "exact", "A", 720, "399-321", 8.8),
     ("all", "rec_yds", "exact", "AB", 895, "405-490", 6.2), ("all", "rec_yds", "at_least", "AB", 903, "409-494", 6.2),
     ("all", "rec_yds", "exact", "O", 34, "18-16", 6.6), ("all", "pass_yds", "exact", "B", 294, "174-120", 6.0),
     ("all", "pass_att", "exact", "B", 45, "26-19", 6.1),
     ("main", None, "at_least", "AT", 22, "12-10", 8.7), ("main", "rush_yds", "exact", "A", 77, "48-29", 18.7),
     ("main", "rec", "exact", "AB", 76, "43-33", 17.6), ("main", "rec", "at_least", "AB", 97, "54-43", 12.6),
     ("main", "rec", "exact", "B", 46, "24-22", 10.0), ("main", "rec", "at_least", "B", 162, "88-74", 9.7),
     ("main", "rush_att", "exact", "AB", 26, "15-11", 11.8), ("main", "rush_att", "at_least", "AB", 50, "28-22", 8.8),
     ("main", "rush_att", "at_least", "B", 59, "32-27", 6.8), ("main", "rec_yds", "at_least", "AB", 81, "44-37", 5.9)]


def main(day: str, out: str):
    led = pd.read_csv(ROOT / "data/live/agreement/ledger_2026.csv")
    ko = pd.to_datetime(led.kickoff, utc=True).dt.tz_convert("America/New_York")
    led["ko_et"] = ko; led = led[(ko.dt.strftime("%Y-%m-%d") == day) & (led.result == "pending")].copy()
    e = M.engine_main()
    for en in "AB":
        x = e[e.engine == en][["game", "player_id", "market", "line", "side", "main"]].rename(columns={"main": "main" + en})
        led = led.merge(x, on=["game", "player_id", "market", "line", "side"], how="left")
    led["main"] = np.where(led.srcs.str.contains("A|B"), led.mainA.fillna(False).astype(bool) | led.mainB.fillna(False).astype(bool), False)
    rows = []
    for r in led.itertuples():
        fl = set(r.srcs.split("+")); hit = []
        for i, (sc, mk, kind, flags, n, rec, roi) in enumerate(G):
            if (mk and r.market != mk) or (sc == "main" and not r.main): continue
            if (kind == "exact" and fl == set(flags)) or (kind == "at_least" and set(flags) <= fl):
                hit.append(f"{'main ' if sc == 'main' else ''}{mk or 'any'} {'+'.join(flags)} {'exact' if kind == 'exact' else 'contains'} ({n} picks {rec}, {roi:+.1f}%)")
        if hit:
            rows.append(dict(kickoff_et=r.ko_et.strftime("%H:%M"), game=r.game, player=r.player, market=r.market, line=r.line, side=r.side,
                             flags=r.srcs, main=bool(r.main), **{f"cost_{s}": getattr(r, f"cost_{s}") for s in AC.S}, groups=" | ".join(hit), n_groups=len(hit)))
    d = pd.DataFrame(rows).sort_values(["kickoff_et", "game", "player", "market"]); d.to_csv(out, index=False)
    print(len(led), "open sides on", day, "->", len(d), "in a listed group")
    print(d.groupby("flags").size().to_dict()); print(d.groupby("market").size().to_dict()); print("main:", int(d.main.sum()))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
