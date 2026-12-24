"""Anytime touchdown for the edge audit's models at Kalshi's time-stamped prices, "yes" side only (docs/edge_audit/anytime_td_kalshi.md).

    python scripts/edge_td_kalshi.py offers   one usable Kalshi price per player and game; no result is read
    python scripts/edge_td_kalshi.py ask      which player-games the slow models must answer, and links to the finished test's inputs and quick answers
    python scripts/edge_td_kalshi.py make <old|2026> slow <name> | <old|2026> blends | combine     edge_td.py's own stages, in this test's folder
    python scripts/edge_td_kalshi.py lock     bet counts, detectable returns and fingerprints, before any return
    python scripts/edge_td_kalshi.py test     the run, once
    python scripts/edge_td_kalshi.py report   docs/edge_audit/anytime_td_kalshi_results.md

The price, name and offer functions are copied from scripts/props_tabfm_kalshi.py at commit 589de19 (branch claude/project-thread-lnqs0d); grading, returns and accuracy are
edge_td_test.py's own. Prices and bets stay in data/cache (never committed); only totals are."""
from __future__ import annotations

import glob
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import polars as pl

import edge_td_test as T
from nflbet.audit import core as C
from nflbet.config import ROOT
from nflbet.engine.data import nflverse as N
from nflbet.sources.ids import norm_name
from nflbet.sources.venues import ks_fee

HERE = ROOT / "data" / "cache" / "edge_td_kalshi"
CANDLES, CHANCES = HERE / "candles.jsonl", HERE / "chances.parquet"
RULES_DOC, LOCK = T.DOCS / "anytime_td_kalshi.md", T.DOCS / "lock_anytime_td_kalshi.json"
RESULT, REPORT = T.OUT / "anytime_td_kalshi.json", T.DOCS / "anytime_td_kalshi_results.md"
JUDGED, BESIDE = "2025-2026", {"2025": (2025,), "2026": (2026,)}
PERIODS = {JUDGED: (2025, 2026), **BESIDE}
BOOKS_2025 = ("DraftKings", "FanDuel", "BetMGM")
MAX_SPREAD, HOURS = 0.10, 3
FEW = 20                                                             # no range is shown under this many bets


# ------------------------------------------------------------------ copied from scripts/props_tabfm_kalshi.py at 589de19

def dollars(c: dict, side: str) -> float | None:
    v = c.get(f"{side}_d") or c.get(side)
    if v is None:
        return None
    v = float(v)
    return v / 100 if v > 1 else v


def kickoff_price(candles: list[dict], kickoff: int, at: float | None = None) -> tuple[float, float, int] | None:
    """(bid, ask, candle end) of the last candle ending at or before `at` (default kickoff), no earlier than HOURS before kickoff, that has a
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
    return pl.concat(out).unique(["game_id", "player_id"], keep="none", maintain_order=True)


def endzone() -> pl.DataFrame:
    """2026 sportsbook yes prices of one moment per player and game: the latest capture, and each book's newest within 15 minutes of it.
    T is the earliest capture kept, so the Kalshi price taken at T is no later than any book's."""
    files = sorted(glob.glob(str(ROOT / "data/live/endzone/*.csv.gz")))
    d = pl.concat([pl.read_csv(f, infer_schema_length=0) for f in files], how="diagonal").filter(
        pl.col("market") == "player_anytime_td", pl.col("over_odds").is_not_null(), pl.col("gsis_id").is_not_null(),
        pl.col("minutes_before_scheduled_start").cast(pl.Float64) > 0)
    d = d.select("game_id", pl.col("gsis_id").alias("player_id"), pl.col("bookmaker").alias("venue"),
                 pl.col("over_odds").map_elements(lambda s: T.Q.DEC(float(s)), return_dtype=pl.Float64).alias("over"),
                 pl.col("captured_at").str.to_datetime(time_zone="UTC", time_unit="us").dt.epoch("s").alias("t"))
    d = d.with_columns(pl.col("t").max().over("game_id", "player_id").alias("T")).filter(pl.col("t") >= pl.col("T") - 900)
    d = d.sort("t").unique(["game_id", "player_id", "venue"], keep="last", maintain_order=True)
    return d.with_columns(pl.col("t").min().over("game_id", "player_id").alias("T")).drop("t")


