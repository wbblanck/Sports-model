"""Do coverage splits repeat? Odd against even games within a season, 2022-2023 only (exploration, docs/gamesim_shells_repeat.txt).
Usage: PYTHONPATH=src:scripts python scripts/gamesim_shells_repeat.py > docs/gamesim_shells_repeat.txt  (cache in /tmp/shells_cache)"""
# Exploration on 2022-2023 only: do coverage splits repeat? Correlation between odd and even games of a season.
import numpy as np, polars as pl
from nflbet.gamesim import shells as SH
part=pl.read_parquet('/tmp/shells_cache/participation_2022_2025.parquet').filter(pl.col('nflverse_game_id').str.slice(0,4).is_in(['2022','2023']))
pbp=pl.concat([pl.read_parquet(f'/tmp/shells_cache/pbp_{s}.parquet') for s in (2022,2023)],how='diagonal_relaxed').filter(pl.col('season_type')=='REG')
lab=SH.labeled(pbp,part).filter(pl.col('epa').is_not_null())
print('dropbacks',lab.height)
names=dict(enumerate(SH.TYPES))
groups={'seven types':{i:names[i] for i in range(7)},
        'man/zone':{i:('man' if i<3 else 'zone') for i in range(7)},
        'one-high/two-high':{0:None,1:'one-high',4:'one-high',2:'two-high',3:'two-high',5:'two-high',6:'two-high'}}
def halves(d,key):
    g=d.select('season',key,'game_id','week').unique().sort('week').with_columns((pl.int_range(pl.len()).over('season',key)%2).alias('half'))
    return d.join(g.select('season',key,'game_id','half'),on=['season',key,'game_id'])
def corr(d,key,val,minn):
    """each unit's deviation vs a type from its own mean in the same half; league deviation for the type removed; weighted corr"""
    d=halves(d,key)
    d=d.with_columns((pl.col(val)-pl.col(val).mean().over('season',key,'half')).alias('v'))
    d=d.with_columns((pl.col('v')-pl.col('v').mean().over('season','grp')).alias('v'))
    a=d.group_by('season',key,'grp','half').agg(pl.col('v').mean(),pl.len().alias('n'))
    j=a.filter(pl.col('half')==0).join(a.filter(pl.col('half')==1),on=['season',key,'grp'])
    j=j.filter((pl.col('n')>=minn)&(pl.col('n_right')>=minn))
    out={}
    for g,x in [('all',j)]+[(k[0],v) for k,v in sorted(j.group_by('grp'))]:
        if x.height<15: continue
        r=np.corrcoef(x['v'],x['v_right'])[0,1]
        out[g]=(x.height,round(float(r),2),round(1.96/np.sqrt(x.height-3),2))
    return out
for gname,m in groups.items():
    d=lab.with_columns(pl.col('cov').replace_strict(m,return_dtype=pl.Utf8).alias('grp')).filter(pl.col('grp').is_not_null())
    print('OFFENSE EPA/dropback split,',gname,corr(d,'posteam','epa',10))
    q=d.filter(pl.col('passer_player_id').is_not_null()); 
    t=d.filter(pl.col('receiver_player_id').is_not_null(),pl.col('att'))
    print('RECEIVER EPA/target split,',gname,corr(t,'receiver_player_id','epa',8))
# overall quality, same method, for scale
d=halves(lab,'posteam').group_by('season','posteam','half').agg(pl.col('epa').mean())
j=d.filter(pl.col('half')==0).join(d.filter(pl.col('half')==1),on=['season','posteam']); print('OFFENSE overall EPA/dropback odd-even',j.height,round(float(np.corrcoef(j['epa'],j['epa_right'])[0,1]),2))
# defence mix odd-even
h=halves(lab,'defteam'); a=h.group_by('season','defteam','half','cov').len().with_columns((pl.col('len')/pl.col('len').sum().over('season','defteam','half')).alias('s'))
for c in range(7):
    x=a.filter(pl.col('cov')==c); j=x.filter(pl.col('half')==0).join(x.filter(pl.col('half')==1),on=['season','defteam']); print('DEFENSE share',names[c],j.height,round(float(np.corrcoef(j['s'],j['s_right'])[0,1]),2))
# target share by type for receivers
t=lab.filter(pl.col('receiver_player_id').is_not_null(),pl.col('att'))
# Will's table: weeks 1-8 vs 9-16
import sys; sys.path[:0]=['scripts']
from gamesim_shells_report import stability
print("Will's tables, weeks 1-8 vs 9-16:",{k:round(v,2) for k,v in stability(pl.read_csv('data/external/shells_fantasypoints_2026.csv')).items()})

