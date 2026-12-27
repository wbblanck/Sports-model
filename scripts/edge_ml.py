"""Moneylines for every model of the edge audit that forecasts a margin (docs/edge_audit/moneyline.md). Research only: no order, no pick list.

    python scripts/edge_ml.py quotes     moneyline prices by price maker, offers and every model's chance -> data/cache/edge_ml/ (never committed)
    python scripts/edge_ml.py lock       bet counts, smallest detectable returns and fingerprints -> docs/edge_audit/lock_moneyline.json
    python scripts/edge_ml.py test       the one run -> data/backtests/edge_audit/moneyline.json
    python scripts/edge_ml.py report     -> docs/edge_audit/moneyline_results.md

A moneyline is the spread at a line of 0: "over" is the home team winning, a tie is a push and returns the stake. Only `test` reads a result."""
from __future__ import annotations

import datetime as dt
import glob
import gzip
import json
import subprocess
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
import edge_game_frame as EF  # noqa: E402
import edge_games as EG  # noqa: E402
import edge_run as ER  # noqa: E402
import edge_td_test as T  # noqa: E402
from nflbet.audit import core as C  # noqa: E402
from nflbet.config import ROOT  # noqa: E402
from nflbet.engine import pricing  # noqa: E402
from nflbet.quant import line_test as LT  # noqa: E402
from nflbet.quant.odds import american_to_decimal as dec  # noqa: E402
from nflbet.sources import asb  # noqa: E402
from nflbet.sources.ids import TEAMS  # noqa: E402

HERE, AUDIT = ROOT / "data" / "cache" / "edge_ml", ROOT / "data" / "cache" / "edge_audit"
SCHED = Path("/tmp/gm/schedules.parquet")
RULES_DOC, LOCK = ROOT / "docs/edge_audit/moneyline.md", ROOT / "docs/edge_audit/lock_moneyline.json"
RESULT, REPORT = ROOT / "data/backtests/edge_audit/moneyline.json", ROOT / "docs/edge_audit/moneyline_results.md"
PERIODS = {"judged": (2022, 2023, 2024, 2025, 2026), "all": tuple(range(2014, 2027))}
RULES = {"All": "good price and the model's chance above the break-even", "T1": "good price and the model sees 3%+ value", "TO": "pays 5%+ more than the next best price and the model sees 3%+ value"}
HOURS = 6                                    # an exchange price older than this at kickoff is not compared with a sportsbook's last price
OFF = 0.08                                   # a book this far from the game's middle chance is taken for a stale or wrong price
BLEND = " + market, weighted on earlier seasons"
KEY = ["game_id", "side"]


# ------------------------------------------------------------------ prices

def price_makers(raw: list) -> dict:
    """(era, book) -> price maker: the audit's own groups (same spread quotes), then joined again where moneyline quotes agree in 60%+ of shared games.
    raw: game_id, book, spread, home and away spread price, home and away moneyline."""
    era = lambda g: next(e for e in EF.ERAS if e[0] <= int(g[:4]) <= e[1])  # noqa: E731
    one = EF.makers([r[:5] for r in raw])
    two = EF.makers([(g, one[(era(g), b)], h, a, None) for g, b, _, _, _, h, a in raw if h is not None and a is not None])
    return {k: two.get((k[0], v), v) for k, v in one.items()}


