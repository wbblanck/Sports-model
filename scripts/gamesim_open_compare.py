"""Simulator vs the Tuesday opening line (docs/gamesim_open_preregistration.md).

Stages (each is its own command; the audit stage reads no outcome column):
  audit    <cache> <lines.csv>              coverage, joins, sign check -> docs/gamesim_open_audit.md
  simulate <cache> <out.pkl> [--heldout]    G2 and G3 fair margin and total for the registered samples (no outcome used)
  analyze  <cache> <lines.csv> <sim.pkl> [--heldout]   outcome join, tests, tables -> docs/gamesim_open_results*.md
The lines file is read from where it was cloned and is never copied into this repository."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from nflbet import config  # noqa: E402
from nflbet.gamesim import open_compare as O  # noqa: E402

ROOT = config.ROOT
SAMPLES = {"2024": (2024, range(2, 19)), "2025": (2025, range(2, 19)), "2026a": (2026, range(2, 13))}
HELD = {"2026h": (2026, range(2, 15))}  # Amendment 4: 2026 weeks 2-14 (was 14-18)
MARKET_COLS = ["game_id", "season", "week", "home_team", "away_team", "home_spread_open", "home_spread_last",
               "home_spread_open_source", "home_spread_last_source", "home_spread_open_timestamp",
               "total_line_open", "total_line_last", "total_line_open_source", "total_line_last_source",
               "home_spread_open_price", "away_spread_open_price", "under_price_open", "over_price_open"]


def sample_of(season, week, held):
    for name, (s, wk) in (HELD if held else SAMPLES).items():
        if season == s and week in wk:
            return name
    return None


def load_lines(path, held=False):
    x = pl.read_csv(path, infer_schema_length=20000, null_values=["", "NA"]).select(
        [c for c in MARKET_COLS if c in pl.read_csv(path, n_rows=0).columns]).filter(pl.col("season") >= 2024)
    x = x.with_columns(pl.struct(["season", "week", "home_team", "away_team"]).map_elements(
        lambda r: O.game_key(r["season"], r["week"], r["home_team"], r["away_team"]), return_dtype=pl.Utf8).alias("key"))
    return x.with_columns(pl.struct(["season", "week"]).map_elements(
        lambda r: sample_of(r["season"], r["week"], held), return_dtype=pl.Utf8).alias("sample")).filter(pl.col("sample").is_not_null())


def schedule(cache, with_outcome=False):
    cols = ["game_id", "season", "week", "game_type", "home_team", "away_team", "spread_line", "total_line", "location"]
    if with_outcome:
        cols += ["result", "total"]
    return pl.read_parquet(f"{cache}/schedules.parquet").filter(pl.col("game_type") == "REG").select(cols)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def audit(cache, lines_path, held=False):
    ln = load_lines(lines_path, held)
    sc = schedule(cache).with_columns(pl.struct(["season", "week", "home_team", "away_team"]).map_elements(
        lambda r: O.game_key(r["season"], r["week"], r["home_team"], r["away_team"]), return_dtype=pl.Utf8).alias("key"))
    sc = sc.filter(pl.struct(["season", "week"]).map_elements(lambda r: sample_of(r["season"], r["week"], held) is not None, return_dtype=pl.Boolean))
    j = sc.join(ln.select("key", "home_spread_last", "home_spread_open", "home_spread_open_timestamp", "total_line_open",
                          "home_spread_open_source", "home_spread_last_source"), on="key", how="left")
    L = ["# Opening-line test: data audit (no outcome column read)", "",
         f"- lines file sha256 `{sha256(lines_path)}`, size {Path(lines_path).stat().st_size} bytes (never committed)",
         f"- schedule games in the registered samples: {sc.height}; joined to a lines row: {sc.filter(pl.col('key').is_in(ln['key'].implode())).height}",
         ""]
    bad = j.filter(pl.col("home_spread_last").is_null() & pl.col("home_spread_open").is_null())
    L += [f"- games with no lines row or no values: {bad.height}"] + [f"  - {g}" for g in bad["game_id"].to_list()[:40]]
    both = j.drop_nulls(["home_spread_last", "spread_line"])
    exact = float((both["home_spread_last"] == both["spread_line"]).mean())
    neg = float((both["home_spread_last"] == -both["spread_line"]).mean())
    L += ["", f"- sign check: home_spread_last equals nflverse spread_line exactly on {exact:.3f} of {both.height} games; equals its negative on {neg:.3f}"]
    L += ["", "| sample | eligible schedule games | open spread | open timestamp | open total | close spread | close total |", "|---|---|---|---|---|---|---|"]
    j = j.with_columns(pl.struct(["season", "week"]).map_elements(lambda r: sample_of(r["season"], r["week"], held), return_dtype=pl.Utf8).alias("sample"))
    lj = ln.select("key", "home_spread_last", "total_line_last").rename({"home_spread_last": "cs", "total_line_last": "ct"})
    j = j.join(lj, on="key", how="left")
    for name, g in j.group_by("sample", maintain_order=True):
        L.append(f"| {name[0]} | {g.height} | {g['home_spread_open'].is_not_null().sum()} | {g['home_spread_open_timestamp'].is_not_null().sum()} | "
                 f"{g['total_line_open'].is_not_null().sum()} | {g['cs'].is_not_null().sum()} | {g['ct'].is_not_null().sum()} |")
    L += ["", "Open source counts (eligible games): " + json.dumps(j["home_spread_open_source"].value_counts().sort("home_spread_open_source").rows(), default=str)]
    L += ["Close source counts: " + json.dumps(j["home_spread_last_source"].value_counts().sort("home_spread_last_source").rows(), default=str)]
    ts = j.drop_nulls("home_spread_open_timestamp")["home_spread_open_timestamp"].str.slice(0, 10).str.to_date(strict=False).dt.weekday()
    L += ["Open timestamp weekday counts (1=Mon): " + json.dumps(sorted(ts.value_counts().rows()))]
    out = "\n".join(L) + "\n"
    (ROOT / "docs" / ("gamesim_open_audit_final.md" if held else "gamesim_open_audit.md")).write_text(out)
    print(out)


def simulate(cache, out_pkl, held=False, sims=1000):
    """G2 and G3 exactly as scripts/gamesim_confirm.py (constants frozen), for the registered samples. No outcome is used."""
    import pickle

    from nflbet.gamesim import engine as E, personnel as P, run as R, teams as TM

    k = json.loads((ROOT / "data" / "backtests" / "gamesim_constants.json").read_text())
    T = json.loads((ROOT / "data" / "backtests" / "gamesim_league.json").read_text())
    tb = E.Tables(T)
    pbp = pl.concat([pl.read_parquet(f"{cache}/pbp_{s}.parquet") for s in range(2015, 2027)], how="diagonal_relaxed")
    kicks, xps = R.kick_pools(pbp)
    fac = TM.factors(TM.game_stats(pbp, T), k["league"], k["h"], k["k"], k["r"])
    sched = pl.read_parquet(f"{cache}/schedules.parquet")
    games = sched.filter(pl.col("game_type") == "REG").select(
        "season", "week", "game_id", "home_team", "away_team", (pl.col("location") == "Neutral").alias("neutral"), "roof", "temp", "wind",
        "home_spread_odds", "away_spread_odds", "result", "spread_line")
    games = games.filter(pl.struct(["season", "week"]).map_elements(lambda r: sample_of(r["season"], r["week"], held) is not None, return_dtype=pl.Boolean))
    games = games.drop("result", "spread_line", "home_spread_odds", "away_spread_odds")  # outcome and market columns are not needed to simulate
    out2, _ = R.simulate_games(games, fac, tb, kicks, xps, k["hfa"], sims=sims, seed=101)
    qg = P.qb_games(pbp)
    pk = k["personnel"]
    qbd = P.qb_delta(sched, qg, P.QBRater(qg, pk["replacement"]))
    inj = P.injury_loss(pl.read_parquet(f"{cache}/injuries.parquet"), pl.read_parquet(f"{cache}/snaps.parquet"),
                        pl.read_parquet(f"{cache}/players.parquet"), sched)
    inp = P.inputs(qbd, inj, sched).filter(pl.col("game_id").is_in(games["game_id"].implode()))
    out3, _ = R.simulate_games(games, fac, tb, kicks, xps, k["hfa"], sims=sims, seed=101, shift=P.shifts(inp, pk["coefs"]))
    pickle.dump({"G2": out2, "G3": out3, "games": games, "sims": sims}, open(out_pkl, "wb"))
    print(f"simulated {games.height} games, G2 and G3, {sims} sims; mean fair G3 {out3['fair'].mean():.3f}, mean total G3 {out3['sim_total'].mean():.3f}")


def sign_flip(lines_path, cache):
    """Pre-registered sign rule: negate the file's spreads when they match nflverse spread_line only after negation."""
    sc = schedule(cache)
    ln = pl.read_csv(lines_path, infer_schema_length=20000, null_values=["", "NA"]).filter(pl.col("season") >= 2024)
    ln = ln.with_columns(pl.struct(["season", "week", "home_team", "away_team"]).map_elements(
        lambda r: O.game_key(r["season"], r["week"], r["home_team"], r["away_team"]), return_dtype=pl.Utf8).alias("key"))
    sc = sc.with_columns(pl.struct(["season", "week", "home_team", "away_team"]).map_elements(
        lambda r: O.game_key(r["season"], r["week"], r["home_team"], r["away_team"]), return_dtype=pl.Utf8).alias("key"))
    b = sc.join(ln.select("key", "home_spread_last"), on="key").drop_nulls(["home_spread_last", "spread_line"])
    return float((b["home_spread_last"] == -b["spread_line"]).mean()) > float((b["home_spread_last"] == b["spread_line"]).mean())


