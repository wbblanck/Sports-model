"""B-1.2 against B-1.1 on 2026 (docs/b12_vs_b11_2026_plan.md). Descriptive; nothing frozen or live changes.

Needs data/cache/engine/features/player_game_b12_with2026.parquet (engine_b12_features.build over 2010-2026).
Arms: B-1.2 (frozen parameters) and B-1.1 as it runs live (frozen parameters, live-style list share). Same rows, seeds, runs.
  accuracy: CRPS on 2026 weeks 2-13, eligible/played/listed rows, vs the frozen baseline and between the arms.
  props:    DraftKings props of weeks 11-13 (engine_test_m screens and matching), log loss of P(over) vs DraftKings' de-vigged P(over);
            B-1.1's saved live forecasts (weeks 11, 13) as a third arm where they exist.
"""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
import json
import sys

import numpy as np
import polars as pl

import engine_b_tune as T
import engine_test_m as TM
from engine_b12_vs_b11 import load_params
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, forecast as FO, scoring as S
from nflbet.engine.challenger import joint as J, model as M
from nflbet.engine.data import nflverse as N, player_week as PW

SIMS, WEEKS, PROP_WEEKS = 4000, tuple(range(2, 14)), (11, 12, 13)
FEATS = "player_game_b12_with2026.parquet"


def load() -> pl.DataFrame:
    feats = pl.read_parquet(N.DIR / "features" / FEATS).filter((pl.col("season") == 2026) & pl.col("week").is_in(list(WEEKS)))
    pw, _ = PW.build(N.read("player_stats", [2026]), N.read("snap_counts", [2026]), N.read("players"))
    df = feats.join(pw.select("player_id", "game_id", *T.OUTCOMES), on=["player_id", "game_id"], how="left")
    assert df.filter(pl.col("played"))[T.OUTCOMES[0]].null_count() == 0
    return df.with_columns([pl.col(c).fill_null(0) for c in T.OUTCOMES])