def quotes() -> pl.DataFrame:
    """One row per game and price maker: decimal moneylines after exchange fees, home first."""
    sched = pl.read_parquet(SCHED).filter(pl.col("game_type") == "REG", pl.col("season").is_between(2014, 2026))
    info = {r["game_id"]: r for r in sched.select("game_id", "season", "week", "home_team", "away_team", "gameday", "gametime").iter_rows(named=True)}
    raw = []
    for x in (AUDIT / "espn_odds.jsonl").open():
        r = json.loads(x)
        for b in r["books"]:
            if r["game_id"] in info and not any(n in b["book"].lower() for n in EF.NOT_BOOKS) and None not in (b["spread"], b["home"], b["away"]):
                raw.append((r["game_id"], b["book"], b["spread"], b["home"], b["away"], b["home_ml"], b["away_ml"]))
    who = price_makers(raw)
    era = lambda g: next(e for e in EF.ERAS if e[0] <= int(g[:4]) <= e[1])  # noqa: E731
    size: dict = defaultdict(int)
    for g, b, *_ in raw:
        size[(era(g), b)] += 1
    raw.sort(key=lambda r: (r[0], -size[(era(r[0]), r[1])], r[1]))
    rows, seen = [], set()

    def add(g, venue, home, away, t, src):
        if home and away and home > 1 and away > 1 and (g, venue) not in seen:
            seen.add((g, venue))
            rows.append((info[g]["season"], info[g]["week"], g, "game", "moneyline", 0.0, venue, float(home), float(away), t, src))
    for g, b, _, _, _, h, a in raw:
        if h is not None and a is not None and abs(h) >= 100 and abs(a) >= 100:
            add(g, "Pinnacle" if b.startswith("Pinnacle") else who[(era(g), b)], dec(h), dec(a), None, "espn")
    days = defaultdict(list)
    for g, r in info.items():
        days[frozenset(EF.OLD_NAMES.get(x, x) for x in (r["home_team"], r["away_team"]))].append((dt.date.fromisoformat(r["gameday"]), g))
    for r in asb.raw():
        d = r["Date"].date() if isinstance(r["Date"], dt.datetime) else r["Date"]
        if not dt.date(2014, 8, 1) <= d <= dt.date(2025, 3, 1):
            continue
        h, a = (EF.OLD_NAMES.get(x, x) for x in (asb.TEAMS.get(r[f"{s} Team"]) or asb.OLD.get(r[f"{s} Team"]) for s in ("Home", "Away")))
        g = next((g for day, g in days.get(frozenset((h, a)), []) if abs((day - d).days) <= 1), None)
        if g is None:
            continue
        p = [asb._f(r[f"{s} Odds Close"]) for s in ("Home", "Away")]
        if EF.OLD_NAMES.get(info[g]["home_team"], info[g]["home_team"]) != h:
            p.reverse()
        add(g, "Pinnacle" if d < dt.date(2018, 3, 1) else "bet365", *p, None, "asb")
    now = {(r["home_team"], r["away_team"]): g for g, r in info.items() if r["season"] == 2026}
    for path in sorted(glob.glob(str(ROOT / "data/live/novig_books/*")), reverse=True):        # newest first: the last look before kickoff is kept
        try:
            mk, ev = (json.load(gzip.open(f"{path}/{n}.json.gz")) for n in ("markets", "events"))
            t = EF.pricing_time(path)
        except (EOFError, FileNotFoundError):
            continue
        mk, ev = (list(x.values()) if isinstance(x, dict) else x for x in (mk, ev))
        names = {e["eventId"]: tuple(TEAMS.get(x) for x in e["description"].split(" @ ")) for e in ev if " @ " in e.get("description", "")}
        for m in mk:
            if m["marketType"] == "MONEY" and m["status"] == "OPEN" and m["startsTs"] / 1000 > t.timestamp() and len(m["outcomes"]) == 2:
                away, home = names.get(m["eventId"], (None, None))
                p = novig(m, home, away, t)
                if (home, away) in now and p and m["startsTs"] / 1000 - t.timestamp() <= HOURS * 3600:
                    add(now[(home, away)], "Novig", *p, t, "novig")
    return pl.DataFrame(rows, schema=["season", "week", "game_id", "player_id", "market", "line", "venue", "over", "under", "t", "src"], orient="row", schema_overrides={"t": pl.Datetime("us", "UTC")})


