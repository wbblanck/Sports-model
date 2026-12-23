"""Every saved player-prop price, one row per venue, prop and line, for the edge audit (docs/edge_audit/methodology_v1.md).
No result is read here. Output: data/cache/edge_audit/quotes.parquet (never committed: some sources have no licence).

    python scripts/edge_quotes.py

Columns: season, week, game_id, player_id, market, line, venue, over, under (decimal odds after exchange fees), t (UTC time
of the price, null where the source saved none), src.
"""
from __future__ import annotations

import datetime as dt
import glob
import gzip
import json
import sys
from collections import Counter
from pathlib import Path

import polars as pl

import engine_test_m as TM
from nflbet.config import ROOT
from nflbet.engine import contracts as K, quotes as Q, registry
from nflbet.engine.data import nflverse as N
from nflbet.fairprice import core as F
from nflbet.props import core as PC
from nflbet.sources import espn, gc_props, ids, parlay
from nflbet.sources.ids import TEAMS, game_key, norm_name
from nflbet.sources.venues import ks_fee, px_fee

UTC = dt.timezone.utc
OUT = ROOT / "data" / "cache" / "edge_audit"
MARKETS = ("pass_att", "pass_cmp", "pass_yds", "rush_att", "rush_yds", "rec", "rec_yds", "pass_rush_yds", "rush_rec_yds",
           "tds", "pass_td", "pass_int", "long_rec", "long_rush", "long_cmp")
RENAME = {"anytime_td": "tds"}
AN = {"DK NJ": "DraftKings", "FanDuel NJ": "FanDuel", "BetRivers NJ": "BetRivers", "BetMGM NJ": "BetMGM"}
GC = {"DK": "DraftKings", "FanDuel": "FanDuel", "bet365": "bet365"}
ENDZONE_BOOK = {"pinnacle": "Pinnacle", "espnbet": "ESPN BET", "betmgm": "BetMGM", "fanduel": "FanDuel", "betonlineag": "BetOnline",
                "bovada": "Bovada", "draftkings": "DraftKings"}
ENDZONE_MARKET = {"player_pass_interceptions": "pass_int", "player_pass_attempts": "pass_att", "player_pass_completions": "pass_cmp",
                  "player_pass_yds": "pass_yds", "player_pass_tds": "pass_td", "player_pass_longest_completion": "long_cmp",
                  "player_receptions": "rec", "player_reception_yds": "rec_yds", "player_reception_longest": "long_rec",
                  "player_rush_attempts": "rush_att", "player_rush_yds": "rush_yds", "player_rush_longest": "long_rush",
                  "player_rush_reception_yds": "rush_rec_yds", "player_pass_rush_yds": "pass_rush_yds", "player_anytime_td": "tds"}
SCHEMA = {"season": pl.Int64, "week": pl.Int64, "game_id": pl.Utf8, "nkey": pl.Utf8, "player": pl.Utf8, "market": pl.Utf8,
          "line": pl.Float64, "venue": pl.Utf8, "over": pl.Float64, "under": pl.Float64, "t": pl.Datetime("us", "UTC"), "src": pl.Utf8}
DEC = F._amer_dec


def schedule() -> pl.DataFrame:
    return N.read("schedules").filter(pl.col("game_type") == "REG")


def action_network(season: int) -> pl.DataFrame:
    """2024-2025: DraftKings, FanDuel, BetRivers, BetMGM (no time). 2023: DraftKings, FanDuel, bet365 (no time)."""
    if season == 2023:
        d, dropped = gc_props.load(2023)
        d = d.filter(pl.col("book").is_in(list(GC))).with_columns(pl.col("book").replace_strict(GC).alias("venue"))
        return d.with_columns(pl.lit("archive 2023").alias("src"))
    d = PC.load_lines(season)
    return d.filter(pl.col("book").is_in(list(AN))).with_columns(pl.col("book").replace_strict(AN).alias("venue"), pl.lit("action network").alias("src"))


def historic(season: int, games: pl.DataFrame, feats: pl.DataFrame) -> tuple[pl.DataFrame, Counter]:
    d, why = action_network(season), Counter()
    d = d.with_columns(pl.col("market").replace(RENAME))
    if "home" in d.columns:
        d = d.with_columns([pl.col(c).replace(ids.TEAM_FIX) for c in ("home", "away")])
        d = d.join(games.select("season", "week", "home_team", "away_team", "game_id"), left_on=["season", "week", "home", "away"],
                   right_on=["season", "week", "home_team", "away_team"], how="left")
    else:                                       # the 2023 archive gives each player's own id, but the team he is on now: his game that week
        who = games.filter(pl.col("season") == season).join(feats, on="game_id").select("week", "game_id", pl.col("player_id").alias("gsis_id"))
        who = who.unique(["week", "gsis_id"], keep="none")                                  # on two teams' lists in one week: left out
        d = d.join(who, on=["week", "gsis_id"], how="left").rename({"gsis_id": "player_id"})
    why["no game"] = d["game_id"].null_count()
    why["one price side only"] = d.filter(pl.col("market") != "tds", pl.col("over_odds").is_null() | pl.col("under_odds").is_null()).height
    why["anytime touchdown, yes price only"] = d.filter(pl.col("market") == "tds").height
    d = d.filter(pl.col("game_id").is_not_null(), pl.col("market").is_in(MARKETS), pl.col("market") != "tds",
                 pl.col("over_odds").is_not_null(), pl.col("under_odds").is_not_null(), pl.col("line").is_not_null())
    rows = [(r["season"], r["week"], r["game_id"], norm_name(r["player"]), r["player"], r["market"], float(r["line"]), r["venue"],
             DEC(r["over_odds"]), DEC(r["under_odds"]), None, r["src"], r.get("player_id")) for r in d.iter_rows(named=True)]
    return pl.DataFrame(rows, schema={**SCHEMA, "player_id": pl.Utf8}, orient="row"), why