def build(cache, lines_path, sim_pkl, held):
    import pickle

    d = pickle.load(open(sim_pkl, "rb"))
    ln = load_lines(lines_path, held)
    if sign_flip(lines_path, cache):
        ln = ln.with_columns(-pl.col("home_spread_open"), -pl.col("home_spread_last"))
    sc = schedule(cache, True).with_columns(pl.struct(["season", "week", "home_team", "away_team"]).map_elements(
        lambda r: O.game_key(r["season"], r["week"], r["home_team"], r["away_team"]), return_dtype=pl.Utf8).alias("key"))
    x = sc.join(ln.drop("season", "week", "home_team", "away_team", "game_id"), on="key")
    for m in ("G2", "G3"):
        x = x.join(d[m].select("game_id", pl.col("fair").alias(f"fair_{m}"), pl.col("sim_total").alias(f"tot_{m}")), on="game_id")
    return x.with_columns((pl.col("season") * 100 + pl.col("week")).alias("cl")).sort("game_id")


def stats_for(x, m, B=O.B):
    """The six registered statistics, plus the paired close-line controls, for model m on frame x."""
    cl_ = lambda y: y["cl"].to_numpy()  # noqa: E731
    out = {}
    s = x.drop_nulls(["home_spread_open", "home_spread_last", f"fair_{m}", "result"])
    if s.height >= 5:
        o, c, f, r, cl = (s["home_spread_open"].to_numpy().astype(float), s["home_spread_last"].to_numpy().astype(float),
                          s[f"fair_{m}"].to_numpy(), s["result"].to_numpy().astype(float), cl_(s))
        out["O1_spread"] = O.slope_test(r, o, f - o, cl, B)
        out["O2_spread"] = O.move_test(c, o, f, cl, B)
        out["O3_spread"] = O.bet_test(*O.spread_bets(o, f, r, 1.5), cl, B)
        out["C1_spread_vs_close"] = O.slope_test(r, c, f - c, cl, B)
        out["C3_spread_vs_close"] = O.bet_test(*O.spread_bets(c, f, r, 1.5), cl, B)
        px = (s["home_spread_open_price"].to_numpy().astype(float), s["away_spread_open_price"].to_numpy().astype(float))
        out["S_price_spread"] = O.bet_test(*O.spread_bets(o, f, r, 1.5, price=px), cl, B)
        same = (s["home_spread_open_source"] == s["home_spread_last_source"]).to_numpy()
        if same.sum() >= 5:
            o_, f_, r_, cl_s = o[same], f[same], r[same], cl[same]
            out["S_samesource_spread"] = O.bet_test(*O.spread_bets(o_, f_, r_, 1.5), cl_s, B)
        out["thresholds_spread"] = {t: _thr(O.spread_bets(o, f, r, t)) for t in (0.5, 1.0, 1.5, 2.0, 3.0)}
        sel = np.abs(f - o) >= 1.5
        out["clv_spread_mean"] = float(O.clv_toward_bet(o, c, f)[sel].mean()) if sel.any() else None
        out["mae"] = {"sim": float(np.abs(f - r).mean()), "open": float(np.abs(o - r).mean()), "close": float(np.abs(c - r).mean()), "n": int(len(r))}
    t = x.drop_nulls(["total_line_open", "total_line_last", f"tot_{m}", "total"])
    if t.height >= 5:
        o, c, f, a, cl = (t["total_line_open"].to_numpy().astype(float), t["total_line_last"].to_numpy().astype(float),
                          t[f"tot_{m}"].to_numpy(), t["total"].to_numpy().astype(float), cl_(t))
        out["O1_total"] = O.slope_test(a, o, f - o, cl, B)
        out["O2_total"] = O.move_test(c, o, f, cl, B)
        out["O3_total"] = O.bet_test(*O.total_bets(o, f, a, 1.5), cl, B)
        out["C1_total_vs_close"] = O.slope_test(a, c, f - c, cl, B)
        out["C3_total_vs_close"] = O.bet_test(*O.total_bets(c, f, a, 1.5), cl, B)
        px = (t["over_price_open"].to_numpy().astype(float), t["under_price_open"].to_numpy().astype(float))
        out["S_price_total"] = O.bet_test(*O.total_bets(o, f, a, 1.5, price=px), cl, B)
        same = (t["total_line_open_source"] == t["total_line_last_source"]).to_numpy()
        if same.sum() >= 5:
            out["S_samesource_total"] = O.bet_test(*O.total_bets(o[same], f[same], a[same], 1.5), cl[same], B)
        out["thresholds_total"] = {t_: _thr(O.total_bets(o, f, a, t_)) for t_ in (0.5, 1.0, 1.5, 2.0, 3.0)}
        out["totals"] = {"sim": float(f.mean()), "open": float(o.mean()), "close": float(c.mean()), "actual": float(a.mean()),
                         "mae_sim": float(np.abs(f - a).mean()), "mae_open": float(np.abs(o - a).mean()), "mae_close": float(np.abs(c - a).mean()), "n": int(len(a))}
    return out