def novig(m: dict, home: str, away: str, t: dt.datetime) -> tuple | None:
    """Decimal price of home and away after the fee: buying a team fills the other team's resting bids. None under $100 of payout on either side."""
    bid = {EF.FIX.get(o["name"], o["name"]): o.get("bid") or {} for o in m["outcomes"]}
    if set(bid) != {home, away} or any(not b.get("price") or b["qty"] < EF.MIN_QTY for b in bid.values()):
        return None
    out = []
    for other in (away, home):
        p = 1 - Fraction(bid[other]["price"])
        out.append(1 / float(p + pricing.taker_fee(m["fee"], p, live=False, at=t)))
    return tuple(out)


def screen(q: pl.DataFrame, off: float | None = OFF) -> pl.DataFrame:
    """The audit's house-cut screen; then sportsbook prices whose no-cut home chance is more than 8 points from the middle of the game's sportsbooks go."""
    a, b = 1 / pl.col("over"), 1 / pl.col("under")
    q = q.filter((a + b - 1).is_between(-0.02, 0.10, closed="left")).with_columns((a / (a + b)).alias("_f"))
    mid = pl.col("_f").filter(pl.col("src") != "novig").median().over("game_id")
    if off is not None:
        q = q.filter(((pl.col("_f") - mid).abs() <= off) | mid.is_null() | (pl.col("src") == "novig"))
    return q.drop("_f")


def make_offers(q: pl.DataFrame) -> pl.DataFrame:
    return C.offers(q).with_columns((~pl.col("venue").is_in(EG.NOT_BETTABLE)).alias("bettable"))


def stage_quotes() -> None:
    HERE.mkdir(parents=True, exist_ok=True)
    q, sched = quotes(), pl.read_parquet(SCHED)
    q.write_parquet(HERE / "quotes.parquet")
    for name, off in (("offers", OFF), ("offers_with", None)):
        x = screen(q, off)
        o = make_offers(x)
        o.write_parquet(HERE / f"{name}.parquet")
        two = o.filter(pl.col("n_ind") >= 1)
        print(name, "quotes", q.height, "kept", x.height)
        print(two.group_by("season").agg(pl.col("game_id").n_unique().alias("games with 2+"), pl.col("venue").n_unique(), pl.col("game_id").filter(pl.col("edge") > 0, pl.col("bettable")).n_unique().alias("good price")).sort("season").rows())
    print(q.group_by("season", "venue").len().sort("season", "len", descending=[False, True]).group_by("season", maintain_order=True).agg(pl.format("{} {}", "venue", "len")).rows())
    line = o.with_columns(pl.lit("spread").alias("market"))                        # line 0: the chance of winning, given no tie
    c = pl.concat([EG.chances(line, sched, f) for f in ("game_models.parquet", "game_models_part2.parquet")], how="diagonal")
    c = c.filter(pl.col("market") == "spread").select("model", "game_id", "p", "forecast").sort("model", "game_id")
    assert c.unique(["model", "game_id"]).height == c.height and c["p"].is_between(0, 1).all()
    c.write_parquet(HERE / "chances.parquet")
    print("models", c["model"].n_unique())


# ------------------------------------------------------------------ the test

def chances() -> dict:
    return {str(m[0]): d.select("game_id", "p") for m, d in sorted(pl.read_parquet(HERE / "chances.parquet").group_by("model"), key=lambda x: x[0])}


def view(o: pl.DataFrame, p: pl.DataFrame) -> pl.DataFrame:
    d = o.join(p, on="game_id", how="left", maintain_order="left")
    return d.with_columns(pl.when(pl.col("side") == "under").then(1 - pl.col("p")).otherwise("p").alias("p"))


def pick(o: pl.DataFrame, rule: str, group: str) -> pl.DataFrame:
    """At most one bet a game, by the audit's own function (largest price edge first)."""
    o = o.filter(pl.col("bettable"))
    if rule != "All" and group in ("BOTH", "MODEL ONLY"):
        o = o.filter(pl.col("p") / pl.col("be") - 1 >= 0.03)
    if rule == "TO" and group != "MODEL ONLY":
        return C.pick(o.filter(pl.col("next_gap") >= 0.05).with_columns(pl.col("next_gap").alias("edge")), group)
    return C.pick(o, group)


