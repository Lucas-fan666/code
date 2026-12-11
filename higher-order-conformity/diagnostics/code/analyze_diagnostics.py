"""Unit-aware paired estimation for the report-driven follow-up."""
from pathlib import Path
import argparse,json,sys
import numpy as np
import pandas as pd
from scipy.stats import t as student_t
from run_diagnostics import ROOT,RATIOS,SCHEMES,POINTS,METRICS
COL={v:i for i,v in enumerate(METRICS)};WEIGHTS={}
PROFILES=['d_ring','b_degree7'];CONTACTS=['high_school','hospital']
def weights(n):
 if n not in WEIGHTS:
  a=np.random.default_rng(20261125).integers(n,size=(4000,n))
  w=np.zeros((4000,n))
  for i,row in enumerate(a):w[i]=np.bincount(row,minlength=n)/n
  WEIGHTS[n]=w
 return WEIGHTS[n]
def estimate(a,den=None,scale=1):
 a=np.asarray(a,dtype=float);bs=weights(len(a))@a;p=a.mean(axis=0)
 if den is not None:
  den=np.asarray(den,dtype=float);p=p/den.mean(axis=0);bs=bs/(weights(len(a))@den)
 lo,hi=np.nanquantile(bs,[.025,.975],axis=0);return np.stack([p,lo,hi])*scale
def roots(r,v):
 out=[]
 for i in range(len(r)-1):
  if v[i]*v[i+1]<0:out.append(float(np.exp(np.log(r[i])-v[i]*(np.log(r[i+1])-np.log(r[i]))/(v[i+1]-v[i]))))
 return out
def root_summary(a,ratios=RATIOS[:9]):
 v=a.mean(axis=0);rr=roots(ratios,v);sample=[]
 for row in weights(len(a))@a:
  q=roots(ratios,row);sample.append(q[0] if len(q)==1 else np.nan)
 sample=np.array(sample);ok=np.isfinite(sample);lo,hi=np.quantile(sample[ok],[.025,.975]) if ok.any() else [np.nan,np.nan]
 return dict(value=rr[0] if len(rr)==1 else np.nan,ci_low=lo,ci_high=hi,unique_root_fraction=float(ok.mean())),sample
def record(rows,attrs,metric,value):
 rows.append(dict(**attrs,metric=metric,value=float(value[0]),ci_low=float(value[1]),ci_high=float(value[2])))

