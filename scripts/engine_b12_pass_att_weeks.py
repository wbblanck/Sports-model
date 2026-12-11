"""Descriptive diagnosis after Test S (not a test): B-1.2 pass_att CRPS minus the frozen baseline by week on 2024-2025, and without 2025 week 1."""
import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
import sys, json
sys.path.insert(0, "/home/user/Sports-model/scripts")
import numpy as np, polars as pl
import engine_b_tune as T
from engine_b12_vs_b11 import load_params
from nflbet.config import ROOT
from nflbet.engine import baselines as BL, scoring as S
from nflbet.engine.challenger import joint as J
P = load_params("engine_B-1.2_params.pkl.gz")
df = T.load((2024, 2025)); masks = T.masks(df)
runs, _ = J.simulate(P, P["rho"], df, masks, 4000, np.random.default_rng(7))
base = json.loads((ROOT/"data/backtests/engine_baselines.json").read_text())
m = masks["pass_att"]; rows = df.filter(pl.Series(m)); y = rows["attempts"].to_numpy()
b = base["markets"]["pass_att"]
bc = S.crps(S.nb_cdf(BL.means(rows, "pass_att", b["constants"])[b["chosen"]], b["baselines"][b["chosen"]]["size"], T.KMAX["pass_att"]), y)
ec = S.crps_samples(runs["pass_att"], y); d = ec - bc
wk = (rows["season"]*100+rows["week"]).to_numpy()
for lvl in (0.05, 0.05/6, 0.05/6/3):
    print(lvl, S.paired_bootstrap(d, wk, level=lvl))
by = {w: d[wk==w].mean() for w in sorted(set(wk))}
v = np.array(list(by.values()))
print("weeks", len(v), "engine better in", int((v<0).sum()), "worse in", int((v>0).sum()))
print("per-week sd of diff", v.std(), "se", v.std()/np.sqrt(len(v)), "mean", v.mean(), "z", v.mean()/(v.std()/np.sqrt(len(v))))
print("worst weeks", sorted(by.items(), key=lambda x:-x[1])[:5])
print("best weeks", sorted(by.items(), key=lambda x:x[1])[:3])
print("rows", len(y), "per-row sd", d.std(), "mean", d.mean(), "baseline crps", bc.mean(), "engine", ec.mean())
# by season
for s in (2024, 2025):
    k = (rows["season"].to_numpy()==s); print(s, k.sum(), d[k].mean(), bc[k].mean(), ec[k].mean())
k = wk==202501
r = rows.filter(pl.Series(k)).with_columns(pl.Series("d", d[k]), pl.Series("eng", runs["pass_att"][k].mean(axis=1)), pl.Series("base", bc[k]), pl.Series("ecrps", ec[k]))
import polars as pl
print(r.select("team","player_id","position","attempts","eng","ecrps","base","d","list_share_pass_att").sort("d", descending=True).head(12) if "list_share_pass_att" in r.columns else r.select("team","player_id","attempts","eng","ecrps","base","d").sort("d",descending=True).head(12))
print("rows week1:", k.sum(), " mean d excluding wk1:", d[~k].mean())
print(S.paired_bootstrap(d[~k], wk[~k], level=0.05/6/3))
