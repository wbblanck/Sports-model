"""One week of the dashboard's "Every model, every prop" chart, scored the way the edge audit scored weeks 5-15. Descriptive: it judges nothing and picks nothing.

The bets are the audit's own (scripts/edge_run.py, "All props", both conditions and model only), taken by its own code from:
  * prices: every stamped two-sided price the trackers saved for the week, after the week's forecasts were made and before kickoff, at the audit's one moment per prop;
  * chances: each model's chance at each line, saved before the games for the agreement record (data/live/crowd_forward/), rounded there to a tenth of a point;
  * the slow models, which that record leaves out: data/live/model_forecasts/<week>/slow_by_model.parquet, saved before the games. Week 16's was not; its file is
    named _rebuilt_after_games (made later, from the inputs saved before the games) and the chart marks those models' week 16. TabFM: tabfm_by_line.parquet.
  * mixed with the market: the audit's committed weights for 2026, fitted on earlier seasons.
Models whose chances were not saved for the week have no row for that prop.

Anytime touchdown is yes bets only and stays out of All props, as in the audit's touchdown test (scripts/edge_td_test.py, whose price and pick code this uses):
  * chances: each model's own, made before the games (data/live/td_forward/.../by_model_*), checked to give back the saved average;
  * prices: the yes prices saved after the forecast and before kickoff (data/live/parlay_td/ and the exchange quotes), one moment per player.

    python scripts/grid_week.py check <dir>    weeks 5-15 again from the audit's saved files (offers_2026, chances_2026, chances_2026_part2, quotes), compared with the committed
                                               tables (2026-12-30: offers identical; 4 of 2,811 cells differ by one bet, all model only and mixed: one bet in each
                                               sits within a ten-millionth of break-even, and the mixing weights are read back at six decimals)
    python scripts/grid_week.py 2026 16        writes data/live/model_grid/2026_w16.json

"Refresh all" runs it for each finished week (scripts/after_week.py, job model_grid). Without forecasts saved before the games it writes nothing; without
touchdown forecasts by model it leaves touchdowns out and says so, and the job runs again at the next refresh.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
import edge_forward as FWD  # noqa: E402
import edge_frame as FR  # noqa: E402
import edge_run as ER  # noqa: E402
import edge_td_test as TD  # noqa: E402
import line_plus_model as L  # noqa: E402
import td_forward as TDR  # noqa: E402
from nflbet.audit import core as C  # noqa: E402
from nflbet.audit import crowd as K  # noqa: E402
from nflbet.config import ROOT  # noqa: E402

AUDIT, OUT = ROOT / "data" / "backtests" / "edge_audit", ROOT / "data" / "live" / "model_grid"
GROUPS = {"BOTH": "both", "MODEL ONLY": "model"}
QUICK = ["average of every model", "average of the 42 models"]                             # rebuilt here
SLOW = ["T-props-1", "T-props-2", "TabICLv2", "tabpfn_v2", "tft_v1", "c1", "c2", "c3", "c6", "r_tft", "r_lgbm_tft"]     # the audit kept these out of them
# the files beside the agreement record that carry the rest, and whether each was made after the games
LATER_FILES = {"slow_by_model": False, "slow_by_model_rebuilt_after_games": True, "tabfm_by_line": False}
AGREE = {"A-1.0, B-1.1 and T-props-2 all": "T-props-2"}                                     # a row built from one of them: rebuilt when its part was


def offers(q: pl.DataFrame) -> pl.DataFrame:
    """scripts/edge_frame.py's steps for 2026, without the columns only the old rules read (their projections and line mover need local caches)."""
    s = C.one_moment(C.screen(q.filter(pl.col("market").is_in(FR.MARKETS)).sort(*C.PROP, "venue", "line", "over")))
    o = C.offers(s)
    own = pl.col("over") ** -1 / (pl.col("over") ** -1 + pl.col("under") ** -1)
    x = s.filter(pl.col("venue") == "DraftKings").select(*C.PROP, "line", own.alias("_f")).unique([*C.PROP, "line"])
    o = o.join(x, on=[*C.PROP, "line"], how="left", maintain_order="left").with_columns(pl.when(pl.col("side") == "over").then(pl.col("_f")).otherwise(1 - pl.col("_f")).alias("nv_dk")).drop("_f")
    return o.with_columns(pl.col("season", "week").cast(pl.Int64), (~pl.col("venue").is_in(FR.NOT_BETTABLE)).alias("bettable"))


