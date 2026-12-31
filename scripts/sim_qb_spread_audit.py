"""Audit of docs/sim_qb_spread_result.md, 2026-12-31: its numbers recomputed on identical games, what makes up the gap to the
line, and why the team-split versions run low. Uses the saved forecasts only; no simulator is run.

    PYTHONPATH=src:scripts python scripts/sim_qb_spread_audit.py <qb_spread files> <hit_rate files> <cache>"""
import sys

import numpy as np
import polars as pl
O, H, CACHE = (x.rstrip("/") + "/" for x in sys.argv[1:4])
V={"on":"older_named","nn":"next_named","os":"older_split","ns":"next_split","on_own":"older_named_own","nn_own":"next_named_own"}
K=["season","week","player_id"]
c=[pl.col("season").cast(pl.Int64),pl.col("week").cast(pl.Int64)]
L=pl.concat([pl.read_parquet(H+f"lines_{s}.parquet") for s in (2024,2025)],how="diagonal_relaxed").with_columns(c)
import nflreadpy as nfl
A=nfl.load_player_stats([2024,2025]).filter(pl.col("season_type")=="REG").with_columns(c).select(*K,"team",pass_yds="passing_yards",pass_att="attempts",pass_cmp="completions",pass_int="passing_interceptions")
def frame(m):
    d=L.filter(pl.col("market")==m).select(*K,"line","p_over","over_hit").join(A.select(*K,y=pl.col(m)),on=K)
    for k,f in V.items():
        x=pl.read_parquet(O+f"qb_fc_{f}.parquet").with_columns(c).filter(pl.col("market")==m).select(*K,pl.col("mean").alias(k),pl.col("p").alias("p_"+k))
        d=d.join(x,on=K)
    return d.sort(K)
rng=np.random.default_rng(3)
def boot(diff,cl):
    ids,inv=np.unique(cl,return_inverse=True); s=np.bincount(inv,weights=diff); n=np.bincount(inv)
    i=rng.integers(0,len(ids),(10000,len(ids))); b=s[i].sum(1)/n[i].sum(1); return diff.mean(),*np.quantile(b,[.025,.975])
for m in ("pass_yds","pass_att","pass_cmp"):
    d=frame(m); y=d["y"].to_numpy().astype(float); ln=d["line"].to_numpy(); cl=(d["season"]*100+d["week"]).to_numpy(); hit=d["over_hit"].cast(float).to_numpy()
    print("\n",m,"same games n",d.height,"line sd %.2f real mean %.2f line mean %.2f"%(ln.std(),y.mean(),ln.mean()))
    ll=lambda p:-(hit*np.log(np.clip(p,1e-3,1-1e-3))+(1-hit)*np.log(1-np.clip(p,1e-3,1-1e-3)))
    for k in V:
        s=d[k].to_numpy(); p=d["p_"+k].to_numpy(); sl=np.cov(ln,s,bias=True)[0,1]/ln.var()
        print(f"{k:7s} mean {s.mean():6.1f} sd {s.std():5.2f} slope_on_line {sl:.3f} var-ratio {s.var()/ln.var():.3f} r_line {np.corrcoef(s,ln)[0,1]:.3f} r_real {np.corrcoef(s,y)[0,1]:.3f} mae {abs(s-y).mean():.2f} mae level-removed {abs(s-s.mean()+y.mean()-y).mean():.2f} logloss {ll(p).mean():.4f} r(p,line) {np.corrcoef(p,ln)[0,1]:.2f} over% {(p>.5).mean():.2f}")
    print("DK logloss %.4f"%ll(d["p_over"].to_numpy()).mean(), "mae line %.2f"%abs(ln-y).mean())
    for a,b in (("on","os"),("nn","ns"),("on_own","on"),("nn_own","nn")):
        x=[d[k].to_numpy() for k in (a,b)]; e=[abs(z-y) for z in x]; e2=[abs(z-z.mean()+y.mean()-y) for z in x]
        print(f" {a} - {b}: mae %.2f [%.2f,%.2f]"%boot(e[0]-e[1],cl),"| level removed %.2f [%.2f,%.2f]"%boot(e2[0]-e2[1],cl),"| logloss %.4f [%.4f,%.4f]"%boot(ll(d["p_"+a].to_numpy())-ll(d["p_"+b].to_numpy()),cl))
