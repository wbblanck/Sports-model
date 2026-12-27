"""Anytime touchdown, "yes" side, for the edge audit's models, on the TabFM test's locked rules (docs/edge_audit/anytime_td.md, part 2).

    python scripts/edge_td_test.py offers   every saved yes price with its price edge; no result is read
    python scripts/edge_td_test.py check    grading against the model tables' own touchdown counts; no price or chance is used
    python scripts/edge_td_test.py lock     bet counts, detectable returns and fingerprints, before any return
    python scripts/edge_td_test.py test     the run, once
    python scripts/edge_td_test.py report   docs/edge_audit/anytime_td_results.md

The price, pick, settlement and accuracy functions are copied from scripts/props_tabfm_td.py at commit 419728c (branch claude/project-thread-lnqs0d), so
both tests do the same thing; the one difference is the wrong book-weeks dropped here. Prices and bets stay in data/cache (never committed); only totals are."""
from __future__ import annotations

import glob
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")

import numpy as np  # noqa: E402
import polars as pl  # noqa: E402
from scipy.stats import norm, t as student  # noqa: E402

import edge_frame as EF  # noqa: E402
import edge_quotes as Q  # noqa: E402
from nflbet.audit import core as C  # noqa: E402
from nflbet.config import ROOT  # noqa: E402
from nflbet.engine.data import nflverse as N  # noqa: E402
from nflbet.sources.ids import norm_name  # noqa: E402

AUDIT, HERE = ROOT / "data" / "cache" / "edge_audit", ROOT / "data" / "cache" / "edge_td"
DOCS, OUT = ROOT / "docs" / "edge_audit", ROOT / "data" / "backtests" / "edge_audit"
RULES_DOC, LOCK, RESULT, REPORT = DOCS / "anytime_td.md", DOCS / "lock_anytime_td.json", OUT / "anytime_td.json", DOCS / "anytime_td_results.md"
PERIODS = {"2024-2025": (2024, 2025), "2026": (2026,)}           # judged
EXTRA = {"2023": (2023,)}                                         # reported, not judged
RULES = {"All": "any good price the model likes", "T1": "good price, model 3%+ above break-even", "TO": "5%+ above the next book, model 3%+"}
NOT_JUDGED = ("player_sim", "game_sim_props")                     # they have no chance for a player who ended without a stat line, known only after the game
TABFM = "TabFM"                                                   # judged by its own test (docs/props_tabfm_td.md on its branch); here for comparison on the same prices
# Book-weeks whose yes prices are another bet's (docs/edge_audit/anytime_td.md, part 2): found from prices alone, before any result
WRONG_PRICES = {("FanDuel", 2023): range(16, 19), ("FanDuel", 2024): range(1, 15), ("BetMGM", 2025): range(16, 19)}
MAYBE = ("BetMGM", 2025)                                          # may be real prices: judged without them, every number also shown with them
NOT_BETTABLE = ("Pinnacle",)
TD_COLUMNS = ("rushing_tds", "receiving_tds", "special_teams_tds", "fumble_recovery_tds")
K = ["season", "week", "game_id", "player_id", "market"]
BANDS = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 1.0)
TOPS = (5, 10, 25)
TOP_TEST = 10                                                     # the accuracy test: each week's ten likeliest scorers


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------ copied from scripts/props_tabfm_td.py at 419728c

def quotes_2023(games: pl.DataFrame, feats: pl.DataFrame) -> tuple[pl.DataFrame, dict]:
    """2023 yes prices (DraftKings, FanDuel, bet365): the archive gives the player's own id and the week, matched as the edge audit does."""
    d = Q.action_network(2023).filter(pl.col("market") == "anytime_td", pl.col("yes_odds").is_not_null())
    who = games.filter(pl.col("season") == 2023).join(feats, on="game_id").select(pl.col("week").cast(pl.Int64), "game_id", pl.col("player_id").alias("gsis_id"))
    who = who.unique(["week", "gsis_id"], keep="none")                                      # on two teams' lists in one week: left out
    d = d.with_columns(pl.col("week").cast(pl.Int64)).join(who, on=["week", "gsis_id"], how="left")
    why = {"yes prices": d.height, "no game or player": d["game_id"].null_count()}
    q = d.filter(pl.col("game_id").is_not_null()).select(pl.lit(2023).alias("season"), "week", "game_id", pl.col("gsis_id").alias("player_id"), "venue",
                                                         pl.col("yes_odds").map_elements(Q.DEC, return_dtype=pl.Float64).alias("over")).unique()
    two = q.group_by("season", "week", "game_id", "player_id", "venue").len().filter(pl.col("len") > 1)
    why["player and book with two different prices, left out"] = two.height
    q = q.join(two.drop("len"), on=["season", "week", "game_id", "player_id", "venue"], how="anti")
    return q.with_columns(pl.col("season", "week").cast(pl.Int64), pl.lit(None, dtype=pl.Datetime("us", "UTC")).alias("t")), why


