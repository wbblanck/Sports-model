"""The coming games' props that match a pair on the Agreement page's "Best model pairs by prop type" chart, at the newest saved prices.

    PYTHONPATH=src:scripts python scripts/pairs_week.py 2026        writes data/live/model_pairs/now_2026.json (part of "Refresh all", stage 3)

A list to look at (Will, 2026-12-31), made again from saved files at every run. It keeps no record, grades nothing and places nothing.
A prop matches when, at the newest prices of its game, it has a good price by the chart's own rule (scripts/model_pairs.py) and both models of a charted pair
give the side a better chance than that price needs. Prop prices over two hours older (touchdowns: one hour) than their game's newest are left out: that line may be gone.
Games that have started, and players listed out, are left out. Touchdown prices are the ones the live touchdown record reads (docs/td_forward_rules.md): data/live/parlay_td/ only,
while the chart's past touchdown bets also used exchange quotes.
"""
import datetime as dt
import gzip
import json
import sys

import numpy as np
import polars as pl

import crowd_forward as CF
import edge_forward as EF
import edge_td_test as TD
import grid_week as GW
import model_pairs as MP
import td_forward as TDR
from nflbet.audit import core as C
from nflbet.audit import forward as FW
from nflbet.config import ROOT
from nflbet.gamesim import mix_live as ML
from nflbet.sources import injuries as INJ

OUT = ROOT / "data/live/model_pairs"
SAME_PULL = dt.timedelta(minutes=60)                                 # one download reaches the books over some minutes
FRESH = dt.timedelta(hours=2)                                        # a prop's price counts this long after it was read, if nothing read since differs
GONE = ("Out", "Injured Reserve", "Suspension", "Physically Unable to Perform", "Non-Football Injury")
UTC = pl.Datetime("us", "UTC")


def newest(q: pl.DataFrame, within: dt.timedelta) -> pl.DataFrame:
    """Each game's newest prices only: those read within that time of the last one."""
    return q.filter(pl.col("t") >= pl.col("t").max().over("game_id") - within)


def prop_prices(q: pl.DataFrame) -> pl.DataFrame:
    """The good prices now, by the live record's code: two or more other venues, better than fair under all four methods, a venue one can bet at. Each line is read at its newest
    moment with enough venues to tell, since a download can reach only some of them. If one of those venues has changed its price since, the line is left out: nobody can tell."""
    q = newest(q, FRESH)
    m = FW.moments(q)
    if not m.height:
        return m
    line = [*C.PROP, "line"]
    m = m.filter(pl.len().over(*line, "moment") >= 3)
    m = m.filter(pl.col("moment") == pl.col("moment").max().over(line))
    last = q.sort("t").unique([*line, "venue"], keep="last").select(*line, "venue", pl.col("over").alias("_o"), pl.col("under").alias("_u"))
    same = ((pl.col("over") - pl.col("_o")).abs() < 1e-6) & ((pl.col("under") - pl.col("_u")).abs() < 1e-6)
    m = m.join(last, on=[*line, "venue"], how="left").filter(same.all().over(line)).drop("_o", "_u")
    if not m.height:
        return m
    o = FW.offers(m).filter(~pl.col("venue").is_in(FW.NOT_BETTABLE), pl.col("n_ind") >= 2, pl.col("edge") > 0)
    return C.pick(o.with_columns(pl.lit(None, pl.Float64).alias("p")), "PRICE ONLY").drop("p", "m_edge", strict=False)


def td_prices(q: pl.DataFrame) -> pl.DataFrame:
    """The good yes prices of the newest download, by the touchdown test's rule with two or more other books."""
    d = newest(q, SAME_PULL)
    at = d.group_by("game_id", "player_id").agg(pl.col("t").max().alias("moment"))
    o, _ = TD.price_edges(d.sort("t").unique(["game_id", "player_id", "venue"], keep="last").drop("t"))
    g = TD.pick(o.filter(pl.col("n_ind") >= 2).with_columns(pl.lit(None, pl.Float64).alias("p")), "All", "PRICE ONLY").drop("p", "m_edge", strict=False)
    return g.join(at, on=["game_id", "player_id"], how="left")


def with_mix(ch: pl.DataFrame, q: pl.DataFrame) -> pl.DataFrame:
    """ch and the props mix where DraftKings has the line now, as scripts/model_pairs.py makes it. ch: model, ON, chance of the over."""
    dk = newest(q, FRESH).filter(pl.col("venue") == "DraftKings").sort("t").unique(MP.ON, keep="last").select(*MP.ON, (pl.col("under") / (pl.col("over") + pl.col("under"))).alias("nv"))
    s = dk.join(ch.filter(pl.col("model") == "game_sim_props"), on=MP.ON).filter(pl.col("market").is_in(list(ML.GROUPS)))
    mix = ML.mix(s["market"].to_numpy(), s["nv"].to_numpy(), s["chance"].to_numpy(), ML.coefs()) if s.height else np.zeros(0)
    return pl.concat([ch, s.select(pl.lit("props mix").alias("model"), *MP.ON, pl.Series("chance", mix, pl.Float64))])