def weights() -> dict:
    out = {}
    for part2, v in ((False, "v3"), (True, "v3bp2")):
        out[part2] = {(m, int(s)): np.array([a, w]) for m, s, a, w in pl.read_csv(AUDIT / f"{v}_2026_weights.csv").iter_rows()}
    return out


def results(season: int) -> pl.DataFrame:
    """What happened, as the audit settled it: a row per player who took an offensive snap or has a stat row."""
    import nflreadpy as nr

    from nflbet.engine.data import player_week as PW
    PW.POSITIONS = ("QB", "RB", "WR", "TE", "FB", "HB")
    st, sn, players = nr.load_player_stats([season]), nr.load_snap_counts([season]), nr.load_players()
    pw = PW.build(FR.as_played(st, sn, players), sn, players)[0]
    return pl.concat([FR.value(pw, m).with_columns(pl.lit(m).alias("market")) for m in FR.MARKETS])


KEY = ["game_id", "player_id", "market", "line", "side"]


def made_rows(b: pl.DataFrame, group: str, version: str, model: str) -> pl.DataFrame:
    return b.select(pl.lit(group).alias("group"), pl.lit(version).alias("version"), pl.lit(model).alias("model"), "season", "week", *KEY, "result", *[c for c in ("profit",) if c in b.columns])


def packed(x: pl.DataFrame, names: dict) -> tuple[pl.DataFrame, pl.DataFrame]:
    """(bets, models) from made_rows: each different bet once, newest week first, and each model's bets as bits in that order."""
    order = ["season", "week", "player", "market", "line", "side"]
    x = x.with_columns(pl.col("player_id").replace_strict(names, default=pl.col("player_id"), return_dtype=pl.String).alias("player"))
    bets = x.select(*order, *KEY[:2], "result").unique(KEY, maintain_order=True)
    bets = bets.sort(*order, "game_id", descending=[True, True, False, False, False, False, False]).with_row_index("i")
    assert x.select(*KEY, "result").unique().height == bets.height, "a bet has two results"
    who = ["group", "version", "model"]
    x = x.join(bets.select(*KEY, "i"), on=KEY, how="left")
    assert x.select(*who, "i").unique().height == x.height, "a model made the same bet twice, which one bit cannot hold"
    models = []
    for key, d in x.sort(who).group_by(who, maintain_order=True):
        bit = np.zeros(bets.height, dtype=np.uint8)
        bit[d["i"].to_numpy()] = 1
        models.append((*key, np.packbits(bit, bitorder="little").tobytes()))
    return bets.select(*order, "result"), pl.DataFrame(models, schema=[*who, "bits"], orient="row")


def save_bets(rows: list, players: pl.DataFrame, stem: Path) -> None:
    """<stem>_bets.parquet and <stem>_models.parquet: the bets behind each square. No price is kept."""
    names = dict(players.filter(pl.col("gsis_id").is_not_null()).select("gsis_id", "display_name").iter_rows())
    bets, models = packed(pl.concat(rows), names)
    stem.parent.mkdir(parents=True, exist_ok=True)
    bets.write_parquet(stem.with_name(stem.name + "_bets.parquet"), compression="zstd", compression_level=19)
    models.write_parquet(stem.with_name(stem.name + "_models.parquet"), compression="zstd", compression_level=19)


