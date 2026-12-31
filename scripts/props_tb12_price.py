"""Phase 1a and 1b of docs/props_tabpfn_b12_price_preregistration.md: T-props-2 and B-1.2 against DraftKings' lines, all six props.
Descriptive only (no verdict). 1a: Action Network DK NJ lines 2024-2025 weeks 2-18 (no timestamps). 1b: ParlayAPI DraftKings
snapshots 2026 weeks 5-13. Writes docs/props_tabpfn_b12_price_phase1.md and data/backtests/props_price_phase1.{json,csv}.

  python scripts/props_tb12_price.py
"""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
import gzip
import json
import sys
import time
from collections import Counter

import numpy as np
import polars as pl

import engine_b_tune as T
import props_ml_explore as E
import props_tb12_explore as X12
import props_tb12_freeze as FZ
from nflbet.props import core as PRC
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, forecast as FO
from nflbet.engine.challenger import joint as J
from nflbet.engine.data import nflverse as N, player_week as PW
from nflbet.engine.features import facts as F
from nflbet.propsml import arms as A, b12 as B, price as P
from nflbet.sources import ids, parlay

OUT_MD, OUT_JSON, OUT_CSV = ROOT / "docs" / "props_tabpfn_b12_price_phase1.md", ROOT / "data" / "backtests" / "props_price_phase1.json", ROOT / "data" / "backtests" / "props_price_phase1.csv"
PARLAY = ROOT / "data" / "live" / "parlay"
MARKETS = list(BL.MARKETS)
WEEKS_1B = tuple(range(5, 14))
SIMS = 4000


def fix(t):
    return ids.TEAM_FIX.get(t, t)


def an_props(seasons, games_) -> tuple[pl.DataFrame, Counter]:
    """Action Network DK NJ lines, six markets, with our game_id; screens applied."""
    drop, out = Counter(), []
    key = {(r["season"], r["week"], r["home"], r["away"]): r["game_id"] for r in games_.iter_rows(named=True)}
    for s in seasons:
        d = PRC.load_lines(s).filter((pl.col("book") == "DK NJ") & pl.col("market").is_in(MARKETS) & (pl.col("week") >= B.FIRST_WEEK))
        for r in d.iter_rows(named=True):
            if r["over_odds"] is None or r["under_odds"] is None:
                drop["quote: one-sided"] += 1
                continue
            why = P.passes_screens(r["line"], r["over_odds"], r["under_odds"])
            if why:
                drop[f"prop: {why}"] += 1
                continue
            gid = key.get((s, r["week"], fix(r["home"]), fix(r["away"])))
            if gid is None:
                drop["prop: game not matched"] += 1
                continue
            out.append({"season": s, "week": r["week"], "game_id": gid, "player": r["player"], "nkey": ids.norm_name(r["player"]), "market": r["market"],
                        "line": r["line"], "over": r["over_odds"], "under": r["under_odds"]})
    return pl.DataFrame(out), drop


def parlay_props(kickoffs: dict, week_of: dict) -> tuple[pl.DataFrame, Counter]:
    """DraftKings props per game from the last ParlayAPI snapshot stamped before kickoff (engine_test_m.dk_props rules), with prices."""
    names = sorted(p.name for p in PARLAY.glob("*.json.gz"))
    out, drop, cache = [], Counter(), {}
    for gid, ko in kickoffs.items():
        _, _, away, home = gid.split("_")
        snap = FO.snapshot_before(names, ko, max_hours=72.0)
        if snap is None:
            drop["game: no DraftKings snapshot before kickoff"] += 1
            continue
        if snap not in cache:
            cache[snap] = parlay.parse(json.load(gzip.open(PARLAY / snap, "rt")))
        d = cache[snap].filter((pl.col("book") == "dk") & (pl.col("game") == ids.game_key(fix(away), fix(home))) & pl.col("market").is_in(MARKETS))
        for r in d.iter_rows(named=True):
            why = P.passes_screens(r["line"], r["over"], r["under"])
            if why:
                drop[f"prop: {why}"] += 1
                continue
            out.append({"season": 2026, "week": week_of[gid], "game_id": gid, "player": r["player"], "nkey": r["nkey"], "market": r["market"],
                        "line": r["line"], "over": r["over"], "under": r["under"], "snapshot": snap})
    return pl.DataFrame(out), drop


