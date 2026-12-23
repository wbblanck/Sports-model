"""The paper record of the edge audit's prop rules F1, F2 and F4 (docs/edge_forward_rules.md). Record only: no orders, no stakes.

    python scripts/edge_forward.py record 2026     rebuilds data/live/edge_forward/bets_2026.csv from the prices the trackers saved and the chances saved
                                                   before kickoff (scripts/edge_week.py), closes and grades finished games, writes docs/edge_forward.md
    python scripts/edge_forward.py judge           the one judgement, after week 18 of 2027; refuses before
    python scripts/edge_forward.py shapes          (once) data/backtests/edge_audit/line_shapes.npz, the audit's line mover as a table

The bets are worked out from saved files only, so a rebuild gives the same bets; a bet that would change between two rebuilds stops the run."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from nflbet.audit import forward as FW  # noqa: E402
from nflbet.config import ROOT  # noqa: E402

HOME, SHAPES, DOC = ROOT / "data/live/edge_forward", ROOT / "data/backtests/edge_audit/line_shapes.npz", ROOT / "docs/edge_forward.md"
FIRST = {2026: 16, 2027: 1}                        # first week that counts
LAST = (2027, 18)
FIXED = ["rule", "season", "week", "game_id", "player_id", "market", "line", "side", "venue", "moment", "forecast_utc", "be", "p"]


def shapes() -> None:
    import edge_frame as EF
    import edge_week as EW
    z = {}
    for m, s in EF.shapes().items():
        a, b = EW.GRID[m]
        lines = np.arange(a, b) + 0.5
        z |= {f"{m}|grid": s.grid, f"{m}|lines": lines, f"{m}|over": np.stack([s.over(float(x)) for x in lines]).astype(np.float64)}
    np.savez_compressed(SHAPES, **z)
    print(SHAPES, f"{SHAPES.stat().st_size / 1e6:.2f} MB")


def forecasts(season: int) -> list:
    """(time saved, chances) of every forecast file whose fingerprint matches its manifest."""
    out = []
    for f in sorted(HOME.glob(f"{season}_w*/manifest_*.json")):
        man = json.loads(f.read_text())
        p = f.with_name(f.name.replace("manifest_", "chances_").replace(".json", ".parquet"))
        assert hashlib.sha256(p.read_bytes()).hexdigest() == man["sha256"], f"{p.name} is not the file its manifest describes"
        out.append((dt.datetime.fromisoformat(man["saved_utc"]), pl.read_parquet(p)))
    return out


def recent(root: Path, since: dt.datetime) -> None:
    """Under root, links to the trackers' price files saved since then, named as edge_quotes reads them: that program is locked with the audit and expects stamps
    to the minute, while the files of data/live/parlay_after_novig (since 2026-12-23) carry seconds."""
    live = ROOT / "data" / "live"
    for name in ("parlay", "parlay_after_novig", "openmarkets", "novig_books"):
        (root / "data/live" / name).mkdir(parents=True)
        for f in sorted((live / name).glob("2*")):
            if dt.datetime.strptime(f.name[:13], "%Y%m%dT%H%M").replace(tzinfo=dt.timezone.utc) >= since:
                rest = f.name[f.name.index("Z"):] if name != "novig_books" else ""
                to = root / "data/live" / name / (f.name if name == "novig_books" else f.name[:13] + rest)
                assert not to.exists(), f"two files of one minute: {f.name}"
                to.symlink_to(f)
    for name in ("close", "endzone"):
        (root / "data/live" / name).symlink_to(live / name)
    (root / "data/pinnacle").symlink_to(ROOT / "data/pinnacle")


def prices(season: int, sched: pl.DataFrame, players: pl.DataFrame, saved: list) -> pl.DataFrame:
    """Every stamped two-sided price the trackers saved for the weeks that count, with the player's id (edge_quotes' reading and matching)."""
    import edge_quotes as EQ
    import engine_test_m as TM
    from nflbet.sources.ids import norm_name
    start = dt.datetime.fromisoformat(sched.filter(pl.col("week") == FIRST[season])["gameday"].min()).replace(tzinfo=dt.timezone.utc)
    with tempfile.TemporaryDirectory() as tmp:
        recent(Path(tmp), start - dt.timedelta(days=14))
        EQ.ROOT, keep = Path(tmp), EQ.ROOT
        try:
            q, _ = EQ.live(sched)
        finally:
            EQ.ROOT = keep
    q = q.filter(pl.col("season") == season, pl.col("week") >= FIRST[season])
    pool = pl.concat([f.select("game_id", "player_id") for _, f in saved]).unique() if saved else pl.DataFrame(schema={"game_id": pl.Utf8, "player_id": pl.Utf8})
    ok, _ = TM.match(q.select("game_id", "nkey", "player").unique(["game_id", "nkey"]), pool, players)
    q = q.join(ok.select("game_id", "nkey", "player_id"), on=["game_id", "nkey"], how="inner").join(players.select(pl.col("gsis_id").alias("player_id"), "display_name").unique("player_id"), on="player_id", how="left")
    same = pl.col("nkey").str.slice(0, 2) == pl.col("display_name").map_elements(lambda n: norm_name(n)[:2], return_dtype=pl.Utf8)      # Jermar is not Justin Jefferson
    return q.filter(same).select(*FW.C.PROP, "venue", "line", "over", "under", "t").unique()


def grade(b: pl.DataFrame, season: int, sched: pl.DataFrame, players: pl.DataFrame) -> pl.DataFrame:
    """Win, loss, push or void once nflverse has the game's stats, snap counts and final score; open until then."""
    import nflreadpy as nr

    import edge_frame as EF
    from nflbet.engine.data import player_week as PW
    st, sn = nr.load_player_stats([season]), nr.load_snap_counts([season])
    done = set(sched.filter(pl.col("home_score").is_not_null())["game_id"]) & set(st["game_id"]) & set(sn["game_id"])
    pw, _ = PW.graded(st, sn, players)
    y = pl.concat([EF.value(pw, m).with_columns(pl.lit(m).alias("market")) for m in EF.MARKETS])
    b = FW.C.settle(b, y)
    over = pl.col("game_id").is_in(list(done))
    return b.with_columns(pl.when(over).then(pl.col(c)).alias(c) for c in ("y", "result", "profit"))


