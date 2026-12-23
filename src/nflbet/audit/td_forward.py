"""The paper record of anytime touchdown "yes" bets (docs/td_forward_rules.md): prices of one download, the bet, its later price, the grade and the judgement.
Pure functions; scripts/td_forward.py reads the files. The price edge itself is scripts/edge_td_test.py's, the audit's touchdown test."""
from __future__ import annotations

import datetime as dt
from typing import Callable

import numpy as np
import polars as pl

from nflbet.audit import core as C
from nflbet.sources.ids import TEAMS
from nflbet.sources.venues import px_fee

MARKETS = ("player_anytime_td", "player_anytime_touchdown_scorer")
VENUE = {"draftkings": "DraftKings", "fanduel": "FanDuel", "betmgm": "BetMGM", "betrivers": "BetRivers", "bovada": "Bovada", "hardrock": "Hard Rock", "novig": "Novig", "prophetx": "ProphetX"}
OLD = 60                                            # minutes: a price the book last updated longer ago than this at the download is not used
FEE = {"Novig": lambda c: 0.03 * c * (1 - c), "ProphetX": px_fee}      # Novig's pregame taker fee since 2026-12-01; ProphetX's 2% commission
CLOSE_WITHIN, CLOSE_AFTER = 60, 30                  # minutes: the last download this close to kickoff, this long after the bet
KEY = ["season", "week", "game_id", "player_id"]


def cost(american: float, venue: str) -> float:
    """What $1 of payout costs, fees included: the chance the bet needs to break even."""
    c = 100 / (american + 100) if american > 0 else -american / (-american + 100)
    return min(c + FEE.get(venue, lambda x: 0.0)(c), 0.9999)


def parse(rows: list, stamp: dt.datetime, games: dict) -> tuple[pl.DataFrame, dict]:
    """The yes prices of one download. games: (home, away) -> [(kickoff, season, week, game_id)]. Full game, one or more touchdowns, before kickoff, with a
    book time no older than OLD minutes. A book with two different prices for one player and game is left out for that player."""
    out, why = [], {"rows": 0, "no game": 0, "started": 0, "no time or old": 0}
    for r in rows:
        if r.get("market_key") not in MARKETS or r.get("bookmaker") not in VENUE or (r.get("period") or "FULL") != "FULL" or r.get("line") not in (None, 0.5) or not r.get("over_price") or not r.get("player"):
            continue
        why["rows"] += 1
        at = dt.datetime.fromisoformat(r["commence_time"].replace("Z", "+00:00")) if r.get("commence_time") else None
        near = [g for g in games.get((TEAMS.get(r.get("home_team")), TEAMS.get(r.get("away_team"))), []) if at and abs(g[0] - at) < dt.timedelta(days=2)]
        if len(near) != 1:
            why["no game"] += 1
            continue
        kick, season, week, game = near[0]
        if stamp >= min(kick, at):
            why["started"] += 1
            continue
        t = r.get("last_update")
        if not t or not dt.timedelta(minutes=-5) <= stamp - dt.datetime.fromisoformat(t.replace("Z", "+00:00")) <= dt.timedelta(minutes=OLD):
            why["no time or old"] += 1
            continue
        v = VENUE[r["bookmaker"]]
        out.append((season, week, game, r["player"], v, 1 / cost(float(r["over_price"]), v), stamp))
    d = pl.DataFrame(out, schema={"season": pl.Int64, "week": pl.Int64, "game_id": pl.Utf8, "player": pl.Utf8, "venue": pl.Utf8, "over": pl.Float64, "moment": pl.Datetime("us", "UTC")}, orient="row").unique(maintain_order=True)
    one = d.group_by("game_id", "player", "venue").len().filter(pl.col("len") == 1).drop("len")
    why["book with two prices for a player"] = d.height - one.height
    return d.join(one, on=["game_id", "player", "venue"], how="semi", maintain_order="left"), why


def offers(q: pl.DataFrame, price_edges: Callable) -> pl.DataFrame:
    """Every price of every download with its price edge; each download is worked out apart."""
    g = q.with_columns(pl.concat_str("game_id", pl.lit("|"), pl.col("moment").dt.epoch("us")).alias("game_id"))
    o, _ = price_edges(g.select(*KEY, "venue", "over"))
    return o.with_columns(pl.from_epoch(pl.col("game_id").str.split("|").list.last().cast(pl.Int64), time_unit="us").dt.replace_time_zone("UTC").cast(pl.Datetime("us", "UTC")).alias("moment"), pl.col("game_id").str.split("|").list.first())


