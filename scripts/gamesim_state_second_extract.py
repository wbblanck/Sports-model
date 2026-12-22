import polars as pl, sys
SRC='/mnt/project-files/data_snapshots/nflverse_cache_2026-12-10/pbp_2022.parquet'
OUT='/tmp/second/states_2022.csv'
MARKS=[(2700,2),(1800,3),(900,4),(600,4),(300,4),(180,4),(120,4)]
d=pl.read_parquet(SRC)
d=d.filter((pl.col('season_type')=='REG')&(pl.col('week')>=2)&pl.col('play_type').is_not_null())
d=d.sort(['game_id','play_id'])
z=lambda c: pl.col(c).fill_null(0)
d=d.with_columns(
  pl.col('play_id').cum_count().over('game_id').alias('idx'),
  (pl.col('timeout')==1).fill_null(False).alias('is_to'),
  pl.when(pl.col('qtr')<=2).then(1).when(pl.col('qtr')<=4).then(2).otherwise(3).alias('half'),
  # previous row attributes (same game, play_id order)
  pl.col('posteam').shift(1).over('game_id').alias('p_pos'),
  pl.col('play_type').shift(1).over('game_id').alias('p_pt'),
  pl.col('timeout').shift(1).over('game_id').alias('p_to'),
  pl.col('incomplete_pass').shift(1).over('game_id').alias('p_inc'),
  pl.col('touchdown').shift(1).over('game_id').alias('p_td'),
  pl.col('penalty').shift(1).over('game_id').alias('p_pen'),
  pl.col('out_of_bounds').shift(1).over('game_id').alias('p_oob'),
)
# opening kickoff receiver
ko=(d.filter(pl.col('play_type')=='kickoff').group_by('game_id',maintain_order=True).first()
    .select('game_id',pl.col('posteam').alias('ko_team'),'home_team').with_columns(
      pl.when(pl.col('ko_team')==pl.col('home_team')).then(0).otherwise(1).alias('recv1')).select('game_id','recv1'))
# timeouts used per team, cumulative strictly before row, within game & half
d=d.with_columns(
  (pl.col('is_to')&(pl.col('timeout_team')==pl.col('home_team'))).cast(pl.Int32).alias('to_h'),
  (pl.col('is_to')&(pl.col('timeout_team')==pl.col('away_team'))).cast(pl.Int32).alias('to_a'))
d=d.with_columns(
  (pl.col('to_h').cum_sum().over(['game_id','half'])-pl.col('to_h')).alias('used_h'),
  (pl.col('to_a').cum_sum().over(['game_id','half'])-pl.col('to_a')).alias('used_a'))
cand=d.filter(pl.col('down').is_not_null()&(pl.col('qtr')<=4)&(pl.col('game_seconds_remaining')>=1)&pl.col('posteam').is_not_null())
parts=[]
for m,q in MARKS:
    s=(cand.filter((pl.col('qtr')==q)&(pl.col('game_seconds_remaining')<=m)).sort(['game_id','play_id'])
       .group_by('game_id',maintain_order=True).first())
    s=s.filter(pl.col('game_seconds_remaining')>m-90).with_columns(pl.lit(m).alias('mark'))
    parts.append(s)
s=pl.concat(parts).join(ko,on='game_id',how='left')
s=s.with_columns(
  ((pl.col('p_pt').is_in(['pass','run']))&(pl.col('p_pos')==pl.col('posteam'))&(z('p_to')==0)&(z('p_inc')==0)
   &(z('p_td')==0)&(z('p_pen')==0)&(z('p_oob')==0)).alias('rc'))
out=s.select(
  'game_id','mark',pl.col('play_id').cast(pl.Int64),
  pl.col('game_seconds_remaining').cast(pl.Int64).alias('sec'),
  pl.when(pl.col('posteam')==pl.col('home_team')).then(0).otherwise(1).alias('pos'),
  'recv1',
  (pl.col('qtr')>=3).cast(pl.Int8).alias('half2'),
  pl.col('yardline_100').cast(pl.Int64).alias('yl'),pl.col('down').cast(pl.Int64),pl.col('ydstogo').cast(pl.Int64).alias('togo'),
  z('total_home_score').cast(pl.Int64).alias('sc_h'),z('total_away_score').cast(pl.Int64).alias('sc_a'),
  (3-pl.col('used_h')).alias('tos_h'),(3-pl.col('used_a')).alias('tos_a'),
  pl.col('rc').cast(pl.Int8),
  # comparison columns kept separately
).sort(['game_id','mark'])
out.write_csv(OUT)
print(out.height)
print(out.group_by('mark').len().sort('mark',descending=True))
ng=d['game_id'].n_unique(); print('games',ng)
cnt=out.group_by('game_id').len()
print('games with <7 states:',ng-cnt.filter(pl.col('len')==7).height)
# why: per game per mark reason
allg=d.select('game_id').unique()
for m,q in MARKS:
    first=(cand.filter((pl.col('qtr')==q)&(pl.col('game_seconds_remaining')<=m)).sort(['game_id','play_id']).group_by('game_id').first())
    none=allg.height-first.height
    far=first.filter(pl.col('game_seconds_remaining')<=m-90).height
    print(m,'no candidate at/after mark:',none,'first candidate too late (gap>=90):',far)
# comparison with provided columns (descriptive only)
c=s.with_columns(
  (3-pl.col('used_h')).alias('mh'),(3-pl.col('used_a')).alias('ma'))
print('neg timeouts',out.filter((pl.col('tos_h')<0)|(pl.col('tos_a')<0)).height)
# provided columns are post-play values at the row; compare to the previous row's provided value (state before row)
prev=d.select('game_id','play_id',pl.col('home_timeouts_remaining').shift(1).over('game_id').alias('ph'),
  pl.col('away_timeouts_remaining').shift(1).over('game_id').alias('pa'),'half')
cc=s.join(prev.select('game_id','play_id','ph','pa'),on=['game_id','play_id'])
# provided counter resets at half start; only compare where the previous row is in same half
cc=cc.filter(pl.col('ph').is_not_null())
print('compare vs previous-row provided counts: n',cc.height,
 'home mismatch',cc.filter(pl.col('ph')!=(3-pl.col('used_h'))).height,
 'away mismatch',cc.filter(pl.col('pa')!=(3-pl.col('used_a'))).height)
print('rc true share',out['rc'].mean())