def match(props: pl.DataFrame, df: pl.DataFrame, players: pl.DataFrame) -> tuple[pl.DataFrame, Counter]:
    """player_id by full normalized name, else last name + first initial, among the game's feature rows (never guessed)."""
    who = df.select("game_id", "player_id").unique().join(players.select(pl.col("gsis_id").alias("player_id"), "display_name"), on="player_id", how="left")
    pool: dict = {}
    for g, pid, name in who.iter_rows():
        pool.setdefault(g, []).append((pid, ids.norm_name(name or ""), ids.last_name(name or "")))
    pids, drop = [], Counter()
    for g, nkey, player in props.select("game_id", "nkey", "player").iter_rows():
        got = None
        for k, val in ((1, nkey), (2, ids.last_name(player))):
            hits = {p[0] for p in pool.get(g, []) if p[k] == val}
            if k == 2 and len(hits) == 1:       # same last name and initial: the first name must be able to be the same person's
                hits = {p[0] for p in pool.get(g, []) if p[0] in hits and ids.same_first(player, p[1])}
            if len(hits) == 1:
                got = hits.pop()
                break
            if len(hits) > 1:
                drop["prop: player ambiguous"] += 1
                got = False
                break
        if got is None:
            drop["prop: player not found among the game's rows"] += 1
        pids.append(got or None)
    return props.with_columns(pl.Series("player_id", pids, dtype=pl.Utf8)).filter(pl.col("player_id").is_not_null()), drop


def score_props(df: pl.DataFrame, props: pl.DataFrame, P12: dict, model: A.FrozenT) -> tuple[pl.DataFrame, Counter]:
    """Attach P(over) from T-props-2 and B-1.2 and the outcome to each prop whose player is in that market's model sample."""
    drop = Counter()
    masks = X12.masks_from_week2(df)
    runs, _ = J.simulate(P12, P12["rho"], df, masks, SIMS, np.random.default_rng(7))
    out = []
    for market in MARKETS:
        rows, X, y = B.prep(df, market)
        pos = {(g, p): i for i, (g, p) in enumerate(rows.select("game_id", "player_id").iter_rows())}
        pm = props.filter(pl.col("market") == market)
        idx, keep = [], []
        for j, (g, p) in enumerate(pm.select("game_id", "player_id").iter_rows()):
            i = pos.get((g, p))
            if i is None:
                drop["prop: player not in the model sample (unlisted, ineligible, or did not play)"] += 1
            else:
                idx.append(i)
                keep.append(j)
        if not idx:
            continue
        pm = pm[keep]
        cdf = model.cdf(market, X[idx], T.KMAX[market])
        lines = pm["line"].to_numpy()
        p_t = np.array([P.p_over_cdf(cdf[k], lines[k]) for k in range(len(idx))])
        p_b = np.array([P.p_over_runs(runs[market][i], lines[k]) for k, i in enumerate(idx)])
        out.append(pm.with_columns(pl.Series("p_t", p_t), pl.Series("p_b", p_b), pl.Series("y", y[idx])))
        print(market, len(idx), flush=True)
    return pl.concat(out), drop


def boot(d: np.ndarray, week: np.ndarray) -> dict:
    return E.boot(d, week)


