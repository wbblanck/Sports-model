"""Every pick behind the Agreement page's "Best model pairs by prop type" chart, with its result, for the lists that open when a pair is tapped.

    PYTHONPATH=src:scripts python scripts/pairs_graded.py past AUDIT_DIR TABFM_DIR TD_DIR    2026 weeks 5 to 15 and 2024 and 2025, the chart's own bets, from the folders scripts/model_pairs.py reads:
                                                                                             data/backtests/model_pairs_picks.json (2026) and model_pairs_picks_2024_25.json. Refuses unless every pair adds up to the chart.
    PYTHONPATH=src:scripts python scripts/pairs_graded.py week 2026 16                       a finished week after them: data/live/model_pairs/graded_2026_w16.json
                                                                                             ("Refresh all" runs it once a week, scripts/after_week.py, job pair_picks)

Descriptive: the pairs were chosen on weeks 5 to 15, so those weeks and the later ones are never added together, and nothing is judged here. The 2024 and 2025 prices carry no
times. A later week's picks are the good
prices of the live agreement record (data/live/crowd_forward/bets_2026.csv, its own results) that both models of a pair like, by the forecasts saved before the pick; the ones made
again after the games are named under `rebuilt`. Touchdowns are priced and settled as in scripts/grid_week.py. The props mix uses DraftKings' price of the two hours before the pick. Voids are left out, as on the chart.
"""
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

import crowd_forward as CF
import edge_forward as EF
import edge_td_test as TD
import grid_bets as GB
import grid_week as GW
import model_pairs as MP
import pairs_week as W
from nflbet.audit import core as C
from nflbet.config import ROOT
from nflbet.gamesim import mix_live as ML

PAST = {"2026": ROOT / "data/backtests/model_pairs_picks.json", "2024_25": ROOT / "data/backtests/model_pairs_picks_2024_25.json"}      # one file a column of the chart
LIVE = ROOT / "data/live/model_pairs"
SETTLED = ["win", "loss", "push"]
COLS = ["week", "game_id", "player_id", "player", "prop", "side", "line", "venue", "be", "y", "result", "profit", "pairs"]
WHO = ["game_id", "player_id"]


def chart() -> dict:
    return {m: x["pairs"] for m, x in json.loads(MP.OUT.read_text())["props"].items() if x["pairs"]}


def picks(b: pl.DataFrame, ch: pl.DataFrame, on: list[str], pairs: dict) -> list[dict]:
    """b: settled good prices. One row a bet that a pair of its prop likes, with the pairs that do, counted from 1 as on the chart."""
    b = b.filter(pl.col("result").is_in(SETTLED), pl.col("market").is_in(list(pairs))).sort("game_id", "player", "player_id", "market")
    if not b.height:
        return []
    names = sorted({m for ps in pairs.values() for p in ps for m in p["models"]})
    L = MP.liked(b, ch.filter(pl.col("model").is_in(names)), on, names)
    out = []
    for i, r in enumerate(b.iter_rows(named=True)):
        hit = [k for k, p in enumerate(pairs[r["market"]], 1) if all(L[i, names.index(m)] for m in p["models"])]
        if hit:
            out.append(dict(zip(COLS, [int(r["week"]), r["game_id"], r["player_id"], r["player"] or r["player_id"], r["market"], r["side"], float(r["line"]), r["venue"], round(float(r["be"]), 5),
                                       float(r["y"]), r["result"], round(float(r["profit"]), 6), hit])))
    return out


def td_bets(offers: pl.DataFrame, y: pl.DataFrame) -> pl.DataFrame:
    """The touchdown test's good yes prices with two or more other books, settled."""
    g = TD.pick(offers.filter(pl.col("n_ind") >= 2).with_columns(pl.lit(None, pl.Float64).alias("p")), "All", "PRICE ONLY").drop("p")
    return C.settle(g.with_columns(pl.lit("tds").alias("market"), pl.lit(0.5).alias("line"), pl.lit("over").alias("side")), y)


def names_of(players: pl.DataFrame) -> pl.DataFrame:
    return players.select(pl.col("gsis_id").alias("player_id"), pl.col("display_name").alias("player")).drop_nulls("player_id").unique("player_id")


def body(rows: list[dict], pairs: dict, cols: list[str] = COLS, **more) -> str:
    """One line a pick. The pairs' names go in too: a list made for other pairs must not be shown under these."""
    head = {**more, "chart": {m: [p["models"] for p in ps] for m, ps in pairs.items()}, "cols": cols}
    return json.dumps(head, indent=1, ensure_ascii=False)[:-2] + ',\n "picks": [\n' + ",\n".join(json.dumps([r[c] for c in cols], ensure_ascii=False, allow_nan=False) for r in rows) + "\n ]\n}\n"


def tally(rows: list[dict], prop: str, pair: int) -> dict:
    d = [r for r in rows if r["prop"] == prop and pair in r["pairs"]]
    return {"n": len(d), "W": sum(r["result"] == "win" for r in d), "L": sum(r["result"] == "loss" for r in d), "roi": sum(r["profit"] for r in d) / len(d) if d else 0.0}