def with_chances(o: pl.DataFrame, saved: list[tuple[dt.datetime, pl.DataFrame]], col: str) -> pl.DataFrame:
    """`p` and `forecast_utc` from the newest forecast that covers the game and was saved before the download."""
    parts = [f.select("game_id", "player_id", pl.col(col).cast(pl.Float64).alias("p")).with_columns(pl.lit(at).cast(pl.Datetime("us", "UTC")).alias("forecast_utc")) for at, f in saved]
    if not parts:
        return o.with_columns(pl.lit(None, dtype=pl.Float64).alias("p"), pl.lit(None, dtype=pl.Datetime("us", "UTC")).alias("forecast_utc"))
    f = pl.concat(parts)
    at = f.select("game_id", "forecast_utc").unique()
    j = o.select("game_id", "moment").unique().join(at, on="game_id", how="inner").filter(pl.col("forecast_utc") < pl.col("moment")).group_by("game_id", "moment").agg(pl.col("forecast_utc").max())
    return o.join(j, on=["game_id", "moment"], how="left", maintain_order="left").join(f, on=["game_id", "player_id", "forecast_utc"], how="left", maintain_order="left")


def bets(o: pl.DataFrame, pick: Callable, rule: str) -> pl.DataFrame:
    """One bet per player and game: the first download where the rule passes, at its largest price edge."""
    good = pick(o.with_columns(pl.concat_str("game_id", pl.lit("|"), pl.col("moment").dt.epoch("us")).alias("_g")).drop("game_id").rename({"_g": "game_id"}).filter(pl.col("p").is_not_null()), rule, "BOTH")
    good = good.with_columns(pl.col("game_id").str.split("|").list.first())
    good = good.filter(pl.col("moment") == pl.col("moment").min().over(KEY))
    return good.select(*KEY, "market", "line", "side", "venue", "moment", "forecast_utc", "be", "n_ind", pl.col("others"), "edge", "next_gap", "p").sort(*KEY)


def later(b: pl.DataFrame, q: pl.DataFrame, kick: dict) -> pl.DataFrame:
    """close_utc and close_value, reported and never judged: the other books' average break-even in the last download of the final hour before kickoff, 30+ minutes
    after the bet, over the bet's break-even, minus 1. The books' cut is in that average, so it flatters every bet by about the cut."""
    by: dict = {}
    for g, p, v, o, t in q.select("game_id", "player_id", "venue", "over", "moment").iter_rows():
        by.setdefault((g, p), []).append((t, v, 1 / o))
    rows = []
    for r in b.iter_rows(named=True):
        end = kick[r["game_id"]]
        x = [v for v in by.get((r["game_id"], r["player_id"]), []) if v[1] != r["venue"] and end - dt.timedelta(minutes=CLOSE_WITHIN) <= v[0] < end and v[0] >= r["moment"] + dt.timedelta(minutes=CLOSE_AFTER)]
        t = max((v[0] for v in x), default=None)
        rows.append((t, float(np.mean([v[2] for v in x if v[0] == t])) / r["be"] - 1 if x else None))
    return pl.concat([b, pl.DataFrame(rows, schema={"close_utc": pl.Datetime("us", "UTC"), "close_value": pl.Float64}, orient="row")], how="horizontal")


def tally(b: pl.DataFrame) -> dict:
    done = b.filter(pl.col("result").is_in(["win", "loss"]))
    out = {"bets": b.height, "settled": done.height, "voids": b.filter(pl.col("result") == "void").height, "open": b.filter(pl.col("result").is_null()).height, "scored": done.filter(pl.col("result") == "win").height,
           "net_usd": round(C.STAKE * float(done["profit"].sum() or 0), 2)}
    if done.height:
        won, week = (done["result"] == "win").to_numpy().astype(float), (done["season"] * 100 + done["week"]).to_numpy()
        acc, roi = C.cluster_t(won - done["be"].to_numpy(), week), C.cluster_t(done["profit"].to_numpy(), week)
        out |= {"weeks": acc["weeks"], "scored_rate": float(won.mean()), "needed": float(done["be"].mean()), "said": float(done["p"].mean()), "accuracy_p": acc["p"], "accuracy_lo": acc["lo"], "accuracy_hi": acc["hi"],
                "roi": roi["roi"], "roi_lo": roi["lo"], "roi_hi": roi["hi"]}
    return out


def verdict(t: dict) -> str:
    """One rule, one test: did the yes picks score more often than their prices needed (one-sided p by whole weeks at 0.05), with a return above zero?"""
    if t["settled"] < C.MIN_BETS or t.get("weeks", 0) < C.MIN_WEEKS:
        return "CAN'T TELL"
    return "PASS" if t["accuracy_p"] <= 0.05 and t["scored_rate"] > t["needed"] and t["roi"] > 0 else "FAIL"