def one_game(o: pl.DataFrame, y: pl.DataFrame) -> pl.DataFrame:
    """One graded row a game, home side: `fair` is the plain average over all its price makers and the four ways of removing the house cut. Ties are left out."""
    d = o.filter(pl.col("side") == "over").join(o.filter(pl.col("side") == "under").select("game_id", "venue", pl.col("be").alias("be2")), on=["game_id", "venue"])
    d = d.with_columns(pl.Series("fair", C.fair_first(d["be"].to_numpy(), d["be2"].to_numpy()).mean(0)))
    d = d.with_columns(pl.col("fair").mean().over("game_id")).unique("game_id", keep="first", maintain_order=True)
    d = C.settle(d.drop("p", strict=False), y).filter(pl.col("result").is_in(["win", "loss"]))
    return d.select("season", "week", "game_id", "fair", (pl.col("result") == "win").cast(pl.Float64).alias("won"))


def loss(p, won) -> np.ndarray:
    p = np.clip(np.asarray(p, float), 0.01, 0.99)
    return -(won * np.log(p) + (1 - won) * np.log(1 - p))


def accuracy(g: pl.DataFrame, p: pl.DataFrame) -> dict:
    """How much lower the model's log loss is than the market's, by week; and how often its favorite won."""
    d = g.join(p, on="game_id", how="inner", maintain_order="left")
    if not d.height:
        return {"games": 0}
    won, m, f = (d[c].to_numpy() for c in ("won", "p", "fair"))
    a, b = loss(m, won), loss(f, won)
    c = C.cluster_t(b - a, (d["season"] * 100 + d["week"]).to_numpy())
    return {"games": d.height, "weeks": c["weeks"], "log_loss": float(a.mean()), "log_loss_market": float(b.mean()), "better_by": c["roi"], "lo": c["lo"], "hi": c["hi"], "p": c["p"],
            "winner_right": float(((m > 0.5) == (won == 1)).mean()), "winner_right_market": float(((f > 0.5) == (won == 1)).mean())}


def blended(g: pl.DataFrame, fair: pl.DataFrame, models: dict) -> dict:
    """Each model blended with the market, as the audit did: log-odds of the market + a + w x (model minus market), a and w from earlier seasons with 500+ games."""
    out = {}
    for m, p in models.items():
        d, all_ = g.join(p, on="game_id"), fair.join(p, on="game_id")
        X = np.column_stack([np.ones(d.height), ER.logit(d["p"]) - ER.logit(d["fair"])])
        s, parts = d["season"].to_numpy(), []
        for (year,), z in all_.group_by("season"):
            e = s < year
            if e.sum() >= 500:
                a, w = ER.logistic(X[e], d["won"].to_numpy()[e], ER.logit(d["fair"])[e])[0]
                f = ER.logit(z["fair"])
                parts.append(z.select("game_id").with_columns(pl.Series("p", 1 / (1 + np.exp(-(f + a + w * (ER.logit(z["p"]) - f)))))))
        if parts:
            out[m + BLEND] = pl.concat(parts)
    return out


def market(o: pl.DataFrame) -> pl.DataFrame:
    """season, game_id, fair (home) for every game with two price makers, no result read."""
    y = o.select("game_id", "player_id", "market").unique().with_columns(pl.lit(1.0).alias("y"))
    return one_game(o.filter(pl.col("n_ind") >= 1), y).select("season", "game_id", "fair")


