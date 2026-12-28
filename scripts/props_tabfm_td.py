"""TabFM against real anytime touchdown prices (docs/props_tabfm_td_preregistration.md). Yes prices only.

    python scripts/props_tabfm_td.py run      TabFM's 2026 anytime TD forecasts (resumes)
    python scripts/props_tabfm_td.py offers   every saved yes price with its price edge and TabFM's chance; no result is read
    python scripts/props_tabfm_td.py check    grading against the model rows' own outcomes; no price is used
    python scripts/props_tabfm_td.py lock     bet counts, detectable returns and fingerprints, before any return
    python scripts/props_tabfm_td.py test     the run, once
    python scripts/props_tabfm_td.py report   docs/props_tabfm_td.md

Prices and bets stay in data/cache (never committed); only totals are."""
from __future__ import annotations

import os
import sys

os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")

import argparse
import datetime as dt
import glob
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
import edge_frame as EF  # noqa: E402
import edge_quotes as Q  # noqa: E402
import props_tabfm as PT  # noqa: E402
from nflbet.audit import core as C  # noqa: E402
from nflbet.config import ROOT  # noqa: E402
from nflbet.engine.data import nflverse as N  # noqa: E402
from nflbet.sources.ids import norm_name  # noqa: E402

PT.ERAS["2026"] = (2026,)
CACHE = ROOT / "data" / "cache" / "tabfm_td"
SAVED = Path(os.environ.get("EDGE_SAVED", "/mnt/project-files/edge_audit_2026-12-23"))
OUT = ROOT / "data" / "backtests" / "props_tabfm_td"
LOCK, RESULT, REPORT = ROOT / "docs" / "props_tabfm_td_lock.json", OUT / "results.json", ROOT / "docs" / "props_tabfm_td.md"
PREREG = ROOT / "docs" / "props_tabfm_td_preregistration.md"
PERIODS = {"2024-2025": (2024, 2025), "2026": (2026,)}           # the six tests
EXTRA = {"2023": (2023,)}                                         # reported, not judged: TabFM's version was picked on 2022-23
RULES = {"All": "any good price TabFM likes", "T1": "TabFM 3%+ above break-even", "TO": "5%+ above the next book, TabFM 3%+"}
NOT_BETTABLE = ("Pinnacle",)
TD_COLUMNS = ("rushing_tds", "receiving_tds", "special_teams_tds", "fumble_recovery_tds")
K = ["season", "week", "game_id", "player_id", "market"]


