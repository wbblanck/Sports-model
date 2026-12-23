"""TabFM on Kalshi's time-stamped anytime touchdown prices (docs/props_tabfm_kalshi_preregistration.md).

    python scripts/props_tabfm_kalshi.py offers   one row per player and game with a usable Kalshi price; no result is read
    python scripts/props_tabfm_kalshi.py lock     bet counts, detectable returns and fingerprints, before any return
    python scripts/props_tabfm_kalshi.py test     the run, once
    python scripts/props_tabfm_kalshi.py report   docs/props_tabfm_kalshi.md

Prices stay in data/cache and the project files (never committed); only totals are."""
from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
import props_tabfm_td as TD  # noqa: E402
from nflbet.audit import core as C  # noqa: E402
from nflbet.config import ROOT  # noqa: E402
from nflbet.engine.data import nflverse as N  # noqa: E402
from nflbet.sources import ids  # noqa: E402
from nflbet.sources.ids import norm_name  # noqa: E402
from nflbet.sources.venues import ks_fee  # noqa: E402

CANDLES = Path(os.environ.get("KALSHI_TD", ROOT / "data" / "cache" / "kalshi_td")) / "candles.jsonl"
CACHE = ROOT / "data" / "cache" / "tabfm_kalshi"
OUT = ROOT / "data" / "backtests" / "props_tabfm_kalshi"
LOCK, RESULT, REPORT = ROOT / "docs" / "props_tabfm_kalshi_lock.json", OUT / "results.json", ROOT / "docs" / "props_tabfm_kalshi.md"
PREREG = ROOT / "docs" / "props_tabfm_kalshi_preregistration.md"
PERIODS = {"2025": 2025, "2026": 2026}
RULES = {"All": "good price, TabFM above the cost", "T1": "good price, TabFM 3%+ above the cost",
         "TO": "5%+ above the best sportsbook, TabFM 3%+"}
BOOKS_2025 = ("DraftKings", "FanDuel", "BetMGM")
MAX_SPREAD, HOURS = 0.10, 3
K = TD.K


def dollars(c: dict, side: str) -> float | None:
    v = c.get(f"{side}_d") or c.get(side)
    if v is None:
        return None
    v = float(v)
    return v / 100 if v > 1 else v


def kickoff_price(candles: list[dict], kickoff: int, at: float | None = None) -> tuple[float, float, int] | None:
    """(bid, ask, candle end) of the last candle ending at or before `at` (default kickoff), no earlier than HOURS before kickoff, with a
    bid, an ask and at most MAX_SPREAD between them."""
    at = kickoff if at is None else min(at, kickoff)
    for c in sorted(candles, key=lambda c: -c["t"]):
        if c["t"] > at:
            continue
        if c["t"] < kickoff - HOURS * 3600:
            break
        bid, ask = dollars(c, "bid"), dollars(c, "ask")
        if bid is not None and ask is not None and 0 < bid <= ask < 1 and ask - bid <= MAX_SPREAD + 1e-9:
            return bid, ask, c["t"]
    return None


def cost(ask: float) -> float:
    return ask + ks_fee(ask, 1.0)


def player_name(title: str) -> str:
    """Kalshi writes "Name: 1+ touchdowns", "Name: Anytime Touchdown" and "City at City: Anytime Touchdown Scorer: Name"."""
    parts = [x.strip() for x in (title or "").split(":")]
    return parts[2] if len(parts) == 3 and parts[1] == "Anytime Touchdown Scorer" else parts[0]


def markets() -> pl.DataFrame:
    rows = []
    with CANDLES.open() as fh:
        for line in fh:
            m = json.loads(line)
            name = player_name(m["title"])
            rows.append({"ticker": m["ticker"], "game_id": m["game_id"], "season": m["season"], "week": m["week"], "kickoff": m["kickoff"],
                         "player": name, "nkey": norm_name(name), "candles": json.dumps(m["candles"])})
    return pl.DataFrame(rows)