def counts(o: pl.DataFrame, models: dict) -> dict:
    out, two = {}, o.filter(pl.col("n_ind") >= 1).select("season", "week", "game_id").unique()
    for m, p in models.items():
        x = view(o, p).filter(pl.col("p").is_not_null())
        for q, seasons in PERIODS.items():
            z, g = x.filter(pl.col("season").is_in(seasons)), two.filter(pl.col("season").is_in(seasons)).join(p, on="game_id")
            row = {"games": g.height, "weeks": g.select(pl.struct("season", "week").n_unique()).item()}
            for r in RULES:
                b = pick(z, r, "BOTH")
                row[r] = {"bets": b.height, "weeks": b.select(pl.struct("season", "week").n_unique()).item(), "sd": float(np.sqrt(((1 - b["be"]) / b["be"]).mean() / b.height)) if b.height else None}
            out[f"{m}|{q}"] = row
    fam = {q: [f"{k}|{r}" for k, v in out.items() if k.endswith("|" + q) for r in RULES if v[r]["bets"] >= C.MIN_BETS and v[r]["weeks"] >= C.MIN_WEEKS] for q in PERIODS}
    acc = {q: [k for k, v in out.items() if k.endswith("|" + q) and v["games"] >= C.MIN_BETS and v["weeks"] >= C.MIN_WEEKS] for q in PERIODS}
    for k, v in out.items():
        for r in RULES:
            sd = v[r].pop("sd")
            v[r]["smallest_detectable_return"] = None if sd is None else round(T.factor(len(fam[k.rsplit("|", 1)[1]])) * sd, 3)
    return {"betting_tests": fam, "accuracy_tests": acc, "counts": out}


def locked_files() -> list[Path]:
    return [RULES_DOC, Path(__file__).resolve(), *[ROOT / x for x in ("scripts/edge_game_frame.py", "scripts/edge_games.py", "scripts/edge_run.py", "scripts/edge_td_test.py", "src/nflbet/quant/line_test.py", "src/nflbet/audit/core.py")],
            AUDIT / "game_models.parquet", AUDIT / "game_models_part2.parquet", *[HERE / f"{n}.parquet" for n in ("quotes", "offers", "offers_with", "chances")]]


def prints() -> dict:
    return {**{str(f.relative_to(ROOT)): T.sha(f) for f in locked_files()}, SCHED.name: T.sha(SCHED)}


def stage_lock() -> None:
    assert not LOCK.exists(), "already locked"
    c = counts(pl.read_parquet(HERE / "offers.parquet"), chances())
    LOCK.write_text(json.dumps({**c, "sha256": prints()}, indent=1) + "\n")
    for q in PERIODS:
        k = f"average of all models|{q}"
        print(q, len(c["betting_tests"][q]), "betting tests,", len(c["accuracy_tests"][q]), "accuracy tests;", k, c["counts"][k])


def locked() -> dict:
    lock = json.loads(LOCK.read_text())
    bad = [k for k, v in prints().items() if lock["sha256"].get(k) != v]
    assert not bad, f"changed since the lock: {bad}"
    git = lambda *a: subprocess.run(["git", *a, "--", str(LOCK)], cwd=ROOT, capture_output=True).returncode == 0  # noqa: E731
    assert git("diff", "--quiet", "HEAD") and git("ls-files", "--error-unmatch"), "the lock is not committed"
    return lock


def weekly(b: pl.DataFrame, weeks: np.ndarray) -> np.ndarray:
    """Profit by week over the staked total: what the shared-luck check flips."""
    w = (b["season"] * 100 + b["week"]).to_numpy()
    return np.array([b["profit"].to_numpy()[w == k].sum() for k in weeks]) / b.height


