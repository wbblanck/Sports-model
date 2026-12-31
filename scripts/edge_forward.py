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
import subprocess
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
CLOSED = HOME / "graded_games.json"                 # games whose bets are final: no bet may be added to them later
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
                if to.exists() and f.is_file() and to.read_bytes() == f.read_bytes():
                    continue                                             # the same download saved twice
                assert not to.exists(), f"two different files of one minute: {f.name}"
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
    return q.filter(same).select(*FW.C.PROP, "venue", "line", "over", "under", "t").unique().sort(*FW.C.PROP, "venue", "t", "line", "over", "under")      # a fixed order: ties in the closing price must fall the same way every run


def finished(sched: pl.DataFrame, season: int) -> set:
    import nflreadpy as nr
    games = sched.filter(pl.col("home_score").is_not_null(), pl.col("week") >= FIRST[season])["game_id"]
    return set(games) & set(nr.load_player_stats([season])["game_id"]) & set(nr.load_snap_counts([season])["game_id"])


def without_forecast(now: dt.datetime) -> list[str]:
    """Counted weeks that are over and have no saved forecast."""
    import nflreadpy as nr
    out = []
    for season, first in FIRST.items():
        if season > now.year:
            continue
        s = nr.load_schedules([season]).filter(pl.col("game_type") == "REG", pl.col("week") >= first)
        for w, last in s.group_by("week").agg(pl.col("gameday").max()).sort("week").iter_rows():
            if last < now.date().isoformat() and not list(HOME.glob(f"{season}_w{w:02d}/manifest_*.json")):
                out.append(f"week {w} of {season}")
    return out


def committed(f: Path) -> dt.datetime | None:
    """When the file first entered the repository's history (all branches; needs a full clone)."""
    out = subprocess.run(["git", "log", "--all", "--diff-filter=A", "--format=%cI", "--", str(f.relative_to(ROOT))], capture_output=True, text=True, cwd=ROOT, check=True).stdout.split()
    return min(map(dt.datetime.fromisoformat, out)).astimezone(dt.timezone.utc) if out else None


def proven(b: pl.DataFrame) -> pl.DataFrame:
    """Only bets whose forecast file was committed before their game's kickoff."""
    import nflreadpy as nr

    from nflbet.fairprice import core as F
    assert subprocess.run(["git", "rev-parse", "--is-shallow-repository"], capture_output=True, text=True, cwd=ROOT).stdout.strip() == "false", "needs the full history"
    at = {}
    for f in HOME.glob("*_w*/manifest_*.json"):
        saved = dt.datetime.fromisoformat(json.loads(f.read_text())["saved_utc"]).strftime("%Y-%m-%dT%H:%M:%SZ")
        at[saved] = committed(f.with_name(f.name.replace("manifest_", "chances_").replace(".json", ".parquet")))
    kick = {g: k for s in FIRST for g, k in F.Schedule(nr.load_schedules([s]).filter(pl.col("game_type") == "REG"), (1, 18)).kick.items()}
    ok = [bool(at.get(f)) and at[f] < kick[g] for f, g in b.select("forecast_utc", "game_id").iter_rows()]
    print(f"{len(ok) - sum(ok)} bets left out: their forecast was not committed before kickoff")
    return b.filter(pl.Series(ok, dtype=pl.Boolean))


def grade(b: pl.DataFrame, season: int, sched: pl.DataFrame, players: pl.DataFrame) -> pl.DataFrame:
    """Win, loss, push or void once nflverse has the game's stats, snap counts and final score; open until then. A game still without a score three weeks after
    its scheduled day counts as cancelled: void."""
    import nflreadpy as nr

    import edge_frame as EF
    from nflbet.engine.data import player_week as PW
    st, sn = nr.load_player_stats([season]), nr.load_snap_counts([season])
    done = finished(sched, season)
    pw, _ = PW.graded(st, sn, players)
    y = pl.concat([EF.value(pw, m).with_columns(pl.lit(m).alias("market")) for m in EF.MARKETS])
    b = FW.C.settle(b, y)
    over = pl.col("game_id").is_in(list(done))
    b = b.with_columns(pl.when(over).then(pl.col(c)).alias(c) for c in ("y", "result", "profit"))
    late = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=21)).date().isoformat()
    gone = pl.col("game_id").is_in(sched.filter(pl.col("home_score").is_null(), pl.col("gameday") < late)["game_id"].to_list())
    return b.with_columns(pl.when(gone).then(pl.lit("void")).otherwise(pl.col("result")).alias("result"), pl.when(gone).then(0.0).otherwise(pl.col("profit")).alias("profit"))


def unchanged(b: pl.DataFrame, old: pl.DataFrame, closed: set) -> None:
    """A rebuild may add bets only in games that had not been graded at the last one, and may change no bet. Changed results and closes are printed."""
    gone = old.join(b, on=FIXED, how="anti")
    assert gone.height == 0, f"{gone.height} recorded bets would change: {gone.select(FIXED).head(3).rows()}"
    new = b.join(old, on=FIXED, how="anti").filter(pl.col("game_id").is_in(list(closed)))
    assert new.height == 0, f"{new.height} new bets in games already graded (a price or forecast file came in late): {new.select(FIXED).head(3).rows()}"
    j = old.filter(pl.col("result").is_not_null()).join(b, on=FIXED, suffix="_new")
    for r in j.filter(pl.col("result").ne_missing(pl.col("result_new")) | pl.col("clv").ne_missing(pl.col("clv_new"))).iter_rows(named=True):
        print(f"::warning::changed since the last run: {r['rule']} {r['player']} {r['market']} {r['side']} {r['line']}: {r['result']} -> {r['result_new']}, closing value {r['clv']} -> {r['clv_new']}")