def tables(pr: pl.DataFrame, label: str):
    p_dk = np.array([P.quote(o, u)[0] for o, u in pr.select("over", "under").iter_rows()])
    yo = (pr["y"].to_numpy() > pr["line"].to_numpy()).astype(float)
    wk = (pr["season"] * 100 + pr["week"]).to_numpy()
    ll = {"DK": P.log_loss(p_dk, yo), "T": P.log_loss(pr["p_t"].to_numpy(), yo), "B": P.log_loss(pr["p_b"].to_numpy(), yo)}
    res = {"n": pr.height, "weeks": int(len(np.unique(wk))), "slices": {}}
    mk = pr["market"].to_numpy()
    for name, k in (("ALL", np.ones(len(yo), bool)), *((m, mk == m) for m in MARKETS)):
        if k.sum() < 5:
            continue
        s = {"n": int(k.sum()), "dk": float(ll["DK"][k].mean()), "t": float(ll["T"][k].mean()), "b": float(ll["B"][k].mean()),
             "t_dk": boot(ll["T"][k] - ll["DK"][k], wk[k]), "b_dk": boot(ll["B"][k] - ll["DK"][k], wk[k]), "t_b": boot(ll["T"][k] - ll["B"][k], wk[k])}
        res["slices"][name] = s
    ps = {m: res["slices"][m]["t_dk"]["p"] for m in MARKETS if m in res["slices"]}
    pb = {m: res["slices"][m]["b_dk"]["p"] for m in MARKETS if m in res["slices"]}
    for m, rej in E.holm(ps).items():
        res["slices"][m]["t_dk_holm"] = bool(rej and res["slices"][m]["t_dk"]["mean"] < 0)
    for m, rej in E.holm(pb).items():
        res["slices"][m]["b_dk_holm"] = bool(rej and res["slices"][m]["b_dk"]["mean"] < 0)
    # calibration: five equal-count bins of each model's P(over)
    res["calibration"] = {}
    for name, col in (("T", "p_t"), ("B", "p_b"), ("DK", None)):
        p = p_dk if col is None else pr[col].to_numpy()
        order = np.argsort(p, kind="stable")
        res["calibration"][name] = [{"mean_p": float(p[b].mean()), "over_rate": float(yo[b].mean()), "n": int(len(b))} for b in np.array_split(order, 5)]
    # disagreement buckets at DraftKings' price, both sides of every prop
    res["buckets"] = {}
    for name, col in (("T", "p_t"), ("B", "p_b")):
        recs = []
        for (o, u, pm_, line, y_), w in zip(pr.select("over", "under", col, "line", "y").iter_rows(), wk):
            over_hit = float(y_ > line)
            for side in ("over", "under"):
                d = P.decimal(o if side == "over" else u)
                pm = pm_ if side == "over" else 1 - pm_
                ev, hit = pm * d - 1, over_hit if side == "over" else 1 - over_hit
                recs.append((ev, d - 1 if hit else -1.0, hit, 1 / d, w))
        a = np.array(recs)
        b = np.digitize(a[:, 0], [0.0, 0.03, 0.06])
        rows_ = [{"bucket": ["<0", "0-3%", "3-6%", "6%+"][i], "bets": int((b == i).sum()), "win": float(a[b == i, 2].mean()) if (b == i).any() else None,
                  "implied": float(a[b == i, 3].mean()) if (b == i).any() else None, "roi": float(a[b == i, 1].mean()) if (b == i).any() else None} for i in range(4)]
        ids_, inv = np.unique(a[:, 4], return_inverse=True)
        rng = np.random.default_rng(7)
        x = b.astype(float)

        # week-clustered bootstrap of the OLS slope of the bet result on the bucket index
        cnt = np.bincount(inv).astype(float)
        sx, sy, sxx, sxy = (np.bincount(inv, weights=v) for v in (x, a[:, 1], x * x, x * a[:, 1]))
        pick = rng.integers(0, len(ids_), size=(10000, len(ids_)))
        n_, X_, Y_, XX, XY = (v[pick].sum(axis=1) for v in (cnt, sx, sy, sxx, sxy))
        sl = (XY - X_ * Y_ / n_) / np.maximum(XX - X_ * X_ / n_, 1e-12)
        full = (sxy.sum() - sx.sum() * sy.sum() / cnt.sum()) / max(sxx.sum() - sx.sum() ** 2 / cnt.sum(), 1e-12)
        res["buckets"][name] = {"rows": rows_, "slope": float(full), "lo": float(np.quantile(sl, 0.025)), "hi": float(np.quantile(sl, 0.975))}
    return res