def screen(q: pl.DataFrame) -> pl.DataFrame:
    """Drops a book under half the other books' average break-even, then one row per player and game: average and best (lowest) break-even."""
    keys = ["game_id", "player_id"]
    q = q.with_columns((1 / pl.col("over")).alias("b")).with_columns(pl.len().over(keys).alias("k"), pl.col("b").sum().over(keys).alias("s"))
    q = q.filter((pl.col("k") == 1) | (pl.col("b") >= 0.5 * (pl.col("s") - pl.col("b")) / (pl.col("k") - 1)))
    extra = [pl.col("T").first()] if "T" in q.columns else []
    return q.group_by(keys).agg(pl.col("b").mean().alias("books_avg"), pl.col("b").min().alias("books_best"), pl.len().alias("n_books"), *extra)


def build_offers(m: pl.DataFrame, books25: pl.DataFrame, books26: pl.DataFrame) -> pl.DataFrame:
    """One row per player and game: Kalshi's price (at the sportsbooks' time in 2026 when there is one), its cost, and the price edge."""
    m = m.join(pl.concat([books25.with_columns(pl.lit(None, dtype=pl.Int64).alias("T")), books26.select("game_id", "player_id", "books_avg", "books_best", "n_books", "T")],
                         how="diagonal"), on=["game_id", "player_id"], how="left", maintain_order="left")
    rows = []
    for r in m.iter_rows(named=True):
        candles = json.loads(r["candles"])
        at_kickoff = kickoff_price(candles, r["kickoff"])
        use = at_kickoff if r["T"] is None else kickoff_price(candles, r["kickoff"], r["T"])
        books = r["books_avg"] is not None and use is not None
        use = use or at_kickoff
        if use is None:
            continue
        bid, ask, t = use
        c = cost(ask)
        rows.append({"season": r["season"], "week": r["week"], "game_id": r["game_id"], "player_id": r["player_id"], "market": "tds", "line": 0.5,
                     "venue": "Kalshi", "side": "over", "be": c, "mid": (bid + ask) / 2, "t": t,
                     "edge": r["books_avg"] - c if books else None, "next_gap": r["books_best"] / c - 1 if books else None,
                     "n_ind": r["n_books"] if books else 0})
    return pl.DataFrame(rows, infer_schema_length=None)


# ------------------------------------------------------------------ this test

def stage_offers() -> None:
    games, players = T.Q.schedule(), N.read("players")
    feats = pl.concat([pl.read_parquet(N.DIR / "features" / f).select("game_id", "player_id") for f in ("player_game.parquet", "player_game_b12.parquet")]).unique()
    raw = markets()
    m = match(raw, feats, players)
    q, _ = T.old_quotes(2025, games, feats, players)
    q, e = q.filter(pl.col("venue").is_in(BOOKS_2025)), screen(endzone())
    for name, x in (("offers", T.without_wrong_prices(q)), ("offers_with", q)):
        d = build_offers(m, screen(x), e).sort(*T.K)
        d.write_parquet(HERE / f"{name}.parquet")
        print(name, d.height, d.group_by("season").agg(pl.len(), pl.col("edge").count().alias("with sportsbooks"), pl.col("week").n_unique()).sort("season").rows())
    (HERE / "matching.json").write_text(json.dumps({"markets": raw.height, "matched to a player": m.height, "with a usable price": d.height}))
    print((HERE / "matching.json").read_text())


def stage_ask() -> None:
    """The slow models answer only the player-games Kalshi priced; the quick models' answers and every input are the finished test's."""
    old = T.HERE
    for e in ("old", "2026"):
        (HERE / e / "scores").mkdir(parents=True, exist_ok=True)
        for f in sorted((old / e / "scores").glob("*.parquet")):
            if not f.name.startswith("slow_"):
                (HERE / e / "scores" / f.name).unlink(missing_ok=True)
                (HERE / e / "scores" / f.name).symlink_to(f)
    for n in ("frame.parquet", "engine_frame_B-1.2_B-1.2.parquet", "game_ridge_v2_forecasts_2018_2026.csv", "mh_game_inputs_2026.parquet", "sims", "tft_tds.npz"):
        (HERE / n).unlink(missing_ok=True)
        (HERE / n).symlink_to((old / n).resolve())
    o = pl.read_parquet(HERE / "offers.parquet").select("game_id", "player_id").unique()
    quick = pl.read_parquet(old / "chances.parquet").filter(pl.col("model") == "average of every model").select("game_id", "player_id")
    d = quick.join(o, on=["game_id", "player_id"], how="semi").sort("game_id", "player_id")
    d = d.with_columns(pl.col("game_id").str.slice(0, 4).cast(pl.Int64).alias("season"), pl.col("game_id").str.slice(5, 2).cast(pl.Int64).alias("week"), pl.lit("tds").alias("market"), pl.lit(0.5).alias("line"))
    d.write_parquet(HERE / "lines.parquet")
    print(d.group_by("season").len().sort("season").rows())


