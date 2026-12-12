"""Agreement combos restricted to main lines (descriptive, 2026-12-12). Main line = the repo's own definition (src/nflbet/ui/mainline.py):
a player's Novig market for that stat whose midpoint is closest to 50/50 in the recorded book. It exists only for Engine A/B sides
(they carry a Novig market_id), so a pick counts as main when an engine flag on it is on the main line. Picks flagged only by M, T or O
have no Novig market and are not classified.   python scripts/agreement_combos_mainlines.py OUT_DIR"""
from __future__ import annotations
import itertools, sys
from pathlib import Path
import numpy as np, pandas as pd, polars as pl
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "scripts"))
import agreement_combos as AC
from nflbet import dashboard as D
from nflbet.sources.ids import game_key as GK

LIVE = ROOT / "data/live"; BOOKS = LIVE / "novig_books"


def engine_main() -> pd.DataFrame:
    parts = []
    for wk in sorted((LIVE / "engine_paper").glob("2026_w*")):
        for name in ("preview.csv", "fills.csv"):             # fills last so they win over the pre-game view
            f = wk / name
            if f.exists() and f.stat().st_size:
                df = pl.read_csv(f, infer_schema_length=0)
                if df.height:
                    df = D.engine_fills_main(df, BOOKS)
                    if "main" in df.columns:
                        parts.append(df.select("engine", "game_id", "player_id", "market", "line", "side", "main").with_columns(src=pl.lit(name)).to_pandas())
    e = pd.concat(parts); e["line"] = e.line.astype(float)
    e["game"] = e.game_id.apply(lambda g: GK(*g.split("_")[2:4][::-1]))   # ledger keys games by sources.ids.game_key(home, away)
    e["rank"] = (e.src == "fills.csv").astype(int)
    return e.sort_values("rank").drop_duplicates(["engine", "game", "player_id", "market", "line", "side"], keep="last")


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    L = AC.regrade(pd.read_csv(ROOT / "data/live/agreement/ledger_2026.csv")); G = L[L.res != "pending"].copy()
    e = engine_main()
    for en in "AB":
        x = e[e.engine == en][["game", "player_id", "market", "line", "side", "main"]].rename(columns={"main": "main" + en})
        G = G.merge(x, on=["game", "player_id", "market", "line", "side"], how="left")
    G["hasA"] = G.srcs.str.contains(r"\bA\b"); G["hasB"] = G.srcs.str.contains(r"\bB\b")
    for s in AC.S: G["has" + s] = G.srcs.str.split("+").apply(lambda v: s in v)
    eng = G.hasA | G.hasB
    G["main"] = np.where(eng, G.mainA.fillna(False).astype(bool) | G.mainB.fillna(False).astype(bool), np.nan)
    chk = G[G.hasA & G.hasB & G.mainA.notna() & G.mainB.notna()]
    print("engine rows", int(eng.sum()), "unmatched to a Novig market", int((eng & G.mainA.isna() & G.mainB.isna()).sum()), "; A/B disagree on main:", int((chk.mainA != chk.mainB).sum()))
    print("engine picks main:", int((G.main == 1).sum()), "not main:", int((G.main == 0).sum()), "; non-engine (unclassified):", int((~eng).sum()))
    G["cost_best"] = G[["cost_" + s for s in AC.S]].min(axis=1)
    rng = np.random.default_rng(AC.SEED); rows = []
    for scope, base in (("main", G[G.main == 1]), ("not_main", G[G.main == 0])):
        for k in range(1, 6):
            for c in itertools.combinations(AC.S, k):
                for kind, d in (("exact", base[base.srcs == "+".join(c)]), ("at_least", base[np.all([base["has" + s] for s in c], axis=0)])):
                    if not len(d) or (k == 5 and kind == "at_least"): continue
                    b = AC.boot(d, "cost_best", rng)
                    if b:
                        dd = d[d.res.isin(["win", "loss"])]
                        rows.append(dict(scope=scope, combo="+".join(c), kind=kind, flags=k, **b,
                                         roi_dearest=AC.prof(dd.res.values, dd[["cost_" + s for s in AC.S]].max(axis=1).values).mean()))
    T = pd.DataFrame(rows)
    fam = T[(T.scope == "main") & (T["flags"] >= 1) & (T["n"] >= 20)].sort_values("p_one_sided")
    m = len(fam); h = np.minimum(1, [(m - i) * p for i, p in enumerate(fam.p_one_sided)]); fam = fam.assign(holm_p=np.maximum.accumulate(h))
    T = T.merge(fam[["scope", "combo", "kind", "holm_p"]], on=["scope", "combo", "kind"], how="left"); T.to_csv(out / "mainlines_combos.csv", index=False)
    pd.set_option("display.width", 250)
    print("main-line rows with n>=20:", m)
    print(T[(T.scope == "main") & (T["n"] >= 20)][["combo", "kind", "n", "wins", "losses", "units", "roi", "ci_lo", "ci_hi", "p_one_sided", "roi_dearest", "holm_p"]].round(3).to_string())
    print(T[(T.scope == "not_main") & (T["n"] >= 20) & (T["flags"] <= 2)][["combo", "kind", "n", "wins", "losses", "units", "roi"]].round(3).to_string())
    rows = []
    for mk, gm in G[G.main == 1].groupby("market"):
        for k in range(1, 6):
            for c in itertools.combinations(AC.S, k):
                for kind, d in (("exact", gm[gm.srcs == "+".join(c)]), ("at_least", gm[np.all([gm["has" + s] for s in c], axis=0)])):
                    if not len(d) or (k == 5 and kind == "at_least"): continue
                    b = AC.boot(d, "cost_best", rng)
                    if b:
                        dd = d[d.res.isin(["win", "loss"])]
                        rows.append(dict(market=mk, combo="+".join(c), kind=kind, flags=k, **b, roi_dearest=AC.prof(dd.res.values, dd[["cost_" + s for s in AC.S]].max(axis=1).values).mean()))
    TM = pd.DataFrame(rows); f2 = TM[TM["n"] >= 20].sort_values("p_one_sided"); m2 = len(f2)
    h2 = np.minimum(1, [(m2 - i) * p for i, p in enumerate(f2.p_one_sided)]); f2 = f2.assign(holm_p=np.maximum.accumulate(h2))
    TM.merge(f2[["market", "combo", "kind", "holm_p"]], on=["market", "combo", "kind"], how="left").to_csv(out / "mainlines_by_market.csv", index=False)
    print("main lines by prop type: rows with picks", len(TM), "with n>=20", m2)
    print(f2[f2.roi > 0.05].sort_values(["market", "roi"], ascending=[True, False])[["market", "combo", "kind", "n", "wins", "losses", "units", "roi", "ci_lo", "ci_hi", "p_one_sided", "roi_dearest", "holm_p"]].round(3).to_string())
    print("main-line, all engine picks by market:")
    mm = G[(G.main == 1) & G.res.isin(["win", "loss"])]
    print(mm.groupby("market").apply(lambda d: pd.Series(dict(n=len(d), w=(d.res == "win").sum(), roi=AC.prof(d.res.values, d.cost_best.values).mean()))).round(3))

if __name__ == "__main__":
    main(Path(sys.argv[1]))