def _thr(b):
    sel, pnl, won, push = b
    return {"n": int(sel.sum()), "cover": float(won[~push].mean()) if (~push).any() else None, "roi": float(pnl.mean()) if len(pnl) else None}


FAMILY = ["O1_spread", "O1_total", "O2_spread", "O2_total", "O3_spread", "O3_total"]


def fmt(v):
    if v is None or v.get("est") is None:
        return "no bets / untestable"
    base = f"{v['est']:+.3f} [{v['lo']:+.3f}, {v['hi']:+.3f}] p={v['p']:.4f} n={v['n']}" if "n" in v and "weeks" not in v else \
        f"ROI {v['est']:+.1%} [{v['lo']:+.1%}, {v['hi']:+.1%}] p={v['p']:.4f}, {v['n']} bets, {v['weeks']} weeks, covers {v['cover']:.1%}"
    return base


def analyze(cache, lines_path, sim_pkl, held, B=O.B):
    from nflbet.quant.stats import holm_levels

    x = build(cache, lines_path, sim_pkl, held)
    res, names = {}, list(HELD if held else SAMPLES)
    parts = {n: x.filter(pl.col("sample") == n) for n in names}
    if not held:
        parts["pooled"] = x
    else:  # descriptive sub-rows beside the verdict sample (Amendment 4)
        parts["2026 wk 2-12 (already read)"] = x.filter(pl.col("week") <= 12)
        parts["2026 wk 13-14 (unread before this run)"] = x.filter(pl.col("week") >= 13)
    for n, y in parts.items():
        res[n] = {"games": y.height, **{m: stats_for(y, m, B) for m in ("G3", "G2")}}
    tag = "heldout" if held else "descriptive"
    L = [f"# Simulator vs the Tuesday opening line: {tag} results", "",
         "Pre-registration: docs/gamesim_open_preregistration.md (amendments 1-6). Statistic definitions are there; "
         f"intervals are 95% cluster-bootstrap percentile ({B} resamples, seed {O.SEED}); p is one-sided for 'above 0'.",
         f"Lines file sha256 `{sha256(lines_path)}`. Per-game lines are not committed; only these aggregates are.", ""]
    for n, r in res.items():
        L += [f"## {n} ({r['games']} games)", ""]
        for m in ("G3", "G2"):
            L += [f"### {m}" + (" (primary, registered family)" if m == "G3" else " (information-matched, descriptive)"), ""]
            for k in FAMILY + ["C1_spread_vs_close", "C3_spread_vs_close", "C1_total_vs_close", "C3_total_vs_close", "S_price_spread", "S_samesource_spread", "S_price_total", "S_samesource_total"]:
                L.append(f"- **{k}**: {fmt(r[m].get(k))}")
            if "mae" in r[m]:
                a = r[m]["mae"]
                L.append(f"- spread MAE vs result (n {a['n']}): sim {a['sim']:.3f}, open {a['open']:.3f}, close {a['close']:.3f}; mean CLV toward O3 side {r[m]['clv_spread_mean']}")
            if "totals" in r[m]:
                a = r[m]["totals"]
                L.append(f"- totals (n {a['n']}): mean sim {a['sim']:.2f}, open {a['open']:.2f}, close {a['close']:.2f}, actual {a['actual']:.2f}; MAE sim {a['mae_sim']:.3f}, open {a['mae_open']:.3f}, close {a['mae_close']:.3f}")
            for lab, key in (("spread", "thresholds_spread"), ("total", "thresholds_total")):
                if key in r[m]:
                    L.append(f"- O3 {lab} by threshold: " + "; ".join(f"{t}: {v['n']} bets, cover {v['cover'] if v['cover'] is None else format(v['cover'], '.1%')}, ROI {v['roi'] if v['roi'] is None else format(v['roi'], '+.1%')}" for t, v in r[m][key].items()))
            L.append("")
    if held:
        g = res["2026h"]["G3"]
        p = {k: (g[k]["p"] if g.get(k) and g[k].get("p") is not None else 1.0) for k in FAMILY}
        ok = {k: True for k in FAMILY}
        for k in ("O3_spread", "O3_total"):
            v = g.get(k)
            ok[k] = bool(v and v["n"] >= 30 and v["weeks"] >= 10)
        hl = holm_levels(p, 0.05, ok)
        L += ["## Verdict: Holm at 0.05 on the six G3 tests (O3 also needs 30+ bets in 10+ weeks)", "",
              "| test | p | Holm level | pass |", "|---|---|---|---|"] + [f"| {k} | {p[k]:.4f} | {hl[k][0]:.4f} | {'PASS' if hl[k][1] else 'FAIL'} |" for k in sorted(p, key=p.get)]
        res["verdict"] = {k: {"p": p[k], "level": hl[k][0], "pass": bool(hl[k][1])} for k in p}
    name = "heldout" if held else "descriptive"
    (ROOT / "data" / "backtests" / f"gamesim_open_{name}.json").write_text(json.dumps(res, indent=1, default=str))
    (ROOT / "docs" / f"gamesim_open_results_{name}.md").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    stage = sys.argv[1]
    held = "--heldout" in sys.argv
    args = [a for a in sys.argv[2:] if not a.startswith("--")]
    if stage == "audit":
        audit(args[0], args[1], held)
    elif stage == "analyze":
        if held:
            import datetime as dt

            sc = schedule(args[0], True).filter((pl.col("season") == 2026) & (pl.col("week") >= 14))
            sc = schedule(args[0], True).filter((pl.col("season") == 2026) & (pl.col("week") >= 2) & (pl.col("week") <= 14))
            if sc.height == 0 or sc["result"].is_null().any() or sc["week"].max() < 14:
                raise SystemExit("final stage refused: weeks 2-14 not complete in the schedule file")
        analyze(args[0], args[1], args[2], held)
    elif stage == "simulate":
        simulate(args[0], args[1], held)
    else:
        raise SystemExit(f"stage {stage} not implemented yet")