def match(d: pl.DataFrame, feats: pl.DataFrame, players: pl.DataFrame) -> pl.DataFrame:
    """Kalshi names -> player ids, as the edge audit matches names, then the first two letters checked."""
    import engine_test_m as TM
    out = []
    for season in (2025, 2026):
        x = d.filter(pl.col("season") == season)
        ok, _ = TM.match(x.select("game_id", "nkey", "player").unique(["game_id", "nkey"]), feats.filter(pl.col("game_id").str.starts_with(str(season))), players)
        x = x.join(ok.select("game_id", "nkey", "player_id"), on=["game_id", "nkey"], how="left")
        x = x.join(players.select(pl.col("gsis_id").alias("player_id"), "display_name"), on="player_id", how="left")
        same = pl.col("nkey").str.slice(0, 2) == pl.col("display_name").map_elements(lambda n: norm_name(n)[:2], return_dtype=pl.Utf8)
        out.append(x.filter(pl.col("player_id").is_not_null() & same))
    return pl.concat(out).unique(["game_id", "player_id"], keep="none")


def endzone() -> pl.DataFrame:
    """2026 sportsbook yes prices of one moment per player and game: the latest capture, and each book's newest within 15 minutes of it.
    T is the earliest capture kept, so the Kalshi price taken at T is no later than any book's."""
    files = sorted(glob.glob(str(ROOT / "data/live/endzone/*.csv.gz")))
    d = pl.concat([pl.read_csv(f, infer_schema_length=0) for f in files], how="diagonal").filter(
        pl.col("market") == "player_anytime_td", pl.col("over_odds").is_not_null(), pl.col("gsis_id").is_not_null(),
        pl.col("minutes_before_scheduled_start").cast(pl.Float64) > 0)
    d = d.select("game_id", pl.col("gsis_id").alias("player_id"), pl.col("bookmaker").alias("venue"),
                 pl.col("over_odds").map_elements(lambda s: C_DEC(float(s)), return_dtype=pl.Float64).alias("over"),
                 pl.col("captured_at").str.to_datetime(time_zone="UTC", time_unit="us").dt.epoch("s").alias("t"))
    d = d.with_columns(pl.col("t").max().over("game_id", "player_id").alias("T")).filter(pl.col("t") >= pl.col("T") - 900)
    d = d.sort("t").unique(["game_id", "player_id", "venue"], keep="last", maintain_order=True)
    return d.with_columns(pl.col("t").min().over("game_id", "player_id").alias("T")).drop("t")


def C_DEC(american: float) -> float:
    return 1 + (american / 100 if american > 0 else 100 / -american)


def screen(q: pl.DataFrame) -> pl.DataFrame:
    """Drops a book under half the other books' average break-even, then one row per player and game: average and best (lowest) break-even."""
    keys = ["game_id", "player_id"]
    q = q.with_columns((1 / pl.col("over")).alias("b")).with_columns(pl.len().over(keys).alias("k"), pl.col("b").sum().over(keys).alias("s"))
    q = q.filter((pl.col("k") == 1) | (pl.col("b") >= 0.5 * (pl.col("s") - pl.col("b")) / (pl.col("k") - 1)))
    extra = [pl.col("T").first()] if "T" in q.columns else []
    return q.group_by(keys).agg(pl.col("b").mean().alias("books_avg"), pl.col("b").min().alias("books_best"), pl.len().alias("n_books"), *extra)


def build_offers(m: pl.DataFrame, books25: pl.DataFrame, books26: pl.DataFrame) -> pl.DataFrame:
    """One row per player and game: Kalshi's price (at the sportsbook's time in 2026 when there is one), its cost, and the price edge."""
    m = m.join(pl.concat([books25.with_columns(pl.lit(None, dtype=pl.Int64).alias("T")), books26.select("game_id", "player_id", "books_avg", "books_best", "n_books", "T")],
                         how="diagonal"), on=["game_id", "player_id"], how="left")
    rows = []
    for r in m.iter_rows(named=True):
        candles = json.loads(r["candles"])
        at_kickoff = kickoff_price(candles, r["kickoff"])
        at_book = kickoff_price(candles, r["kickoff"], r["T"]) if r["T"] is not None else None
        use = at_book if r["T"] is not None else at_kickoff
        books = r["books_avg"] is not None and use is not None
        if use is None:
            books, use = False, at_kickoff
        if use is None:
            continue
        bid, ask, t = use
        c = cost(ask)
        rows.append({"season": r["season"], "week": r["week"], "game_id": r["game_id"], "player_id": r["player_id"], "market": "tds", "line": 0.5,
                     "venue": "Kalshi", "side": "over", "be": c, "mid": (bid + ask) / 2, "t": t,
                     "edge": r["books_avg"] - c if books else None, "next_gap": r["books_best"] / c - 1 if books else None,
                     "n_books": r["n_books"] if books else 0})
    return pl.DataFrame(rows, infer_schema_length=None)


