"""Descriptive: DraftKings-line log loss per prop market, 2026 weeks 11 and 13 (the weeks with saved live forecasts), for
DraftKings, Engine A-1.0 (saved), Engine B-1.1 (saved live), and B-1.2 (reconstructed, as engine_b12_2026.py). Same props for all four."""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
import json
import numpy as np
import polars as pl
import engine_b_tune as T, engine_test_m as TM, engine_b12_2026 as X
from engine_b12_vs_b11 import load_params
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, forecast as FO, scoring as S
from nflbet.engine.challenger import joint as J
from nflbet.engine.data import nflverse as N, player_week as PW

P12 = load_params("engine_B-1.2_params.pkl.gz")
df = X.load(); masks = T.masks(df)
runs = J.simulate(P12, P12["rho"], df, masks, 4000, np.random.default_rng(7))[0]
key = {}
for market in BL.MARKETS:
    for i, (g, p) in enumerate(df.filter(pl.Series(masks[market])).select("game_id", "player_id").iter_rows()):
        key[(g, p, market)] = i
players = N.read("players"); pw, _ = PW.build(N.read("player_stats", [2026]), N.read("snap_counts", [2026]), players)
frames = []
for w in (11, 13):
    g = df.filter(pl.col("week") == w).select("game_id", "kickoff").unique()
    props, _ = TM.dk_props(dict(g.iter_rows()))
    props, _ = TM.match(props, df.filter(pl.col("week") == w).select("game_id", "player_id"), players)
    props = props.join(pw.select("player_id", "game_id", *FO.MARKETS.values()), on=["player_id", "game_id"], how="inner")
    props = props.with_columns(pl.struct(["market", *FO.MARKETS.values()]).map_elements(lambda s: s[FO.MARKETS[s["market"]]], return_dtype=pl.Int64).alias("y")).drop(list(FO.MARKETS.values()))
    p12 = [float(np.mean(runs[m][key[(g_, p, m)]] > l)) if (g_, p, m) in key else np.nan for g_, p, m, l in props.select("game_id", "player_id", "market", "line").iter_rows()]
    fcs = pl.read_parquet(TM.FC / f"2026_w{w:02d}" / "forecasts.parquet")
    frames.append(props.with_columns(pl.Series("p12", p12), pl.Series("pA", TM.engine_p(props, fcs, "A")), pl.Series("pB", TM.engine_p(props, fcs, "B")), pl.lit(w).alias("week")))
d = pl.concat(frames).drop_nans(["p12", "pA", "pB"])
y = (d["y"].to_numpy() > d["line"].to_numpy()).astype(float)
ll = {k: TM.log_loss(d[c].to_numpy(), y) for k, c in (("DraftKings", "p_dk"), ("A-1.0", "pA"), ("B-1.1", "pB"), ("B-1.2", "p12"))}
L = [f"| Market | Props | DraftKings | A-1.0 | B-1.1 live | B-1.2 |", "|---|---|---|---|---|---|"]
out = {}
for mk in ["ALL", *FO.MARKETS]:
    k = np.ones(len(y), bool) if mk == "ALL" else (d["market"] == mk).to_numpy()
    if k.any():
        out[mk] = {"n": int(k.sum()), **{n: float(v[k].mean()) for n, v in ll.items()}}
        L.append(f"| {mk} | {int(k.sum())} | " + " | ".join(f"{v[k].mean():.4f}" for v in ll.values()) + " |")
(ROOT / "docs" / "engine" / "models_by_market_2026.md").write_text("\n".join(L) + "\n")
(ROOT / "data" / "backtests" / "engine_models_by_market_2026.json").write_text(json.dumps(out, indent=1) + "\n")
print("\n".join(L))