# ---- decomposition of yards slope
f={m:frame(m) for m in ("pass_yds","pass_att","pass_cmp")}
w=f["pass_yds"]
for m in ("pass_att","pass_cmp"): w=w.join(f[m],on=K,suffix="_"+m)
print("\nlog decomposition, n",w.height); x=np.log(w["line"].to_numpy())
def comps(k): 
    a,cm,yd=(np.log(w[k+s].to_numpy()) for s in ("_pass_att","_pass_cmp","")); return a,cm-a,yd-cm
for k in ("line","on","nn","on_own","nn_own","os","ns"):
    print(k,"att %.3f cmp%% %.3f yds/cmp %.3f total %.3f"%(*[np.cov(z,x,bias=True)[0,1]/x.var() for z in comps(k)],sum(np.cov(z,x,bias=True)[0,1]/x.var() for z in comps(k))))
# vs saved 10k
for k,n in (("on","old_named"),("nn","next_named"),("os","old_split"),("ns","next_split")):
    z=pl.concat([pl.read_parquet(H+f"forecasts_{s}.parquet") for s in (2024,2025)],how="diagonal_relaxed").with_columns(c).filter(pl.col("sim")==n,pl.col("market")=="pass_yds").select(*K,"p_sim")
    j=w.join(z,on=K); print(k,"vs saved p: n",j.height,"max diff %.3f mean diff %.4f"%(abs(j["p_"+k]-j["p_sim"]).max(),(j["p_"+k]-j["p_sim"]).mean()))

# ---- the parts of the gap, with ranges from resampling whole weeks
cl=(w["season"]*100+w["week"]).to_numpy(); ids,inv=np.unique(cl,return_inverse=True); by=[np.flatnonzero(inv==i) for i in range(len(ids))]
def comps(k): 
    a,cm,yd=(np.log(w[k+s].to_numpy()) for s in ("_pass_att","_pass_cmp","")); return np.array([a,cm-a,yd-cm])
C={k:comps(k) for k in ("line","on","nn","on_own","nn_own")}; x=np.log(w["line"].to_numpy())
def g(ix):
    z=x[ix]; s={k:np.array([np.cov(r[ix],z,bias=True)[0,1]/z.var() for r in v]) for k,v in C.items()}
    o=[]
    for k in ("on","nn"):
        gap=s["line"]-s[k]; o+=list(gap/gap.sum()); o.append((s[k+"_own"].sum()-s[k].sum())/gap.sum())
    return np.array(o)
b=np.array([g(np.concatenate([by[i] for i in rng.integers(0,len(ids),len(ids))])) for _ in range(3000)])
pt=g(np.arange(len(x))); lo,hi=np.quantile(b,[.025,.975],axis=0)
for n,p,l,h in zip(["on att","on cmp%","on y/c","on own closes","nn att","nn cmp%","nn y/c","nn own closes"],pt,lo,hi): print(n,"%.0f%% [%.0f,%.0f]"%(100*p,100*l,100*h))
d=f["pass_yds"]
for k in ("on","nn"): print(k,"expected r(p,line) for an honest forecast with this spread: %.2f"%-np.sqrt(1-d[k].var()/d["line"].var()),"real-per-sim slope", "%.2f [%.2f,%.2f]"%(lambda s,y,c2:(np.cov(s,y,bias=True)[0,1]/s.var(),*np.quantile([(lambda q:np.cov(s[q],y[q],bias=True)[0,1]/s[q].var())(np.concatenate([np.flatnonzero(c2==i) for i in rng.choice(np.unique(c2),len(np.unique(c2)))])) for _ in range(2000)],[.025,.975])))(d[k].to_numpy(),d["y"].to_numpy().astype(float),(d["season"]*100+d["week"]).to_numpy()))
hit=d["over_hit"].cast(float).to_numpy(); c2=(d["season"]*100+d["week"]).to_numpy()
for k in ("on","nn"):
    p=d["p_"+k].to_numpy(); print(k,"yds log loss minus coin %.4f [%.4f,%.4f]"%boot(-(hit*np.log(p)+(1-hit)*np.log(1-p))-np.log(2),c2))

