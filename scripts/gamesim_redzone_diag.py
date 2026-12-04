"""Red-zone diagnostic (docs/gamesim_rules_results.md): simulated vs real red-zone entries and touchdown rate per entry, 2025.
Edit C (cache dir); run with PYTHONPATH=src."""
import json, numpy as np, polars as pl
from nflbet import config
from nflbet.gamesim import engine as E, rules as RU, run as R
BT=config.ROOT/"data"/"backtests"; C="/tmp/claude-0/-home-user/c497331a-1bfb-55f2-8348-ec943f86bf46/scratchpad/cache"
p=pl.read_parquet(f"{C}/pbp_2025.parquet"); kicks,xps=R.kick_pools(p); r=p.filter(pl.col("season_type")=="REG"); ng=r["game_id"].n_unique()
d=r.filter(pl.col("drive_inside20")==1).group_by("game_id","drive").agg(pl.col("fixed_drive_result").first().alias("res"))
print("REAL red-zone drives/game %.2f, TD rate %.3f, FG rate %.3f; drives/game %.2f"%(d.height/ng,(d["res"]=="Touchdown").mean(),(d["res"]=="Field goal").mean(), r.select("game_id","drive").unique().height/ng))
N=60000; z={f:np.zeros((N,2)) for f in E.FACTORS}
for name,(lg,rl) in {"partial":("gamesim_league_2025_26.json","gamesim_rules_2025_26.json"),"full":("gamesim_league_2025_26_full.json","gamesim_rules_2025_26_full.json"),"old":("gamesim_league.json","gamesim_rules_2025_26.json")}.items():
    tb=E.Tables(json.loads((BT/lg).read_text())); ext=RU.Ext(json.loads((BT/rl).read_text())) if name!="old" else None; st={}
    E.simulate(tb,z,z,([kicks["y"].to_numpy().astype(float)],np.zeros(N,int)),np.full(N,float(xps["good"].mean())),np.full(N,2025),0.0,seed=9,stats=st,ext=ext)
    print(name,"SIM red-zone entries/game %.2f, TD per entry %.3f, possessions/game %.2f, td/g %.2f, fg/g %.2f"%(st["rz"],st["rztd"]/st["rz"],st["poss"],st["td"],st["fg"]))