def score(where: Path, y: pl.DataFrame, rows: list) -> dict:
    """{(group, version): {model: {prop: [bets, wins, losses, units]}}} from the offers and chances in `where`. Every offer's game must have its results in y.
    Each model's settled bets are added to `rows`."""
    w, out = weights(), {(g, v): {} for g in GROUPS.values() for v in ("own", "mixed")}
    runs = [(where, False, w[False], None), (where, True, w[True], None)]
    if (where / "tabfm").is_dir():                                     # TabFM was tested on its own, with its own weights
        t = pl.read_csv(ROOT / "data/backtests/props_tabfm_price/tabfmp2_2026_weights.csv")
        runs.append((where / "tabfm", True, {(m, int(s)): np.array([a, b]) for m, s, a, b in t.iter_rows()}, "TabFM"))
    for cache, part2, wts, only in runs:
        ER.CACHE = cache
        u = ER.Universe("2026", part2)
        for version in ("own", "mixed"):
            if version == "mixed":
                u.names = ER.blend(u, wts)
            for _, n, g, b in ER.bets(u, ("All props",)):
                if g not in GROUPS or n == "-" or (only and n.removesuffix(ER.BLEND) != only):
                    continue
                d = C.settle(b, y).filter(pl.col("result") != "void")
                if not d.height:
                    continue
                cells = d.group_by("market").agg(pl.len().alias("n"), (pl.col("result") == "win").sum().alias("w"), (pl.col("result") == "loss").sum().alias("l"), pl.col("profit").sum().alias("u"))
                rows.append(made_rows(d, GROUPS[g], version, n.removesuffix(ER.BLEND)))
                by = {m: [k, won, lost, units] for m, k, won, lost, units in cells.iter_rows()}
                by["all"] = [d.height, int((d["result"] == "win").sum()), int((d["result"] == "loss").sum()), float(d["profit"].sum())]
                out[(GROUPS[g], version)][n.removesuffix(ER.BLEND)] = by
    return out


def long(chances: pl.DataFrame, named: dict) -> pl.DataFrame:
    """The saved agreement file (a column a model, thousandths) as the audit's table (a row a model and line). On a line where every model was below 25% or above
    75% only the side was stored: each model named for that stat then gets the 25% or 75% mark itself, which likes the same side at any screened price."""
    ms = [c for c in chances.columns if c not in (*K.KEY, "models", "every")]
    d = chances.filter(pl.col("every").is_null()).unpivot(on=ms, index=K.KEY, variable_name="model", value_name="p").drop_nulls("p").with_columns(pl.col("p").cast(pl.Float64) / K.SCALE)
    who = pl.DataFrame([(m, x) for m, xs in named.items() for x in xs], schema=["market", "model"], orient="row")
    far = chances.filter(pl.col("every").is_not_null()).join(who, on="market").with_columns(pl.when(pl.col("every") == "under").then(K.FAR[0] - 1e-4).otherwise(K.FAR[1] + 1e-4).alias("p"))
    return pl.concat([d, far.select(d.columns)])


def averages(d: pl.DataFrame) -> pl.DataFrame:
    """scripts/edge_chances.py's two plain averages on the log-odds scale."""
    cols = ["model", "market", "game_id", "player_id", "line", "p"]
    d = d.select(cols)
    x = d.with_columns(pl.col("p").clip(L.CLIP, 1 - L.CLIP).alias("q")).with_columns((pl.col("q") / (1 - pl.col("q"))).log().alias("z"))
    for name, who, least in ((L.BUNDLE, L.MODELS, 20), ("average of every model", d["model"].unique().to_list(), 30)):
        g = x.filter(pl.col("model").is_in(list(who))).group_by(cols[1:5]).agg(pl.len(), pl.col("z").mean()).filter(pl.col("len") >= least)
        d = pl.concat([d, g.select(pl.lit(name).alias("model"), *cols[1:5], (1 / (1 + (-pl.col("z")).exp())).alias("p"))])
    return d


