"""Paper record of the anytime touchdown rule (docs/td_forward_rules.md). Paper only: no stakes, no orders.

    python scripts/td_forward.py record 2026     data/live/td_forward/bets_2026.csv and docs/td_forward.md, rebuilt from saved prices and forecasts
    python scripts/td_forward.py judge           once, after the last week of 2027's regular season
"""
from __future__ import annotations

import datetime as dt
import gzip
import hashlib
import json
import sys

import numpy as np
import polars as pl

from nflbet.audit import core as C
from nflbet.audit import td_forward as TF
from nflbet.config import ROOT

HOME, PRICES, DOC = ROOT / "data/live/td_forward", ROOT / "data/live/parlay_td", ROOT / "docs/td_forward.md"
RULE, MODEL = "All", "p_average"                    # docs/td_forward_rules.md
FIRST, LAST = {2026: 16, 2027: 1}, (2027, 18)       # first week that counts; the last game week before the judgement
CLOSED = HOME / "graded_games.json"                 # games whose bets are final: no bet may be added to them later
START = dt.datetime(2026, 12, 24, 5, tzinfo=dt.timezone.utc)      # midnight Eastern, Thursday 2026-12-24: no earlier download counts
FIXED = [*TF.KEY, "venue", "moment", "forecast_utc", "be", "p"]
TIMES = ("moment", "forecast_utc", "close_utc")


def forecasts(season: int) -> list:
    out = []
    for f in sorted(HOME.glob(f"{season}_w*/manifest_*.json")):
        man = json.loads(f.read_text())
        p = f.with_name(f.name.replace("manifest_", "chances_").replace(".json", ".parquet"))
        assert hashlib.sha256(p.read_bytes()).hexdigest() == man["sha256"], f"{p.name} is not the file its manifest describes"
        out.append((dt.datetime.fromisoformat(man["saved_utc"]), pl.read_parquet(p)))
    return out


def downloads(season: int, sched: pl.DataFrame, players: pl.DataFrame, saved: list) -> tuple[pl.DataFrame, dict]:
    """Every usable yes price of the season's downloads, players matched by name among those with a forecast in the game (full name, else last name and first initial)."""
    import engine_test_m as TM
    from nflbet.fairprice import core as F
    from nflbet.sources.ids import norm_name
    kick, games = F.Schedule(sched, (1, 18)).kick, {}
    for g, w, h, a in sched.filter(pl.col("week") >= FIRST[season]).select("game_id", "week", "home_team", "away_team").iter_rows():
        games.setdefault((h, a), []).append((kick[g], season, w, g))
    parts, why = [], {"downloads": 0}
    for f in sorted(PRICES.glob("*.json.gz")):
        stamp = dt.datetime.strptime(f.name.split(".")[0], "%Y%m%dT%H%M%SZ").replace(tzinfo=dt.timezone.utc)
        if stamp < START:
            continue
        d, n = TF.parse(json.load(gzip.open(f, "rt")), stamp, games)
        parts.append(d)
        why["downloads"] += 1
        for k, v in n.items():
            why[k] = why.get(k, 0) + v
    if not parts or not saved:
        return pl.DataFrame(), why
    q = pl.concat(parts).with_columns(pl.col("player").map_elements(norm_name, return_dtype=pl.Utf8).alias("nkey"))
    pool = pl.concat([f.select("game_id", "player_id") for _, f in saved]).unique()
    ok, _ = TM.match(q.select("game_id", "nkey", "player").unique(["game_id", "nkey"]), pool, players)
    names = players.select(pl.col("gsis_id").alias("player_id"), "display_name").unique("player_id")
    j = q.join(ok.select("game_id", "nkey", "player_id"), on=["game_id", "nkey"], how="inner").join(names, on="player_id", how="left")
    same = pl.col("nkey").str.slice(0, 2) == pl.col("display_name").map_elements(lambda n: norm_name(n)[:2], return_dtype=pl.Utf8)      # Jermar is not Justin Jefferson
    j = j.filter(same)
    why["no forecast for the player"] = q.height - j.height
    j = j.select(*TF.KEY, "venue", "over", "moment").unique()
    two = j.group_by(*TF.KEY, "venue", "moment").len().filter(pl.col("len") > 1)              # two names of one player with two prices at one book
    return j.join(two, on=[*TF.KEY, "venue", "moment"], how="anti"), why


