"""The paper record of the audit's three prop rules on new games (docs/edge_forward_rules.md): when a bet is made, its closing price and its judgement.
Pure functions: no files, no network. Prices are decimal, chances are of the over unless a side is named."""
from __future__ import annotations

import datetime as dt

import numpy as np
import polars as pl

from nflbet.audit import core as C

WINDOW = 15                                       # minutes: quotes of one moment
CLOSE_WITHIN, CLOSE_AFTER = 60, 30                # a close is seen in the last 60 minutes before kickoff and 30+ minutes after the bet
NOT_BETTABLE = ("Pinnacle", "BettorEdge")
FAIR4 = [f"fair_{m}" for m in C.METHODS]
P_OF = {"F1": "p_average", "F2": "p_average", "F4": "p_tprops1"}
fair = pl.mean_horizontal(FAIR4)
RULES = {                                          # besides these, every rule needs both edges above zero (core.pick, group BOTH)
    "F1": pl.col("n_ind") >= 2,
    "F2": (pl.col("n_ind") >= 1) & (pl.col("side") == "under"),
    "F4": (pl.col("n_ind") >= 2) & (pl.col("next_gap") >= 0.05) & (fair / pl.col("be") - 1 >= 0.03) & (pl.col("p") / pl.col("be") - 1 >= 0.03),
}
KEY = ["game_id", "player_id", "market"]


def moments(q: pl.DataFrame) -> pl.DataFrame:
    """q: stamped two-sided quotes (core.PROP, venue, line, over, under, t). Every time a price of a prop arrived is a moment; it holds each venue's newest
    quote per line of the last 15 minutes. Moments without two venues on one line are left out. Adds `moment`."""
    out = []
    for _, d in C.screen(q).group_by(C.PROP):
        d = d.sort("t", maintain_order=True)
        t = d["t"].dt.epoch("s").to_numpy()
        line, venue = d["line"].to_list(), d["venue"].to_list()
        for i in np.flatnonzero(np.r_[t[1:] != t[:-1], True]):
            j = int(np.searchsorted(t, t[i] - 60 * WINDOW))
            if len(set(zip(line[j:i + 1], venue[j:i + 1]))) > len(set(line[j:i + 1])):
                w = d[j:int(i) + 1].unique(["venue", "line"], keep="last", maintain_order=True)
                out.append(w.with_columns(pl.lit(d["t"][int(i)]).alias("moment")))
    return pl.concat(out) if out else C.screen(q).with_columns(pl.col("t").alias("moment")).clear()


def offers(m: pl.DataFrame) -> pl.DataFrame:
    """core.offers for every moment apart."""
    g = m.with_columns(pl.concat_str("game_id", pl.lit("|"), pl.col("moment").dt.epoch("s")).alias("game_id"))
    o = C.offers(g.drop("moment"))
    return o.with_columns(pl.from_epoch(pl.col("game_id").str.split("|").list.last().cast(pl.Int64), time_unit="s").dt.replace_time_zone("UTC").cast(pl.Datetime("us", "UTC")).alias("moment"),
                          pl.col("game_id").str.split("|").list.first())


def with_chances(o: pl.DataFrame, saved: list[tuple[dt.datetime, pl.DataFrame]]) -> pl.DataFrame:
    """The chances of the newest forecast of the game saved before the moment. saved: (time saved, table with game_id, player_id, market, line, p_average, p_tprops1)."""
    cols = ["p_average", "p_tprops1"]
    parts = [f.select(*KEY, "line", *[pl.col(c).cast(pl.Float64) for c in cols]).with_columns(pl.lit(at).cast(pl.Datetime("us", "UTC")).alias("forecast_utc")) for at, f in saved]
    if not parts:
        return o.with_columns(*[pl.lit(None, dtype=pl.Float64).alias(c) for c in cols], pl.lit(None, dtype=pl.Datetime("us", "UTC")).alias("forecast_utc"))
    f = pl.concat(parts)
    games = f.select("game_id", "forecast_utc").unique().sort("forecast_utc")
    o = o.sort("moment").join_asof(games.rename({"forecast_utc": "_at"}).with_columns(pl.col("_at").alias("forecast_utc")).sort("_at"), left_on="moment", right_on="_at", by="game_id", strategy="backward", allow_exact_matches=False)
    o = o.drop("_at", strict=False).join(f, on=[*KEY, "line", "forecast_utc"], how="left", maintain_order="left")
    return o.with_columns([pl.when(pl.col("side") == "under").then(1 - pl.col(c)).otherwise(pl.col(c)).alias(c) for c in cols])


def bets(o: pl.DataFrame) -> pl.DataFrame:
    """The paper bets: per rule, player, stat and game the first moment with a side that passes, at the largest price edge of that moment."""
    o, out = o.filter(~pl.col("venue").is_in(NOT_BETTABLE)), []
    for name, rule in RULES.items():
        d = o.with_columns(pl.col(P_OF[name]).alias("p")).filter(pl.col("p").is_not_null()).filter(rule, pl.col("edge") > 0, pl.col("p") > pl.col("be"))
        d = d.filter(pl.col("moment") == pl.col("moment").min().over(C.PROP))
        out.append(C.pick(d, "BOTH").with_columns(pl.lit(name).alias("rule")))
    keep = ["rule", *C.PROP, "line", "side", "venue", "moment", "forecast_utc", "be", "n_ind", *FAIR4, "edge", "next_gap", "p"]
    return pl.concat(out).select(keep).sort("season", "week", "game_id", "player_id", "market", "rule")