def saved_chances(season: int, wk: int) -> tuple[pl.DataFrame, dict, list]:
    """(chances, {game: when its forecast was made}, files used): for each game the newest agreement file that has it, each checked against its own fingerprint."""
    home = ROOT / "data/live/crowd_forward" / f"{season}_w{wk:02d}"
    chances, made, used = None, {}, []
    for m in sorted(home.glob("manifest_*.json")):
        man, p = json.loads(m.read_text()), m.with_name(m.name.replace("manifest_", "chances_").replace(".json", ".parquet"))
        assert hashlib.sha256(p.read_bytes()).hexdigest() == man["sha256"], f"{p.name} is not the file its manifest describes"
        named = json.loads((ROOT / man["from"].replace("chances_", "manifest_").replace(".parquet", ".json")).read_text())["models"]
        d = long(pl.read_parquet(p), named).filter(pl.col("game_id").is_in(man["games"]))
        raw = pl.read_parquet(p).filter(pl.col("game_id").is_in(man["games"])).select(*K.KEY, "every")
        chances = (d, raw) if chances is None else tuple(pl.concat([old.filter(~pl.col("game_id").is_in(man["games"])), new], how="diagonal_relaxed") for old, new in zip(chances, (d, raw)))
        made |= {g: dt.datetime.fromisoformat(man["forecast_utc"]) for g in man["games"]}
        used.append(str(m.relative_to(ROOT)))
    assert used, f"no saved chances for week {wk}"
    return chances, made, used


def td_chances(season: int, wk: int) -> tuple[pl.DataFrame, dict, list]:
    """(model, game_id, player_id, p; {game: when the forecast was saved}; files used). The two averages are added, and the average of every model must be the
    one the touchdown rule saved before the games."""
    home = ROOT / "data/live/td_forward" / f"{season}_w{wk:02d}"
    keys, parts, made, used = ["game_id", "player_id"], {}, {}, []
    for m in sorted(home.glob("by_model_*.json")):
        man, p = json.loads(m.read_text()), m.with_suffix(".parquet")
        record = home / man["from"]
        saved = record.with_name(record.name.replace("manifest_", "chances_").replace(".json", ".parquet"))
        assert hashlib.sha256(p.read_bytes()).hexdigest() == man["sha256"], f"{p.name} is not the file its manifest describes"
        assert hashlib.sha256(saved.read_bytes()).hexdigest() == man["from_sha256"], f"{saved.name} is not the file {m.name} was checked against"
        d = averages(pl.read_parquet(p).filter(~pl.col("model").is_in(SLOW)))
        d = pl.concat([d, pl.read_parquet(p).filter(pl.col("model").is_in(SLOW)).select(d.columns)])
        x = pl.read_parquet(saved).join(d.filter(pl.col("model") == "average of every model"), on=keys, how="left")
        gap = (x["p_average"] - x["p"].cast(pl.Float32)).abs()
        assert gap.null_count() == 0 and gap.max() < 1e-6, f"{p.name} does not give back the average saved before the games"
        t = pl.read_parquet(saved).join(d.filter(pl.col("model") == "T-props-1"), on=keys, how="left")          # kept out of the average, so checked on its own
        gap = (t["p_tprops1"] - t["p"].cast(pl.Float32)).abs()
        assert gap.filter(t["p_tprops1"].is_not_null()).fill_null(1).max() in (None, 0.0), f"{p.name} does not give back the T-props-1 forecast saved before the games"
        saved_utc = json.loads(record.read_text())["saved_utc"]
        for g in d["game_id"].unique():
            parts[g], made[g] = d.filter(pl.col("game_id") == g).select("model", *keys, pl.col("p").cast(pl.Float64)), dt.datetime.fromisoformat(saved_utc)
        used.append(str(p.relative_to(ROOT)))
    return (pl.concat([parts[g] for g in sorted(parts)]) if parts else pl.DataFrame()), made, used