def old_quotes(season: int, games: pl.DataFrame, feats: pl.DataFrame, players: pl.DataFrame) -> tuple[pl.DataFrame, dict]:
    """2024-2025 yes prices: the Action Network files and ESPN BET; players matched as the edge audit matches them."""
    from nflbet.sources import ids
    import engine_test_m as TM
    d = Q.action_network(season).filter(pl.col("market").is_in(["anytime_td", "tds"]), pl.col("yes_odds").is_not_null())
    d = d.with_columns([pl.col(c).replace(ids.TEAM_FIX) for c in ("home", "away")])
    d = d.join(games.select("season", "week", "home_team", "away_team", "game_id"), left_on=["season", "week", "home", "away"],
               right_on=["season", "week", "home_team", "away_team"], how="left")
    why = {"yes prices": d.height, "no game": d["game_id"].null_count()}
    d = d.filter(pl.col("game_id").is_not_null()).with_columns(pl.col("player").map_elements(norm_name, return_dtype=pl.Utf8).alias("nkey"))
    fc = feats.filter(pl.col("game_id").str.starts_with(str(season)))
    ok, _ = TM.match(d.select("game_id", "nkey", "player").unique(["game_id", "nkey"]), fc, players)
    d = d.drop("player_id", strict=False).join(ok.select("game_id", "nkey", "player_id"), on=["game_id", "nkey"], how="left")
    d = d.join(players.select(pl.col("gsis_id").alias("player_id"), "display_name"), on="player_id", how="left")
    same = pl.col("nkey").str.slice(0, 2) == pl.col("display_name").map_elements(lambda n: norm_name(n)[:2], return_dtype=pl.Utf8)
    why["player not matched or wrong first name"] = d.height - d.filter(pl.col("player_id").is_not_null() & same).height
    d = d.filter(pl.col("player_id").is_not_null() & same)
    a = d.select("season", "week", "game_id", "player_id", "venue", pl.col("yes_odds").map_elements(Q.DEC, return_dtype=pl.Float64).alias("over"))
    e = pl.read_csv(ROOT / "data" / "espn" / f"espn_props_{season}.csv.gz", infer_schema_length=0).filter(
        pl.col("type_name") == "Anytime Touchdown Scorer", pl.col("cur_odds").is_not_null(), pl.col("side") == "over",
        pl.col("cur_line").cast(pl.Float64) == 0.5)                    # ESPN also files 2+ and 3+ touchdown prices under this type
    pid = N.read("players").select(pl.col("espn_id").cast(pl.Utf8).alias("athlete_id"), pl.col("gsis_id").alias("player_id")).drop_nulls().unique("athlete_id")
    g = games.select(pl.col("espn").cast(pl.Utf8).alias("event_id"), "game_id", "season", "week")
    e = e.drop("season", "week").join(pid, on="athlete_id").join(g, on="event_id")
    why["ESPN BET yes prices"] = e.height
    b = e.select("season", "week", "game_id", "player_id", pl.lit("ESPN BET").alias("venue"),
                 pl.col("cur_odds").map_elements(lambda s: Q.DEC(100.0 if str(s).lower() == "even" else float(str(s).replace("+", ""))), return_dtype=pl.Float64).alias("over"))
    cast = lambda x: x.with_columns(pl.col("season", "week").cast(pl.Int64), pl.col("over").cast(pl.Float64))  # noqa: E731
    q = pl.concat([cast(a), cast(b)]).unique()
    two = q.group_by("season", "week", "game_id", "player_id", "venue").len().filter(pl.col("len") > 1)
    why["player and book with two different prices, left out"] = two.height
    q = q.join(two.drop("len"), on=["season", "week", "game_id", "player_id", "venue"], how="anti")
    return q.with_columns(pl.lit(None, dtype=pl.Datetime("us", "UTC")).alias("t")), why


