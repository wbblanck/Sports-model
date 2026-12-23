"""Every bet that could have been made on the saved prop prices, with its fair price from the other books and the facts the strategies use
(docs/edge_audit/methodology_v1.md). No result of any 2023-2026 game is read here.

    python scripts/edge_frame.py old | 2026      -> data/cache/edge_audit/offers_<era>.parquet and offers_<era>_wide.parquet (never committed),
                                                 and for 2026 offers_2026_early.parquet: the earliest moment, with the move to the last fair price
"""
from __future__ import annotations

import sys

import polars as pl

from nflbet.audit import core as C, shape as S
from nflbet.config import ROOT
from nflbet.engine.data import nflverse as N, player_week as PW

CACHE = ROOT / "data" / "cache" / "edge_audit"
BOOKS = ("DraftKings", "FanDuel", "BetRivers", "BetMGM", "bet365")     # "books differ" in the old rules: the books they were written on (bet365 stands in for the missing ones in 2023)
NOT_BETTABLE = ("Pinnacle", "BettorEdge")        # Pinnacle takes no US bets; BettorEdge's fee is unknown. Both still count toward a fair price.
SHAPE_SEASONS = (2019, 2022)
MARKETS = ("pass_att", "pass_cmp", "pass_yds", "pass_td", "pass_int", "rush_att", "rush_yds", "rec", "rec_yds", "pass_rush_yds", "rush_rec_yds")


def stats(seasons) -> pl.DataFrame:
    """The repo's own settlement table: one row per player who took an offensive snap or has a stat row; no row means void."""
    PW.POSITIONS = ("QB", "RB", "WR", "TE", "FB", "HB")
    st, sn, pl_ = N.read("player_stats", seasons), N.read("snap_counts", seasons), N.read("players")
    return PW.build(as_played(st, sn, pl_), sn, pl_)[0]


def as_played(st: pl.DataFrame, sn: pl.DataFrame, players: pl.DataFrame) -> pl.DataFrame:
    """A player the stats file lists at another position (Travis Hunter, CB) keeps his stat row when he took offensive snaps at one of ours that week.
    Without this his row is dropped and he is graded zero (docs/edge_audit/amendments.md, version 3)."""
    ids = players.filter(pl.col("pfr_id").is_not_null(), pl.col("gsis_id").is_not_null()).select("pfr_id", pl.col("gsis_id").alias("player_id")).unique("pfr_id", keep="none")
    at = (sn.filter(pl.col("position").is_in(PW.POSITIONS), pl.col("offense_snaps") > 0).join(ids, left_on="pfr_player_id", right_on="pfr_id")
          .select("player_id", pl.col("season").cast(st.schema["season"]), pl.col("week").cast(st.schema["week"]), pl.col("position").alias("_at")).unique(["player_id", "season", "week"], keep="first", maintain_order=True))
    st = st.join(at, on=["player_id", "season", "week"], how="left", maintain_order="left")
    keep = pl.col("position").is_in(PW.POSITIONS)
    return st.with_columns(pl.when(keep.fill_null(False)).then(pl.col("position")).otherwise(pl.coalesce("_at", "position")).alias("position")).drop("_at")


def shapes() -> dict:
    """Fitted on Market Hawk ridge_v1's own 2019-2022 forecasts against what happened."""
    a, b = SHAPE_SEASONS
    y = stats(range(a, b + 1))
    fr = {}
    for m in MARKETS:
        f = pl.read_parquet(ROOT / "data/cache/allmodels_test/mh" / f"{m}.parquet").filter(pl.col("season").is_between(a, b)).select("player_id", "game_id", "ridge_v1").drop_nulls()
        j = f.join(value(y, m), on=["player_id", "game_id"])
        fr[m] = (j["ridge_v1"].to_numpy(), j["y"].to_numpy())
    return S.fit(fr)


COLS = {"pass_att": ["attempts"], "pass_cmp": ["completions"], "pass_yds": ["passing_yards"], "pass_td": ["passing_tds"], "pass_int": ["passing_interceptions"],
        "rush_att": ["carries"], "rush_yds": ["rushing_yards"], "rec": ["receptions"], "rec_yds": ["receiving_yards"],
        "pass_rush_yds": ["passing_yards", "rushing_yards"], "rush_rec_yds": ["rushing_yards", "receiving_yards"]}


def value(pw: pl.DataFrame, market: str) -> pl.DataFrame:
    return pw.select("player_id", "game_id", pl.sum_horizontal([pl.col(c).fill_null(0) for c in COLS[market]]).cast(pl.Float64).alias("y"))