def espn_bet(season: int, games: pl.DataFrame) -> pl.DataFrame:
    """ESPN BET's final line (checked as pregame in docs/espn_validation.txt). Matched by ESPN's own ids."""
    p = espn.paired(espn.load(season)).filter(pl.col("cur_over").is_not_null(), pl.col("cur_under").is_not_null())
    pid = N.read("players").select(pl.col("espn_id").cast(pl.Utf8).alias("athlete_id"), pl.col("gsis_id").alias("player_id"), "display_name").drop_nulls().unique("athlete_id")
    g = games.select(pl.col("espn").cast(pl.Utf8).alias("event_id"), "game_id")
    p = p.join(pid, on="athlete_id", how="inner").join(g, on="event_id", how="inner")
    return p.select("season", "week", "game_id", "player_id", "market", pl.col("cur_line").alias("line"), pl.lit("ESPN BET").alias("venue"),
                    pl.col("cur_over").map_elements(DEC, return_dtype=pl.Float64).alias("over"),
                    pl.col("cur_under").map_elements(DEC, return_dtype=pl.Float64).alias("under"),
                    pl.lit(None, dtype=SCHEMA["t"]).alias("t"), pl.lit("espn").alias("src"))


def with_fee(cost: float, venue: str) -> float:
    fee = {"kalshi": lambda c: ks_fee(c, 1.0), "prophetx": px_fee}.get(venue, lambda c: 0.0)
    return 1 / min(cost + fee(cost), 0.9999)