def new_quotes(games: pl.DataFrame) -> tuple[pl.DataFrame, dict]:
    """2026 yes prices that carry a time: the Endzone archive, Novig and Pinnacle."""
    files = sorted(glob.glob(str(ROOT / "data/live/endzone/*.csv.gz")))
    d = pl.concat([pl.read_csv(f, infer_schema_length=0) for f in files], how="diagonal").filter(pl.col("market") == "player_anytime_td", pl.col("over_odds").is_not_null())
    why = {"endzone yes prices": d.height, "endzone: no player id": d["gsis_id"].null_count()}
    d = d.filter(pl.col("gsis_id").is_not_null(), pl.col("minutes_before_scheduled_start").cast(pl.Float64) > 0)
    g = games.filter(pl.col("season") == 2026).select("game_id", "week")
    a = d.join(g, on="game_id").select(pl.lit(2026).alias("season"), pl.col("week").cast(pl.Int64), "game_id", pl.col("gsis_id").alias("player_id"),
                                       pl.col("bookmaker").replace(Q.ENDZONE_BOOK).alias("venue"), pl.col("over_odds").map_elements(lambda s: Q.DEC(float(s)), return_dtype=pl.Float64).alias("over"),
                                       pl.col("captured_at").str.to_datetime(time_zone="UTC", time_unit="us").alias("t"))
    b = pl.read_parquet(AUDIT / "quotes.parquet").filter(pl.col("season") == 2026, pl.col("market") == "tds", pl.col("line") == 0.5).select(
        "season", "week", "game_id", "player_id", "venue", "over", "t")
    why["novig and pinnacle quotes"] = b.height
    cast = lambda x: x.with_columns(pl.col("season", "week").cast(pl.Int64), pl.col("over").cast(pl.Float64), pl.col("t").cast(pl.Datetime("us", "UTC")))  # noqa: E731
    q = pl.concat([cast(a), cast(b)]).filter(pl.col("player_id").is_not_null(), pl.col("over") > 1)
    q = q.unique(["season", "week", "game_id", "player_id", "venue", "t"], keep="first", maintain_order=True)
    one = q.with_columns(pl.lit("tds").alias("market"), pl.lit(0.5).alias("line"))
    return C.one_moment(one).select("season", "week", "game_id", "player_id", "venue", "over", "t"), why


def price_edges(q: pl.DataFrame) -> tuple[pl.DataFrame, int]:
    """One offer per book of each player and game that two or more books priced: break-even, edge (other books' average break-even
    minus this one's), next_gap (how much more the best price pays than the next; empty for the others). A book under half the others'
    average break-even is dropped as an error, then everything is worked out again."""
    keys = ["season", "week", "game_id", "player_id"]

    def others(d):
        d = d.with_columns((1 / pl.col("over")).alias("be")).with_columns(pl.len().over(keys).alias("_k"), pl.col("be").sum().over(keys).alias("_s"))
        return d.filter(pl.col("_k") >= 2).with_columns(((pl.col("_s") - pl.col("be")) / (pl.col("_k") - 1)).alias("_o"))

    d = others(q)
    bad = d.filter(pl.col("be") < 0.5 * pl.col("_o")).height
    d = others(d.filter(pl.col("be") >= 0.5 * pl.col("_o")).drop("be", "_k", "_s", "_o"))
    d = d.sort(*keys, "be", "venue").with_columns(pl.col("be").rank("ordinal").over(keys).alias("_r"), pl.col("be").sort().slice(1, 1).first().over(keys).alias("_2"))
    d = d.with_columns((pl.col("_o") - pl.col("be")).alias("edge"), (pl.col("_k") - 1).alias("n_ind"),
                       pl.when(pl.col("_r") == 1).then(pl.col("_2") / pl.col("be") - 1).alias("next_gap"),
                       pl.lit("tds").alias("market"), pl.lit(0.5).alias("line"), pl.lit("over").alias("side"))
    return d.filter(~pl.col("venue").is_in(NOT_BETTABLE)).select(*K, "line", "venue", "side", "be", "edge", "n_ind", "next_gap", pl.col("_o").alias("others")), bad


def pick(o: pl.DataFrame, rule: str, group: str) -> pl.DataFrame:
    """group: BOTH (price and model), PRICE ONLY, MODEL ONLY (the model at the best price it likes)."""
    likes = pl.col("p") > pl.col("be") if rule == "All" else pl.col("p") / pl.col("be") - 1 >= 0.03
    good = pl.col("edge") > 0 if rule != "TO" else pl.col("next_gap") >= 0.05
    if group == "BOTH":
        return C.pick(o.filter(good & likes), "BOTH", price=-1.0, model=-1.0)          # the rule's own filter is the condition
    if group == "PRICE ONLY":
        return C.pick(o.filter(good), "PRICE ONLY", price=-1.0)
    return C.pick(o.filter(likes), "MODEL ONLY", model=-1.0)


