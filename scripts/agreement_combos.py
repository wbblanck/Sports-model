"""Agreement combos, descriptive (Will, 2026-12-12). Reads the committed Agreement ledger, regrades every graded row
independently from nflverse (player stats; snap counts for a player with no stat row), and tabulates record, units and ROI
for every combination of the five flags (M props mix, A Engine A-1.0, B Engine B-1.1, T TabPFN rule, O outliers).
Record only, in-sample, unvalidated; it changes no tracker and sets no bet.

  python scripts/agreement_combos.py OUT_DIR

Pricing bases (cost per $1 of payout, all-in; profit per 1u: win (1-c)/c, loss -1, push/void 0; ROI = units / (wins+losses)):
  cost_best  cheapest recorded entry cost among the flags in the label (headline)
  cost_mean / cost_worst  mean / dearest of the same
  own_X      the entry cost recorded by flag X alone (A, B = Novig all-in incl. fee; M, O = best recorded price; T = DK/FD)
  dk_M       DraftKings price from data/live/mix_record_2026.csv, rows flagged by M only
"""
from __future__ import annotations
import itertools, sys
from pathlib import Path
import numpy as np, pandas as pd, nflreadpy as nr

ROOT = Path(__file__).resolve().parents[1]
S = ["M", "A", "B", "T", "O"]
COLS = {"rec": ["receptions"], "rec_yds": ["receiving_yards"], "rush_yds": ["rushing_yards"], "rush_att": ["carries"],
        "pass_att": ["attempts"], "pass_yds": ["passing_yards"], "pass_cmp": ["completions"],
        "td": ["rushing_tds", "receiving_tds"], "int": ["passing_interceptions"], "pass_td": ["passing_tds"]}
REPS, SEED = 10_000, 7


def prof(res, c):
    return np.where(res == "win", (1 - c) / c, np.where(res == "loss", -1.0, 0.0))


def regrade(L: pd.DataFrame) -> pd.DataFrame:
    st = nr.load_player_stats(2026).to_pandas()
    st = st[st.season_type == "REG"]
    idx = st.set_index(["player_id", "week"])
    played = set(zip(st.week, st.team))
    sn = nr.load_snap_counts(2026).to_pandas()
    pl = nr.load_players().to_pandas()
    pfr = dict(zip(pl.gsis_id, pl.pfr_id))
    snaps = sn.set_index(["pfr_player_id", "week"]).offense_snaps
    res, ys = [], []
    for r in L.itertuples():
        a, h = r.game.split("|")
        if r.result == "pending" or ((r.week, a) not in played and (r.week, h) not in played):
            res.append("pending"); ys.append(np.nan); continue
        k = (r.player_id, r.week)
        if k in idx.index:
            y = float(idx.loc[k, COLS[r.market]].to_numpy().sum())
        elif (snaps.get((pfr.get(r.player_id), r.week), 0) or 0) > 0:
            y = 0.0
        else:
            res.append("void"); ys.append(np.nan); continue
        res.append("push" if y == r.line else "win" if (y > r.line) == (r.side == "Over") else "loss"); ys.append(y)
    L = L.copy(); L["ledger_result"] = L["result"]; L["res"] = res; L["y_new"] = ys
    return L