def main() -> int:
    P12, P11 = load_params("engine_B-1.2_params.pkl.gz"), load_params("engine_B-1.1_params.pkl.gz")
    P11 = {**P11, "list_share": True}
    df = load()
    masks = T.masks(df)
    base = json.loads((ROOT / "data" / "backtests" / "engine_baselines.json").read_text())
    runs = {n: J.simulate(P, P["rho"], df, masks, SIMS, np.random.default_rng(7))[0] for n, P in (("B-1.2", P12), ("B-1.1", P11))}
    out = {"accuracy": {}, "props": {}}
    L = ["# B-1.2 against B-1.1 on 2026 (descriptive)", "",
         "Plan: docs/b12_vs_b11_2026_plan.md, committed before these outcomes were scored. 2026 is not a clean test for B-1.2 (its fix was",
         "found after week 13's live forecasts). Lists use the nflverse injury report (Out, Doubtful) in place of ESPN snapshots.", "",
         "## Accuracy, weeks 2-13 (CRPS, lower is better)", "",
         "| Market | Rows | Baseline | B-1.1 live | B-1.2 | B-1.2 minus B-1.1 (95% interval) | B-1.2 minus baseline (95%) | B-1.1 minus baseline (95%) |", "|---|---|---|---|---|---|---|---|"]
    sc = {n: T.score(P, df, base, SIMS, 0.05, runs=runs[n]) for n, P in (("B-1.2", P12), ("B-1.1", P11))}
    for market, (ycol, _, _) in BL.MARKETS.items():
        m = masks[market]
        y = df[ycol].to_numpy()[m]
        week = df["week"].to_numpy()[m]
        a, b = S.crps_samples(runs["B-1.2"][market], y), S.crps_samples(runs["B-1.1"][market], y)
        d, lo, hi = S.paired_bootstrap(a - b, week, level=0.05)
        s2, s1 = sc["B-1.2"][market], sc["B-1.1"][market]
        out["accuracy"][market] = {"n": int(m.sum()), "baseline": s2["baseline_crps"], "b11": float(b.mean()), "b12": float(a.mean()),
                                   "diff": [d, lo, hi], "b12_vs_base": s2["diff"], "b11_vs_base": s1["diff"]}
        L.append(f"| {market} | {int(m.sum()):,} | {s2['baseline_crps']:.3f} | {b.mean():.3f} | {a.mean():.3f} | {d:+.3f} ({lo:+.3f} to {hi:+.3f}) | "
                 f"{s2['diff'][0]:+.3f} ({s2['diff'][1]:+.3f} to {s2['diff'][2]:+.3f}) | {s1['diff'][0]:+.3f} ({s1['diff'][1]:+.3f} to {s1['diff'][2]:+.3f}) |")
    # props
    players = N.read("players")
    pw, _ = PW.build(N.read("player_stats", [2026]), N.read("snap_counts", [2026]), players)
    key = {}
    for market in BL.MARKETS:
        rows = df.filter(pl.Series(masks[market]))
        for i, (g, p) in enumerate(rows.select("game_id", "player_id").iter_rows()):
            key[(g, p, market)] = i
    frames = []
    for w in PROP_WEEKS:
        g = df.filter(pl.col("week") == w).select("game_id", "kickoff").unique()
        props, drop = TM.dk_props(dict(g.iter_rows()))
        # match on the week's forecast rows = our sample rows (game_id, player_id) for any market
        fc = df.filter(pl.col("week") == w).select("game_id", "player_id")
        props, d2 = TM.match(props, fc, players)
        played = pw.select("player_id", "game_id", *FO.MARKETS.values())
        props = props.join(played, on=["player_id", "game_id"], how="inner")
        props = props.with_columns(pl.struct(["market", *FO.MARKETS.values()]).map_elements(
            lambda s: s[FO.MARKETS[s["market"]]], return_dtype=pl.Int64).alias("y")).drop(list(FO.MARKETS.values()))
        p12, p11 = [], []
        for gid, pid, mk, line in props.select("game_id", "player_id", "market", "line").iter_rows():
            i = key.get((gid, pid, mk))
            p12.append(float(np.mean(runs["B-1.2"][mk][i] > line)) if i is not None else np.nan)
            p11.append(float(np.mean(runs["B-1.1"][mk][i] > line)) if i is not None else np.nan)
        props = props.with_columns(pl.Series("p12", p12), pl.Series("p11", p11), pl.lit(w).alias("week"))
        d = TM.FC / f"2026_w{w:02d}"
        if d.exists():
            fcs = pl.read_parquet(d / "forecasts.parquet")
            props = props.with_columns(pl.Series("p11saved", TM.engine_p(props, fcs, "B")))
        else:
            props = props.with_columns(pl.lit(np.nan).alias("p11saved"))
        frames.append(props)
    pr = pl.concat(frames).drop_nans(["p12", "p11"])
    y = (pr["y"].to_numpy() > pr["line"].to_numpy()).astype(float)
    week = pr["week"].to_numpy()
    ll = {"DraftKings": TM.log_loss(pr["p_dk"].to_numpy(), y), "B-1.1 live": TM.log_loss(pr["p11"].to_numpy(), y),
          "B-1.2": TM.log_loss(pr["p12"].to_numpy(), y)}
    L += ["", "## Props: DraftKings, weeks 11-13 (log loss, lower is better)", "", f"{pr.height:,} props that both versions priced.", "",
          "| Slice | Props | DraftKings | B-1.1 live | B-1.2 | B-1.2 minus B-1.1 (95%) | B-1.2 minus DraftKings (95%) | B-1.1 minus DraftKings (95%) |", "|---|---|---|---|---|---|---|---|"]

    def row(label, k):
        w = week[k]
        f = lambda x: f"{x[0]:+.4f} ({x[1]:+.4f} to {x[2]:+.4f})" if len(np.unique(w)) > 1 else f"{x[0]:+.4f}"
        d1 = S.paired_bootstrap(ll["B-1.2"][k] - ll["B-1.1 live"][k], w, level=0.05)
        d2 = S.paired_bootstrap(ll["B-1.2"][k] - ll["DraftKings"][k], w, level=0.05)
        d3 = S.paired_bootstrap(ll["B-1.1 live"][k] - ll["DraftKings"][k], w, level=0.05)
        out["props"][label] = {"n": int(k.sum()), "dk": float(ll["DraftKings"][k].mean()), "b11": float(ll["B-1.1 live"][k].mean()),
                               "b12": float(ll["B-1.2"][k].mean()), "b12_minus_b11": list(d1), "b12_minus_dk": list(d2), "b11_minus_dk": list(d3)}
        L.append(f"| {label} | {int(k.sum()):,} | {ll['DraftKings'][k].mean():.4f} | {ll['B-1.1 live'][k].mean():.4f} | {ll['B-1.2'][k].mean():.4f} | {f(d1)} | {f(d2)} | {f(d3)} |")

    row("All", np.ones(len(y), bool))
    for mk in FO.MARKETS:
        k = (pr["market"] == mk).to_numpy()
        if k.any():
            row(mk, k)
    for w in PROP_WEEKS:
        row(f"week {w}", week == w)
    sv = pr.filter(pl.col("p11saved").is_not_nan())
    if sv.height:
        ys = (sv["y"].to_numpy() > sv["line"].to_numpy()).astype(float)
        a = TM.log_loss(sv["p11saved"].to_numpy(), ys)
        b = TM.log_loss(sv["p11"].to_numpy(), ys)
        c = TM.log_loss(sv["p12"].to_numpy(), ys)
        out["saved_check"] = {"n": sv.height, "saved": float(a.mean()), "reconstructed": float(b.mean()), "b12": float(c.mean()),
                              "mean_abs_p_diff": float(np.mean(np.abs(sv["p11saved"].to_numpy() - sv["p11"].to_numpy()))),
                              "dk": float(TM.log_loss(sv["p_dk"].to_numpy(), ys).mean())}
        L += ["", "## Check: B-1.1's saved live forecasts (weeks 11, 13) against the reconstruction", "",
              f"{sv.height:,} props with a saved forecast. Log loss: saved live B-1.1 {a.mean():.4f}, reconstructed B-1.1 {b.mean():.4f}, "
              f"B-1.2 {c.mean():.4f}, DraftKings {out['saved_check']['dk']:.4f}. Mean absolute gap between saved and reconstructed P(over): "
              f"{out['saved_check']['mean_abs_p_diff']:.4f}."]
    # by-week accuracy for the two passing markets
    L += ["", "## Pass attempts by week (CRPS)", "", "| Week | Rows | B-1.1 live | B-1.2 | Baseline |", "|---|---|---|---|---|"]
    m = masks["pass_att"]
    y = df["attempts"].to_numpy()[m]
    wk = df["week"].to_numpy()[m]
    a, b = S.crps_samples(runs["B-1.2"]["pass_att"], y), S.crps_samples(runs["B-1.1"]["pass_att"], y)
    rows = df.filter(pl.Series(m))
    bch = base["markets"]["pass_att"]
    bc = S.crps(S.nb_cdf(BL.means(rows, "pass_att", bch["constants"])[bch["chosen"]], bch["baselines"][bch["chosen"]]["size"], T.KMAX["pass_att"]), y)
    for w in sorted(set(wk)):
        k = wk == w
        L.append(f"| {w} | {int(k.sum())} | {b[k].mean():.3f} | {a[k].mean():.3f} | {bc[k].mean():.3f} |")
    (ROOT / "docs" / "engine" / "b12_vs_b11_2026.md").write_text("\n".join(L) + "\n")
    (ROOT / "data" / "backtests" / "engine_b12_vs_b11_2026.json").write_text(json.dumps(out, indent=1, default=float) + "\n")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    sys.exit(main())