def results() -> pl.DataFrame:
    """Touchdowns a book pays "anytime" on: rushing, receiving and returns, not passing. No snap and no stat row: no row, void."""
    pw = EF.stats([2023, 2024, 2025, 2026])
    return pw.select("player_id", "game_id", pl.lit("tds").alias("market"), pl.sum_horizontal([pl.col(c).fill_null(0) for c in TD_COLUMNS]).cast(pl.Float64).alias("y"))


def summary(b: pl.DataFrame) -> dict:
    void = int((b["result"] == "void").sum())
    b = b.filter(pl.col("result") != "void")
    if not b.height:
        return {"bets": 0, "voids": void}
    c = C.cluster_t(b["profit"].to_numpy(), (b["season"] * 100 + b["week"]).to_numpy())
    return {"bets": b.height, "voids": void, "wins": int((b["result"] == "win").sum()), "units": float(b["profit"].sum()), "avg_break_even": float(b["be"].mean()),
            "roi": c["roi"], "lo": c["lo"], "hi": c["hi"], "p": c["p"], "weeks": c["weeks"]}


def one_each(x: pl.DataFrame, y: pl.DataFrame) -> pl.DataFrame:
    """One row per player and game with a chance from the model, graded: the model's chance, the books' average break-even, scored or not."""
    g = x.filter(pl.col("p").is_not_null()).with_columns(((pl.col("others") * pl.col("n_ind") + pl.col("be")) / (pl.col("n_ind") + 1)).alias("books"))
    g = C.settle(g.unique(K, keep="first", maintain_order=True), y).filter(pl.col("result") != "void")
    return g.with_columns((pl.col("result") == "win").cast(pl.Float64).alias("scored"))


def bands(g: pl.DataFrame, col: str) -> list[dict]:
    out = []
    for lo, hi in zip(BANDS[:-1], BANDS[1:]):
        x = g.filter((pl.col(col) >= lo) & (pl.col(col) < (hi if hi < 1 else 1.01)))
        out.append({"from": lo, "to": hi, "players": x.height, "said": None if not x.height else float(x[col].mean()),
                    "scored": None if not x.height else float(x["scored"].mean())})
    return out


def top_picks(g: pl.DataFrame, n: int) -> dict:
    """Each week, the n likeliest scorers by the model and by the books' average price, and how many of each scored. Range: weeks resampled."""
    hit = {}
    for col in ("p", "books"):
        top = g.sort(["season", "week", col, "game_id", "player_id"], descending=[False, False, True, False, False]).group_by("season", "week", maintain_order=True).head(n)
        hit[col] = top.group_by("season", "week").agg(pl.col("scored").sum(), pl.len().alias("k")).sort("season", "week")
    a, b = hit["p"], hit["books"]
    w = np.random.default_rng(20261223).integers(0, a.height, (10000, a.height))
    diff = (a["scored"].to_numpy() - b["scored"].to_numpy())[w].sum(1) / a["k"].to_numpy()[w].sum(1)
    return {"weeks": a.height, "model": float(a["scored"].sum() / a["k"].sum()), "books": float(b["scored"].sum() / b["k"].sum()),
            "lo": float(np.quantile(diff, 0.025)), "hi": float(np.quantile(diff, 0.975))}


def yes_picks(b: pl.DataFrame) -> dict:
    """The yes picks of one rule: how often they scored, against what the model said and what the price needed."""
    b = b.filter(pl.col("result") != "void")
    if not b.height:
        return {"picks": 0}
    won = (b["result"] == "win").to_numpy().astype(float)
    return {"picks": b.height, "scored": float(won.mean()), "model_said": float(b["p"].mean()), "price_needed": float(b["be"].mean())}


# ------------------------------------------------------------------ this test

def without_wrong_prices(q: pl.DataFrame, keep: tuple = ()) -> pl.DataFrame:
    for (book, season), weeks in WRONG_PRICES.items():
        if (book, season) == keep:
            continue
        q = q.filter(~((pl.col("venue") == book) & (pl.col("season") == season) & pl.col("week").is_in(list(weeks))))
    return q


def agreement(q: pl.DataFrame) -> pl.DataFrame:
    """For every two books in a week: the share of the players both priced whose two break-evens are within a factor of 5/3 of each other."""
    k = ["season", "week", "game_id", "player_id"]
    q = q.with_columns((1 / pl.col("over")).alias("be"))
    j = q.join(q.select(*k, pl.col("venue").alias("other"), pl.col("be").alias("be2")), on=k).filter(pl.col("venue") < pl.col("other"))
    return j.group_by("season", "week", "venue", "other").agg(pl.len().alias("players"), (pl.col("be") / pl.col("be2")).is_between(0.6, 1 / 0.6).mean().alias("near"))