def render(label: str, drops: Counter, res: dict) -> list[str]:
    f = lambda d: f"{d['mean']:+.4f} ({d['lo']:+.4f} to {d['hi']:+.4f})"
    L = [f"## {label}", "", f"{res['n']:,} props over {res['weeks']} weeks. Dropped (count by reason): " + "; ".join(f"{k} {v:,}" for k, v in sorted(drops.items())), "",
         "Log loss (lower is better); differences are model minus DraftKings, 95% week-clustered interval; Holm over six markets within a model.", "",
         "| Slice | Props | DraftKings | T-props-2 | B-1.2 | T-props-2 minus DK | B-1.2 minus DK | T-props-2 minus B-1.2 |", "|---|---|---|---|---|---|---|---|"]
    for k, s in res["slices"].items():
        th = " (Holm)" if s.get("t_dk_holm") else ""
        bh = " (Holm)" if s.get("b_dk_holm") else ""
        L.append(f"| {k} | {s['n']:,} | {s['dk']:.4f} | {s['t']:.4f} | {s['b']:.4f} | {f(s['t_dk'])}{th} | {f(s['b_dk'])}{bh} | {f(s['t_b'])} |")
    L += ["", "Calibration, five equal-count bins (mean P(over) -> observed over rate):", "", "| Source | Bin 1 | Bin 2 | Bin 3 | Bin 4 | Bin 5 |", "|---|---|---|---|---|---|"]
    for name, bins in res["calibration"].items():
        L.append(f"| {name} | " + " | ".join(f"{b['mean_p']:.2f} -> {b['over_rate']:.2f}" for b in bins) + " |")
    for name, bk in res["buckets"].items():
        L += ["", f"Disagreement buckets, {'T-props-2' if name == 'T' else 'B-1.2'} (both sides of every prop at DraftKings' price; backtest table, not bets). "
              f"Slope of ROI on bucket {bk['slope']:+.3f} ({bk['lo']:+.3f} to {bk['hi']:+.3f}):", "",
              "| Model EV | Bets | Win rate | Implied | ROI (1 unit) |", "|---|---|---|---|---|"]
        for r in bk["rows"]:
            L.append(f"| {r['bucket']} | {r['bets']:,} | " + (f"{r['win']:.1%} | {r['implied']:.1%} | {r['roi']:+.1%}" if r["bets"] else "n/a | n/a | n/a") + " |")
    return L


def main() -> int:
    t0 = time.time()
    P12 = X12.frozen_b12()
    model = A.FrozenT(FZ.NPZ)
    frozen = json.loads(FZ.REC.read_text())
    assert FZ.record_of(FZ.NPZ) == {k: v for k, v in frozen.items() if k != "features_sha256_fit"}, "frozen T-props-2 record does not match"
    players, sched = N.read("players"), N.read("schedules")
    games_ = F.games(sched)
    L = ["# T-props-2 and B-1.2 against DraftKings' lines (phase 1, descriptive)", "",
         "Pre-registration: docs/props_tabpfn_b12_price_preregistration.md. Written by `scripts/props_tb12_price.py`. No verdict: phase 1a has no timestamps",
         "and phase 1b rebuilds 2026 forecasts from nflverse with the injury-report stand-in for the list. All six markets; only pass_att passed the accuracy gate.", ""]
    out, frames = {}, []
    # 1a
    df = T.load((2024, 2025))
    props, d1 = an_props((2024, 2025), games_)
    props, d2 = match(props, df, players)
    d1.update(d2)
    pr, d3 = score_props(df, props, P12, model)
    d1.update(d3)
    res = tables(pr, "1a")
    out["1a"] = res
    L += render("Phase 1a: Action Network DK NJ lines, 2024-2025 weeks 2-18", d1, res)
    frames.append(pr.with_columns(pl.lit("1a").alias("phase")).select("phase", "season", "week", "game_id", "player_id", "market", "line", "over", "under", "y", "p_t", "p_b"))
    print("1a done", time.time() - t0, flush=True)
    # 1b
    feats = pl.read_parquet(N.DIR / "features" / T.FEATURES).filter((pl.col("season") == 2026) & pl.col("week").is_in(list(WEEKS_1B)))
    pw, _ = PW.build(N.read("player_stats", [2026]), N.read("snap_counts", [2026]), players)
    df26 = feats.join(pw.select("player_id", "game_id", *T.OUTCOMES), on=["player_id", "game_id"], how="left")
    df26 = df26.with_columns([pl.col(c).fill_null(0) for c in T.OUTCOMES])
    g26 = games_.filter((pl.col("season") == 2026) & pl.col("week").is_in(list(WEEKS_1B)))
    props, d1 = parlay_props(dict(g26.select("game_id", "kickoff").iter_rows()), dict(g26.select("game_id", "week").iter_rows()))
    props, d2 = match(props, df26, players)
    d1.update(d2)
    pr, d3 = score_props(df26, props, P12, model)
    d1.update(d3)
    res = tables(pr, "1b")
    out["1b"] = res
    L += [""] + render("Phase 1b: ParlayAPI DraftKings, 2026 weeks 5-13", d1, res)
    frames.append(pr.with_columns(pl.lit("1b").alias("phase")).select("phase", "season", "week", "game_id", "player_id", "market", "line", "over", "under", "y", "p_t", "p_b"))
    pl.concat(frames).write_csv(OUT_CSV)
    OUT_JSON.write_text(json.dumps(out, indent=1, default=float) + "\n")
    L += ["", f"Wall time {(time.time() - t0) / 60:.1f} min."]
    OUT_MD.write_text("\n".join(L) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