def judge(o: pl.DataFrame, models: dict, y: pl.DataFrame, fam: dict, acc: dict) -> dict:
    out, series = {}, defaultdict(dict)
    games = one_game(o.filter(pl.col("n_ind") >= 1), y)
    for m, p in models.items():
        x = view(o, p).filter(pl.col("p").is_not_null())
        for q, seasons in PERIODS.items():
            z, g = x.filter(pl.col("season").is_in(seasons)), games.filter(pl.col("season").is_in(seasons))
            row = {"accuracy": accuracy(g, p)}
            for r in RULES:
                b = C.settle(pick(z, r, "BOTH"), y).filter(pl.col("result") != "void")
                row[r] = {**T.summary(b), "price alone, same games": T.summary(C.settle(pick(z, r, "PRICE ONLY"), y))}
                if b.height:
                    row[r]["label"] = C.label(b)
                    row[r]["split"] = {n: T.summary(b.filter(e)) for n, e in {"favorites": pl.col("be") > 0.5, "underdogs": pl.col("be") <= 0.5, "home": pl.col("side") == "over", "road": pl.col("side") == "under"}.items()}
                    row[r]["seasons"] = {str(s): T.summary(b.filter(pl.col("season") == s)) for s in sorted(b["season"].unique())}
                    row[r]["win_pct"] = row[r]["wins"] / max(1, b.filter(pl.col("result") != "push").height)
                if f"{m}|{q}|{r}" in fam.get(q, []):
                    series[q][f"{m}|{q}|{r}"] = b
            row["model alone"] = T.summary(C.settle(pick(z.filter(pl.col("n_ind") >= 1), "T1", "MODEL ONLY"), y))
            out[f"{m}|{q}"] = row
    for q in PERIODS:
        cell = {k: out[k.rsplit("|", 1)[0]][k.rsplit("|", 1)[1]] for k in series[q]}
        enough = {k: v["bets"] >= C.MIN_BETS and v["weeks"] >= C.MIN_WEEKS for k, v in cell.items()}
        h = C.holm({k: v["p"] if enough[k] else 1.0 for k, v in cell.items()})
        if cell:
            weeks = np.unique(np.concatenate([(b["season"] * 100 + b["week"]).to_numpy() for b in series[q].values()]))
            rw = LT.stepdown(np.stack([weekly(b, weeks) for b in series[q].values()])[:, None, :], draws=20_000)
        for i, (k, v) in enumerate(cell.items()):
            v |= {"p_holm": h[k], "p_shared_luck": float(rw[i]), "verdict": "CAN'T TELL" if not enough[k] else "PASS" if h[k] <= 0.05 and v["roi"] > 0 else "NOT SHOWN"}
        a = {k: out[k]["accuracy"] for k in acc.get(q, [])}
        for k, v in C.holm({k: v["p"] for k, v in a.items()}).items():
            a[k] |= {"p_holm": v, "verdict": "PASS" if v <= 0.05 and a[k]["better_by"] > 0 else "NOT SHOWN"}
    return out


def results() -> pl.DataFrame:
    return EG.results(pl.read_parquet(SCHED)).filter(pl.col("market") == "spread").with_columns(pl.lit("moneyline").alias("market"))


def stage_test() -> None:
    lock = locked()
    assert not RESULT.exists(), "already run"
    y, o, m = results(), pl.read_parquet(HERE / "offers.parquet"), chances()
    g = one_game(o.filter(pl.col("n_ind") >= 1), y)
    none = o.with_columns(pl.lit(None, dtype=pl.Float64).alias("p"))
    alone = {q: {r: T.summary(C.settle(pick(none.filter(pl.col("season").is_in(s)), r, "PRICE ONLY"), y)) for r in RULES} for q, s in PERIODS.items()}
    res = {"price alone, all games": alone, "models": judge(o, m, y, lock["betting_tests"], lock["accuracy_tests"]), "blends, not judged": judge(o, blended(g, market(o), m), y, {}, {}),
           "with prices far from the other books": {k: {r: {x: v for x, v in row[r].items() if x in ("bets", "roi")} for r in RULES} for k, row in judge(pl.read_parquet(HERE / "offers_with.parquet"), m, y, {}, {}).items()}}
    RESULT.write_text(json.dumps(res, indent=1) + "\n")
    print("written")