def boot(d: pd.DataFrame, col: str, rng) -> dict | None:
    d = d[d.res.isin(["win", "loss"]) & d[col].notna()]
    if not len(d):
        return None
    p = prof(d.res.values, d[col].values)
    ug, inv = np.unique(d.game.values, return_inverse=True)
    sp, sn = np.bincount(inv, weights=p), np.bincount(inv).astype(float)
    idx = rng.integers(0, len(ug), (REPS, len(ug)))
    r = sp[idx].sum(1) / sn[idx].sum(1)
    return dict(n=len(d), wins=int((d.res == "win").sum()), losses=int((d.res == "loss").sum()), units=p.sum(), roi=p.mean(),
                ci_lo=np.percentile(r, 2.5), ci_hi=np.percentile(r, 97.5), p_one_sided=float((r <= 0).mean()),
                games=len(ug), player_games=d.groupby(["game", "player_id"]).ngroups)


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    L = regrade(pd.read_csv(ROOT / "data/live/agreement/ledger_2026.csv"))
    L[L.ledger_result.ne("pending") & L.ledger_result.ne(L.res)].to_csv(out / "regrade_differences.csv", index=False)
    G = L[L.res != "pending"].copy()
    for s in S:
        G["has" + s] = G.srcs.str.split("+").apply(lambda x: s in x)
    cc = G[["cost_" + s for s in S]]
    G["cost_best"], G["cost_mean"], G["cost_worst"] = cc.min(axis=1), cc.mean(axis=1), cc.max(axis=1)
    mr = pd.read_csv(ROOT / "data/live/mix_record_2026.csv")
    mr["side"] = mr.side.str.capitalize()
    mr["dk"] = np.where(mr.odds < 0, -mr.odds / (-mr.odds + 100), 100 / (mr.odds + 100))
    mr = mr.sort_values("run_utc").drop_duplicates(["player_id", "market", "line", "side", "week"], keep="last")
    G = G.merge(mr[["player_id", "market", "line", "side", "week", "dk"]], on=["player_id", "market", "line", "side", "week"], how="left")
    G["dk_M"] = np.where(G.hasM, G.dk, np.nan)
    rng = np.random.default_rng(SEED)
    rows = []
    for k in range(1, 6):
        for c in itertools.combinations(S, k):
            sup = G[np.all([G["has" + s] for s in c], axis=0)]
            for kind, d in (("exact", G[G.srcs == "+".join(c)]), ("at_least", sup)):
                if not len(d) or (k == 5 and kind == "at_least"):
                    continue
                b = boot(d, "cost_best", rng)
                if b is None:
                    continue
                row = dict(combo="+".join(c), kind=kind, flags=k, **b, pushes=int((d.res == "push").sum()), voids=int((d.res == "void").sum()))
                for col in ["cost_mean", "cost_worst", "dk_M"] + ["cost_" + s for s in c]:
                    dd = d[d.res.isin(["win", "loss"]) & d[col].notna()]
                    row["roi_" + col] = prof(dd.res.values, dd[col].values).mean() if len(dd) else np.nan
                for ph in ("sample", "descriptive"):
                    dd = d[(d.phase == ph) & d.res.isin(["win", "loss"])]
                    row[f"n_{ph}"] = len(dd)
                rows.append(row)
    T = pd.DataFrame(rows)
    fam = T[(T["flags"] >= 2) & (T["n"] >= 20)].sort_values("p_one_sided").copy()
    m = len(fam)
    fam["holm_p"] = np.minimum(1, [(m - i) * p for i, p in enumerate(fam.p_one_sided)])
    fam["holm_p"] = fam.holm_p.cummax()
    T = T.merge(fam[["combo", "kind", "holm_p"]], on=["combo", "kind"], how="left")
    T.to_csv(out / "combos.csv", index=False)
    q = T[(T["flags"] >= 2) & (T["n"] >= 20) & (T["roi"] > 0.05)]
    q.to_csv(out / "qualifying.csv", index=False)
    cols = ["week", "game", "player", "market", "line", "side", "srcs", "cost_M", "cost_A", "cost_B", "cost_T", "cost_O", "res", "y_new", "phase"]
    G[G.hasA & G.hasB & G.hasO][cols].to_csv(out / "picks_A+B+O.csv", index=False)
    G[G.hasB & G.hasT][cols].to_csv(out / "picks_B+T.csv", index=False)
    print("graded rows", len(G), "ledger rows", len(L), "regrade differences", int((L.ledger_result.ne("pending") & L.ledger_result.ne(L.res)).sum()))
    print("label sets with graded picks (multi-flag):", len(T[T["flags"] >= 2]), "; with n>=20:", m, "; qualifying:", len(q))
    pd.set_option("display.width", 250)
    print(T[["combo", "kind", "n", "wins", "losses", "units", "roi", "ci_lo", "ci_hi", "p_one_sided", "holm_p"]].round(3).to_string())


if __name__ == "__main__":
    main(Path(sys.argv[1]))