def stage_make() -> None:
    """edge_td.py and the audit's programs, unchanged; only the folder differs. T-props-2 is T-props-1 on touchdowns (every chance was identical), so it is copied."""
    import edge_td as ET
    ET.HERE = ET.EC.HERE = HERE
    ET.EC.INPUTS["2026"] = HERE / "mh_game_inputs_2026.parquet"
    sys.argv = ["edge_td.py", *sys.argv[2:]]
    if sys.argv[1] == "combine":
        for e in ("old", "2026"):
            d = pl.read_parquet(HERE / e / "scores" / "slow_T-props-1__tds.parquet")
            d.with_columns(pl.lit("T-props-2").alias("model")).write_parquet(HERE / e / "scores" / "slow_T-props-2__tds.parquet")
    ET.main()


def chances() -> dict:
    d = pl.read_parquet(CHANCES).filter(pl.col("market") == "tds", pl.col("line") == 0.5)
    assert d.unique(["model", "game_id", "player_id"]).height == d.height and d["p"].is_between(0, 1).all()
    out = {str(m[0]): g.select("game_id", "player_id", "p") for m, g in sorted(d.group_by("model"), key=lambda x: x[0])}
    out[T.TABFM] = pl.read_parquet(T.HERE / "tabfm.parquet").select("game_id", "player_id", "p")
    return out


def pick(o: pl.DataFrame, rule: str, group: str) -> pl.DataFrame:
    """One Kalshi price per player and game, so a rule is a filter. group: BOTH, PRICE ONLY, MODEL ONLY (3%+ above the cost)."""
    more = pl.col("p") / pl.col("be") - 1 >= 0.03
    good = pl.col("edge") > 0 if rule != "TO" else pl.col("next_gap") >= 0.05
    return o.filter({"BOTH": good & (pl.col("p") > pl.col("be") if rule == "All" else more), "PRICE ONLY": good, "MODEL ONLY": more}[group])


def judged(model: str) -> bool:
    return model not in (*T.NOT_JUDGED, T.TABFM)


def counts(o: pl.DataFrame, models: dict) -> dict:
    out = {}
    for m, p in models.items():
        x = T.with_model(o, p)
        for period, seasons in PERIODS.items():
            z = x.filter(pl.col("season").is_in(seasons))
            row = {"player_games": int(z["p"].count()), "weeks": z.filter(pl.col("p").is_not_null()).select(pl.struct("season", "week").n_unique()).item()}
            for rule in T.RULES:
                b = pick(z, rule, "BOTH")
                row[rule] = {"bets_with_voids": b.height, "weeks": b.select(pl.struct("season", "week").n_unique()).item(),
                             "sd": float(np.sqrt(((1 - b["be"]) / b["be"]).mean() / b.height)) if b.height else None}
            out[f"{m}|{period}"] = row
    family = [f"{k}|{r}" for k, row in out.items() for r in T.RULES if k.endswith("|" + JUDGED) and judged(k.split("|")[0]) and row[r]["bets_with_voids"] >= C.MIN_BETS and row[r]["weeks"] >= C.MIN_WEEKS]
    f = T.factor(len(family))
    for row in out.values():
        for r in T.RULES:
            sd = row[r].pop("sd")
            row[r]["smallest_detectable_return"] = None if sd is None else round(f * sd, 3)
    n = sum(1 for k in out if k.endswith("|" + JUDGED) and judged(k.split("|")[0]))
    weeks = max(row["weeks"] for k, row in out.items() if k.endswith("|" + JUDGED))
    # both lists of ten scoring about 45% of the time, with no player in common: the widest the weekly gap can be from luck alone
    gap = T.factor(n) * np.sqrt(2 * 0.45 * 0.55 / T.TOP_TEST / weeks)
    return {"judged_betting_tests": family, "factor": round(f, 3), "judged_accuracy_tests": n, "smallest_detectable_accuracy_gap_at_most": round(float(gap), 3), "counts": out}