def main():
 p=argparse.ArgumentParser();p.add_argument('--source-root',required=True);args=p.parse_args();src=Path(args.source_root).resolve()
 tasks=pd.read_csv(ROOT/'data/tasks.csv.gz');initial=pd.read_csv(ROOT/'data/initial_rates.csv.gz')
 old=pd.read_csv(src/'data/noise30_terminal.csv.gz')
 test=tasks[(tasks.time==20)&(tasks.scheme!='P*')&tasks.noise_ratio.isin([1.4,2.,4.])&tasks.profile.isin(PROFILES)]
 old=old[old.informed==.6];z=test.merge(old,on=['profile','network_id','task_id','noise_ratio','scheme'])
 err=float(abs(z['mean']-z.terminal_mean).max());assert len(z)==7200 and err<3e-14
 oldlate=pd.read_csv(src/'data/transition_probe_terminal.csv.gz')
 z=tasks[(tasks.profile=='d_ring')&(tasks.network_id<10)&(tasks.scheme!='P*')&(tasks.time>=20)&(tasks.noise_ratio<=2.2)].copy();z['gamma']=z.scheme.map({'M0':0,'M2':2})
 z=z.merge(oldlate[oldlate.n==300],left_on=['network_id','task_id','noise_ratio','gamma','time'],right_on=['network_id','task_id','ratio','gamma','time'],suffixes=('','_old'))
 lateerr=float(abs(z['mean']-z.mean_old).max());assert len(z)==10800 and lateerr<3e-14
 curves=[];summaries=[];boundaries=[];root_diffs=[];path=[];recover=[];intervalchecks=[];refs=[];initial_rows=[];amplifications=[]
 for f in PROFILES:
  cube=np.stack([np.load(ROOT/'blocks'/f'{f}_{n:02d}.npz')['curves'] for n in range(30)])
  assert cube.shape==(30,10,3,len(POINTS),len(METRICS))
  baseline=cube[:,:,0,0,COL['mse']];gains=baseline[:,:,None,None]-cube[:,:,:,:,COL['mse']]
  at20=np.flatnonzero(POINTS==20)[0]
  record(amplifications,dict(profile=f,noise_ratio=1.4,time=20),'M2_over_M0_gain',estimate(gains[:,0,2,at20],gains[:,0,1,at20]))
  for ri,r in enumerate(RATIOS):
   for si,s in enumerate(SCHEMES):
    # Main curves and mechanism fields retain their network replication unit.
    mapping={'relative_gain_pct':gains[:,ri,si],
      'biased_weight':cube[:,ri,si,:,COL['biased_weight']],
      'between_gain_pct':-cube[:,ri,si,:,COL['between_risk_change']],
      'cross_informed_gain_pct':-cube[:,ri,si,:,COL['cross_informed_change']],
      'cross_biased_gain_pct':-cube[:,ri,si,:,COL['cross_biased_change']],
      'within_gain_pct':-cube[:,ri,si,:,COL['within_risk_change']],
      'drift_gain_pct':-cube[:,ri,si,:,COL['drift_budget']],
      'jump_gain_pct':-cube[:,ri,si,:,COL['jump_budget']],
      'range_bound_pct':cube[:,ri,si,:,COL['range_bound_budget']]}
    for metric,a in mapping.items():
     value=estimate(a,baseline[:,ri,None],100) if metric.endswith('pct') else estimate(a)
     for ti,t in enumerate(POINTS):record(curves,dict(profile=f,scheme=s,noise_ratio=r,time=t),metric,value[:,ti])
    if s=='M2' and r==1.8:
     a=cube[:,ri,si,:,COL['informed_variance']];b=cube[:,ri,si,:,COL['biased_variance']]
     # A ratio of pooled variances describes initial-identity groups, not detected clusters.
     vals=np.sqrt(estimate(a,b));
     for ti,t in enumerate(POINTS):record(curves,dict(profile=f,scheme=s,noise_ratio=r,time=t),'initial_group_sd_ratio',vals[:,ti])
    if s=='M2' and r in [1.4,1.8,2.2]:
     for at in [1,2,5,10,20,40,80]:
      ti=np.flatnonzero(POINTS==at)[0];record(summaries,dict(profile=f,scheme=s,noise_ratio=r,time=at),'relative_gain_pct',estimate(gains[:,ri,si,ti],baseline[:,ri],100))
    if s=='M2' and r==4:
     ti=np.flatnonzero(POINTS==20)[0]
     for metric in ['between_risk_change','cross_informed_change','cross_biased_change','within_risk_change']:
      record(path,dict(profile=f,noise_ratio=4,scheme=s,time=20),metric,estimate(cube[:,ri,si,ti,COL[metric]],baseline[:,ri],100))
    if s=='M2' and r==1.8:
     ti=np.flatnonzero(POINTS==2)[0];tf=np.flatnonzero(POINTS==20)[0]
     recovery=gains[:,ri,si,tf]-gains[:,ri,si,ti];q=estimate(recovery,baseline[:,ri],100)
     record(recover,dict(profile=f,scheme=s,noise_ratio=r,start=2,end=20),'gain_recovery_pct',q)
     # Student-t sensitivity check for the paired gain contrast via its ratio influence function.
     value=recovery.mean()/baseline[:,ri].mean();influence=(recovery-value*baseline[:,ri])/baseline[:,ri].mean()
     half=student_t.ppf(.975,29)*influence.std(ddof=1)/np.sqrt(30)
     intervalchecks.append(dict(profile=f,metric='gain_recovery_pct',value=100*value,t_ci_low=100*(value-half),t_ci_high=100*(value+half),bootstrap_low=q[1],bootstrap_high=q[2]))
     for t0,t1 in [(0,2),(2,5),(5,10),(10,20),(20,80)]:
      a=np.flatnonzero(POINTS==t0)[0];b=np.flatnonzero(POINTS==t1)[0]
      for layer in ['face','pair']:
       num=cube[:,ri,si,b,COL[layer+'_biased_references']]-cube[:,ri,si,a,COL[layer+'_biased_references']]
       den=cube[:,ri,si,b,COL[layer+'_events']]-cube[:,ri,si,a,COL[layer+'_events']]
       opp=cube[:,ri,si,b,COL[layer+'_biased_opportunities']]-cube[:,ri,si,a,COL[layer+'_biased_opportunities']]
       opt=cube[:,ri,si,b,COL[layer+'_opportunities']]-cube[:,ri,si,a,COL[layer+'_opportunities']]
       w=weights(30);ratio=num.mean()/den.mean();excess=ratio-opp.mean()/opt.mean()
       bs=(w@num)/(w@den)-(w@opp)/(w@opt);lo,hi=np.quantile(bs,[.025,.975])
       refs.append(dict(profile=f,layer=layer,start=t0,end=t1,reference_share=ratio,opportunity_share=opp.mean()/opt.mean(),excess=excess,ci_low=lo,ci_high=hi))
   for name,sa,sb in [('M0-P*',1,0),('M2-M0',2,1),('M2-P*',2,0)]:
    at=np.flatnonzero(POINTS==20)[0];val=estimate(gains[:,ri,sa,at]-gains[:,ri,sb,at],baseline[:,ri],100)
    record(summaries,dict(profile=f,scheme=name,noise_ratio=r,time=20),'relative_gain_pct',val)
  # Dense-grid roots at common task identities and all discussion horizons.
  for at in [1,2,5,10,20,40,80]:
   ti=np.flatnonzero(POINTS==at)[0];samples={}
   for si,s in enumerate(SCHEMES):
    q,bs=root_summary(gains[:,:9,si,ti]);boundaries.append(dict(profile=f,scheme=s,time=at,**q));samples[s]=bs
   for sa,sb in [('M0','P*'),('M2','M0'),('M2','P*')]:
    aa=next(r for r in reversed(boundaries) if r['scheme']==sa and r['profile']==f and r['time']==at)
    bb=next(r for r in reversed(boundaries) if r['scheme']==sb and r['profile']==f and r['time']==at)
    v=samples[sa]-samples[sb];ok=np.isfinite(v);lo,hi=np.quantile(v[ok],[.025,.975])
    root_diffs.append(dict(profile=f,scheme=sa+'-'+sb,time=at,value=aa['value']-bb['value'],ci_low=lo,ci_high=hi,finite_fraction=ok.mean()))
  for s,g in initial[initial.profile==f].groupby('scheme'):
   v=g.groupby(['network_id','noise_ratio']).initial_gain_rate.mean().unstack('noise_ratio')[RATIOS[:9]].to_numpy()
   q,_=root_summary(v);initial_rows.append(dict(profile=f,scheme=s,**q))
 # Real contact structures: task-level pairing within each fixed observed topology.
 contact_roots=[];contact_gain=[]
 for f in CONTACTS:
  g=tasks[(tasks.profile==f)&(tasks.time==20)]
  samples={};values={}
  for s in SCHEMES:
   v=g[g.scheme==s].pivot(index='task_id',columns='noise_ratio',values='mse')[RATIOS].to_numpy()
   base=g[g.scheme==s].pivot(index='task_id',columns='noise_ratio',values='mse0')[RATIOS].to_numpy();gain=base-v;values[s]=gain
   q,bs=root_summary(gain[:,:9]);samples[s]=bs
   contact_roots.append(dict(profile=f,scheme=s,time=20,tasks=240,**q))
   for ri,r in enumerate(RATIOS):record(contact_gain,dict(profile=f,scheme=s,noise_ratio=r,time=20),'relative_gain_pct',estimate(gain[:,ri],base[:,ri],100))
  base=g[g.scheme=='M2'].pivot(index='task_id',columns='noise_ratio',values='mse0')[RATIOS].to_numpy()
  for sa,sb in [('M0','P*'),('M2','M0'),('M2','P*')]:
   for ri,r in enumerate(RATIOS):record(contact_gain,dict(profile=f,scheme=sa+'-'+sb,noise_ratio=r,time=20),'relative_gain_pct',estimate(values[sa][:,ri]-values[sb][:,ri],base[:,ri],100))
 frames={'curves.csv.gz':curves,'summary.csv':summaries,'boundaries.csv':boundaries,'boundary_differences.csv':root_diffs,'path_split.csv':path,
   'recovery.csv':recover,'reference_windows.csv':refs,'initial_boundaries.csv':initial_rows,'contact_boundaries.csv':contact_roots,
   'contact_gains.csv':contact_gain,'interval_sensitivity.csv':intervalchecks,'amplification.csv':amplifications}
 for name,rows in frames.items():pd.DataFrame(rows).to_csv(ROOT/'data'/name,index=False,compression='gzip' if name.endswith('.gz') else None)
 # A compact, explicit long table drives every new figure and manuscript number.
 scalar=[]
 for name,rows in frames.items():
  for row in rows:
   if 'value' in row:scalar.append(dict(record_type=name.replace('.csv.gz','').replace('.csv',''),**row))
 pd.DataFrame(scalar).to_csv(ROOT/'data/observations.csv.gz',index=False,compression='gzip')
 report=dict(status='passed',source_endpoint_matches=7200,source_endpoint_max_error=err,long_path_matches=10800,long_path_max_error=lateerr,
   synthetic_units=30,synthetic_tasks_per_unit=20,contacts_replication='240 paired tasks per fixed topology',
   bootstrap_draws=4000,bootstrap_seed=20261125,primary_boundary_grid=RATIOS[:9].tolist(),extra_mechanism_ratio=4,
   root_rule='Adjacent sign change; no extrapolation or forced unique boundary. Unique-root fraction reported.',
   label_rule='All labels passive; exact per-task path-risk closure checked during each replay.',
   range_bound='At every event, conditional jump second moment is below the recorded range-dependent bound.')
 (ROOT/'analysis_validation.json').write_text(json.dumps(report,indent=2)+'\n')
 print('BOUNDARIES AT 20\n',pd.DataFrame(boundaries).query('time==20').to_string(index=False))
 print('CONTACT ROOTS\n',pd.DataFrame(contact_roots).to_string(index=False))
 print('RECOVERY\n',pd.DataFrame(recover).to_string(index=False))
 print('PATH SPLIT\n',pd.DataFrame(path).to_string(index=False))
 print('REFERENCE WINDOWS\n',pd.DataFrame(refs).query('layer=="face"').to_string(index=False))
 print('INITIAL ROOTS\n',pd.DataFrame(initial_rows).to_string(index=False))
 print('SUMMARY\n',pd.DataFrame(summaries).query('time==20 and noise_ratio in [1.4,1.8,2.2] and scheme in ["M0-P*","M2-M0","M0","M2"]').to_string(index=False))

if __name__=='__main__':main()