def later_chances(season: int, wk: int) -> tuple[pl.DataFrame | None, list, list]:
    """(model, market, game_id, player_id, line, p; models made after the games; files used) from the files in LATER_FILES, each checked against its fingerprint."""
    home = ROOT / "data/live/model_forecasts" / f"{season}_w{wk:02d}"
    parts, rebuilt, used = [], [], []
    for name, after in LATER_FILES.items():
        p = home / f"{name}.parquet"
        if not p.exists():
            continue
        man = json.loads(p.with_suffix(".json").read_text())
        assert hashlib.sha256(p.read_bytes()).hexdigest() == man["sha256"], f"{p.name} is not the file its description names"
        assert man.get("rebuilt_after_games", False) == after, f"{p.name} and its description disagree on when it was made"
        d = pl.read_parquet(p)
        d = d.unpivot(on=[c for c in d.columns if c not in K.KEY], index=K.KEY, variable_name="model", value_name="p").drop_nulls("p")
        parts.append(d.select("model", "market", "game_id", "player_id", pl.col("line").cast(pl.Float64), pl.col("p").cast(pl.Float64) / K.SCALE))
        rebuilt += sorted(d["model"].unique()) if after else []
        used.append(str(p.relative_to(ROOT)))
    if not parts:
        return None, [], []
    d = pl.concat(parts)
    assert d.unique(["model", "market", "game_id", "player_id", "line"]).height == d.height, "a model's chance is saved twice"
    return d, rebuilt, used


def td_prices(season: int, wk: int, sched: pl.DataFrame, players: pl.DataFrame, made: dict) -> pl.DataFrame:
    """Every saved yes price for one or more touchdowns after that game's forecast and before kickoff, then the audit's one moment per player."""
    books, _ = TDR.downloads(season, sched, players, TDR.forecasts(season))                       # the sportsbooks' yes prices, downloads before kickoff only
    swaps = FWD.prices(season, sched, players, FWD.forecasts(season)).filter(pl.col("market") == "tds", pl.col("line") == 0.5)      # exchange quotes
    cols = ["season", "week", "game_id", "player_id", "venue", "over", "t"]
    one = lambda d: d.select(*cols).with_columns(pl.col("season", "week").cast(pl.Int64), pl.col("over").cast(pl.Float64), pl.col("t").cast(pl.Datetime("us", "UTC")))  # noqa: E731
    q = pl.concat([one(books.rename({"moment": "t"})), one(swaps)]).filter(pl.col("week") == wk, pl.col("game_id").is_in(list(made)), pl.col("over") > 1)
    q = q.filter(pl.col("t") > pl.col("game_id").replace_strict(made, return_dtype=pl.Datetime("us", "UTC")))
    q = q.unique(["season", "week", "game_id", "player_id", "venue", "t"], keep="first", maintain_order=True).sort("game_id", "player_id", "venue", "t")
    if not q.height:
        return q.select("season", "week", "game_id", "player_id", "venue", "over", "t")
    return C.one_moment(q.with_columns(pl.lit("tds").alias("market"), pl.lit(0.5).alias("line"))).select("season", "week", "game_id", "player_id", "venue", "over", "t")


def td_score(offers_: pl.DataFrame, d: pl.DataFrame, y: pl.DataFrame, rows: list) -> dict:
    """{group: {model: [bets, wins, losses, units]}}: the audit's touchdown rule "All" (the price pays more than the other books' average, the model's chance is
    above break-even) and the model alone at the best price it likes."""
    out = {g: {} for g in GROUPS.values()}
    for (model,), x in d.group_by("model"):
        z = TD.with_model(offers_, x.select("game_id", "player_id", "p")).filter(pl.col("p").is_not_null())
        for g, name in GROUPS.items():
            b = C.settle(TD.pick(z, "All", g), y).filter(pl.col("result") != "void")
            if b.height:
                rows.append(made_rows(b.with_columns(pl.lit("tds").alias("market"), pl.lit(0.5).alias("line"), pl.lit("yes").alias("side")), name, "own", model))
                out[name][model] = [b.height, int((b["result"] == "win").sum()), int((b["result"] == "loss").sum()), float(b["profit"].sum())]
    return out