def matches(b: pl.DataFrame, ch: pl.DataFrame, on: list[str], pairs: dict) -> list[dict]:
    """One row a good price that both models of one or more charted pairs like. pairs: prop -> its charted pairs; `pairs` in a row counts them from 1, as the chart does."""
    names, out = sorted({m for ps in pairs.values() for p in ps for m in p["models"]}), []
    if not b.height:
        return out
    L = MP.liked(b, ch.filter(pl.col("model").is_in(names)), on, names)
    for i, r in enumerate(b.iter_rows(named=True)):
        hit = [k for k, p in enumerate(pairs.get(r["market"], []), 1) if all(L[i, names.index(m)] for m in p["models"])]
        if hit:
            out.append({"prop": r["market"], "game_id": r["game_id"], "player_id": r["player_id"], "side": r["side"], "line": r["line"], "venue": r["venue"], "be": round(r["be"], 5),
                        "others": int(r["n_ind"]), "prices_utc": r["moment"].isoformat(timespec="seconds"), "pairs": hit})
    return out


def statuses() -> dict[str, str]:
    """player_id -> what ESPN's newest saved list calls a player who is not simply active."""
    f = sorted((ROOT / "data/live/injuries").glob("*.json.gz"))[-1]
    d = INJ.parse(json.loads(gzip.open(f, "rt").read())).join(INJ.espn_ids(), on="espn_id", how="inner")
    return {p: s for p, s in d.select("player_id", "status").iter_rows() if s and s != "Active"}


def main(season: int) -> int:
    import nflreadpy as nr
    if season != 2026:
        raise SystemExit("only 2026: the price readers read that season")
    now, sched, players, kick = dt.datetime.now(dt.timezone.utc), CF.schedule(season), nr.load_players(), CF.kickoffs(season)
    chart = {m: x["pairs"] for m, x in json.loads(MP.OUT.read_text())["props"].items()}
    weeks = dict(sched.select("game_id", "week").iter_rows())
    ahead = [g for g, k in kick.items() if k > now]
    wk = min((weeks[g] for g in ahead), default=None)                 # the active week: the first with a game still to come
    have = wk and list(CF.HOME.glob(f"{season}_w{wk:02d}/manifest_*.json"))
    out = {"season": season, "week": wk, "made_utc": now.isoformat(timespec="seconds"), "forecasts": bool(have), "no_forecasts": [], "priced": {}, "sides": []}
    if have:
        games = [g for g in ahead if weeks[g] == wk]
        (ch, _), _, _ = GW.saved_chances(season, wk)
        later, _, _ = GW.later_chances(season, wk)
        ch = pl.concat([ch.select("model", *MP.ON, pl.col("p").cast(pl.Float64).alias("chance"))] + ([later.select("model", *MP.ON, pl.col("p").alias("chance"))] if later is not None else []))
        q = EF.prices(season, sched, players, CF.forecasts(season)).filter(pl.col("game_id").is_in(games), pl.col("market") != "tds")
        out["priced"] = {m: t.isoformat(timespec="seconds") for m, t in sorted(q.group_by("market").agg(pl.col("t").max()).iter_rows())}
        sides = matches(prop_prices(q), with_mix(ch, q), MP.ON, chart)
        books, _ = TDR.downloads(season, sched, players, TDR.forecasts(season))
        books = books.rename({"moment": "t"}).filter(pl.col("game_id").is_in(games)).select("season", "week", "game_id", "player_id", "venue", pl.col("over").cast(pl.Float64), pl.col("t").cast(UTC))
        if books.height:
            out["priced"]["tds"] = books["t"].max().isoformat(timespec="seconds")
            td, _, _ = GW.td_chances(season, wk)                      # empty when the week's touchdown forecasts were saved without each model's own
            more = [d.filter(pl.col("market") == "tds", pl.col("line") == 0.5).select("model", "game_id", "player_id", pl.col("p").alias("chance")) for d in (later,) if d is not None]
            if td.height:
                td = pl.concat([td.select("model", "game_id", "player_id", pl.col("p").alias("chance")), *more]).unique(["model", "game_id", "player_id"], keep="first", maintain_order=True)
                sides += matches(td_prices(books), td, ["game_id", "player_id"], chart)
            else:
                out["no_forecasts"].append("tds")
        name, hurt = dict(players.select("gsis_id", "display_name").iter_rows()), statuses()
        out["left_out"] = sorted(name[s["player_id"]] for s in sides if hurt.get(s["player_id"]) in GONE)
        out["sides"] = sorted(({**s, "player": name[s["player_id"]], "status": hurt.get(s["player_id"]), "kickoff": kick[s["game_id"]].isoformat(timespec="seconds")} for s in sides if hurt.get(s["player_id"]) not in GONE),
                              key=lambda s: (s["prop"], s["kickoff"], s["game_id"], -len(s["pairs"]), s["player"]))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"now_{season}.json").write_text(json.dumps(out, indent=1) + "\n")
    print(f"week {wk}: {len(out['sides'])} props match a charted pair", {m: sum(s["prop"] == m for s in out["sides"]) for m in chart}, "newest prices", out["priced"], "left out", out.get("left_out"))
    return 0


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1])))