def stage_offers() -> None:
    assert sha(AUDIT / "quotes.parquet") == json.loads((DOCS / "lock_v3.json").read_text())["sha256"]["data/cache/edge_audit/quotes.parquet"]
    games, players = Q.schedule(), N.read("players")
    feats = pl.concat([pl.read_parquet(N.DIR / "features" / f).select("game_id", "player_id") for f in ("player_game.parquet", "player_game_b12.parquet")]).unique()
    parts, log = [], {}
    for s, (q, why) in {2023: quotes_2023(games, feats), **{s: old_quotes(s, games, feats, players) for s in (2024, 2025)}, 2026: new_quotes(games)}.items():
        parts.append(q)
        log[s] = why
    raw = pl.concat(parts)
    q = without_wrong_prices(raw)
    log["prices in the wrong book-weeks, dropped"] = raw.height - q.height
    a = agreement(q).filter(pl.col("players") >= 10)
    assert a["near"].min() >= 0.6, a.sort("near").head()
    log["lowest agreement left between two books in a week"] = round(a["near"].min(), 3)
    d, log["quotes dropped as errors"] = price_edges(q)
    d.sort(*K, "venue").write_parquet(HERE / "offers.parquet")
    w, log["quotes dropped as errors, with the BetMGM weeks"] = price_edges(without_wrong_prices(raw, MAYBE))
    w.sort(*K, "venue").write_parquet(HERE / "offers_with.parquet")
    print(json.dumps(log, indent=1, default=int))
    print(d.unique(K).group_by("season").agg(pl.len().alias("player-games at 2+ books"), pl.col("week").n_unique().alias("weeks")).sort("season").rows())


def chances() -> dict:
    d = pl.read_parquet(HERE / "chances.parquet").filter(pl.col("market") == "tds", pl.col("line") == 0.5)
    assert d.unique(["model", "game_id", "player_id"]).height == d.height
    out = {str(m[0]): g.select("game_id", "player_id", "p") for m, g in sorted(d.group_by("model"), key=lambda x: x[0])}
    if (HERE / "tabfm.parquet").exists():
        t = pl.read_parquet(HERE / "tabfm.parquet").select("game_id", "player_id", "p")
        assert t.unique(["game_id", "player_id"]).height == t.height and t["p"].is_between(0, 1).all()
        out[TABFM] = t
    return out


def with_model(o: pl.DataFrame, p: pl.DataFrame) -> pl.DataFrame:
    return o.join(p, on=["game_id", "player_id"], how="left", maintain_order="left")


def stage_check() -> None:
    """The results table against the audit's own touchdown counts for the same player-games."""
    import allmodels_explore as E1
    f = pl.read_parquet(AUDIT / "frame.parquet").filter(pl.col("season").is_in([2023, 2024, 2025, 2026]))
    d, y = E1.rows_of(f, "tds")[:2]
    d = d.select("season", "game_id", "player_id").with_columns(pl.Series("own", np.asarray(y, float))).join(results(), on=["game_id", "player_id"], how="left")
    print(d.group_by("season").agg(pl.len(), pl.col("y").null_count().alias("ungraded"), (pl.col("y") >= 1).ne(pl.col("own") >= 1).sum().alias("differ")).sort("season").rows())


def factor(m: int) -> float:
    """Standard errors above zero that a true return must be to be found 80% of the time at the first Holm step of m tests."""
    return float(norm.ppf(1 - 0.05 / max(m, 1)) + norm.ppf(0.8))


def counts(o: pl.DataFrame, models: dict) -> dict:
    out = {}
    for m, p in models.items():
        x = with_model(o, p)
        for period, seasons in {**EXTRA, **PERIODS}.items():
            z = x.filter(pl.col("season").is_in(seasons))
            row = {"player_games": z.filter(pl.col("p").is_not_null()).unique(K).height}
            for rule in RULES:
                b = pick(z, rule, "BOTH")
                row[rule] = {"bets_with_voids": b.height, "weeks": b.select(pl.struct("season", "week").n_unique()).item(),
                             "sd": float(np.sqrt(((1 - b["be"]) / b["be"]).mean() / b.height)) if b.height else None}
            out[f"{m}|{period}"] = row
    family = [f"{k}|{r}" for k, row in out.items() for r in RULES if k.split("|")[1] in PERIODS and k.split("|")[0] not in (*NOT_JUDGED, TABFM)
              and row[r]["bets_with_voids"] >= C.MIN_BETS and row[r]["weeks"] >= C.MIN_WEEKS]
    f = factor(len(family))
    for row in out.values():
        for r in RULES:
            sd = row[r].pop("sd")
            row[r]["smallest_detectable_return"] = None if sd is None else round(f * sd, 3)
    return {"judged_tests": family, "factor": round(f, 3), "counts": out}


