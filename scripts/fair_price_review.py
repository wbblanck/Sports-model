"""Checks behind the 2026-12-22 review of the fair-price plan. Exploratory, 2026 weeks 10-15, saved files only.

  python scripts/fair_price_review.py
"""
import collections,gzip,json,glob,math,datetime as dt
from pathlib import Path
import numpy as np, polars as pl, nflreadpy as nfl
import fair_price_explore as X
from nflbet import config
from nflbet.fairprice import core as F
from nflbet.engine import contracts as K, pricing, registry, quotes as Q
ROOT=config.ROOT; U=F.UTC
sched=nfl.load_schedules([2026]).filter(pl.col("game_type")=="REG",pl.col("week").is_between(10,15))
sch=F.Schedule(sched,(10,15)); st=F.Store(kick=sch.kick,week=sch.week)
F.load_books(st,sch,ROOT)
# real quote time per (venue,key,filestamp,line)
lu={}; batch=collections.defaultdict(set)
for f in sorted(glob.glob(str(ROOT/"data/live/parlay/*.json.gz"))):
    t=dt.datetime.strptime(Path(f).name[:14],"%Y%m%dT%H%MZ").replace(tzinfo=U)
    for r in json.load(gzip.open(f,"rt")):
        v,m=F.parlay.BOOKS.get(r.get("bookmaker")),F.parlay.KEYS.get(r.get("market_key"))
        h,a=F.TEAMS.get(r.get("home_team")),F.TEAMS.get(r.get("away_team"))
        if not(v in("dk","fd") and m in F.SIX and h and a and r.get("player") and r.get("commence_time") and r.get("line") is not None): continue
        g=sch.game_id(F.game_key(h,a),F._ts(r["commence_time"]))
        if g:
            x=F._ts(r["last_update"]); lu[(v,(g,F.norm_name(r["player"]),m),t,float(r["line"]))]=x
            batch[(v,t,g)].add(x)
print("distinct last_update per book-file-game: median",np.median([len(s) for s in batch.values()]), "share with 1:",np.mean([len(s)==1 for s in batch.values()]).round(2))
depth={}
by=registry.by_novig_type()
for d in sorted(glob.glob(str(ROOT/"data/live/novig_books/*"))):
    if not Path(d,"summary.json").exists(): continue
    s=Q.load(Path(d)); F.load_novig(st,sch,s)
    ev={e["eventId"]:e for e in s["events"]}
    for m in s["markets"]:
        if m.get("marketType") not in by: continue
        c,_=K.match_novig(m,ev.get(m.get("eventId")),by)
        b=s["books"].get(m["marketId"])
        if c is None or b is None or c.market not in F.SIX or not c.starts_ms: continue
        g=sch.game_id(c.game,dt.datetime.fromtimestamp(c.starts_ms/1000,U))
        if g: depth[((g,c.player_key,c.market),float(c.line),Q._utc(b["fetched_utc"]))]=(b,m,c)
out=X.Outcomes(sched); R=F.RECIPES[0]
rows,_=X.graded_flags(st,out,R)
print("flags",len(rows))
# A quote age
ok=0;ages=[];nolu=0
for r in rows:
    key=(r["game_id"],r["nkey"],r["market"]); worst=None
    for v in r["venues"].split("+"):
        t,_l=st.latest(v,key,r["flag_utc"])
        x=lu.get((v,key,t,r["line"]))
        if v in("dk","fd") and x is None: nolu+=1
        if x is not None:
            a=(r["flag_utc"]-x).total_seconds()/60; worst=a if worst is None else max(worst,a)
    r["age"]=worst
    if worst is not None: ages.append(worst)
print("A flags with known quote time",len(ages),"reads without",nolu,"median oldest",np.median(ages).round(1),"over 15:",sum(a>15 for a in ages),"max",max(ages))
# B fee
old=[r for r in rows if r["flag_utc"]<dt.datetime(2026,12,1,tzinfo=U)]
def ed(r,avg):return r["ref_p"]/avg-1
k=[r for r in old if r["ref_p"]/(r["cost"]+0.03*r["cost"]*(1-r["cost"]))-1>=.03]
print("B flags before Dec 1",len(old),"still >=3% with the Dec fee",len(k),"; after",len(rows)-len(old))
# C depth
sz=[];top=[]
for r in rows:
    key=(r["game_id"],r["nkey"],r["market"]); b,m,c=depth[(key,r["line"],r["flag_utc"])]
    side=r["side"].capitalize(); best=0
    for n in list(range(1000,20001,1000))+[30000,50000,100000,200000]:
        q=Q.side_quote(b,m,c,side,n)
        if q["unfilled"] or q["all_in"] is None or r["ref_p"]/q["all_in"]-1<.03: break
        best=n
    sz.append(best/100*r["cost"])