def stage_offers() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    games, players = TD.Q.schedule(), N.read("players")
    feats = pl.concat([pl.read_parquet(N.DIR / "features" / f).select("game_id", "player_id") for f in ("player_game.parquet", "player_game_b12.parquet")]).unique()
    raw = markets()
    m = match(raw, feats, players)
    q25, _ = TD.old_quotes(2025, games, feats, players)
    d = build_offers(m, screen(q25.filter(pl.col("venue").is_in(BOOKS_2025))), screen(endzone()))
    d = d.join(TD.chances().drop("scored_1plus"), on=["game_id", "player_id"], how="left")
    d.write_parquet(CACHE / "offers.parquet")
    (CACHE / "matching.json").write_text(json.dumps({"markets": raw.height, "matched_to_a_player": m.height, "unmatched": raw.height - m.height,
                                                     "with_a_usable_kalshi_price": d.height}))
    print(f"markets {raw.height:,}; matched to a player {m.height:,}; with a usable Kalshi price {d.height:,}")
    print(d.group_by("season").agg(pl.len().alias("player-games"), pl.col("edge").count().alias("with a sportsbook price"), pl.col("p").count().alias("with TabFM"),
                                   (pl.col("p").is_not_null() & pl.col("edge").is_not_null()).sum().alias("with both"), pl.col("week").n_unique().alias("weeks")).sort("season"))


def pick(o: pl.DataFrame, rule: str, group: str) -> pl.DataFrame:
    """One Kalshi price per player and game, so a rule is a filter. group: BOTH, PRICE ONLY, MODEL ONLY (3%+ above the cost)."""
    likes = pl.col("p") > pl.col("be") if rule == "All" else pl.col("p") / pl.col("be") - 1 >= 0.03
    good = pl.col("edge") > 0 if rule != "TO" else pl.col("next_gap") >= 0.05
    if group == "BOTH":
        return o.filter(good & likes)
    if group == "PRICE ONLY":
        return o.filter(good)
    return o.filter(pl.col("p") / pl.col("be") - 1 >= 0.03)


def counts(o: pl.DataFrame) -> dict:
    out = {}
    for period, season in PERIODS.items():
        x = o.filter(pl.col("season") == season)
        for rule in RULES:
            b = pick(x, rule, "BOTH")
            n = b.height
            sd = float(np.sqrt(((1 - b["be"]) / b["be"]).mean() / n)) if n else None
            out[f"{period}|{rule}"] = {"bets_with_voids": n, "weeks": b.select(pl.struct("season", "week").n_unique()).item(),
                                       "smallest_detectable_return": None if sd is None else round(3.236 * sd, 4)}
    return out


def locked_files() -> list[Path]:
    return [PREREG, Path(__file__).resolve(), ROOT / "scripts/props_tabfm_td.py", ROOT / "scripts/fetch/kalshi_td.py", CACHE / "offers.parquet", CANDLES]


def stage_lock() -> None:
    assert not LOCK.exists(), "already locked"
    info = {"counts_before_any_result": counts(pl.read_parquet(CACHE / "offers.parquet")),
            "matching": json.loads((CACHE / "matching.json").read_text()), "sha256": {f.name: TD.sha(f) for f in locked_files()}}
    LOCK.write_text(json.dumps(info, indent=1) + "\n")
    print(json.dumps(info["counts_before_any_result"], indent=1))


def locked() -> None:
    want = json.loads(LOCK.read_text())["sha256"]
    bad = [f.name for f in locked_files() if want.get(f.name) != TD.sha(f)]
    assert not bad, f"changed since the lock: {bad}"
    assert subprocess.run(["git", "diff", "--quiet", "HEAD", "--", str(LOCK)], cwd=ROOT).returncode == 0 and \
        subprocess.run(["git", "ls-files", "--error-unmatch", str(LOCK)], cwd=ROOT, capture_output=True).returncode == 0, "the lock is not committed"


def graded(x: pl.DataFrame, y: pl.DataFrame) -> pl.DataFrame:
    """One row per player and game with a TabFM chance: TabFM's chance, Kalshi's middle price ("books" for the shared helpers), scored or not."""
    g = C.settle(x.filter(pl.col("p").is_not_null()), y).filter(pl.col("result") != "void")
    return g.with_columns(pl.col("mid").alias("books"), (pl.col("result") == "win").cast(pl.Float64).alias("scored"))