def locked_files() -> list[Path]:
    return [RULES_DOC, Path(__file__).resolve(), ROOT / "scripts/edge_td.py", ROOT / "src/nflbet/audit/core.py", ROOT / "scripts/edge_frame.py", ROOT / "scripts/edge_quotes.py",
            HERE / "offers.parquet", HERE / "offers_with.parquet", HERE / "chances.parquet", *[f for f in [HERE / "tabfm.parquet"] if f.exists()]]


def stage_lock() -> None:
    assert not LOCK.exists(), "already locked"
    c = counts(pl.read_parquet(HERE / "offers.parquet"), chances())
    LOCK.write_text(json.dumps({**c, "sha256": {str(f.relative_to(ROOT)): sha(f) for f in locked_files()}}, indent=1) + "\n")
    print(len(c["judged_tests"]), "judged tests, factor", c["factor"])


def locked() -> dict:
    lock = json.loads(LOCK.read_text())
    bad = [str(f.relative_to(ROOT)) for f in locked_files() if lock["sha256"].get(str(f.relative_to(ROOT))) != sha(f)]
    assert not bad, f"changed since the lock: {bad}"
    assert subprocess.run(["git", "diff", "--quiet", "HEAD", "--", str(LOCK)], cwd=ROOT).returncode == 0 and \
        subprocess.run(["git", "ls-files", "--error-unmatch", str(LOCK)], cwd=ROOT, capture_output=True).returncode == 0, "the lock is not committed"
    return lock


def weekly_gap(g: pl.DataFrame, n: int) -> dict:
    """The accuracy test: in each week, the share of the model's n likeliest scorers who scored minus the same for the books; one-sided t over weeks."""
    share = {}
    for col in ("p", "books"):
        top = g.sort(["season", "week", col, "game_id", "player_id"], descending=[False, False, True, False, False]).group_by("season", "week", maintain_order=True).head(n)
        share[col] = top.group_by("season", "week").agg(pl.col("scored").mean()).sort("season", "week")["scored"].to_numpy()
    d = share["p"] - share["books"]
    if len(d) < C.MIN_WEEKS:
        return {"weeks": len(d), "gap": float(d.mean()) if len(d) else None, "p": 1.0}
    se = d.std(ddof=1) / np.sqrt(len(d))
    return {"weeks": len(d), "gap": float(d.mean()), "p": 1.0 if se == 0 else float(student.sf(d.mean() / se, len(d) - 1))}


def log_loss(p: pl.Series, won: np.ndarray) -> float:
    p = np.clip(p.to_numpy(), 0.01, 0.99)
    return float(-(won * np.log(p) + (1 - won) * np.log(1 - p)).mean())