sz=np.array(sz);print("C stake $ available at 3%+ edge: median",np.median(sz).round(2),"q25,q75",np.quantile(sz,[.25,.75]).round(1),"min",sz.min().round(2),"max",sz.max().round(0),">= $5:",(sz>=5).sum())
# E
w=[r for r in rows if r["result"] in("win","loss")]
wins=sum(r["result"]=="win" for r in w)
for n in("ref_p","novig_p"):
    p=np.array([r[n] for r in w]); print("E wins",wins,"of",len(w),"expected by",n,p.sum().round(1),"sd",np.sqrt((p*(1-p)).sum()).round(1))
# F
print("F distinct players",len({(r["game_id"],r["nkey"]) for r in rows}),"games",len({r["game_id"] for r in rows}),"top games",collections.Counter(r["game_id"] for r in rows).most_common(4))
# G
c=[r for r in rows if r["clv"] is not None]
print("G with close: mean edge at flag",np.mean([r["edge"] for r in c]).round(4),"mean CLV",np.mean([r["clv"] for r in c]).round(4),"ref unchanged exactly",sum(abs(r["close_p"]-r["ref_p"])<1e-9 for r in c),"minutes flag->close window n<60min before",sum(r["minutes_before"]<60 for r in c))
# K one read per window
for lim in(30,45,90): print("K flags first seen within",lim,"min of kickoff",sum(r["minutes_before"]<=lim for r in rows))
# restrict novig books to last 45 min
s2=F.Store(kick=st.kick,week=st.week);s2.reads=st.reads
for kk,l in st.novig.items():
    z=[q for q in l if (st.kick[kk[0]]-q[0]).total_seconds()<=2700]
    if z:s2.novig[kk]=z
f2,_=F.flags(s2,R);print("K2 flags using only Novig books saved in the last 45 min",len(f2),collections.Counter(r["week"] for r in f2),"games with such books",len({kk[0] for kk in s2.novig}))
# D encompassing: all matched props, latest novig book with fair
import collections as co
best={}
for kk,l in st.novig.items():
    for q in sorted(l,reverse=True):
        g=F.fair(st,R,kk[:3],kk[3],q[0])
        if g:
            pn=q[3]/(q[3]+q[4]); cand=(q[0],-abs(pn-.5),kk[3],g[0],pn)
            if kk[:3] not in best or cand>best[kk[:3]]: best[kk[:3]]=cand
            break
D=[]
for key,(t,_,line,pf,pn) in best.items():
    y=out.y(*key)
    if y is None or y==line: continue
    D.append((st.week[key[0]],key[0],pf,pn,int(y>line)))
A=np.array([(a[2],a[3],a[4]) for a in D]);wk=np.array([a[0] for a in D]);L=lambda p:np.log(p/(1-p))
def ll(w,A):p=1/(1+np.exp(-(w*L(A[:,0])+(1-w)*L(A[:,1]))));return -(A[:,2]*np.log(p)+(1-A[:,2])*np.log(1-p)).mean()
grid=np.linspace(-6,6,1201)
def fit(A):return grid[np.argmin([ll(w,A) for w in grid])]
print("D props",len(A),"weeks",co.Counter(wk.tolist()),"games",len({a[1] for a in D}),"LL fair",ll(1,A).round(5),"LL novig",ll(0,A).round(5),"best weight on fair",fit(A).round(2),"sd gap logit",np.std(L(A[:,0])-L(A[:,1])).round(3))
G=np.array([a[1] for a in D]);gs=sorted(set(G));rng=np.random.default_rng(0);idx=[np.flatnonzero(G==g) for g in gs]
fs=[fit(A[np.concatenate([idx[i] for i in rng.integers(0,len(gs),len(gs))])]) for _ in range(400)]
print("  weight 95% by game",np.quantile(fs,[.025,.975]).round(2))
# D2 does the gap predict Novig's next move, all props, first matched book vs last later book same line
P=[]
for kk,l in st.novig.items():
    l=sorted(l)
    for i,q in enumerate(l[:-1]):
        g=F.fair(st,R,kk[:3],kk[3],q[0])
        if not g: continue
        last=l[-1]; g2=F.fair(st,R,kk[:3],kk[3],last[0])
        if g2 is None or last[0]<=q[0]: continue
        pn0=q[3]/(q[3]+q[4]);pn1=last[3]/(last[3]+last[4]);P.append((st.week[kk[0]],kk[0],g[0]-pn0,pn1-pn0,g2[0]-g[0]));break
