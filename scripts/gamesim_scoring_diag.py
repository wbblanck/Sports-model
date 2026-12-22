"""Scoring diagnostic (docs/gamesim_rules_results.md): simulated vs real touchdowns, field goals, turnovers, sacks, 3rd-down conversion,
completion rate, yards per play, 2025 league-average games, partial vs full refit. Usage: edit C (cache dir), run with PYTHONPATH=src."""
import json, sys
import numpy as np
import polars as pl
sys.path.insert(0,"scripts")
from nflbet import config
from nflbet.gamesim import engine as E, rules as RU, run as R, league as L
BT=config.ROOT/"data"/"backtests"; C="/tmp/claude-0/-home-user/c497331a-1bfb-55f2-8348-ec943f86bf46/scratchpad/cache"
p=pl.read_parquet(f"{C}/pbp_2025.parquet"); kicks,xps=R.kick_pools(p); r=p.filter(pl.col("season_type")=="REG"); ng=r["game_id"].n_unique()
N=60000; z={f:np.zeros((N,2)) for f in E.FACTORS}
def sim(lg,rl):
    tb=E.Tables(json.loads((BT/lg).read_text())); ext=RU.Ext(json.loads((BT/rl).read_text())); st={}
    h,a=E.simulate(tb,z,z,([kicks["y"].to_numpy().astype(float)],np.zeros(N,int)),np.full(N,float(xps["good"].mean())),np.full(N,2025),0.0,seed=9,stats=st,ext=ext)
    return st,(h+a).mean()/2
sc=L.scrimmage(r).filter(~pl.col("is_pen"))
pl_=sc.filter(pl.col("qb_dropback")==1|(pl.col("play_type")=="run"))
real={"td/g":r.filter(pl.col("touchdown")==1).select("game_id","play_id").unique().height/ng,
 "fg made/g":r.filter(pl.col("field_goal_result")=="made").height/ng,
 "int/g":r.filter(pl.col("interception")==1).height/ng,"sack/g":r.filter(pl.col("sack")==1).height/ng,
 "fumlost/g":r.filter(pl.col("fumble_lost")==1).height/ng,
 "yds/play":sc["yards_gained"].mean(),
 "3rd conv %":sc.filter(pl.col("down")==3).select(((pl.col("yards_gained")>=pl.col("ydstogo"))|(pl.col("touchdown")==1)).mean()).item()*100,
 "comp %":sc.filter(pl.col("pass_attempt")==1).select((pl.col("complete_pass")==1).mean()).item()*100,
 "snaps/g(nonpen)":sc.height/ng}
for name,(lg,rl) in {"partial":("gamesim_league_2025_26.json","gamesim_rules_2025_26.json"),"full":("gamesim_league_2025_26_full.json","gamesim_rules_2025_26_full.json")}.items():
    st,pts=sim(lg,rl)
    s={"td/g":st["td"],"fg made/g":st["fg"],"int/g":st["int"],"sack/g":st["sack"],"fumlost/g":st["fum"],"yds/play":st["yds"]/(st["comp"]+st["inc"]+st["run"]+st["scr"]+st["sack"]+st["int"]) ,"3rd conv %":st["c3"]/max(st["d3"],1)*100,
       "comp %":st["comp"]/max(st["comp"]+st["inc"]+st["int"],1)*100,"pts/team":pts}
    print(name,{k:round(float(v),3) for k,v in s.items()})
print("real",{k:round(float(v),3) for k,v in real.items()})