def then(games: list[tuple[str, str]], game: str) -> str:
    """A player's team at a game: as recorded for it, else as of his latest game before it that season, and only if that team is in it. games: (game_id, team), in order."""
    season, _, away, home = game.split("_")
    t = next((t for g, t in reversed(games) if g[:4] == season and g[:7] <= game[:7]), "")
    return t if t in (away, home) else ""


def past(audit: Path, tabfm: Path, td: Path) -> int:
    import nflreadpy as nr
    pairs, who = chart(), names_of(nr.load_players())
    TD.HERE = td
    td_ch = pl.concat([d.select(pl.lit(m).alias("model"), *WHO, pl.col("p").cast(pl.Float64).alias("chance")) for m, d in TD.chances().items() if m not in GW.QUICK])
    offers = pl.read_parquet(td / "offers.parquet")
    for key, (u, seasons) in MP.PERIODS.items():
        y, ch = GB.results(seasons), MP.chances(u, audit, tabfm)
        rows = picks(C.settle(MP.good_prices(u, audit, ch), y).join(who, on="player_id", how="left"), ch, MP.ON, {m: p for m, p in pairs.items() if m != "tds"})
        rows += picks(td_bets(offers.filter(pl.col("season").is_in(TD.PERIODS["2026" if key == "2026" else "2024-2025"])), y).join(who, on="player_id", how="left"), td_ch, WHO, {"tds": pairs["tds"]})
        for m, ps in pairs.items():
            for k, p in enumerate(ps, 1):
                t, c = tally(rows, m, k), p[key] or {"n": 0, "W": 0, "L": 0, "roi": 0.0}
                assert (t["n"], t["W"], t["L"]) == (c["n"], c["W"], c["L"]) and abs(t["roi"] - c["roi"]) < 1e-4, f"{key} {m} {p['models']}: {t} is not the chart's {c}"
        if key == "2026":
            PAST[key].write_text(body(rows, pairs, season=2026, weeks=[5, 15]))
        else:                                                      # a player's team then, for his mark: the page only knows this season's
            played = nr.load_player_stats(seasons).select("player_id", "game_id", "team").drop_nulls().sort("game_id")
            rows = [{**r, "team": then(played.filter(pl.col("player_id") == r["player_id"]).select("game_id", "team").rows(), r["game_id"])} for r in rows]
            PAST[key].write_text(body(rows, pairs, [*COLS, "team"], seasons=[2024, 2025]))
        print(f"{key}: {len(rows)} picks, every pair adds up to the chart: {PAST[key].relative_to(ROOT)}")
    return 0


def with_mix(b: pl.DataFrame, ch: pl.DataFrame, q: pl.DataFrame) -> pl.DataFrame:
    """ch and the props mix at each pick's line, from DraftKings' newest price of the two hours up to the pick's moment. No such price, no mix."""
    dk = q.filter(pl.col("venue") == "DraftKings").select(*MP.ON, "t", "over", "under").join(b.select(*MP.ON, "moment"), on=MP.ON).filter(pl.col("t") <= pl.col("moment"), pl.col("t") >= pl.col("moment") - W.FRESH)
    dk = dk.sort("t").unique(MP.ON, keep="last").select(*MP.ON, (pl.col("under") / (pl.col("over") + pl.col("under"))).alias("nv"))
    s = dk.join(ch.filter(pl.col("model") == "game_sim_props"), on=MP.ON).filter(pl.col("market").is_in(list(ML.GROUPS)))
    mix = ML.mix(s["market"].to_numpy(), s["nv"].to_numpy(), s["chance"].to_numpy(), ML.coefs()) if s.height else np.zeros(0)
    return pl.concat([ch, s.select(pl.lit("props mix").alias("model"), *MP.ON, pl.Series("chance", mix, pl.Float64))])


def quick(b: pl.DataFrame, season: int, wk: int) -> tuple[pl.DataFrame, dict, list]:
    """(chances, {prop: the models with a forecast of it that week}, files used): for each pick the saved forecast the agreement record used for it, never a newer one."""
    out, have, used = [], {}, []
    for m in sorted((CF.HOME / f"{season}_w{wk:02d}").glob("manifest_*.json")):
        man, p = json.loads(m.read_text()), m.with_name(m.name.replace("manifest_", "chances_").replace(".json", ".parquet"))
        assert hashlib.sha256(p.read_bytes()).hexdigest() == man["sha256"], f"{p.name} is not the file its manifest describes"
        mine = b.filter(pl.col("forecast_utc") == dt.datetime.fromisoformat(man["saved_utc"]).strftime("%Y-%m-%dT%H:%M:%SZ"))
        named = json.loads((ROOT / man["from"].replace("chances_", "manifest_").replace(".parquet", ".json")).read_text())["models"]
        d = GW.long(pl.read_parquet(p), named)
        for (x,), g in d.group_by("market"):
            have.setdefault(x, set()).update(g["model"])
        d = d.join(mine.select(MP.ON), on=MP.ON, how="semi")
        out.append(d.select("model", *MP.ON, pl.col("p").cast(pl.Float64).alias("chance")))
        used.append(str(m.relative_to(ROOT)))
    ch = pl.concat(out)
    assert ch.join(b.select(MP.ON).unique(), on=MP.ON, how="semi").select(MP.ON).unique().height == b.height, "a pick's forecast file is missing"
    return ch, have, used