def evaluate(o: pl.DataFrame, y: pl.DataFrame) -> dict:
    tests, views = {}, {}
    for period, season in PERIODS.items():
        x = o.filter(pl.col("season") == season)
        for rule in RULES:
            b = C.settle(pick(x, rule, "BOTH"), y)
            tests[f"{period}|{rule}"] = TD.summary(b)
            views[f"{period}|{rule}|yes picks"] = TD.yes_picks(b)
            views[f"{period}|{rule}|price alone"] = TD.summary(C.settle(pick(x, rule, "PRICE ONLY"), y))
        views[f"{period}|TabFM only"] = TD.summary(C.settle(pick(x, "T1", "MODEL ONLY"), y))
        views[f"{period}|TabFM only|yes picks"] = TD.yes_picks(C.settle(pick(x, "T1", "MODEL ONLY"), y))
        g = graded(x, y)
        won = g["scored"].to_numpy()
        ll = lambda p: float(-(won * np.log(np.clip(p, 0.01, 0.99)) + (1 - won) * np.log(1 - np.clip(p, 0.01, 0.99))).mean())  # noqa: E731
        views[f"{period}|log loss"] = {"player_games": g.height, "tabfm": ll(g["p"].to_numpy()), "kalshi": ll(g["books"].to_numpy()),
                                       "tabfm_mean": float(g["p"].mean()), "kalshi_mean": float(g["books"].mean()), "scored_rate": float(won.mean())}
        views[f"{period}|bands"] = {"tabfm": TD.bands(g, "p"), "kalshi": TD.bands(g, "books")}
        views[f"{period}|top"] = {str(n): TD.top_picks(g, n) for n in TD.TOPS}
    ps = {k: (r["p"] if r["bets"] >= C.MIN_BETS and r["weeks"] >= C.MIN_WEEKS else 1.0) for k, r in tests.items()}
    adj = C.holm(ps)
    for k, r in tests.items():
        big = r["bets"] >= C.MIN_BETS and r["weeks"] >= C.MIN_WEEKS
        r["p_holm_6"] = adj[k]
        r["verdict"] = "CAN'T TELL" if not big else "PASS" if adj[k] <= 0.05 and r["roi"] > 0 else "NOT SHOWN"
    return {"tests": tests, "views": views}


def stage_test() -> None:
    locked()
    assert not RESULT.exists(), "already run"
    res = evaluate(pl.read_parquet(CACHE / "offers.parquet"), TD.results())
    OUT.mkdir(parents=True, exist_ok=True)
    RESULT.write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res["tests"], indent=1))