def locked_files() -> list[Path]:
    return [RULES_DOC, Path(__file__).resolve(), ROOT / "scripts/edge_td_test.py", ROOT / "scripts/edge_td.py", ROOT / "src/nflbet/audit/core.py",
            CANDLES, HERE / "offers.parquet", HERE / "offers_with.parquet", CHANCES, T.HERE / "tabfm.parquet"]


def stage_lock() -> None:
    assert not LOCK.exists(), "already locked"
    c = counts(pl.read_parquet(HERE / "offers.parquet"), chances())
    LOCK.write_text(json.dumps({**c, "matching": json.loads((HERE / "matching.json").read_text()), "sha256": {str(f.relative_to(ROOT)): T.sha(f) for f in locked_files()}}, indent=1) + "\n")
    print(len(c["judged_betting_tests"]), "betting tests, factor", c["factor"], "accuracy tests", c["judged_accuracy_tests"], "gap", c["smallest_detectable_accuracy_gap_at_most"])


def locked() -> dict:
    lock = json.loads(LOCK.read_text())
    bad = [str(f.relative_to(ROOT)) for f in locked_files() if lock["sha256"].get(str(f.relative_to(ROOT))) != T.sha(f)]
    assert not bad, f"changed since the lock: {bad}"
    git = lambda *a: subprocess.run(["git", *a, "--", str(LOCK)], cwd=ROOT, capture_output=True).returncode == 0  # noqa: E731
    assert git("diff", "--quiet", "HEAD") and git("ls-files", "--error-unmatch"), "the lock is not committed"
    return lock


def graded(z: pl.DataFrame, y: pl.DataFrame) -> pl.DataFrame:
    """One row per player and game with a chance from the model; "books" is Kalshi's middle price, which has no house cut."""
    g = C.settle(z.filter(pl.col("p").is_not_null()), y).filter(pl.col("result") != "void")
    return g.with_columns(pl.col("mid").alias("books"), (pl.col("result") == "win").cast(pl.Float64).alias("scored"))


def judge(o: pl.DataFrame, models: dict, y: pl.DataFrame, family: list[str]) -> dict:
    out = {}
    for m, p in models.items():
        x = T.with_model(o, p)
        for period, seasons in PERIODS.items():
            z = x.filter(pl.col("season").is_in(seasons))
            g = graded(z, y)
            row = {"player_games": g.height}
            if g.height:
                won = g["scored"].to_numpy()
                row |= {"top": {str(n): T.top_picks(g, n) for n in T.TOPS}, "top_test": T.weekly_gap(g, T.TOP_TEST), "bands": {"model": T.bands(g, "p"), "books": T.bands(g, "books")},
                        "model_mean": float(g["p"].mean()), "books_mean": float(g["books"].mean()), "scored_rate": float(won.mean()),
                        "log_loss": T.log_loss(g["p"], won), "log_loss_books": T.log_loss(g["books"], won)}
            for rule in T.RULES:
                b = C.settle(pick(z, rule, "BOTH"), y)
                row[rule] = {**T.summary(b), "yes": T.yes_picks(b), "price alone, same players": T.summary(C.settle(pick(z.filter(pl.col("p").is_not_null()), rule, "PRICE ONLY"), y))}
            b = C.settle(pick(z, "T1", "MODEL ONLY"), y)
            row["model alone"] = {**T.summary(b), "yes": T.yes_picks(b)}
            out[f"{m}|{period}"] = row
    big = lambda r: r["bets"] >= C.MIN_BETS and r["weeks"] >= C.MIN_WEEKS  # noqa: E731
    cell = {k: out[k.rsplit("|", 1)[0]][k.rsplit("|", 1)[1]] for k in family}
    adj = C.holm({k: r["p"] if big(r) else 1.0 for k, r in cell.items()})
    for k, row in out.items():
        m, period = k.split("|")
        if period != JUDGED:
            continue
        for r in T.RULES:
            c, name = row[r], f"{k}|{r}"
            c["p_holm"] = adj.get(name)
            c["verdict"] = "NOT JUDGED" if not judged(m) else "CAN'T TELL" if name not in adj or not big(c) else "PASS" if adj[name] <= 0.05 and c["roi"] > 0 else "NOT SHOWN"
    acc = {k: r["top_test"] for k, r in out.items() if k.endswith("|" + JUDGED) and judged(k.split("|")[0])}
    for k, a in C.holm({k: r["p"] for k, r in acc.items()}).items():
        acc[k] |= {"p_holm": a, "verdict": "CAN'T TELL" if acc[k]["weeks"] < C.MIN_WEEKS else "PASS" if a <= 0.05 and acc[k]["gap"] > 0 else "NOT SHOWN"}
    return out