# ---- the method on planted and shuffled splits, then other measures
rng=np.random.default_rng(0)
m=groups['one-high/two-high']; mz=groups['man/zone']
# known answers: plant a true split of SD 0.10 EPA per dropback per offense-type; and a noise-only version (labels shuffled within offense-season)
def grp(mm): return lab.with_columns(pl.col('cov').replace_strict(mm,return_dtype=pl.Utf8).alias('grp')).filter(pl.col('grp').is_not_null())
for gname,mm in groups.items():
    d=grp(mm); keys=d.select('season','posteam','grp').unique().sort('season','posteam','grp')
    for sd in (0.10,0.20):
        p=keys.with_columns(pl.Series('add',rng.normal(0,sd,keys.height)))
        x=d.join(p,on=['season','posteam','grp']).with_columns((pl.col('epa')+pl.col('add')).alias('epa2'))
        print('PLANTED sd',sd,gname,corr(x,'posteam','epa2',10)['all'])
    r=[corr(d.with_columns(pl.col('grp').shuffle(seed=i).over('season','posteam')),'posteam','epa',10)['all'][1] for i in range(20)]
    print('SHUFFLED',gname,'mean',round(np.mean(r),3),'range',min(r),max(r))
lab=lab.with_columns(pl.col('success').cast(pl.Float64).alias('succ'),pl.col('cp').cast(pl.Float64).alias('comp'),pl.col('sk').cast(pl.Float64).alias('sack1'))
for gname,mm in groups.items():
    d=grp(mm)
    for v in ('succ','sack1'): print('OFFENSE',v,gname,corr(d,'posteam',v,10)['all'])
    print('OFFENSE comp',gname,corr(d.filter(pl.col('natt')),'posteam','comp',10)['all'])
    # receiver: share of team targets, by type (his share vs type minus his overall share)
    t=d.filter(pl.col('receiver_player_id').is_not_null(),pl.col('att'))
    big=t.group_by('season','posteam','receiver_player_id').len().filter(pl.col('len')>=60).select('season','posteam','receiver_player_id')
    rows=t.join(big.rename({'receiver_player_id':'pid'}),on=['season','posteam']).with_columns((pl.col('receiver_player_id')==pl.col('pid')).cast(pl.Float64).alias('hit'))
    print('RECEIVER target share',gname,corr(rows,'pid','hit',10)['all'])

# ---- target share, with the position average removed, resampling players
pos=pl.read_parquet('/tmp/shells_cache/players.parquet').select(pl.col('gsis_id').alias('pid'),pl.col('position').alias('pos')).unique('pid')
rng=np.random.default_rng(1)
for gname,mm in groups.items():
    d=lab.with_columns(pl.col('cov').replace_strict(mm,return_dtype=pl.Utf8).alias('grp')).filter(pl.col('grp').is_not_null())
    t=d.filter(pl.col('receiver_player_id').is_not_null(),pl.col('att'))
    big=t.group_by('season','posteam','receiver_player_id').len().filter(pl.col('len')>=60).select('season','posteam',pl.col('receiver_player_id').alias('pid'))
    act=t.select('game_id',pl.col('receiver_player_id').alias('pid')).unique()   # games he was targeted in
    r=t.join(big,on=['season','posteam']).join(act,on=['game_id','pid']).join(pos,on='pid',how='left').with_columns((pl.col('receiver_player_id')==pl.col('pid')).cast(pl.Float64).alias('hit'))
    r=halves(r,'pid')
    r=r.with_columns((pl.col('hit')-pl.col('hit').mean().over('season','pid','half')).alias('v'))
    for label,by in (('league average removed',['season','grp']),('position average removed',['season','grp','pos'])):
        x=r.with_columns((pl.col('v')-pl.col('v').mean().over(by)).alias('v'))
        a=x.group_by('season','pid','pos','grp','half').agg(pl.col('v').mean(),pl.len().alias('n'))
        j=a.filter(pl.col('half')==0).join(a.filter(pl.col('half')==1),on=['season','pid','grp']).filter(pl.col('n')>=10,pl.col('n_right')>=10)
        u=j.select('season','pid').unique(); k=u.height
        base=np.corrcoef(j['v'],j['v_right'])[0,1]
        g=[y.select('v','v_right').to_numpy() for _,y in j.group_by('season','pid')]
        b=[]
        for _ in range(2000):
            z=np.concatenate([g[i] for i in rng.integers(0,len(g),len(g))]); b.append(np.corrcoef(z.T)[0,1])
        print('TARGET SHARE',gname,label,'players-seasons',k,'r',round(float(base),2),'95%',np.round(np.quantile(b,[.025,.975]),2))
        for p in ('WR','TE','RB'):
            q=j.filter(pl.col('pos')==p)
            if q.height>30: print('    ',p,q.height,round(float(np.corrcoef(q['v'],q['v_right'])[0,1]),2))