def stage_report() -> None:
    lock, res = locked(), json.loads(RESULT.read_text())
    pct = lambda x: "" if x is None or x != x else f"{100 * x:+.1f}%"  # noqa: E731
    one = lambda x: "" if x is None or x != x else f"{100 * x:.1f}%"  # noqa: E731
    short = lambda r: "0" if not r.get("bets") else f"{r['bets']}, {pct(r['roi'])}"  # noqa: E731
    num = lambda x: "" if x is None else f"{x:.2f}"  # noqa: E731
    M, names = res["models"], sorted({k.rsplit("|", 1)[0] for k in res["models"]})
    title = {"judged": "2022-2026, the judged seasons", "all": "2014-2026, every season (weaker: the models were partly chosen on them)"}
    L = ["# Moneylines for every model that forecasts a margin: results", "", "Rules: `docs/edge_audit/moneyline.md`. Written by `scripts/edge_ml.py report`. Research only, $5 flat, one bet a game.", "",
         "**ESPN's saved prices and the archive's closing prices carry no times, so two of them may not have been live together.** A good price before 2026 may not have existed when the bet was offered.", ""]
    for q in PERIODS:
        L += [f"## {title[q]}", "", f"### Win chances against the market's ({len(lock['accuracy_tests'][q])} tests)", "", "Log loss: lower is better. The market is the average no-cut chance of the game's price makers.", "",
              "| Model | Games | Log loss, model | Log loss, market | Model better by (95% range) | p, corrected | Result | Picked the winner | Market's favorite won |", "|---|---|---|---|---|---|---|---|---|"]
        for m in sorted(names, key=lambda n: -(M[f"{n}|{q}"]["accuracy"].get("better_by") or -9)):
            a = M[f"{m}|{q}"]["accuracy"]
            if a["games"]:
                L.append(f"| {m} | {a['games']:,} | {a['log_loss']:.4f} | {a['log_loss_market']:.4f} | {a['better_by']:+.4f} ({a['lo']:+.4f} to {a['hi']:+.4f}) | {num(a.get('p_holm'))} | {a.get('verdict', 'NOT JUDGED')} | {one(a['winner_right'])} | {one(a['winner_right_market'])} |")
        L += ["", f"### The betting rules ({len(lock['betting_tests'][q])} tests)", ""]
        for r, words in RULES.items():
            L += [f"**{r}: {words}.** The price alone, every game: {short(res['price alone, all games'][q][r])}.", "",
                  "| Model | Bets | Won | Needed | Return | 95% range | p | p, corrected | p, shared luck | Result | Could detect | Favorites | Underdogs | Home | Road | With prices that look wrong left in | Blended with the market |", "|" + "---|" * 17]
            for m in names:
                v = M[f"{m}|{q}"][r]
                if not v["bets"]:
                    continue
                s, d = v["split"], lock["counts"][f"{m}|{q}"][r]["smallest_detectable_return"]
                L.append(f"| {m} | {v['bets']} | {one(v['win_pct'])} | {one(v['avg_break_even'])} | {pct(v['roi'])} | {'under 20 bets' if v['bets'] < 20 else pct(v['lo']) + ' to ' + pct(v['hi'])} | {num(v['p'])} | {num(v.get('p_holm'))} | {num(v.get('p_shared_luck'))} | "
                         + f"{v.get('verdict', 'CAN' + chr(39) + 'T TELL')} | {'' if d is None else f'{100 * d:.0f}%'} | " + " | ".join(short(s[k]) for k in ("favorites", "underdogs", "home", "road"))
                         + f" | {short(res['with prices far from the other books'][m + '|' + q][r])} | {short(res['blends, not judged'].get(m + BLEND + '|' + q, dict()).get(r, dict()))} |")
            L.append("")
    REPORT.write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    {"quotes": stage_quotes, "lock": stage_lock, "test": stage_test, "report": stage_report}[sys.argv[1]]()