def touchdown_results(season: int, players: pl.DataFrame) -> pl.DataFrame:
    """One or more touchdowns for each player who took an offensive snap or has a stat row, as the paper record settles them."""
    import nflreadpy as nr
    from nflbet.engine.data import player_week as PW
    pw, _ = PW.graded(nr.load_player_stats([season]), nr.load_snap_counts([season]), players)
    return pw.select("player_id", "game_id", pl.lit("tds").alias("market"), pl.sum_horizontal([pl.col(c).fill_null(0) for c in TD.TD_COLUMNS]).cast(pl.Float64).alias("y"))


def week(season: int, wk: int) -> int:
    import nflreadpy as nr
    if not list((ROOT / "data/live/crowd_forward" / f"{season}_w{wk:02d}").glob("manifest_*.json")):
        print(f"::warning::week {wk}: no forecasts were saved before the games, so the chart has no week {wk}")
        return 0
    sched, players = nr.load_schedules([season]).filter(pl.col("game_type") == "REG"), nr.load_players()
    (d, raw), made, used = saved_chances(season, wk)
    more, rebuilt, more_used = later_chances(season, wk)
    if more is not None:
        assert not set(more["model"].unique()) & set(d["model"].unique()), "a model is in both the agreement record and a later file"
        d = pl.concat([d, more.filter(pl.col("market") != "tds", pl.col("game_id").is_in(list(made))).select(d.columns)])
    q = FWD.prices(season, sched, players, FWD.forecasts(season)).filter(pl.col("week") == wk, pl.col("game_id").is_in(list(made)))
    q = q.filter(pl.col("t") > pl.col("game_id").replace_strict(made, return_dtype=pl.Datetime("us", "UTC")))          # only prices seen after that game's forecast
    o = offers(q)
    if not o.height:
        print(f"::warning::week {wk}: no price was saved between the forecasts and kickoff, so the chart has no week {wk}")
        return 0
    done = FWD.finished(sched, season)
    assert set(o["game_id"]) <= done, f"not finished or no results yet: {sorted(set(o['game_id']) - done)}"
    priced = o.filter(pl.col("n_ind") >= 1, pl.col("bettable")).select("market", "game_id", "player_id", "line").unique()
    one_side = priced.join(raw.filter(pl.col("every").is_not_null()), on=K.KEY, how="semi").height
    absent = priced.join(raw, on=K.KEY, how="anti").height
    with tempfile.TemporaryDirectory() as tmp:
        where = Path(tmp)
        o.write_parquet(where / "offers_2026.parquet")
        averages(d.filter(~pl.col("model").is_in([*SLOW, "TabFM"]))).write_parquet(where / "chances_2026.parquet")
        d.filter(pl.col("model").is_in(SLOW)).select("model", "market", "game_id", "player_id", "line", "p").write_parquet(where / "chances_2026_part2.parquet")
        tabfm = d.filter(pl.col("model") == "TabFM").select("model", "market", "game_id", "player_id", "line", "p")
        if tabfm.height:
            (where / "tabfm").mkdir()
            for f in ("offers_2026.parquet", "chances_2026.parquet"):
                shutil.copy(where / f, where / "tabfm" / f)
            tabfm.write_parquet(where / "tabfm" / "chances_2026_part2.parquet")
        rows: list = []
        cells = score(where, results(season), rows)
    td, td_made, td_used = td_chances(season, wk)
    if td_used and more is not None:
        td = pl.concat([td, more.filter(pl.col("market") == "tds", pl.col("line") == 0.5, pl.col("game_id").is_in(list(td_made))).select(td.columns)])
    priced_td = {"td_from": td_used, "td_players_priced": 0, "td_games": 0}
    tq = td_prices(season, wk, sched, players, td_made) if td_used else None
    if tq is not None and tq.height:                                   # its own column: not part of All props, and no version mixed with the market
        assert set(tq["game_id"]) <= done, f"touchdown prices in games without results: {sorted(set(tq['game_id']) - done)}"
        to, _ = TD.price_edges(tq.drop("t"))
        priced_td |= {"td_players_priced": to.select(C.PROP).unique().height, "td_games": to["game_id"].n_unique()}
        for group, models in td_score(to, td, touchdown_results(season, players), rows).items():
            for model, c in models.items():
                cells[(group, "own")].setdefault(model, {})["tds"] = c
    else:
        priced_td["td_from"] = []
        print(f"::warning::week {wk}: no touchdown forecast was saved model by model, or no price after it, so the chart has no touchdowns for it")
    rebuilt = rebuilt + [row for row, part in AGREE.items() if part in rebuilt]
    out = {"season": season, "week": wk, "forecast_utc": max(made.values()).isoformat(timespec="seconds"), "from": used + more_used, "rebuilt": sorted(rebuilt), "games": o["game_id"].n_unique(), "props_priced": o.select(C.PROP).unique().height,
           "lines_priced": priced.height, "lines_stored_as_one_side": one_side, "lines_not_in_file": absent,
           **priced_td,
           "views": {f"{g}|{v}": {m: {k: [c[0], c[1], c[2], round(c[3], 6)] for k, c in sorted(by.items())} for m, by in sorted(cells[(g, v)].items())} for g, v in cells}}
    f = OUT / f"{season}_w{wk:02d}.json"
    OUT.mkdir(parents=True, exist_ok=True)
    save_bets(rows, players, OUT / "bets" / f"{season}_w{wk:02d}")
    f.write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False) + "\n")
    print({k: v for k, v in out.items() if k != "views"}, {k: len(v) for k, v in out["views"].items()}, f"{f.stat().st_size / 1e3:.0f} KB")
    return 0