P2=np.array([p[2:] for p in P]);print("D2 lines with two matched times",len(P2),"games",len({p[1] for p in P}),"weeks",co.Counter(p[0] for p in P))
gap=P2[:,0]
def sl(a,b):return ((a-a.mean())*(b-b.mean())).sum()/((a-a.mean())**2).sum()
GG=np.array([p[1] for p in P]);gs=sorted(set(GG));idx=[np.flatnonzero(GG==g) for g in gs]
for n,j in(("novig move per 1 of gap",1),("fair move per 1 of gap",2)):
    bs=[]
    for _ in range(2000):
        ii=np.concatenate([idx[i] for i in rng.integers(0,len(gs),len(gs))]);bs.append(sl(gap[ii],P2[ii,j]))
    print("  ",n,sl(gap,P2[:,j]).round(3),np.quantile(bs,[.025,.975]).round(3))
# H agreement
cm=F.common_moments(st,("dk","fd","pinn"));V=[]
for m in cm:
    V.append([F.venue_price(st.latest(v,m["key"],m["t"])[1][m["line"]],"prop")[0] for v in("dk","fd","pinn")])
V=np.array(V);print("H n",len(V),"corr dk-fd,dk-pinn,fd-pinn",np.corrcoef(V.T)[[0,0,1],[1,2,2]].round(3),"mean abs diff pts",[(100*np.abs(V[:,a]-V[:,b]).mean()).round(2) for a,b in((0,1),(0,2),(1,2))])
print("side mix of books:", co.Counter(r["side"] for r in rows))

# L quote time taken from the provider's own clock instead of the download time, and the December fee for every week
CUT=dt.datetime(2026,12,1,tzinfo=U); base=F.Store.latest
def real(self,venue,key,t,window=F.WINDOW):
    """As Store.latest, but a DraftKings or FanDuel line whose own last_update is over `window` old (or after t) is dropped.
    Reads saved without a quote time are kept."""
    got=base(self,venue,key,t,window)
    if got is None: return None
    keep={ln:v for ln,v in got[1].items() if (venue,key,got[0],ln) not in lu or 0<=(t-lu[(venue,key,got[0],ln)]).total_seconds()<=window}
    return got[0],keep
fee=F.Store(kick=st.kick,week=st.week); fee.reads=st.reads
for kk,l in st.novig.items():
    fee.novig[kk]=[q if q[0]>=CUT else (q[0],q[3]+.03*q[3]*(1-q[3]),q[4]+.03*q[4]*(1-q[4]),q[3],q[4]) for q in l]
for name,store,fn in(("as explored",st,base),("true quote time",st,real),("December fee",fee,base),("both",fee,real)):
    F.Store.latest=fn; r,_=X.graded_flags(store,out,R); m=X.measures(r)
    print("L",name,len(r),dict(sorted(collections.Counter(x["week"] for x in r).items())),"closes",m["n_close"],"CLV",m["t1"] and round(m["t1"]["mean"],4),"t2 n",m["n_t2"],X.record(r))
F.Store.latest=base


# false positives of the planned week bootstrap vs a t test on weekly blocks (unequal weeks, ICC .02)
rng=np.random.default_rng(3)
from math import sqrt
from scipy import stats
for W in(10,18):
    N=1500; res=collections.Counter()
    for _ in range(N):
        n=rng.multinomial(12*W,rng.dirichlet(np.ones(W)*3)); n=n[n>0]
        s=np.array([rng.normal(rng.normal(0,.0425*sqrt(.02)),.0425*sqrt(.98),k).sum() for k in n])
        i=rng.integers(0,len(n),(1000,len(n))); m=s[i].sum(1)/n[i].sum(1); p=(1+(m<=0).sum())/1001
        mu=s.sum()/n.sum(); e=s-mu*n; G=len(n); se=sqrt(G/(G-1)*(e**2).sum())/n.sum(); pt=stats.t.sf(mu/se,G-1)
        for a in(.05,.05/3): res[("boot",round(a,4))]+=p<=a; res[("t",round(a,4))]+=pt<=a
    print("weeks",W,{k:round(v/N,3) for k,v in res.items()})
z=stats.norm.ppf
for sd in(.0425,.0668):
    for a,l in((.05/3,"Holm first step"),(.05,"5% each")): print("sd",sd,l,"flags for +1%:",int(np.ceil(((z(1-a)+z(.8))*sd/.01)**2*1.25)))
