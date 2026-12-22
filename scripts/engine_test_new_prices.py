"""Side look for Test N (docs/engine_newmarkets_preregistration.md): the engines against 2024-2025 DraftKings lines in
five of the new markets. Descriptive only: no pass or fail, nothing is tuned or added from it.

  python scripts/engine_test_new_prices.py --dry-run     2024-2025 lines are NOT read: the code path on made-up lines
                                                         for 2023, printed and not written
  python scripts/engine_test_new_prices.py --run-once    once, after the accuracy test, with a clean working tree
"""
import gzip
import json
import subprocess
import sys

import numpy as np
import polars as pl

import engine_test_m as TM
import engine_test_new as TN
from nflbet.config import ROOT
from nflbet.engine import newtest as NT
from nflbet.engine.data import nflverse as N
from nflbet.props import core
from nflbet.sources import ids

DK, EDGE = "68", 0.03
MARKETS = {"anytime_td": "tds", "pass_td": "pass_td", "pass_int": "pass_int", "pass_rush_yds": "pass_rush_yds",
           "rush_rec_yds": "rush_rec_yds"}                       # Action Network market -> ours
RESULT = TN.BT / "engine_test_new_prices.json"
ROWS = TN.BT / "engine_test_new_prices_rows.csv.gz"
REPORT = ROOT / "docs" / "engine" / "test_new_markets_prices.md"


def implied(o: float) -> float:
    return 100 / (o + 100) if o > 0 else -o / (-o + 100)


def payout(o: float) -> float:
    """Profit on a winning 1-unit stake at American odds."""
    return o / 100 if o > 0 else 100 / -o


def lines(season: int) -> tuple[pl.DataFrame, dict]:
    """DraftKings lines of the five markets, screened. Anytime TD keeps the yes price; the rest need both sides, a
    half-point line, no-vig P(over) 0.35-0.65 and hold under 10%."""
    d = core.load_lines(season, where=(pl.col("book_id") == DK) & pl.col("market").is_in(list(MARKETS)))
    # load_lines does not check anytime TD for duplicates: one "1 or more" yes price per player and game, or refuse.
    atd = d.filter(pl.col("market") == "anytime_td")
    assert atd.filter(pl.col("line").is_not_null() & ~pl.col("line").is_in([0.0, 0.5])).height == 0, "anytime TD row at another line"
    assert atd.unique(["week", "an_game_id", "an_player_id"]).height == atd.height, "two anytime TD rows for one player and game"
    out, drop = [], {}
    for r in d.iter_rows(named=True):
        m = MARKETS[r["market"]]
        base = {"season": season, "week": r["week"], "home": ids.TEAM_FIX.get(r["home"], r["home"]),
                "away": ids.TEAM_FIX.get(r["away"], r["away"]), "player": r["player"], "nkey": ids.norm_name(r["player"]), "market": m}
        if m == "tds":
            over = r["yes_odds"] if r["yes_odds"] is not None else r["over_odds"]
            if over is None:
                drop["no yes price"] = drop.get("no yes price", 0) + 1
                continue
            out.append({**base, "line": 0.5, "over": float(over), "under": None, "fair": None})
            continue
        if r["over_odds"] is None or r["under_odds"] is None:
            drop["one side missing"] = drop.get("one side missing", 0) + 1
            continue
        o, u = implied(r["over_odds"]), implied(r["under_odds"])
        fair, hold = o / (o + u), o + u - 1
        if r["line"] % 1 != 0.5:
            drop["whole-number line"] = drop.get("whole-number line", 0) + 1
        elif not (0.35 <= fair <= 0.65) or hold >= 0.10:
            drop["fails the price screens"] = drop.get("fails the price screens", 0) + 1
        else:
            out.append({**base, "line": float(r["line"]), "over": float(r["over_odds"]), "under": float(r["under_odds"]), "fair": fair})
    schema = {"season": pl.Int64, "week": pl.Int64, "home": pl.Utf8, "away": pl.Utf8, "player": pl.Utf8, "nkey": pl.Utf8,
              "market": pl.Utf8, "line": pl.Float64, "over": pl.Float64, "under": pl.Float64, "fair": pl.Float64}
    return pl.DataFrame(out, schema=schema), drop


def engine_probabilities(df: pl.DataFrame, seasons) -> dict:
    """(engine, market) -> {row index: histogram of the runs}, for every row whose position takes the market and who
    played (B: rows with both parts forecast), with the test's own seeds and parameters."""
    from nflbet.engine import registry
    P = TN.load_params()
    pos = lambda m: df["position"].is_in(list(registry.load()[m].positions)).to_numpy() & df["played"].to_numpy()
    store: dict = {}

    def keeper(engine):
        def keep(market, idx, x):
            x = np.clip(np.asarray(x, int), 0, NT.KMAX[market])
            for i, row in zip(idx, x):
                store.setdefault((engine, market), {})[int(i)] = np.bincount(row, minlength=NT.KMAX[market] + 1)
        return keep

    masks = {m: pos(m) for m in MARKETS.values()}
    _, broke, same = TN.run_a(P, df, seasons, masks, keeper("A"))
    if broke or not same:
        raise SystemExit(f"REFUSED: accounting violations {broke}, six markets unchanged {same}")
    TN.run_b(P, df, seasons, {m: masks[m] for m in TN.COMBOS}, keeper("B"))
    return store