def grade(b: pl.DataFrame, season: int, sched: pl.DataFrame, players: pl.DataFrame, done: set) -> pl.DataFrame:
    """Scored or not once nflverse has the game; void without a snap or stat line, or when the game has no score three weeks after its day; open until then."""
    import nflreadpy as nr

    from edge_td_test import TD_COLUMNS
    from nflbet.engine.data import player_week as PW
    pw, _ = PW.graded(nr.load_player_stats([season]), nr.load_snap_counts([season]), players)
    y = pw.select("player_id", "game_id", pl.lit("tds").alias("market"), pl.sum_horizontal([pl.col(c).fill_null(0) for c in TD_COLUMNS]).cast(pl.Float64).alias("y"))
    b = C.settle(b, y)
    b = b.with_columns(pl.when(pl.col("game_id").is_in(list(done))).then(pl.col(c)).alias(c) for c in ("y", "result", "profit"))
    late = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=21)).date().isoformat()
    gone = pl.col("game_id").is_in(sched.filter(pl.col("home_score").is_null(), pl.col("gameday") < late)["game_id"].to_list())
    return b.with_columns(pl.when(gone).then(pl.lit("void")).otherwise(pl.col("result")).alias("result"), pl.when(gone).then(0.0).otherwise(pl.col("profit")).alias("profit"))


def unchanged(b: pl.DataFrame, old: pl.DataFrame, closed: set) -> None:
    """A rebuild may add bets only in games not graded at the last one, and may change no bet."""
    gone = old.join(b, on=FIXED, how="anti")
    assert gone.height == 0, f"{gone.height} recorded bets would change: {gone.select(FIXED).head(3).rows()}"
    new = b.join(old, on=FIXED, how="anti").filter(pl.col("game_id").is_in(list(closed)))
    assert new.height == 0, f"{new.height} new bets in games already graded: {new.select(FIXED).head(3).rows()}"
    for r in old.filter(pl.col("result").is_not_null()).join(b, on=FIXED, suffix="_new").filter(pl.col("result").ne_missing(pl.col("result_new"))).iter_rows(named=True):
        print(f"::warning::changed since the last run: {r['player']} {r['game_id']}: {r['result']} -> {r['result_new']}")


def record(season: int) -> int:
    import nflreadpy as nr

    from edge_td_test import pick, price_edges
    from nflbet.fairprice import core as F
    if season != 2026:
        raise SystemExit("only 2026: 2027 needs the amendment named in docs/td_forward_rules.md")
    sched, players = nr.load_schedules([season]).filter(pl.col("game_type") == "REG"), nr.load_players()
    saved = forecasts(season)
    q, why = downloads(season, sched, players, saved)
    print(json.dumps(why))
    HOME.mkdir(parents=True, exist_ok=True)
    b = TF.bets(TF.with_chances(TF.offers(q, price_edges), saved, MODEL), pick, RULE) if q.height else None
    f = HOME / f"bets_{season}.csv"
    if b is None or not b.height:
        assert not f.exists(), "bets are on record but none came back: a saved price or forecast file is missing or changed"
        print(f"no bets yet: {len(saved)} forecasts, {q.height} prices")
        return 0
    kick, now = F.Schedule(sched, (1, 18)).kick, dt.datetime.now(dt.timezone.utc)
    done = set(sched.filter(pl.col("home_score").is_not_null())["game_id"]) & set(nr.load_player_stats([season])["game_id"]) & set(nr.load_snap_counts([season])["game_id"])
    b = TF.later(b, q, kick).with_columns([pl.when(pl.col("game_id").replace_strict(kick) <= now).then(pl.col(c)).alias(c) for c in ("close_utc", "close_value")])
    b = b.with_columns((pl.col("p") / pl.col("be") - 1 >= 0.03).alias("t1"), ((pl.col("next_gap") >= 0.05) & (pl.col("p") / pl.col("be") - 1 >= 0.03)).fill_null(False).alias("to"))
    b = grade(b, season, sched, players, done).join(players.select(pl.col("gsis_id").alias("player_id"), pl.col("display_name").alias("player")).unique("player_id"), on="player_id", how="left")
    b = b.with_columns(pl.col(*TIMES).dt.strftime("%Y-%m-%dT%H:%M:%SZ"), pl.selectors.float().round(6)).sort(*TF.KEY)
    if f.exists():
        unchanged(b, pl.read_csv(f, schema_overrides=dict(b.schema)), set(json.loads(CLOSED.read_text())))
    b.write_csv(f)
    CLOSED.write_text(json.dumps(sorted({*done.intersection(kick), *(json.loads(CLOSED.read_text()) if CLOSED.exists() else [])}), indent=0) + "\n")
    report()
    print(f"{b.height} bets, {b['result'].count()} graded")
    return 0