def record(season: int) -> int:
    import nflreadpy as nr

    from nflbet.fairprice import core as F
    sched, players = nr.load_schedules([season]).filter(pl.col("game_type") == "REG"), nr.load_players()
    saved = forecasts(season)
    q = prices(season, sched, players, saved)
    kick = F.Schedule(sched, (1, 18)).kick
    b = FW.bets(FW.with_chances(FW.offers(FW.moments(q)), saved)) if saved and q.height else None
    if b is None or not b.height:
        print(f"no bets yet: {len(saved)} forecasts, {q.height} prices")
        return 0
    now = dt.datetime.now(dt.timezone.utc)
    b = FW.closing(b, q, kick, FW.Moves(np.load(SHAPES)))
    b = b.with_columns([pl.when(pl.col("game_id").replace_strict(kick) <= now).then(pl.col(c)).alias(c) for c in ("clv", *[f"close_{m}" for m in FW.C.METHODS])])
    b = grade(b, season, sched, players).join(players.select(pl.col("gsis_id").alias("player_id"), pl.col("display_name").alias("player")).unique("player_id"), on="player_id", how="left")
    b = b.with_columns(pl.col("moment", "forecast_utc", "close_utc").dt.strftime("%Y-%m-%dT%H:%M:%SZ"), pl.selectors.float().round(6)).sort("season", "week", "game_id", "player_id", "market", "rule")
    f = HOME / f"bets_{season}.csv"
    if f.exists():
        old = pl.read_csv(f, schema_overrides={c: b.schema[c] for c in FIXED}).select(FIXED)
        gone = old.join(b.select(FIXED), on=FIXED, how="anti")
        assert gone.height == 0, f"{gone.height} recorded bets would change: {gone.head(3).rows()}"
    b.write_csv(f)
    report()
    print(b.group_by("rule").agg(pl.len(), pl.col("result").is_not_null().sum().alias("graded"), pl.col("clv").is_not_null().sum().alias("with a close")).sort("rule"))
    return 0


def ledger() -> pl.DataFrame:
    return pl.concat([pl.read_csv(f, infer_schema_length=None) for f in sorted(HOME.glob("bets_*.csv"))], how="diagonal_relaxed")


def report(final: dict | None = None) -> None:
    b = ledger()
    pct = lambda x: "none yet" if not x else f"{100 * x['mean']:+.1f}%" + (f" ({100 * x['lo']:+.1f}% to {100 * x['hi']:+.1f}%)" if x["weeks"] > 1 else "")  # noqa: E731
    L = ["# The audit's three prop rules on new games", "", "Rules: [edge_forward_rules.md](edge_forward_rules.md). Paper only, $5 a bet, no orders. **Unvalidated.** " +
         ("Judged once, below." if final else "Interim numbers are descriptive; the one judgement comes after week 18 of 2027."), "",
         "| Rule | Bets | Won-lost | Void | Open | Net | Return (95% range) | Closing-line value (95% range) | Bets with a close |", "|---|---|---|---|---|---|---|---|---|"]
    label = {"F1": "F1: any side, two or more other books", "F2": "F2: unders", "F4": "F4: outlier price and TabPFN"}
    for r in FW.RULES:
        t = FW.tally(b.filter(pl.col("rule") == r))
        L.append(f"| {label[r]} | {t['bets']} | {t['wins']}-{t['losses']} | {t['voids']} | {t['open']} | {'-' if t['net_usd'] < 0 else '+'}${abs(t['net_usd']):,.2f} | {pct(t.get('roi'))} | {pct(t.get('clv'))} | {t['with_close']} |")
    two = b.filter((pl.col("rule") == "F4") & pl.col("market").is_in(["pass_att", "rush_att"])).height
    L += ["", f"F4 bets on passing and rushing attempts, the two stats of the older rule: {two}.", ""]
    if final:
        L += [f"- {r}: {x['verdict']} (Holm {x['holm']:.3f})" for r, x in final.items()]
    DOC.write_text("\n".join(L) + "\n")


def judge() -> int:
    import nflreadpy as nr
    s = nr.load_schedules([LAST[0]]).filter(pl.col("game_type") == "REG", pl.col("week") <= LAST[1])
    if s.height == 0 or s["home_score"].null_count():
        print("REFUSED: the 2027 regular season is not over")
        return 1
    f = HOME / "judgement.json"
    if f.exists():
        print("REFUSED: already judged once")
        return 1
    b = ledger()
    assert b["result"].null_count() == 0, "ungraded bets: run `record` first"
    t = {r: FW.tally(b.filter(pl.col("rule") == r)) for r in FW.RULES}
    v = FW.verdict(t)
    f.write_text(json.dumps({"judged_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "tally": t, "verdict": v}, indent=1) + "\n")
    report(v)
    print(json.dumps(v, indent=1))
    return 0


def main() -> int:
    a = sys.argv[1:]
    if a[:1] == ["record"] and len(a) == 2:
        return record(int(a[1]))
    if a == ["judge"]:
        return judge()
    if a == ["shapes"]:
        shapes()
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