def closing(b: pl.DataFrame, q: pl.DataFrame, kick: dict, move) -> pl.DataFrame:
    """Adds close_<method>, close_books, close_utc and clv, the judged closing value: only venues other than the bet's own. The close is the last quote of the final 60
    minutes before kickoff, 30+ minutes after the bet, with every venue's quotes of the 15 minutes up to it: each venue's nearest line (within 1 or 25% of the bet's
    line), moved to the bet's line by `move(market, line0, p0, line1)`, averaged. clv = that chance of the bet's side (mean of the four house-cut methods) over the
    break-even chance, minus 1. clv_all (the bet's own venue counted too) and clv_pinnacle (Pinnacle alone) are only reported."""
    q = C.screen(q)
    F = C.fair_first(1 / q["over"].to_numpy(), 1 / q["under"].to_numpy()) if q.height else np.zeros((4, 0))
    by: dict = {}
    for i, r in enumerate(q.select(*KEY, "venue", "line", "t").iter_rows()):
        by.setdefault(r[:3], []).append((r[5], r[3], r[4], F[:, i]))

    def close(r: dict, wanted) -> tuple | None:
        end = kick[r["game_id"]]
        x = [v for v in by.get((r["game_id"], r["player_id"], r["market"]), []) if wanted(v[1])
             and end - dt.timedelta(minutes=CLOSE_WITHIN) <= v[0] < end and v[0] >= r["moment"] + dt.timedelta(minutes=CLOSE_AFTER)]
        if not x:
            return None
        last, got = max(v[0] for v in x), {}
        for _, venue, line, f in sorted((v for v in x if v[0] >= last - dt.timedelta(minutes=WINDOW)), key=lambda v: v[0]):
            d = abs(line - r["line"])
            if d <= max(1.0, 0.25 * r["line"]) and (venue not in got or d <= got[venue][0]):      # nearest line; the newest of equals
                got[venue] = (d, line, f)
        if not got:
            return None
        p = np.mean([[fm if line == r["line"] else move(r["market"], line, float(fm), r["line"]) for fm in f] for _, line, f in got.values()], axis=0)
        return [float(v if r["side"] == "over" else 1 - v) for v in p], len(got), last

    rows = []
    for r in b.iter_rows(named=True):
        c, *more = (close(r, w) for w in (lambda v: v != r["venue"], lambda v: True, lambda v: v == "Pinnacle"))  # noqa: B023
        rows.append((*(c[0] if c else [None] * 4), c[1] if c else 0, c[2] if c else None, *[np.mean(m[0]) / r["be"] - 1 if m else None for m in more]))
    names = [f"close_{m}" for m in C.METHODS]
    c = pl.DataFrame(rows, schema={**{n: pl.Float64 for n in names}, "close_books": pl.Int64, "close_utc": pl.Datetime("us", "UTC"), "clv_all": pl.Float64, "clv_pinnacle": pl.Float64}, orient="row")
    return pl.concat([b, c], how="horizontal").with_columns((pl.mean_horizontal(names) / pl.col("be") - 1).alias("clv"))


class Moves:
    """nflbet.audit.shape's line mover from a saved table (chance of the over by level and line), so a run needs no history."""

    def __init__(self, z):
        self.t = {m: (np.log(z[f"{m}|grid"]), z[f"{m}|lines"], z[f"{m}|over"].astype(float)) for m in {k.split("|")[0] for k in z.files}}

    def __call__(self, market: str, line0: float, p0: float, line1: float) -> float:
        g, lines, over = self.t[market]
        at = lambda x: over[int(np.argmin(np.abs(lines - x)))]  # noqa: E731
        return float(np.interp(np.interp(p0, at(line0), g), g, at(line1)))


def tally(b: pl.DataFrame) -> dict:
    """What one rule's settled bets show: closing-line value and return, by week."""
    done = b.filter(pl.col("result").is_in(["win", "loss", "push"]))
    week = lambda d: (d["season"] * 100 + d["week"]).to_numpy()  # noqa: E731
    out = {"bets": b.height, "settled": done.height, "voids": b.filter(pl.col("result") == "void").height, "open": b.filter(pl.col("result").is_null()).height,
           "wins": done.filter(pl.col("result") == "win").height, "losses": done.filter(pl.col("result") == "loss").height, "net_usd": round(C.STAKE * float(done["profit"].sum() or 0), 2)}
    c = done.filter(pl.col("clv").is_not_null())
    out["with_close"], out["close_weeks"] = c.height, len(np.unique(week(c)))
    for name, d, col in (("clv", c, "clv"), ("roi", done, "profit"), *((k, done.filter(pl.col(k).is_not_null()), k) for k in ("clv_all", "clv_pinnacle") if k in done.columns)):
        if d.height:
            out[name] = {("mean" if k == "roi" else k): v for k, v in C.cluster_t(d[col].to_numpy(), week(d)).items()}
    return out


def verdict(t: dict) -> dict:
    """The one judgement, after the last game. t: rule -> tally. Holm over the rules on closing-line value, one-sided; a pass also needs a return above zero.
    Under 100 bets with a close or 10 weeks: can't tell (such a rule still counts in Holm, with p = 1)."""
    enough = {r: x["with_close"] >= C.MIN_BETS and x["close_weeks"] >= C.MIN_WEEKS for r, x in t.items()}
    h = C.holm({r: x["clv"]["p"] if enough[r] else 1.0 for r, x in t.items()})
    return {r: {"holm": h[r], "verdict": "CAN'T TELL" if not enough[r] else "PASS" if h[r] <= 0.05 and x["roi"]["mean"] > 0 else "FAIL"} for r, x in t.items()}