def judge(o: pl.DataFrame, models: dict, y: pl.DataFrame, family: list[str]) -> dict:
    out = {}
    for m, p in models.items():
        x = with_model(o, p)
        for period, seasons in {**EXTRA, **PERIODS}.items():
            z = x.filter(pl.col("season").is_in(seasons))
            g = one_each(z, y)
            row = {"player_games": g.height}
            if g.height:
                won = g["scored"].to_numpy()
                row |= {"top": {str(n): top_picks(g, n) for n in TOPS}, "top_test": weekly_gap(g, TOP_TEST), "bands": {"model": bands(g, "p"), "books": bands(g, "books")},
                        "model_mean": float(g["p"].mean()), "books_mean": float(g["books"].mean()), "scored_rate": float(won.mean()),
                        "log_loss": log_loss(g["p"], won), "log_loss_books": log_loss(g["books"], won)}
            for rule in RULES:
                b = C.settle(pick(z, rule, "BOTH"), y)
                row[rule] = {**summary(b), "yes": yes_picks(b), "price alone, same players": summary(C.settle(pick(z.filter(pl.col("p").is_not_null()), rule, "PRICE ONLY"), y)),
                             "model alone": summary(C.settle(pick(z, rule, "MODEL ONLY"), y))}
            out[f"{m}|{period}"] = row
    big = lambda r: r["bets"] >= C.MIN_BETS and r["weeks"] >= C.MIN_WEEKS  # noqa: E731
    cell = {k: out[k.rsplit("|", 1)[0]][k.rsplit("|", 1)[1]] for k in family}
    adj = C.holm({k: r["p"] if big(r) else 1.0 for k, r in cell.items()})
    for k, row in out.items():
        m, period = k.split("|")
        if period not in PERIODS:
            continue
        six = C.holm({f"{q}|{r}": out[f"{m}|{q}"][r]["p"] if out[f"{m}|{q}"][r]["bets"] and big(out[f"{m}|{q}"][r]) else 1.0 for q in PERIODS for r in RULES})
        for r in RULES:
            c, name = row[r], f"{k}|{r}"
            c["p_holm"], c["p_holm_6_as_tabfm"] = adj.get(name), six[f"{period}|{r}"]
            c["verdict"] = "NOT JUDGED" if m in (*NOT_JUDGED, TABFM) else "CAN'T TELL" if name not in adj or not big(c) else "PASS" if adj[name] <= 0.05 and c["roi"] > 0 else "NOT SHOWN"
    acc = {k: r["top_test"] for k, r in out.items() if k.split("|")[1] == "2024-2025" and k.split("|")[0] not in (*NOT_JUDGED, TABFM) and "top_test" in r}
    for k, a in C.holm({k: r["p"] for k, r in acc.items()}).items():
        acc[k] |= {"p_holm": a, "verdict": "CAN'T TELL" if acc[k]["weeks"] < C.MIN_WEEKS else "PASS" if a <= 0.05 and acc[k]["gap"] > 0 else "NOT SHOWN"}
    return out


def stage_test() -> None:
    lock = locked()
    assert not RESULT.exists(), "already run"
    o, y = pl.read_parquet(HERE / "offers.parquet"), results()
    everyone = {}
    for period, seasons in {**EXTRA, **PERIODS}.items():
        everyone[period] = {r: summary(C.settle(pick(o.filter(pl.col("season").is_in(seasons)).with_columns(pl.lit(None, dtype=pl.Float64).alias("p")), r, "PRICE ONLY"), y)) for r in RULES}
    side = judge(pl.read_parquet(HERE / "offers_with.parquet"), chances(), y, [])
    for r in side.values():                                           # shown beside, never judged
        r.get("top_test", {}).pop("verdict", None)
        for k in RULES:
            r[k].pop("verdict", None)
    res = {"judged_tests": len(lock["judged_tests"]), "price alone, all players": everyone, "models": judge(o, chances(), y, lock["judged_tests"]),
           "with BetMGM 2025 weeks 16-18": {k: r for k, r in side.items() if k.endswith("|2024-2025")}}
    RESULT.write_text(json.dumps(res, indent=1) + "\n")
    print("written")