def p_over(hist: np.ndarray, line: float) -> float:
    return float(hist[int(np.floor(line)) + 1:].sum() / hist.sum())


def evaluate(j: pl.DataFrame) -> dict:
    """One engine-market's matched rows (p: engine P(over), y: outcome, over / under odds, fair, season, week)."""
    week = (j["season"] * 100 + j["week"]).to_numpy()
    p, y, line = j["p"].to_numpy(), j["y"].to_numpy(), j["line"].to_numpy()
    hit = (y > line).astype(float)
    out = {"n": j.height, "engine_p": float(p.mean()), "actual": float(hit.mean())}
    if j["fair"].null_count() == 0:
        fair = j["fair"].to_numpy()
        diff = NT.log_loss(p, hit) - NT.log_loss(fair, hit)
        lo, hi = np.quantile(NT.boot_means(diff, week), [0.025, 0.975])
        out.update({"price_p": float(fair.mean()), "logloss_diff": float(diff.mean()), "logloss_interval": [float(lo), float(hi)]})
    else:
        out["price_p"] = float(np.mean([implied(o) for o in j["over"].to_list()]))       # includes the book's margin
    sides = []                                                 # (week, season, profit, won)
    for pr, h, o, u, w, s in zip(p, hit, j["over"].to_list(), j["under"].to_list(), week, j["season"].to_list()):
        edges = [(pr - implied(o), o, h == 1)]
        if u is not None:
            edges.append(((1 - pr) - implied(u), u, h == 0))
        edge, odds, won = max(edges, key=lambda t: t[0])
        if edge >= EDGE:
            sides.append((int(w), int(s), payout(odds) if won else -1.0, bool(won)))
    out["sides"] = len(sides)
    for name, sub in [("all", sides)] + [(str(s), [t for t in sides if t[1] == s]) for s in sorted(set(j["season"].to_list()))]:
        if not sub:
            continue
        prof, w = np.array([t[2] for t in sub]), np.array([t[0] for t in sub])
        lo, hi = np.quantile(NT.boot_means(prof, w), [0.025, 0.975])
        out[name] = {"sides": len(sub), "wins": int(sum(t[3] for t in sub)), "profit": float(prof.sum()),
                     "roi": float(prof.mean()), "interval": [float(lo), float(hi)]}
    return out


def match(ln: pl.DataFrame, df: pl.DataFrame, players: pl.DataFrame) -> tuple[pl.DataFrame, dict]:
    """Game by season, week and teams, then the player by Test M's name rule among the game's feature rows."""
    games = (N.read("schedules").select("game_id", "season", "week", "home_team", "away_team")
             .with_columns([pl.col(c).replace(ids.TEAM_FIX) for c in ("home_team", "away_team")]))
    j = ln.join(games, left_on=["season", "week", "home", "away"], right_on=["season", "week", "home_team", "away_team"], how="left")
    drop = {"no game": j.filter(pl.col("game_id").is_null()).height}
    j, d2 = TM.match(j.filter(pl.col("game_id").is_not_null()), df.select("game_id", "player_id"), players)
    drop.update({k.replace("not on the projected list", "not on the active list"): v for k, v in d2.items()})
    return j, drop