def stage_report() -> None:
    res, info = json.loads(RESULT.read_text()), json.loads(LOCK.read_text())
    lock, match_ = info["counts_before_any_result"], info["matching"]
    t, v = res["tests"], res["views"]
    pct = lambda x: "" if x is None or x != x else f"{100 * x:+.1f}%"  # noqa: E731
    share = lambda x: "" if x is None else f"{100 * x:.1f}%"  # noqa: E731
    cell = lambda r: "0" if not r.get("bets") else f"{r['bets']:,}, {pct(r['roi'])}"  # noqa: E731
    L = ["# TabFM on Kalshi's time-stamped anytime touchdown prices", "",
         "Rules: `docs/props_tabfm_kalshi_preregistration.md`. Written by `scripts/props_tabfm_kalshi.py report`. Research only.", "",
         "Yes only, at Kalshi's ask plus its fee. A bet in the six tests needs a good price (Kalshi cheaper than the sportsbooks'",
         "average) AND TabFM. **2025's sportsbook prices have no times**, and 2025 is not a fresh season: TabFM's results on it were",
         "already seen at sportsbook prices.", "",
         f"Kalshi markets in the regular seasons: {match_['markets']:,}; matched to a player {match_['matched_to_a_player']:,} ({match_['unmatched']:,} not: team",
         f"defenses, \"No Touchdown\" entries and names not on that game's player list); with a usable price {match_['with_a_usable_kalshi_price']:,}. 2026's sportsbook prices are the Endzone",
         "archive's (BetMGM, BetOnline, Bovada, DraftKings, FanDuel, Pinnacle); Kalshi's price is taken no later than the earliest of them.", "",
         "## Are TabFM's yes picks accurate?", "",
         "Each week's likeliest scorers, TabFM's list against Kalshi's (its middle price).", "",
         "| Season | Picks a week | TabFM's scored | Kalshi's scored | TabFM minus Kalshi, 95% range |", "|---|---|---|---|---|"]
    for period in PERIODS:
        for n in TD.TOPS:
            r = v[f"{period}|top"][str(n)]
            L.append(f"| {period} | {n} | {share(r['tabfm'])} | {share(r['books'])} | {100 * r['lo']:+.1f} to {100 * r['hi']:+.1f} points |")
    L += ["", "The yes bets (TabFM's chance, how often they scored, what the price needed):", "",
          "| Season | Rule | Picks | TabFM said | Scored | Needed |", "|---|---|---|---|---|---|"]
    for period in PERIODS:
        for rule, words in {**RULES, "TabFM only": "TabFM 3%+ above the cost, no price condition"}.items():
            r = v[f"{period}|{rule}|yes picks"]
            L.append(f"| {period} | {words} | {r['picks']:,} | " + ("|  |" if not r["picks"] else f"{share(r['tabfm_said'])} | {share(r['scored'])} | {share(r['price_needed'])} |"))
    L += ["", "When a chance is given in a range, how often the player scored:", "",
          "| Season | Chance | Players, TabFM | TabFM said | Scored | Players, Kalshi | Kalshi said | Scored |", "|---|---|---|---|---|---|---|---|"]
    for period in PERIODS:
        for a, b in zip(v[f"{period}|bands"]["tabfm"], v[f"{period}|bands"]["kalshi"]):
            L.append(f"| {period} | {100 * a['from']:.0f}-{100 * a['to']:.0f}% | {a['players']:,} | {share(a['said'])} | {share(a['scored'])} | {b['players']:,} | {share(b['said'])} | {share(b['scored'])} |")
    L += ["", "| Season | Player-games | TabFM log loss | Kalshi log loss | TabFM's average chance | Kalshi's | Scored |", "|---|---|---|---|---|---|---|"]
    for period in PERIODS:
        x = v[f"{period}|log loss"]
        L.append(f"| {period} | {x['player_games']:,} | {x['tabfm']:.3f} | {x['kalshi']:.3f} | {share(x['tabfm_mean'])} | {share(x['kalshi_mean'])} | {share(x['scored_rate'])} |")
    L += ["", "Log loss: lower is better.", "", "## The six betting tests", "",
          "| Season | Rule | Bets | Won | Return | 95% range | p, corrected | Result | Smallest return it could detect |", "|---|---|---|---|---|---|---|---|---|"]
    for period in PERIODS:
        for rule, words in RULES.items():
            r, d = t[f"{period}|{rule}"], lock[f"{period}|{rule}"]["smallest_detectable_return"]
            judged = r["verdict"] in ("PASS", "NOT SHOWN")
            L.append(f"| {period} | {words} | {r['bets']:,} | {r.get('wins', 0)} | {pct(r.get('roi'))} | " + (f"{pct(r['lo'])} to {pct(r['hi'])}" if judged else "too few bets")
                     + f" | {format(r['p_holm_6'], '.2f') if judged else ''} | {r['verdict']} | {'' if d is None else f'{100 * d:.0f}%'} |")
    L += ["", "**PASS:** 100+ bets over 10+ weeks, ahead, and it survives the correction for six tests. **NOT SHOWN:** it did not.",
          "**CAN'T TELL:** under 100 bets or 10 weeks.", "", "## Beside them (not tests)", "",
          "| Season | Rule | Price alone | Price AND TabFM |", "|---|---|---|---|"]
    for period in PERIODS:
        for rule, words in RULES.items():
            L.append(f"| {period} | {words} | {cell(v[f'{period}|{rule}|price alone'])} | {cell(t[f'{period}|{rule}'])} |")
    L += ["", "TabFM only (3%+ above the cost, no price condition, every week with a price):", "", "| Season | Bets | Return | 95% range |", "|---|---|---|---|"]
    for period in PERIODS:
        r = v[f"{period}|TabFM only"]
        L.append(f"| {period} | {r['bets']:,} | {pct(r.get('roi'))} | " + ("" if not r["bets"] else f"{pct(r['lo'])} to {pct(r['hi'])}") + " |")
    REPORT.write_text("\n".join(L) + "\n")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stage", choices=("offers", "lock", "test", "report"))
    a = ap.parse_args()
    {"offers": stage_offers, "lock": stage_lock, "test": stage_test, "report": stage_report}[a.stage]()
    print("DONE", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