def qb_out(seasons: list[int], inj: pl.DataFrame) -> pl.DataFrame:
    """Team-games whose quarterback of the last four games (half the dropbacks or more) is listed Out or Doubtful: the rule leaves them out (its Amendment 1)."""
    x = N.read("player_stats", seasons).filter(pl.col("season_type") == "REG").group_by("team", "season", "week", "player_id").agg((pl.col("attempts").fill_null(0) + pl.col("sacks_suffered").fill_null(0)).sum().alias("db"))
    out, listed = [], set(inj.filter(pl.col("report_status").is_in(["Out", "Doubtful"])).select("player_id", "season", "week").iter_rows())
    for (team, season), d in x.group_by(["team", "season"]):
        weeks = sorted(d["week"].unique())
        for w in range(2, max(weeks) + 2):
            past = [v for v in weeks if v < w][-4:]
            g = d.filter(pl.col("week").is_in(past)).group_by("player_id").agg(pl.col("db").sum())
            n = g["db"].sum()
            if n and any((p, season, w) in listed for p, v in g.iter_rows() if v >= n / 2):
                out.append((team, season, w))
    return pl.DataFrame(out, schema={"team": pl.Utf8, "season": pl.Int64, "week": pl.Int64}, orient="row")


def absences(first: int, last: int) -> pl.DataFrame:
    """Share of the recent usage freed by teammates listed Out or Doubtful (docs/teammate_absence_preregistration.md): player, season, week, market, q."""
    from nflbet.props import injury_redist as IR, player_proj as M
    seasons = list(range(first - 1, last + 1))
    st = M.stats(seasons)
    mk = [m for m in IR.POOL if m in st.columns]
    su = IR.usage_post(st, mk)
    inj = N.read("injuries").filter(pl.col("season").is_between(first, last)).rename({"gsis_id": "player_id"})
    q = IR.shares(IR.recent(su, mk), inj, mk)
    q = q.with_columns(pl.col("season", "week").cast(pl.Int64)).join(qb_out(seasons, inj), on=["team", "season", "week"], how="anti")
    return q.filter(pl.col("active"), pl.col("season").is_between(first, last)).select("player_id", "season", "week", "market", "q").unique(["player_id", "season", "week", "market"])


def facts(o: pl.DataFrame, q: pl.DataFrame) -> pl.DataFrame:
    """Adds what the strategies ask about: the books' lines, one venue's own fair chance, the projection, the teammate's share."""
    b = q.filter(pl.col("venue").is_in(BOOKS))
    g = b.group_by(C.PROP).agg(pl.col("venue").n_unique().alias("books"), pl.col("line").max().alias("hi"), pl.col("line").min().alias("lo"),
                               pl.col("line").filter(pl.col("venue") == "DraftKings").first().alias("dk_line"),
                               pl.col("line").filter(pl.col("venue") == "FanDuel").first().alias("fd_line"))
    o = o.join(g, on=C.PROP, how="left", maintain_order="left")
    own = pl.col("over") ** -1 / (pl.col("over") ** -1 + pl.col("under") ** -1)
    for v, n in (("DraftKings", "dk"), ("Kalshi", "kalshi"), ("BettorEdge", "bettoredge"), ("ProphetX", "prophetx"), ("Novig", "novig"), ("Pinnacle", "pinnacle")):
        x = q.filter(pl.col("venue") == v).select(*C.PROP, "line", own.alias("_f")).unique([*C.PROP, "line"])
        o = o.join(x, on=[*C.PROP, "line"], how="left", maintain_order="left").with_columns(
            pl.when(pl.col("side") == "over").then(pl.col("_f")).otherwise(1 - pl.col("_f")).alias(f"nv_{n}")).drop("_f")
    b = 1 / pl.col("over")
    x = q.filter(pl.col("venue") == "Pinnacle").select(*C.PROP, "line", b.alias("_a"), (1 / pl.col("under")).alias("_b")).unique([*C.PROP, "line"])
    x = x.with_columns(pl.Series("_f", C.fair_first(x["_a"].to_numpy(), x["_b"].to_numpy())[2] if x.height else [], dtype=pl.Float64)).drop("_a", "_b")
    return o.join(x, on=[*C.PROP, "line"], how="left", maintain_order="left").with_columns(
        pl.when(pl.col("side") == "over").then(pl.col("_f")).otherwise(1 - pl.col("_f")).alias("nvpow_pinnacle")).drop("_f")