def committed() -> dict:
    """The audit's committed counts for weeks 5-15, in score()'s shape: [bets, wins, losses, units]."""
    out = {(g, v): {} for g in GROUPS.values() for v in ("own", "mixed")}
    for v in ("v3", "v3bp2"):
        for kind, suffix in (("results", ".csv"), ("breakdown", ".csv.gz")):
            f = pl.read_csv(AUDIT / f"{v}_2026_{kind}{suffix}", infer_schema_length=None).filter(pl.col("strategy") == "All props", pl.col("group").is_in(list(GROUPS)), pl.col("bets") > 0)
            if kind == "breakdown":
                f = f.filter(pl.col("split") == "market")
            for x in f.iter_rows(named=True):
                version = "mixed" if x["model"].endswith(ER.BLEND) else "own"
                prop = "all" if kind == "results" else x["value"]
                out[(GROUPS[x["group"]], version)].setdefault(x["model"].removesuffix(ER.BLEND), {})[prop] = [x["bets"], x["wins"], x["losses"], x["units"]]
    return out


def compare(got: dict, want: dict) -> tuple[int, list]:
    """(cells compared, cells that differ)."""
    n, bad = 0, []
    for key in want:
        for m in sorted(set(want[key]) | set(got[key])):
            a, b = want[key].get(m, {}), got[key].get(m, {})
            for prop in sorted(set(a) | set(b)):
                n += 1
                x, z = a.get(prop), b.get(prop)
                if x is None or z is None or x[:3] != z[:3] or abs(x[3] - z[3]) > 1e-6:
                    bad.append((*key, m, prop, x, z))
    return n, bad