def run(seasons, ln: pl.DataFrame, drops: dict, write: bool) -> int:
    df = TN.frame(seasons)
    players = N.read("players")
    j, d2 = match(ln, df, players)
    drops.update(d2)
    store = engine_probabilities(df, seasons)
    key = {(g, p): i for i, (g, p) in enumerate(zip(df["game_id"].to_list(), df["player_id"].to_list()))}
    out, rows = {}, []
    for eng, m in [("A", m) for m in MARKETS.values()] + [("B", m) for m in TN.COMBOS]:
        hists = store.get((eng, m), {})
        sub = j.filter(pl.col("market") == m).with_columns(
            pl.Series("_i", [key.get((g, p), -1) for g, p in j.filter(pl.col("market") == m).select("game_id", "player_id").iter_rows()], dtype=pl.Int64))
        keep = sub.filter(pl.col("_i").is_in(list(hists)))
        idx = keep["_i"].to_list()
        keep = keep.with_columns(pl.Series("p", [p_over(hists[i], line) for i, line in zip(idx, keep["line"].to_list())], dtype=pl.Float64),
                                 pl.Series("y", df[f"y_{m}"].to_numpy()[idx]))
        if keep.height:
            out[f"{eng}|{m}"] = {**evaluate(keep), "lines": sub.height, "without_forecast_or_not_played": sub.height - keep.height}
            rows.append(keep.select("season", "week", "game_id", "player_id", "market", "line", "over", "under", "fair", "p", "y")
                        .with_columns(pl.lit(eng).alias("engine")))
    L = [f"# Test N side look: engines against {'/'.join(map(str, seasons))} DraftKings lines", "",
         "Descriptive only: **no pass or fail**. Pre-registration: docs/engine_newmarkets_preregistration.md. The line files",
         "carry no timestamps. No exchange fee. Paper side: engine probability at least 0.03 above the price's, 1 unit.", "",
         "## Forecast against the price", "",
         "| Engine | Market | Lines compared | Engine's average P(over) | Price's average P(over) | Actual over rate | Log loss, engine minus DraftKings no-vig (95% interval) |",
         "|---|---|---|---|---|---|---|"]
    for k, o in out.items():
        eng, m = k.split("|")
        ll = (f"{o['logloss_diff']:+.4f} ({o['logloss_interval'][0]:+.4f} to {o['logloss_interval'][1]:+.4f})" if "logloss_diff" in o
              else "yes price only (price includes the book's margin)")
        L.append(f"| {TN.ENGINE[eng]} | {TN.LABEL[m]} | {o['n']:,} | {o['engine_p']:.1%} | {o['price_p']:.1%} | {o['actual']:.1%} | {ll} |")
    L += ["", "## Paper sides at DraftKings' price", "",
          "| Engine | Market | Season | Sides | Won | Profit (units) | ROI (95% interval) |", "|---|---|---|---|---|---|---|"]
    for k, o in out.items():
        eng, m = k.split("|")
        for s in ["all"] + [str(s) for s in seasons]:
            if s in o:
                v = o[s]
                L.append(f"| {TN.ENGINE[eng]} | {TN.LABEL[m]} | {'both' if s == 'all' else s} | {v['sides']:,} | {v['wins']:,} | "
                         f"{v['profit']:+.1f} | {v['roi']:+.1%} ({v['interval'][0]:+.1%} to {v['interval'][1]:+.1%}) |")
    L += ["", "Lines left out: " + "; ".join(f"{k} {v:,}" for k, v in drops.items() if v) + ". Lines of players without a forecast or who did not play: "
          + "; ".join(f"{TN.ENGINE[k.split('|')[0]]} {TN.LABEL[k.split('|')[1]]} {o['without_forecast_or_not_played']:,}" for k, o in out.items()) + "."]
    print("\n".join(L))
    table = pl.concat(rows).write_csv().encode()                 # built on a dry run too, so a fault shows before the run
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    result = json.dumps({"commit": head, "drops": drops, "markets": out}, indent=1) + "\n"
    if write:
        with gzip.GzipFile(ROWS, "wb", mtime=0) as f:
            f.write(table)
        REPORT.write_text("\n".join(L) + "\n")
        RESULT.write_text(result)                                # last: its presence is what refuses a second run
    return 0


def made_up_lines(season: int = 2023) -> pl.DataFrame:
    """A line at -110 both ways on every eligible player of a tune season (anytime TD: +150 yes), to exercise the code."""
    df = TN.frame((season,))
    names = dict(N.read("players").select("gsis_id", "display_name").iter_rows())
    games = {r["game_id"]: (r["home_team"], r["away_team"]) for r in N.read("schedules").iter_rows(named=True)}
    out = []
    for m, line in (("tds", 0.5), ("pass_td", 1.5), ("pass_int", 0.5), ("pass_rush_yds", 249.5), ("rush_rec_yds", 59.5)):
        for r in df.filter(pl.Series(TN.sample(df, "A", m))).iter_rows(named=True):
            home, away = (ids.TEAM_FIX.get(t, t) for t in games[r["game_id"]])
            name = names.get(r["player_id"]) or ""
            out.append({"season": season, "week": r["week"], "home": home, "away": away, "player": name, "nkey": ids.norm_name(name),
                        "market": m, "line": line, "over": 150.0 if m == "tds" else -110.0,
                        "under": None if m == "tds" else -110.0, "fair": None if m == "tds" else 0.5})
    return pl.DataFrame(out, schema_overrides={"under": pl.Float64, "fair": pl.Float64}, infer_schema_length=None)


def main() -> int:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "--dry-run":
        return run((2023,), made_up_lines(), {}, write=False)
    if mode != "--run-once":
        print(__doc__)
        return 2
    dirty = subprocess.run(["git", "status", "--porcelain"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    frozen = json.loads(TN.FROZEN.read_text())
    same = frozen["params_sha256"] == {n: TN.sha_file(TN.BT / n) for n in TN.PARAMS}
    if RESULT.exists() or not TN.RESULT.exists() or not same or dirty:
        print(f"REFUSED: result exists={RESULT.exists()}, accuracy test run={TN.RESULT.exists()}, parameters match={same}, "
              f"uncommitted changes={bool(dirty)}")
        return 1
    drops: dict = {}
    frames = []
    for s in TN.TEST:
        ln, d = lines(s)
        frames.append(ln)
        for k, v in d.items():
            drops[k] = drops.get(k, 0) + v
    return run(TN.TEST, pl.concat(frames), drops, write=True)


if __name__ == "__main__":
    sys.exit(main())