def sha(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------ prices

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
    b = pl.read_parquet(SAVED / "quotes.parquet").filter(pl.col("season") == 2026, pl.col("market") == "tds", pl.col("line") == 0.5).select(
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


def chances() -> pl.DataFrame:
    arm = PT.frozen()["markets"]["tds"]["arm"]
    out = []
    for era in ("explore", "confirm", "2026"):
        r = PT.rows(era, "tds")
        p = 1 - PT.arm_cdfs(era, "tds", (arm,))[arm][:, 0]
        d = pl.DataFrame({"game_id": r["game"], "player_id": r["player"], "p": np.clip(p, 0.0, 1.0), "scored_1plus": (r["yt"] >= 1)})
        out.append(d.filter(~pl.col("game_id").str.starts_with("2022")))
    return pl.concat(out)


def inputs_of_offers() -> dict:
    return {"quotes.parquet (audit)": sha(SAVED / "quotes.parquet")}


def stage_offers() -> None:
    assert sha(SAVED / "quotes.parquet") == json.loads((ROOT / "docs/edge_audit/lock_v3.json").read_text())["sha256"]["data/cache/edge_audit/quotes.parquet"]
    CACHE.mkdir(parents=True, exist_ok=True)
    games, players = Q.schedule(), N.read("players")
    feats = pl.concat([pl.read_parquet(N.DIR / "features" / f).select("game_id", "player_id") for f in ("player_game.parquet", "player_game_b12.parquet")]).unique()
    q23, why23 = quotes_2023(games, feats)
    parts, log = [q23], {2023: why23}
    for s in (2024, 2025):
        q, why = old_quotes(s, games, feats, players)
        parts.append(q)
        log[s] = why
    q, log[2026] = new_quotes(games)
    parts.append(q)
    d, bad = price_edges(pl.concat(parts))
    log["quotes dropped as errors"] = bad
    d = d.join(chances().drop("scored_1plus"), on=["game_id", "player_id"], how="left")
    d.write_parquet(CACHE / "offers.parquet")
    print(json.dumps(log, indent=1, default=int))
    g = d.unique(K)
    print(g.group_by("season").agg(pl.len().alias("player-games with 2+ books"), pl.col("p").count().alias("with a TabFM chance"), pl.col("week").n_unique().alias("weeks")).sort("season"))
    print(d.group_by("season", "venue").len().sort("season", "venue").rows())


# ------------------------------------------------------------------------------------------ bets

def pick(o: pl.DataFrame, rule: str, group: str) -> pl.DataFrame:
    """group: BOTH (price and TabFM), PRICE ONLY, MODEL ONLY (TabFM at the best price it likes)."""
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


def stage_check() -> None:
    mine = chances().join(results(), on=["game_id", "player_id"], how="left")
    have = mine.filter(pl.col("y").is_not_null())
    agree = int(((have["y"] >= 1) == have["scored_1plus"]).sum())
    print(f"grading against the model rows: {mine.height:,} rows, {have.height:,} graded, {agree:,} agree, {have.height - agree} differ")


def counts(o: pl.DataFrame) -> dict:
    out = {}
    for period, seasons in {**PERIODS, **EXTRA}.items():
        x = o.filter(pl.col("season").is_in(seasons))
        for rule in RULES:
            b = pick(x, rule, "BOTH")
            n = b.height
            sd = float(np.sqrt(((1 - b["be"]) / b["be"]).mean() / n)) if n else None
            out[f"{period}|{rule}"] = {"bets_with_voids": n, "weeks": b.select(pl.struct("season", "week").n_unique()).item(),
                                       "smallest_detectable_return": None if sd is None else round(3.236 * sd, 4)}
    return out


def locked_files() -> list[Path]:
    return [PREREG, Path(__file__).resolve(), ROOT / "scripts/props_tabfm.py", PT.FREEZE, ROOT / "src/nflbet/audit/core.py", ROOT / "scripts/edge_frame.py", CACHE / "offers.parquet"]


def stage_lock() -> None:
    assert not LOCK.exists(), "already locked"
    info = {"counts_before_any_result": counts(pl.read_parquet(CACHE / "offers.parquet")), "sha256": {str(f.relative_to(ROOT)): sha(f) for f in locked_files()}, **inputs_of_offers()}
    LOCK.write_text(json.dumps(info, indent=1) + "\n")
    print(json.dumps(info["counts_before_any_result"], indent=1))


def locked() -> None:
    want = json.loads(LOCK.read_text())["sha256"]
    bad = [str(f.relative_to(ROOT)) for f in locked_files() if want.get(str(f.relative_to(ROOT))) != sha(f)]
    assert not bad, f"changed since the lock: {bad}"
    assert subprocess.run(["git", "diff", "--quiet", "HEAD", "--", str(LOCK)], cwd=ROOT).returncode == 0 and \
        subprocess.run(["git", "ls-files", "--error-unmatch", str(LOCK)], cwd=ROOT, capture_output=True).returncode == 0, "the lock is not committed"


def summary(b: pl.DataFrame) -> dict:
    void = int((b["result"] == "void").sum())
    b = b.filter(pl.col("result") != "void")
    if not b.height:
        return {"bets": 0, "voids": void}
    c = C.cluster_t(b["profit"].to_numpy(), (b["season"] * 100 + b["week"]).to_numpy())
    return {"bets": b.height, "voids": void, "wins": int((b["result"] == "win").sum()), "units": float(b["profit"].sum()), "avg_break_even": float(b["be"].mean()),
            "roi": c["roi"], "lo": c["lo"], "hi": c["hi"], "p": c["p"], "weeks": c["weeks"]}


BANDS = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 1.0)
TOPS = (5, 10, 25)


def one_each(x: pl.DataFrame, y: pl.DataFrame) -> pl.DataFrame:
    """One row per player and game with a TabFM chance, graded: TabFM's chance, the books' average break-even, scored or not."""
    g = x.filter(pl.col("p").is_not_null()).with_columns(((pl.col("others") * pl.col("n_ind") + pl.col("be")) / (pl.col("n_ind") + 1)).alias("books"))
    g = C.settle(g.unique(K, keep="first", maintain_order=True), y).filter(pl.col("result") != "void")
    return g.with_columns((pl.col("result") == "win").cast(pl.Float64).alias("scored"))


def yes_picks(b: pl.DataFrame) -> dict:
    """The yes picks of one rule: how often they scored, against what TabFM said and what the price needed."""
    b = b.filter(pl.col("result") != "void")
    if not b.height:
        return {"picks": 0}
    won = (b["result"] == "win").to_numpy().astype(float)
    return {"picks": b.height, "scored": float(won.mean()), "tabfm_said": float(b["p"].mean()), "price_needed": float(b["be"].mean())}


def bands(g: pl.DataFrame, col: str) -> list[dict]:
    out = []
    for lo, hi in zip(BANDS[:-1], BANDS[1:]):
        x = g.filter((pl.col(col) >= lo) & (pl.col(col) < (hi if hi < 1 else 1.01)))
        out.append({"from": lo, "to": hi, "players": x.height, "said": None if not x.height else float(x[col].mean()),
                    "scored": None if not x.height else float(x["scored"].mean())})
    return out


def top_picks(g: pl.DataFrame, n: int) -> dict:
    """Each week, the n likeliest scorers by TabFM and by the books' average price, and how many of each scored. Range: weeks resampled."""
    hit = {}
    for col in ("p", "books"):
        top = g.sort(["season", "week", col, "game_id", "player_id"], descending=[False, False, True, False, False]).group_by("season", "week", maintain_order=True).head(n)
        hit[col] = top.group_by("season", "week").agg(pl.col("scored").sum(), pl.len().alias("k")).sort("season", "week")
    a, b = hit["p"], hit["books"]
    w = np.random.default_rng(20261223).integers(0, a.height, (10000, a.height))
    diff = (a["scored"].to_numpy() - b["scored"].to_numpy())[w].sum(1) / a["k"].to_numpy()[w].sum(1)
    return {"weeks": a.height, "tabfm": float(a["scored"].sum() / a["k"].sum()), "books": float(b["scored"].sum() / b["k"].sum()),
            "lo": float(np.quantile(diff, 0.025)), "hi": float(np.quantile(diff, 0.975))}


def stage_test() -> None:
    locked()
    assert not RESULT.exists(), "already run"
    o, y = pl.read_parquet(CACHE / "offers.parquet"), results()
    tests, views = {}, {}
    for period, seasons in {**PERIODS, **EXTRA}.items():
        x = o.filter(pl.col("season").is_in(seasons))
        for rule in RULES:
            b = C.settle(pick(x, rule, "BOTH"), y)
            (tests if period in PERIODS else views)[f"{period}|{rule}"] = summary(b)
            views[f"{period}|{rule}|yes picks"] = yes_picks(b)
            views[f"{period}|{rule}|price alone"] = summary(C.settle(pick(x, rule, "PRICE ONLY"), y))
            views[f"{period}|{rule}|price alone, TabFM's players"] = summary(C.settle(pick(x.filter(pl.col("p").is_not_null()), rule, "PRICE ONLY"), y))
            views[f"{period}|{rule}|TabFM alone"] = summary(C.settle(pick(x, rule, "MODEL ONLY"), y))
        g = one_each(x, y)
        won = g["scored"].to_numpy()
        views[f"{period}|bands"] = {"tabfm": bands(g, "p"), "books": bands(g, "books")}
        views[f"{period}|top"] = {str(n): top_picks(g, n) for n in TOPS}
        ll = lambda p: float(-(won * np.log(np.clip(p, 0.01, 0.99)) + (1 - won) * np.log(1 - np.clip(p, 0.01, 0.99))).mean())  # noqa: E731
        views[f"{period}|log loss"] = {"player_games": g.height, "tabfm": ll(g["p"].to_numpy()), "books_average": ll(g["books"].to_numpy()),
                                       "tabfm_mean": float(g["p"].mean()), "books_mean": float(g["books"].mean()), "scored_rate": float(won.mean())}
    ps = {k: (r["p"] if r["bets"] >= C.MIN_BETS and r["weeks"] >= C.MIN_WEEKS else 1.0) for k, r in tests.items()}
    adj = C.holm(ps)
    for k, r in tests.items():
        big = r["bets"] >= C.MIN_BETS and r["weeks"] >= C.MIN_WEEKS
        r["p_holm_6"] = adj[k]
        r["verdict"] = "CAN'T TELL" if not big else "PASS" if adj[k] <= 0.05 and r["roi"] > 0 else "NOT SHOWN"
    OUT.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(json.dumps({"tests": tests, "views": views}, indent=1) + "\n")
    print(json.dumps(tests, indent=1))


def stage_report() -> None:
    locked()
    res, lock = json.loads(RESULT.read_text()), json.loads(LOCK.read_text())["counts_before_any_result"]
    t, v = res["tests"], res["views"]
    pct = lambda x: "" if x is None or x != x else f"{100 * x:+.1f}%"  # noqa: E731
    cell = lambda r: "0" if not r.get("bets") else f"{r['bets']:,}, {pct(r['roi'])}"  # noqa: E731
    L = ["# TabFM against real anytime touchdown prices", "",
         "Rules: `docs/props_tabfm_td_preregistration.md`. Written by `scripts/props_tabfm_td.py report`. Research only.", "",
         "Most books post only a \"yes\" price, so the house cut cannot be removed. **A good price here means it pays more than the",
         "other books pay for the same player**, which is weaker than \"better than the fair price\". A bet needs that AND TabFM's chance",
         "of a touchdown above the price's break-even. $5 flat, one bet per player and game.", "",
         "**2024-2025 prices carry no times**, so two books may not have been live together: not evidence that a bet was available.", "",
         "## Are TabFM's yes picks accurate?", "",
         "Each week's likeliest scorers, TabFM's list against the books' list (their average price), among players two or more books priced.", "",
         "| Games | Picks a week | TabFM's scored | Books' scored | TabFM minus books, 95% range |", "|---|---|---|---|---|"]
    for period in {**EXTRA, **PERIODS}:
        for n in TOPS:
            r = v[f"{period}|top"][str(n)]
            L.append(f"| {period} | {n} | {100 * r['tabfm']:.1f}% | {100 * r['books']:.1f}% | {100 * r['lo']:+.1f} to {100 * r['hi']:+.1f} points |")
    L += ["", "When TabFM or the books give a chance in a range, how often the player scored (books' figures include the house cut):", "",
          "| Games | Chance given | Players, TabFM | TabFM said | Scored | Players, books | Books said | Scored |", "|---|---|---|---|---|---|---|---|"]
    half = lambda r: f"{r['players']:,} | {'' if not r['players'] else f'{100 * r[chr(115) + 'aid']:.1f}%'} | {'' if not r['players'] else f'{100 * r[chr(115) + 'cored']:.1f}%'}"  # noqa: E731
    for period in {**EXTRA, **PERIODS}:
        for a, b in zip(v[f"{period}|bands"]["tabfm"], v[f"{period}|bands"]["books"]):
            L.append(f"| {period} | {100 * a['from']:.0f}-{100 * a['to']:.0f}% | {half(a)} | {half(b)} |")
    L += ["", "The yes bets of each rule (good price and TabFM likes them):", "",
          "| Games | Rule | Picks | TabFM said they'd score | Scored | Needed to break even |", "|---|---|---|---|---|---|"]
    for period in {**EXTRA, **PERIODS}:
        for rule, words in RULES.items():
            r = v[f"{period}|{rule}|yes picks"]
            L.append(f"| {period} | {words} | {r['picks']:,} | " + ("|  |" if not r["picks"] else f"{100 * r['tabfm_said']:.1f}% | {100 * r['scored']:.1f}% | {100 * r['price_needed']:.1f}% |"))
    L += ["", "## The six betting tests", "",
         "| Games | Rule | Bets | Won | Return | 95% range | p, corrected | Result | Smallest return it could detect |", "|---|---|---|---|---|---|---|---|---|"]
    for period in PERIODS:
        for rule, words in RULES.items():
            r, d = t[f"{period}|{rule}"], lock[f"{period}|{rule}"]["smallest_detectable_return"]
            span = "" if not r["bets"] else f"{pct(r['lo'])} to {pct(r['hi'])}"
            L.append(f"| {period} | {words} | {r['bets']:,} | {r.get('wins', 0)} | {pct(r.get('roi'))} | {span} | {'' if r['verdict'] == chr(67) + 'AN' + chr(39) + 'T TELL' else f'{r[chr(112) + '_holm_6']:.2f}'} | {r['verdict']} | {'' if d is None else f'{100 * d:.0f}%'} |")
    for rule, words in RULES.items():
        r = v[f"2023|{rule}"]
        L.append(f"| 2023, not judged | {words} | {r['bets']:,} | {r.get('wins', 0)} | {pct(r.get('roi'))} | {'' if not r['bets'] else pct(r['lo']) + ' to ' + pct(r['hi'])} |  | not judged |  |")
    L += ["", "**PASS:** 100+ bets over 10+ weeks, ahead, and it survives the correction for six tests. **NOT SHOWN:** it did not.",
          "**CAN'T TELL:** under 100 bets or 10 weeks. 2023 is not judged: TabFM's version was picked using 2022-2023 results.", "", "## Beside them (not tests)", "",
          "| Games | Rule | Price alone, all players | Price alone, TabFM's players | TabFM alone | Price AND TabFM |", "|---|---|---|---|---|---|"]
    for period in {**EXTRA, **PERIODS}:
        for rule, words in RULES.items():
            L.append(f"| {period} | {words} | {cell(v[f'{period}|{rule}|price alone'])} | {cell(v[f'{period}|{rule}|price alone, TabFM' + chr(39) + 's players'])} | {cell(v[f'{period}|{rule}|TabFM alone'])} | {cell({**t, **v}[f'{period}|{rule}'])} |")
    L += ["", "## TabFM's chances against the books'", "",
          "Log loss on each player-game with a TabFM chance, lower is better. The books' figure is their average break-even chance, which",
          "includes the house cut.", "", "| Games | Player-games | TabFM | Books | TabFM's average chance | Books' average | Scored |", "|---|---|---|---|---|---|---|"]
    for period in {**EXTRA, **PERIODS}:
        x = v[f"{period}|log loss"]
        L.append(f"| {period} | {x['player_games']:,} | {x['tabfm']:.3f} | {x['books_average']:.3f} | {100 * x['tabfm_mean']:.1f}% | {100 * x['books_mean']:.1f}% | {100 * x['scored_rate']:.1f}% |")
    REPORT.write_text("\n".join(L) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=("run", "offers", "check", "lock", "test", "report"))
    a = ap.parse_args()
    done = True
    if a.stage == "run":
        done = PT.stage_run("2026", 1e9, ["tds"], {"tds": PT.frozen()["markets"]["tds"]["arm"]})
    else:
        {"offers": stage_offers, "check": stage_check, "lock": stage_lock, "test": stage_test, "report": stage_report}[a.stage]()
    print("DONE" if done else "MORE LEFT", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