def ledger() -> pl.DataFrame:
    b = pl.concat([pl.read_csv(f, infer_schema_length=None) for f in sorted(HOME.glob("bets_*.csv"))], how="diagonal_relaxed")
    return b.with_columns(pl.col("y", "profit", "close_value").cast(pl.Float64), pl.col("result").cast(pl.Utf8))


def report(final: str | None = None) -> None:
    b = ledger()
    one = lambda x: "none yet" if x is None else f"{100 * x:.1f}%"  # noqa: E731
    rng = lambda t: "none yet" if "roi" not in t else f"{100 * t['roi']:+.1f}%" + (f" ({100 * t['roi_lo']:+.1f}% to {100 * t['roi_hi']:+.1f}%)" if np.isfinite(t["roi_lo"]) else "")  # noqa: E731
    L = ["# Anytime touchdown on new games: the paper record", "", "Rules: [td_forward_rules.md](td_forward_rules.md). Yes side only. Paper only, $5 a bet, no orders. **Unvalidated.** " +
         (f"Judged once: **{final}**." if final else "Interim numbers are descriptive; the one judgement comes after week 18 of 2027."), "",
         "| Bets | Number | Scored | Did not | Void | Open | Share that scored | What the prices needed | What the model said | Net | Return (95% range) |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, d in (("The rule", b), ("Of them, model 3%+ above break-even", b.filter(pl.col("t1"))), ("Of them, price also 5%+ above the next book", b.filter(pl.col("to")))):
        t = TF.tally(d)
        L.append(f"| {name} | {t['bets']} | {t['scored']} | {t['settled'] - t['scored']} | {t['voids']} | {t['open']} | {one(t.get('scored_rate'))} | {one(t.get('needed'))} | {one(t.get('said'))} | {'-' if t['net_usd'] < 0 else '+'}${abs(t['net_usd']):,.2f} | {rng(t)} |")
    L += ["", "| Book | Bets |", "|---|---|"] + [f"| {v} | {n} |" for v, n in b.group_by("venue").len().sort("len", "venue", descending=[True, False]).iter_rows()]
    c = b.filter(pl.col("close_value").is_not_null())
    if c.height:
        L += ["", f"Later price: {c.height} bets have a download 30+ minutes later and in the last hour before kickoff. The other books' average there was {100 * c['close_value'].mean():+.1f}% against the bet's price. Their cut is in it, so this flatters every bet."]
    DOC.write_text("\n".join(L) + "\n")


def judge() -> int:
    import nflreadpy as nr

    import edge_forward as EDF
    f = HOME / "judgement.json"
    if f.exists():
        print("REFUSED: already judged once")
        return 1
    s = nr.load_schedules([LAST[0]]).filter(pl.col("game_type") == "REG", pl.col("week") <= LAST[1])
    late = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=21)).date().isoformat()
    if s.height == 0 or s.filter(pl.col("home_score").is_null(), pl.col("gameday") >= late).height:
        print("REFUSED: the 2027 regular season is not over")
        return 1
    for season in FIRST:
        record(season)
    b = ledger()
    assert set(b["season"].unique()) == set(FIRST) and b["result"].null_count() == 0, "a season without bets, or ungraded bets"
    EDF.HOME = HOME                                  # the same proof: only bets whose forecast was committed before kickoff
    b = EDF.proven(b)
    t = TF.tally(b)
    f.write_text(json.dumps({"judged_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "tally": t, "verdict": TF.verdict(t)}, indent=1) + "\n")
    report(TF.verdict(t))
    print(TF.verdict(t))
    return 0


def main() -> int:
    a = sys.argv[1:]
    if a[:1] == ["record"] and len(a) == 2:
        return record(int(a[1]))
    if a == ["judge"]:
        return judge()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