def in_time(ch: pl.DataFrame, b: pl.DataFrame, saved: dict) -> pl.DataFrame:
    """ch without the chances of a model whose file was saved after the pick. saved: model -> when its file was saved; the rebuilt ones are not in it, they carry their own label."""
    at = pl.DataFrame({"model": list(saved), "_at": list(saved.values())}, schema={"model": pl.Utf8, "_at": W.UTC})
    j = ch.join(b.select(*MP.ON, "moment"), on=MP.ON, how="inner").join(at, on="model", how="left")
    late = j.filter(pl.col("_at") > pl.col("moment"))
    if late.height:
        print(f"::warning::{late.select(MP.ON).unique().height} picks came before the forecasts of {', '.join(sorted(late['model'].unique()))} were saved, so those models do not count there")
    return j.filter(pl.col("_at").is_null() | (pl.col("_at") <= pl.col("moment"))).select(ch.columns)


def absent(pairs: dict, have: dict) -> dict:
    """{prop: the charted models with no forecast of it for the week}. have: prop -> the models that have one."""
    out = {m: sorted({x for p in ps for x in p["models"]} - have.get(m, set())) for m, ps in pairs.items()}
    return {m: xs for m, xs in out.items() if xs}


def week(season: int, wk: int) -> int:
    import nflreadpy as nr
    if season != 2026 or wk < 16:
        raise SystemExit("weeks 16 to 18 of 2026: earlier weeks are the chart's own")
    if not list((CF.HOME / f"{season}_w{wk:02d}").glob("manifest_*.json")):
        print(f"::warning::week {wk}: no forecasts were saved before the games, so the pairs have no picks")
        return 0
    pairs, sched, players = chart(), CF.schedule(season), nr.load_players()
    games = set(sched.filter(pl.col("week") == wk)["game_id"])
    if left := sorted(games - set(json.loads(CF.CLOSED.read_text()))):
        raise SystemExit(f"the agreement record has not graded {', '.join(left)}")
    b = pl.read_csv(CF.HOME / f"bets_{season}.csv", infer_schema_length=None).filter(pl.col("rule") == "good", pl.col("week") == wk).with_columns(pl.col("moment").str.to_datetime("%Y-%m-%dT%H:%M:%SZ", time_zone="UTC", time_unit="us"))
    assert b["result"].null_count() == 0, "a pick of a finished game has no result"
    ch, have, used = quick(b, season, wk)
    later, rebuilt, more_used = GW.later_chances(season, wk)
    if later is not None:
        for (x,), g in later.group_by("market"):
            have.setdefault(x, set()).update(g["model"])
        saved = {x: dt.datetime.fromisoformat(json.loads((ROOT / f).with_suffix(".json").read_text())["saved_utc"]) for f in more_used for x in pl.read_parquet_schema(ROOT / f) if x not in rebuilt}
        ch = pl.concat([ch, in_time(later.select("model", *MP.ON, pl.col("p").alias("chance")), b, saved)])
    q = EF.prices(season, sched, players, CF.forecasts(season)).filter(pl.col("week") == wk)
    ch = with_mix(b, ch, q)
    for m in ML.GROUPS:
        have.setdefault(m, set()).add("props mix")
    rows = picks(b, ch, MP.ON, {m: p for m, p in pairs.items() if m != "tds"})
    td, made, td_used = GW.td_chances(season, wk)
    if td_used:                                                        # the charted touchdown pairs need none of the later files
        have["tds"] = set(td["model"])
        tq = GW.td_prices(season, wk, sched, players, made)
        if tq.height:
            o, _ = TD.price_edges(tq.drop("t"))
            rows += picks(td_bets(o, GW.touchdown_results(season, players)).join(names_of(players), on="player_id", how="left"), td.rename({"p": "chance"}), WHO, {"tds": pairs["tds"]})
    else:
        print(f"::warning::week {wk}: no touchdown forecast saved model by model, so no touchdown picks; the job runs again at the next refresh")
    out = LIVE / f"graded_{season}_w{wk:02d}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(body(rows, pairs, season=season, weeks=[wk, wk], made_utc=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), td=bool(td_used), rebuilt=rebuilt, absent=absent(pairs, have), **{"from": used + more_used + td_used}))
    print(f"week {wk}: {len(rows)} picks of a charted pair, no forecasts from {absent(pairs, have) or 'none'}: {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["past"] and len(a) == 4:
        sys.exit(past(*map(Path, a[1:])))
    if a[:1] == ["week"] and len(a) == 3:
        sys.exit(week(int(a[1]), int(a[2])))
    print(__doc__)
    sys.exit(2)