def check(src: Path) -> int:
    """Known answers: the committed weeks 5-15 tables, from the audit's saved offers and chances. Then the two things week 16 does differently, each alone:
    offers built here from the saved quotes, and chances put through the agreement file's rounding."""
    y, want = results(2026), committed()
    o = pl.read_parquet(src / "offers_2026.parquet")
    mine = offers(pl.read_parquet(src / "quotes.parquet").filter(pl.col("season") == 2026))
    k, cols = [*C.PROP, "venue", "line", "side"], ["be", "n_ind", "edge", "nv_dk", "bettable"]
    j = o.select(*k, *cols).join(mine.select(*k, *cols), on=k, how="full", suffix="_mine", coalesce=True)
    off = j.filter(pl.any_horizontal((pl.col(c).cast(pl.Float64) - pl.col(f"{c}_mine").cast(pl.Float64)).abs().fill_null(0) > 1e-9 for c in cols) | (pl.col("be").is_null() != pl.col("be_mine").is_null()))
    print(f"offers: {o.height} saved, {mine.height} built here, {off.height} differ")
    one, two = (pl.read_parquet(src / f"{n}.parquet") for n in ("chances_2026", "chances_2026_part2"))
    # as the agreement file holds them: the quick models and T-props-1 in one table, rounded, lines with 30 or more models only
    full = pl.concat([one.filter(~pl.col("model").is_in(QUICK)).select(one.columns), two.filter(pl.col("model").is_in(SLOW)).select(one.columns)])
    saved = K.pack(full)
    named = {m: sorted(x) for m, x in full.group_by("market").agg(pl.col("model").unique()).iter_rows()}
    packed = long(saved, named)
    split = lambda d: (averages(d.filter(~pl.col("model").is_in(SLOW))), d.filter(pl.col("model").is_in(SLOW)).select("model", "market", "game_id", "player_id", "line", "p"))  # noqa: E731
    same = set(full["model"].unique()) | set(QUICK) | {"two thirds of the models", "A-1.0 and B-1.1 both", "props mix", "A-1.0, B-1.1 and props mix all", "projection and player simulator both"}
    for label, tables in (("saved files", (one, two)), ("same lines, unrounded chances", split(full.join(saved.select(K.KEY), on=K.KEY, how="semi"))), ("agreement file's rounding against that", split(packed))):
        with tempfile.TemporaryDirectory() as tmp:
            where = Path(tmp)
            shutil.copy(src / "offers_2026.parquet", where)
            for name, d in zip(("chances_2026", "chances_2026_part2"), tables):
                d.write_parquet(where / f"{name}.parquet")
            got = score(where, y, [])
        if label == "same lines, unrounded chances":
            want = got
            continue
        keep = lambda t: {k: {m: c for m, c in v.items() if label == "saved files" or m in same} for k, v in t.items()}  # noqa: E731
        g, w_ = keep(got), keep(want)
        for key in want:
            n, bad = compare({key: g[key]}, {key: w_[key]})
            total = sum(c["all"][0] for c in w_[key].values())
            moved = [abs((x or [0])[0] - (z or [0])[0]) for *_, p, x, z in bad if p == "all"]
            wins = [abs((x or [0, 0])[1] - (z or [0, 0])[1]) + abs((x or [0, 0, 0])[2] - (z or [0, 0, 0])[2]) for *_, p, x, z in bad if p == "all"]
            print(f"{label}, {key[0]}, {key[1]}: {len(bad)} of {n} cells differ; All props: {total} bets, counts off by {sum(moved)}, won and lost off by {sum(wins)}, largest in one cell {max(wins, default=0)}")
    return 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["check"] and len(a) == 2:
        sys.exit(check(Path(a[1])))
    if len(a) == 2 and all(x.isdigit() for x in a):
        sys.exit(week(int(a[0]), int(a[1])))
    print(__doc__)
    sys.exit(2)