def live(games: pl.DataFrame) -> tuple[pl.DataFrame, Counter]:
    """2026: every stamped price saved by the trackers."""
    sch, rows, why = F.Schedule(games.filter(pl.col("season") == 2026), (1, 18)), [], Counter()

    def add(gid, nkey, player, m, line, venue, o, u, t, src):
        if gid is None:
            why[f"{src}: no game"] += 1
        elif t >= sch.kick[gid]:
            why[f"{src}: after kickoff"] += 1
        elif m in MARKETS and o and u and o > 1 and u > 1:
            rows.append((2026, sch.week[gid], gid, nkey, player, m, float(line), venue, float(o), float(u), t, src))

    for f in sorted(glob.glob(str(ROOT / "data/live/parlay/*.json.gz")) + glob.glob(str(ROOT / "data/live/parlay_after_novig/*.json.gz"))):
        t = dt.datetime.strptime(Path(f).name[:14], "%Y%m%dT%H%MZ").replace(tzinfo=UTC)
        for r in json.load(gzip.open(f, "rt")):
            v, m = parlay.BOOKS.get(r.get("bookmaker")), parlay.KEYS.get(r.get("market_key"))
            h, a = TEAMS.get(r.get("home_team")), TEAMS.get(r.get("away_team"))
            if not (v and m and h and a and r.get("player") and r.get("commence_time")) or (r.get("period") or "FULL") != "FULL":
                continue
            if r.get("line") is None or not r.get("over_price") or not r.get("under_price") or not r.get("last_update"):
                why["parlay: incomplete row"] += 1
                continue
            add(sch.game_id(game_key(h, a), F._ts(r["commence_time"])), norm_name(r["player"]), r["player"], m, r["line"],
                {"dk": "DraftKings", "fd": "FanDuel"}[v], DEC(r["over_price"]), DEC(r["under_price"]), min(F._ts(r["last_update"]), t), "parlay")
    for f in sorted(glob.glob(str(ROOT / "data/live/openmarkets/*.csv.gz"))):
        t = dt.datetime.strptime(Path(f).name[:14], "%Y%m%dT%H%MZ").replace(tzinfo=UTC)
        for r in pl.read_csv(f, infer_schema_length=None).iter_rows(named=True):
            if r["p_over"] and r["p_under"] and 0 < r["p_over"] < 1 and 0 < r["p_under"] < 1:
                if min(r["avail_over"] or 0, r["avail_under"] or 0) < 5:
                    why["exchange: under $5 on offer"] += 1
                    continue
                add(sch.game_id(r["game"], t, days=8), r["nkey"], r["player"], r["market"], r["line"], {"kalshi": "Kalshi", "prophetx": "ProphetX", "bettoredge": "BettorEdge"}[r["venue"]],
                    with_fee(r["p_over"], r["venue"]), with_fee(r["p_under"], r["venue"]), t, "openmarkets")
    by_type = registry.by_novig_type()
    for snap in F.novig_snapshots(ROOT):
        events, cat = {e["eventId"]: e for e in snap["events"]}, snap["summary"]["catalog_fetched_utc"]
        for m in snap["markets"]:
            if m.get("marketType") not in by_type:
                continue
            c, _ = K.match_novig(m, events.get(m.get("eventId")), by_type)
            book = snap["books"].get(m["marketId"])
            if c is None or c.market not in MARKETS or not c.starts_ms or not Q.fresh(book, m, cat)[0]:
                continue
            o, u = (Q.side_quote(book, m, c, s, F.SIZE) for s in ("Over", "Under"))
            if o["unfilled"] or u["unfilled"] or o["all_in"] is None or u["all_in"] is None:
                continue
            add(sch.game_id(c.game, dt.datetime.fromtimestamp(c.starts_ms / 1000, UTC)), c.player_key, c.player_name, c.market, float(c.line),
                "Novig", 1 / o["all_in"], 1 / u["all_in"], Q._utc(book["fetched_utc"]), "novig")
    for name in ("books_2026.csv", "pinnacle_2026.csv", "pinnacle_runs_2026.csv"):
        for r in pl.read_csv(ROOT / "data/live/close" / name, infer_schema_length=None).iter_rows(named=True):
            v = {"dk": "DraftKings", "fd": "FanDuel", "pinnacle": "Pinnacle"}.get(r["source"])
            if v:
                add(sch.game_id(r["game"], F._ts(r["kickoff"])), r["nkey"], r["player"], r["market"], r["line"], v, r["over_dec"], r["under_dec"],
                    F._ts(r["snap_utc"]), "close files")
    store = F.Store(kick=sch.kick, week=sch.week)
    F.load_radar(store, sch, ROOT / "data/pinnacle/radar/tidy/specials.csv.gz")
    for key, reads in store.reads["pinn"].items():
        for t, lines in reads.items():
            for line, prices in lines.items():
                for o, u in prices:
                    add(key[0], key[1], key[1], key[2], line, "Pinnacle", o, u, t, "pinnacle radar")
    for f in sorted(glob.glob(str(ROOT / "data/live/endzone/*.csv.gz"))):
        for r in pl.read_csv(f, infer_schema_length=0).iter_rows(named=True):
            m, v = ENDZONE_MARKET.get(r["market"]), ENDZONE_BOOK[r["bookmaker"]]
            if m is None or not r["under_odds"] or not r["over_odds"]:
                why["endzone: one price side only"] += 1
                continue
            gid = r["game_id"] if r["game_id"] in sch.kick else None
            add(gid, norm_name(r["player_name"]), r["player_name"], m, r["line"] or 0.5, v, DEC(float(r["over_odds"])), DEC(float(r["under_odds"])),
                F._ts(r["captured_at"]), "endzone")
    return pl.DataFrame(rows, schema=SCHEMA, orient="row"), why


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    games, players = schedule(), N.read("players")
    feats = pl.concat([pl.read_parquet(N.DIR / "features" / f).select("game_id", "player_id") for f in ("player_game.parquet", "player_game_b12.parquet")]).unique()
    parts, log = [], {}
    for s in (2023, 2024, 2025, 2026):
        d, why = live(games) if s == 2026 else historic(s, games, feats)
        if s == 2023:
            parts.append(d.select("season", "week", "game_id", "player_id", "market", "line", "venue", "over", "under", "t", "src"))
            log[s] = dict(why)
            continue
        fc = feats.filter(pl.col("game_id").str.starts_with(str(s)))
        who = d.select("game_id", "nkey", "player").unique(["game_id", "nkey"])
        ok, drop = TM.match(who, fc, players)
        d = d.drop("player_id", strict=False).join(ok.select("game_id", "nkey", "player_id"), on=["game_id", "nkey"], how="left")
        # last name + first initial can pick the wrong man (Jermar is not Justin Jefferson): the first two letters must agree
        d = d.join(players.select(pl.col("gsis_id").alias("player_id"), "display_name"), on="player_id", how="left")
        same = pl.col("nkey").str.slice(0, 2) == pl.col("display_name").map_elements(lambda n: norm_name(n)[:2], return_dtype=pl.Utf8)
        why["rows whose player was not matched"] = d["player_id"].null_count()
        why["rows with a wrong first name"] = d.filter(pl.col("player_id").is_not_null() & ~same).height
        d = d.filter(pl.col("player_id").is_not_null() & same).select("season", "week", "game_id", "player_id", "market", "line", "venue", "over", "under", "t", "src")
        parts.append(d)
        if s in (2024, 2025):
            parts.append(espn_bet(s, games).cast({"season": pl.Int64, "week": pl.Int64}))
        log[s] = {**why, **drop}
    q = pl.concat(parts).unique()
    q.write_parquet(OUT / "quotes.parquet")
    print(json.dumps(log, indent=1, default=int))
    print(q.group_by("season", "venue").len().sort("season", "venue").pivot(on="season", index="venue", values="len"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