def stage_test() -> None:
    lock = locked()
    assert not RESULT.exists(), "already run"
    y, o = T.results(), pl.read_parquet(HERE / "offers.parquet")
    none = o.with_columns(pl.lit(None, dtype=pl.Float64).alias("p"))
    alone = {q: {r: T.summary(C.settle(pick(none.filter(pl.col("season").is_in(s)), r, "PRICE ONLY"), y)) for r in T.RULES} for q, s in PERIODS.items()}
    side = judge(pl.read_parquet(HERE / "offers_with.parquet"), chances(), y, [])
    keep = {k: {r: {x: v for x, v in row[r].items() if x != "verdict"} for r in T.RULES} for k, row in side.items() if k.endswith("|" + JUDGED)}
    RESULT.write_text(json.dumps({"price alone, all players": alone, "models": judge(o, chances(), y, lock["judged_betting_tests"]), "with BetMGM 2025 weeks 16-18": keep}, indent=1) + "\n")
    print("written")


def stage_report() -> None:
    lock = locked()
    res = json.loads(RESULT.read_text())
    M, cnt, got = res["models"], lock["counts"], lock["matching"]
    pct = lambda x: "" if x is None or x != x else f"{100 * x:+.1f}%"  # noqa: E731
    one = lambda x: "" if x is None or x != x else f"{100 * x:.1f}%"  # noqa: E731
    rng = lambda r: "" if r["bets"] < FEW else f"{pct(r['lo'])} to {pct(r['hi'])}"  # noqa: E731
    names = sorted((k.split("|")[0] for k in M if k.endswith("|" + JUDGED)), key=lambda m: (-(M[f"{m}|{JUDGED}"].get("top_test", {}).get("gap") or 0), m))
    top = lambda r: f"{one(r['top'][str(T.TOP_TEST)]['model'])} | {one(r['top'][str(T.TOP_TEST)]['books'])}" if "top" in r else " | "  # noqa: E731
    gap = lambda w: "" if not w else f"{100 * w['lo']:+.1f} to {100 * w['hi']:+.1f} points"  # noqa: E731
    L = ["# Anytime touchdown for the audit's models at Kalshi's time-stamped prices: results", "",
         "Rules: `docs/edge_audit/anytime_td_kalshi.md`. Written by `scripts/edge_td_kalshi.py report`. Research only, \"yes\" side only, $5 flat, one bet per player and game.", "",
         f"Kalshi markets in the regular seasons: {got['markets']:,}; matched to a player: {got['matched to a player']:,}; with a usable price: {got['with a usable price']:,}.",
         "**2025 and 2026 are not fresh**: most of these models' touchdown results on them were seen at sportsbook prices. **2025's sportsbook prices carry no times.**", "",
         "## Are the yes picks accurate?", "",
         f"Each week's {T.TOP_TEST} likeliest scorers by the model against the {T.TOP_TEST} likeliest by Kalshi's middle price, among the players both cover. Tested once per model on both seasons together, corrected for {lock['judged_accuracy_tests']} models.", "",
         "| Model | Weeks | Model's ten scored | Kalshi's ten scored | 95% range of the gap | p, corrected | Result | 2025: model | 2025: Kalshi | 2026: model | 2026: Kalshi |", "|---|---|---|---|---|---|---|---|---|---|---|"]
    for m in names:
        r = M[f"{m}|{JUDGED}"]
        t, w = r.get("top_test", {}), r.get("top", {}).get(str(T.TOP_TEST))
        L.append(f"| {m} | {t.get('weeks', 0)} | {top(r)} | {gap(w)} | {'' if 'p_holm' not in t else format(t['p_holm'], '.2f')} | {t.get('verdict', 'NOT JUDGED')} | "
                 + " | ".join(top(M[f"{m}|{q}"]) for q in BESIDE) + " |")
    L += ["", "## How often the player scored when the chance was in a range (both seasons)", "", "Each cell: players, what was said, what happened. Log loss: lower is better.", "",
          "| Model | " + " | ".join(f"{100 * a:.0f}-{100 * b:.0f}%" for a, b in zip(T.BANDS[:-1], T.BANDS[1:])) + " | Log loss, model | Log loss, Kalshi |", "|---|" + "---|" * (len(T.BANDS) + 1)]
    show = lambda b: "" if not b["players"] else f"{b['players']}: {one(b['said'])}, {one(b['scored'])}"  # noqa: E731
    whole = max((M[f"{m}|{JUDGED}"] for m in names), key=lambda r: r["player_games"])
    L.append("| Kalshi's middle price | " + " | ".join(show(b) for b in whole["bands"]["books"]) + f" |  | {whole['log_loss_books']:.4f} |")
    for m in sorted(names):
        r = M[f"{m}|{JUDGED}"]
        if "bands" in r:
            L.append(f"| {m} | " + " | ".join(show(b) for b in r["bands"]["model"]) + f" | {r['log_loss']:.4f} | {r['log_loss_books']:.4f} |")
    L += ["", f"## The betting rules, both seasons together ({len(lock['judged_betting_tests'])} tests)", "",
          "A good price: Kalshi's ask plus fee costs less than the sportsbooks' average break-even for the same player. Their house cut is in that average, so this is weaker than beating a fair price.", ""]
    for rule, words in T.RULES.items():
        a = res["price alone, all players"][JUDGED][rule]
        L += [f"### {rule}: {words}", "", f"The price alone, every player: {a['bets']:,} bets, {pct(a.get('roi'))}.", "",
              "| Model | Bets | Scored | Model said | Price needed | Return | 95% range | p, corrected | Result | Could detect | 2025 | 2026 | With BetMGM 2025 weeks 16-18 |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        short = lambda r: "0" if not r["bets"] else f"{r['bets']}, {pct(r['roi'])}"  # noqa: E731
        for m in sorted(names):
            r, d = M[f"{m}|{JUDGED}"][rule], cnt[f"{m}|{JUDGED}"][rule]["smallest_detectable_return"]
            if not r["bets"]:
                L.append(f"| {m} | 0 |  |  |  |  |  |  | {r['verdict']} |  | 0 | 0 | {short(res['with BetMGM 2025 weeks 16-18'][m + '|' + JUDGED][rule])} |")
                continue
            y = r["yes"]
            L.append(f"| {m} | {r['bets']} | {one(y['scored'])} | {one(y['model_said'])} | {one(y['price_needed'])} | {pct(r['roi'])} | {rng(r)} | {'' if r['p_holm'] is None or r['verdict'] != 'NOT SHOWN' and r['verdict'] != 'PASS' else format(r['p_holm'], '.2f')} | "
                     f"{r['verdict']} | {'' if d is None else f'{100 * d:.0f}%'} | {short(M[f'{m}|2025'][rule])} | {short(M[f'{m}|2026'][rule])} | {short(res['with BetMGM 2025 weeks 16-18'][m + '|' + JUDGED][rule])} |")
        L.append("")
    L += ["## The model alone, no price condition (not a test)", "", "Every yes the model puts 3%+ above Kalshi's cost. It does not ask for a good price, so it is not one of Will's two-condition rules.", "",
          "| Model | Bets | Scored | Model said | Price needed | Return | 95% range |", "|---|---|---|---|---|---|---|"]
    for m in sorted(names):
        r = M[f"{m}|{JUDGED}"]["model alone"]
        L.append(f"| {m} | {r['bets']:,} | " + (f"{one(r['yes']['scored'])} | {one(r['yes']['model_said'])} | {one(r['yes']['price_needed'])} | {pct(r['roi'])} | {rng(r)} |" if r["bets"] else " |  |  |  |  |"))
    REPORT.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    {"offers": stage_offers, "ask": stage_ask, "make": stage_make, "lock": stage_lock, "test": stage_test, "report": stage_report}[sys.argv[1]]()