def ahead(o: pl.DataFrame, s: pl.DataFrame) -> pl.DataFrame:
    """Minutes from the last quote of the bet's moment to kickoff; empty where prices carry no times."""
    if s["t"].is_null().all():
        return o.with_columns(pl.lit(None, dtype=pl.Float64).alias("minutes_ahead"))
    g = pl.read_parquet("/tmp/gm/schedules.parquet").filter(pl.col("season") == 2026).select("game_id", pl.concat_str("gameday", pl.lit(" "), "gametime").str.to_datetime("%Y-%m-%d %H:%M").dt.replace_time_zone("America/New_York").dt.convert_time_zone("UTC").alias("_k"))
    x = s.group_by(C.PROP).agg(pl.col("t").max().alias("_t")).join(g, on="game_id").with_columns(((pl.col("_k") - pl.col("_t")).dt.total_seconds() / 60).cast(pl.Float64).alias("minutes_ahead"))
    return o.join(x.select(*C.PROP, "minutes_ahead"), on=C.PROP, how="left", maintain_order="left")


def closing(early: pl.DataFrame, q1: pl.DataFrame, q2: pl.DataFrame, move) -> pl.DataFrame:
    """Adds close_fair and clv to the offers of the early moment: the average no-vig chance (all venues, proportional) at the prop's last moment, each venue's
    nearest line moved to the bet's line; clv = close_fair / break-even - 1. Empty unless the last moment is 30+ minutes after the early one."""
    span = q1.group_by(C.PROP).agg(pl.col("t").max().alias("t1")).join(q2.group_by(C.PROP).agg(pl.col("t").max().alias("t2")), on=C.PROP)
    late = {r[:5] for r in span.filter((pl.col("t2") - pl.col("t1")).dt.total_minutes() >= 30).iter_rows()}
    last = {}
    for *k, venue, line, a, b in q2.select(*C.PROP, "venue", "line", "over", "under").iter_rows():
        last.setdefault(tuple(k), {}).setdefault(venue, []).append((line, b / (a + b)))              # 1/a over 1/a + 1/b
    out = []
    for *k, line, side, be in early.select(*C.PROP, "line", "side", "be").iter_rows():
        k, p = tuple(k), None
        if k in late and k in last:
            near = [min(v, key=lambda x: abs(x[0] - line)) for v in last[k].values()]
            near = [x for x in near if abs(x[0] - line) <= max(1.0, 0.25 * line)]
            if near:
                p = sum(f if ln == line else move(k[4], ln, f, line) for ln, f in near) / len(near)
        out.append(None if p is None else (p if side == "over" else 1 - p))
    return early.with_columns(pl.Series("close_fair", out, dtype=pl.Float64)).with_columns((pl.col("close_fair") / pl.col("be") - 1).alias("clv"))


def main() -> int:
    era = sys.argv[1]
    a, z = (2023, 2025) if era == "old" else (2026, 2026)
    q = pl.read_parquet(CACHE / "quotes.parquet").filter(pl.col("season").is_between(a, z), pl.col("market").is_in(MARKETS)).sort(*C.PROP, "venue", "line", "over")
    sh = shapes()
    print("spread (negative binomial size) of the counts, lowest and highest level:", {m: (round(float(s.size.min()), 1), round(float(s.size.max()), 1)) for m, s in sh.items() if s.size is not None})
    move = lambda m, l0, p0, l1: sh[m].move(l0, p0, l1)  # noqa: E731
    proj = pl.concat([pl.read_parquet(CACHE / "sims" / f"proj_{y}.parquet") for y in range(a, z + 1)]).unique(["season", "week", "player_id", "market"])
    ab = absences(a, z)
    for name, lo, hi in (("", 0.35, 0.65), ("_wide", 0.10, 0.90), *([("_early", 0.35, 0.65)] if era == "2026" else [])):
        s = C.screen(q, lo, hi)
        if era == "2026":
            full, s = s, C.one_moment(s, first=name == "_early")
        o = ahead(facts(C.offers(s, move), s), s)
        if name == "_early":
            o = closing(o, s, C.one_moment(full), move)
        cast = lambda d: d.with_columns(pl.col("season", "week").cast(pl.Int64))  # noqa: E731
        o = cast(o).join(cast(proj), on=["season", "week", "player_id", "market"], how="left", maintain_order="left")
        o = o.join(cast(ab), on=["season", "week", "player_id", "market"], how="left", maintain_order="left").with_columns(pl.col("q").fill_null(0.0))
        o = o.with_columns((~pl.col("venue").is_in(NOT_BETTABLE)).alias("bettable"))
        if name == "_wide":                                              # only lines a near-even screen leaves out
            o = o.filter(~pl.col("fair_x").is_between(0.35, 0.65) | pl.col("fair_x").is_null())
        o.write_parquet(CACHE / f"offers_{era}{name}.parquet")
        two = o.filter(pl.col("n_ind") >= 1, pl.col("bettable"))
        print(era, name or "main", "offers", o.height, "| props", o.select(C.PROP).unique().height, "| props with another book on the same line", two.select(C.PROP).unique().height,
              "| with a price edge above 0:", two.filter(pl.col("edge") > 0).select(C.PROP).unique().height, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