# ---- shares, listed starters, interceptions
from nflbet.props.sim import Simulator, inputs, _beta_share
from nflbet.gamesim.teams import FRANCHISE
from nflbet.props import core as PC
sim=Simulator(fit_season=2024,seasons=[2023,2024,2025])
R=pl.concat([inputs(sim.pg,sim.sched,s,sim.pos_mean,sim.dfac) for s in (2024,2025)],how="diagonal_relaxed").with_columns(c).filter(pl.col("pos")=="QB")
sch=pl.read_parquet(CACHE + "schedules.parquet").filter(pl.col("game_type")=="REG",pl.col("season").is_in([2024,2025])).with_columns(c)
st=pl.concat([sch.select("season","week",team=pl.col(a).replace(FRANCHISE),starter=pl.col(b)) for a,b in (("home_team","home_qb_id"),("away_team","away_qb_id"))])
d=frame("pass_yds"); a=frame("pass_att").select(*K,"on","nn","os","ns","line","y").rename({x:"att_"+x for x in ("on","nn","os","ns","line","y")})
j=d.join(a,on=K,how="left").join(R.select(*K,team=pl.col("team").replace(FRANCHISE),share="att_share",cmp="cmp",ypcmp="ypcmp"),on=K).join(st,on=["season","week","team"],how="left")
print("n",j.height,"named passer is not the listed starter:",j.filter(pl.col("player_id")!=pl.col("starter")).height)
# passers with lines but not named
allq=L.filter(pl.col("market")=="pass_yds").select(*K).unique(); print("QB lines",allq.height,"in set",d.height)
print("att_share quantiles",[round(j["share"].quantile(q),3) for q in (.05,.1,.25,.5,.75,.9)],"mean %.3f"%j["share"].mean(), "real mean share of team throws needed")
for lab,x in (("share>=.95",j.filter(pl.col("share")>=.95)),(".8-.95",j.filter(pl.col("share").is_between(.8,.95,closed="left"))),("<.8",j.filter(pl.col("share")<.8))):
    z=x.drop_nulls("att_os"); print(lab,"n",x.height,"line %.1f real %.1f | os %.1f ns %.1f on %.1f nn %.1f"%tuple(x[k].mean() for k in ("line","y","os","ns","on","nn")),"| att line %.1f real %.1f os %.1f on %.1f"%tuple(z[k].mean() for k in ("att_line","att_y","att_os","att_on")),
     "| sd line %.1f os %.1f on %.1f"%tuple(x[k].std() for k in ("line","os","on")),"r_line os %.2f on %.2f"%tuple(np.corrcoef(x[k],x["line"])[0,1] for k in ("os","on")),"mae os %.1f on %.1f"%tuple((x[k]-x["y"]).abs().mean() for k in ("os","on")))
b=_beta_share(np.random.default_rng(0),.999,200000); print("beta share at 1.0 clipped .999: mean %.4f"%b.mean())
print("var of att_os explained by share r2 %.3f"%np.corrcoef(j.drop_nulls("att_os")["att_os"],j.drop_nulls("att_os")["share"])[0,1]**2)
# interceptions: unscreened DK
i=frame("pass_int"); print("\nint n",i.height,"DK screened sd %.4f range %.3f-%.3f"%(i["p_over"].std(),i["p_over"].min(),i["p_over"].max()), "lines",i["line"].value_counts().to_dicts())
full=[]
for s in (2024,2025):
    g=PC.graded(PC.join(PC.load_lines(s),PC.load_stats(s),PC.load_snaps(s))).filter(pl.col("book")=="DK NJ",pl.col("market")=="pass_int")
    full.append(g.with_columns(c).select(*K,"line","p_over","hold"))
full=pl.concat(full).unique(K); q=full.filter(pl.col("hold")<.1)
print("DK int all",full.height,"hold<10%",q.height,"lines",q["line"].value_counts().to_dicts(),"sd %.4f"%q.filter(pl.col("line")==.5)["p_over"].std(),"outside .35-.65:",q.filter(~pl.col("p_over").is_between(.35,.65)).height)
for k in ("on","nn","os","ns"):
    p=i["p_"+k].to_numpy(); y=(i["y"]>=1).cast(float).to_numpy(); ll=lambda p:-(y*np.log(p)+(1-y)*np.log(1-p)).mean()
    print(k,"sd %.3f r_dk %.2f logloss %.4f"%(p.std(),np.corrcoef(p,i["p_over"])[0,1],ll(p)),"DK %.4f"%ll(i["p_over"].to_numpy()),"real yes-rate %.3f mean p %.3f"%(y.mean(),p.mean()), "slope of outcome on p %.2f"%(np.cov(p,y,bias=True)[0,1]/p.var()))
