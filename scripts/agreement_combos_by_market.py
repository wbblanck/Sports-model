import sys, itertools
sys.path.insert(0,'scripts')
import numpy as np, pandas as pd
import agreement_combos as AC
L=AC.regrade(pd.read_csv('data/live/agreement/ledger_2026.csv'))
G=L[L.res!='pending'].copy()
S=AC.S
for s in S: G['has'+s]=G.srcs.str.split('+').apply(lambda x:s in x)
G['cost_best']=G[['cost_'+s for s in S]].min(axis=1)
rng=np.random.default_rng(7)
rows=[]
for mk,gm in list(G.groupby('market'))+[('ALL',G)]:
    for k in range(1,6):
        for c in itertools.combinations(S,k):
            sup=gm[np.all([gm['has'+s] for s in c],axis=0)]
            for kind,d in (('exact',gm[gm.srcs=='+'.join(c)]),('at_least',sup)):
                if k==5 and kind=='at_least': continue
                if len(d)==0: continue
                b=AC.boot(d,'cost_best',rng)
                if b: rows.append(dict(market=mk,combo='+'.join(c),kind=kind,flags=k,**b,
                    roi_dearest=(lambda dd:AC.prof(dd.res.values,dd[[ 'cost_'+s for s in S]].max(axis=1).values).mean())(d[d.res.isin(['win','loss'])])))
T=pd.DataFrame(rows)
T.to_csv('/tmp/work/bymarket.csv',index=False)
print(T[T.market!='ALL'].groupby('market').size().sum(), 'rows with picks across markets')
q=T[(T.market!='ALL')&(T.n>=20)&(T.roi>0.05)].sort_values(['market','roi'],ascending=[True,False])
pd.set_option('display.width',250)
print(len(T[(T.market!='ALL')&(T.n>=20)]),'rows with n>=20')
print(q[['market','combo','kind','n','wins','losses','units','roi','ci_lo','ci_hi','p_one_sided','roi_dearest']].round(3).to_string())
print(G.groupby('market').size())
