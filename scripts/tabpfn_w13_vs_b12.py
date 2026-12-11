import os as _os; _os.environ.setdefault("ENGINE_B_VERSION", "B-1.2")   # shadow/research: B-1.2 (live default is B-1.1, model.py)
import sys; sys.path.insert(0,"/home/user/Sports-model/scripts")
import numpy as np, polars as pl
import engine_b_tune as T, engine_b12_2026 as X
from engine_b12_vs_b11 import load_params
from nflbet.engine import scoring as S
from nflbet.engine.challenger import joint as J
P=load_params("engine_B-1.2_params.pkl.gz"); df=X.load(); masks=T.masks(df)
runs=J.simulate(P,P["rho"],df,masks,4000,np.random.default_rng(7))[0]
tp=pl.read_parquet("data/live/tabpfn_forecasts/2026_w13/forecasts.parquet")
for mk,col in (("pass_att","attempts"),("rush_att","carries")):
    rows=df.filter(pl.Series(masks[mk])).with_row_index("i").filter(pl.col("week")==13)
    t=tp.filter(pl.col("market")==mk).select("game_id","player_id","cdf")
    j=rows.join(t,on=["game_id","player_id"],how="inner")
    y=j[col].to_numpy(); 
    ct=np.array([ (np.array(c)-(np.arange(len(c))>=yy)).__pow__(2).sum() for c,yy in zip(j["cdf"].to_list(),y)])
    x=runs[mk][j["i"].to_numpy()]
    print(mk,len(y),"TabPFN(saved,live skew)",ct.mean().round(3),"B-1.2",S.crps_samples(x,y).mean().round(3))