def record(season: int) -> int:
    import nflreadpy as nr

    if season != 2026:
        raise SystemExit("only 2026: the price reader (edge_quotes.live) reads that season; 2027 needs the amendment named in docs/edge_forward_rules.md")

    from nflbet.fairprice import core as F
    sched, players = nr.load_schedules([season]).filter(pl.col("game_type") == "REG"), nr.load_players()
    saved = forecasts(season)
    q = prices(season, sched, players, saved)
    kick = F.Schedule(sched, (1, 18)).kick
    assert not saved or q.height, "forecasts are saved but no price was read"
    b = FW.bets(FW.with_chances(FW.offers(FW.moments(q)), saved)) if saved and q.height else None
    if b is None or not b.height:
        print(f"no bets yet: {len(saved)} forecasts, {q.height} prices")
        return 0
    now = dt.datetime.now(dt.timezone.utc)
    b = FW.closing(b, q, kick, FW.Moves(np.load(SHAPES)))
    b = b.with_columns([pl.when(pl.col("game_id").replace_strict(kick) <= now).then(pl.col(c)).alias(c) for c in ("clv", "clv_all", "clv_pinnacle", "close_utc", *[f"close_{m}" for m in FW.C.METHODS])])
    b = grade(b, season, sched, players).join(players.select(pl.col("gsis_id").alias("player_id"), pl.col("display_name").alias("player")).unique("player_id"), on="player_id", how="left")
    b = b.with_columns(pl.col("moment", "forecast_utc", "close_utc").dt.strftime("%Y-%m-%dT%H:%M:%SZ"), pl.selectors.float().round(6)).sort("season", "week", "game_id", "player_id", "market", "rule")
    f = HOME / f"bets_{season}.csv"
    if f.exists():
        unchanged(b, pl.read_csv(f, schema_overrides={c: t for c, t in b.schema.items()}), set(json.loads(CLOSED.read_text())))
    b.write_csv(f)
    CLOSED.write_text(json.dumps(sorted({*finished(sched, season), *(json.loads(CLOSED.read_text()) if CLOSED.exists() else [])}), indent=0) + "\n")
    report()
    print(b.group_by("rule").agg(pl.len(), pl.col("result").is_not_null().sum().alias("graded"), pl.col("clv").is_not_null().sum().alias("with a close")).sort("rule"))
    return 0


def ledger() -> pl.DataFrame:
    b = pl.concat([pl.read_csv(f, infer_schema_length=None) for f in sorted(HOME.glob("bets_*.csv"))], how="diagonal_relaxed")
    empty = [c for c in b.columns if c.startswith(("clv", "close_")) or c in ("y", "profit")]     # before the first graded game these columns are empty and read as text
    return b.with_columns(pl.col([c for c in empty if c != "close_utc"]).cast(pl.Float64))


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
    L += ["Closing-line value two other ways, reported only:", "", "| Rule | The bet's own venue counted too | Pinnacle alone |", "|---|---|---|"]
    L += [f"| {r} | {pct(t.get('clv_all'))} | {pct(t.get('clv_pinnacle'))} |" for r, t in ((r, FW.tally(b.filter(pl.col("rule") == r))) for r in FW.RULES)]
    L += ["", f"Weeks without a saved forecast, so without bets: {', '.join(without_forecast(dt.datetime.now(dt.timezone.utc))) or 'none'}.", ""]
    if final:
        L += [f"- {r}: {x['verdict']} (Holm {x['holm']:.3f})" for r, x in final.items()]
    DOC.write_text("\n".join(L) + "\n")


def judge() -> int:
    import nflreadpy as nr
    f = HOME / "judgement.json"
    if f.exists():
        print("REFUSED: already judged once")
        return 1
    s = nr.load_schedules([LAST[0]]).filter(pl.col("game_type") == "REG", pl.col("week") <= LAST[1])
    late = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=21)).date().isoformat()
    if s.height == 0 or s.filter(pl.col("home_score").is_null(), pl.col("gameday") >= late).height:
        print("REFUSED: the 2027 regular season is not over")
        return 1
    for season in FIRST:                                                  # both seasons as they stand now
        record(season)
    b = ledger()
    assert set(b["season"].unique()) == set(FIRST), "a season has no recorded bets"
    assert b["result"].null_count() == 0, "ungraded bets"
    b = proven(b)
    t = {r: FW.tally(b.filter(pl.col("rule") == r)) for r in FW.RULES}
    v = FW.verdict(t)
    f.write_text(json.dumps({"judged_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "weeks_without_a_forecast": without_forecast(dt.datetime.now(dt.timezone.utc)), "tally": t, "verdict": v}, indent=1) + "\n")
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