def stage_report() -> None:
    lock = locked()
    res = json.loads(RESULT.read_text())
    M, cnt = res["models"], lock["counts"]
    pct = lambda x: "" if x is None or x != x else f"{100 * x:+.1f}%"  # noqa: E731
    one = lambda x: "" if x is None or x != x else f"{100 * x:.1f}%"  # noqa: E731
    names = [k.split("|")[0] for k in M if k.endswith("|2024-2025")]
    L = ["# Anytime touchdown for the audit's models: results", "",
         "Rules: `docs/edge_audit/anytime_td.md`. Written by `scripts/edge_td_test.py report`. Research only, \"yes\" side only, $5 flat, one bet per player and game.", "",
         "**A good price here means it pays more than the other books pay for the same player.** Most books post no \"no\" price, so the house cut cannot be removed.",
         "**2023-2025 prices carry no times**, so two books may not have been live together: not evidence that a bet was available.", "",
         "## Are the yes picks accurate?", "",
         "Each week's 10 likeliest scorers by the model against the 10 likeliest by the books' average price, among the priced players the model covers.",
         f"The gap in 2024-2025 is tested once per model and corrected for {sum(1 for k in M if k.endswith('|2024-2025') and 'p_holm' in M[k].get('top_test', {}))} models.", "",
         "| Model | 2023: model | 2023: books | 2024-25: model | 2024-25: books | p, corrected | Result | 2026: model | 2026: books |", "|---|---|---|---|---|---|---|---|---|"]
    top = lambda r: (one(r["top"][str(TOP_TEST)]["model"]), one(r["top"][str(TOP_TEST)]["books"])) if "top" in r else ("", "")  # noqa: E731
    gap = lambda m: -(M[f"{m}|2024-2025"].get("top_test", {}).get("gap") or 0)  # noqa: E731
    for m in sorted(names, key=gap):
        a, b, c = (M[f"{m}|{q}"] for q in ("2023", "2024-2025", "2026"))
        t = b.get("top_test", {})
        L.append(f"| {m} | {' | '.join(top(a))} | {' | '.join(top(b))} | {'' if 'p_holm' not in t else format(t['p_holm'], '.2f')} | {t.get('verdict', 'NOT JUDGED')} | {' | '.join(top(c))} |")
    L += ["", "## How often the player scored when the chance was in a range (2024-2025)", "", "Each cell: players, what was said, what happened. The books' figures include the house cut.", "",
          "| Model | " + " | ".join(f"{100 * a:.0f}-{100 * b:.0f}%" for a, b in zip(BANDS[:-1], BANDS[1:])) + " | Log loss, model | Log loss, books |", "|---|" + "---|" * (len(BANDS) + 1)]
    show = lambda b: "" if not b["players"] else f"{b['players']}: {one(b['said'])}, {one(b['scored'])}"  # noqa: E731
    for m in names:
        r = M[f"{m}|2024-2025"]
        if "bands" in r:
            L.append(f"| {m} | " + " | ".join(show(b) for b in r["bands"]["model"]) + f" | {r['log_loss']:.3f} | {r['log_loss_books']:.3f} |")
    for period in (*PERIODS, *EXTRA):
        judged = period in PERIODS
        L += ["", f"## The bets, {period}" + ("" if judged else " (not judged)"), "",
              f"Price alone on all players: " + "; ".join(f"{r}: {v['bets']:,} bets, {pct(v.get('roi'))}" for r, v in res["price alone, all players"][period].items()) + ".", "",
              "| Model | Rule | Yes picks | Scored | Model said | Needed | Return | 95% range | p, corrected | Result | Price alone, same players | Model alone | Smallest return it could detect |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for m in names:
            for r in RULES:
                c = M[f"{m}|{period}"][r]
                v = c["yes"]
                if not c["bets"]:
                    L.append(f"| {m} | {r} | 0 |  |  |  |  |  |  | {c.get('verdict', '')} |  |  |  |")
                    continue
                side = lambda s: f"{s['bets']:,}, {pct(s.get('roi'))}" if s["bets"] else "0"  # noqa: E731
                ph = c.get("p_holm")
                L.append(f"| {m} | {r} | {c['bets']:,} | {one(v['scored'])} | {one(v['model_said'])} | {one(v['price_needed'])} | {pct(c['roi'])} | {pct(c['lo'])} to {pct(c['hi'])} | {'' if ph is None else format(ph, '.2f')} | "
                         f"{c.get('verdict', 'not judged')} | {side(c['price alone, same players'])} | {side(c['model alone'])} | {one(cnt[f'{m}|{period}'][r]['smallest_detectable_return'])} |")
    side = res["with BetMGM 2025 weeks 16-18"]
    L += ["", "## 2024-2025 again, with BetMGM's 2025 weeks 16-18 kept in (shown beside, not judged)", "", "Those prices may be real, so this is the same table with them. Each cell: bets, share that scored, share needed, return.", "",
          "| Model | Top 10 a week, model | Top 10, books | " + " | ".join(RULES) + " |", "|---|---|---|" + "---|" * len(RULES)]
    for m in names:
        r = side[f"{m}|2024-2025"]
        cells = ["0" if not r[k]["bets"] else f"{r[k]['bets']:,}, {one(r[k]['yes']['scored'])}, {one(r[k]['yes']['price_needed'])}, {pct(r[k]['roi'])}" for k in RULES]
        L.append(f"| {m} | {' | '.join(top(r))} | {' | '.join(cells)} |")
    L += ["", "Rules: " + "; ".join(f"**{k}** = {v}" for k, v in RULES.items()) + ".", "",
          f"**PASS:** 100+ bets over 10+ weeks, ahead, and it survives the correction for the {res['judged_tests']} judged tests. **NOT SHOWN:** it did not. **CAN'T TELL:** under 100 bets or 10 weeks.",
          "**NOT JUDGED:** player_sim and game_sim_props have no chance for a player who ended the game without a stat line, which is known only after the game and flatters them.",
          "TabFM is judged by its own test, on prices that still held the wrong FanDuel weeks; its rows here are for comparison."]
    REPORT.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    {"offers": stage_offers, "check": stage_check, "lock": stage_lock, "test": stage_test, "report": stage_report}[sys.argv[1]]()
