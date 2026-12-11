"""Network-block audit and finite-size/time analysis, appended to the single long table."""
from pathlib import Path
import json,sqlite3
import numpy as np
import pandas as pd
from scipy.interpolate import interp1d
from experiments import random_stream,FAMILY_CODE
from store import Store
from build_store import COLS,TEXT,boot
from run_transition_probe import RATIOS,POINTS,METRICS

ROOT=Path(__file__).resolve().parents[1]

def append(frame):
    d=frame.copy()
    for c in COLS:
        if c not in d:d[c]='' if c in TEXT else np.nan
    for c in TEXT:d[c]=d[c].fillna('').astype(str)
    con=sqlite3.connect(ROOT/'data/analysis.sqlite')
    d[COLS].to_sql('observations',con,index=False,if_exists='append',chunksize=4000);con.close()

def minority():
    d=pd.read_csv(ROOT/'data/noise30_terminal.csv.gz')
    signs={(p,n,t):1 if random_stream(20261126,201,FAMILY_CODE[p],300,n,t,6).random()<.5 else -1
           for p,n,t in d[['profile','network_id','task_id']].drop_duplicates().itertuples(index=False,name=None)}
    d['bias_sign']=[signs[p,n,t] for p,n,t in d[['profile','network_id','task_id']].itertuples(index=False,name=None)]
    d['minority_weight']=np.where(d.informed<.5,d.informed_influence,1-d.informed_influence)
    d['minority_fraction']=np.minimum(d.informed,1-d.informed)
    d['minority_weight_excess']=d.minority_weight-d.minority_fraction
    d['weight_reversal']=(d.minority_weight>.5).astype(float)
    minority_center=np.where(d.informed<.5,.5,.5+.2*d.bias_sign)
    majority_center=np.where(d.informed<.5,.5+.2*d.bias_sign,.5)
    started=(abs(d.initial_mean-majority_center)<abs(d.initial_mean-minority_center))
    d['endpoint_reversal']=(started&(abs(d.terminal_mean-minority_center)<abs(d.terminal_mean-majority_center))).astype(float)
    records=[];units=[]
    keys=['profile','informed','noise_ratio','gamma']
    for key,g in d.groupby(keys):
        attrs=dict(zip(keys,key));u=g.groupby('network_id').mean(numeric_only=True)
        for metric in ['minority_weight','minority_weight_excess','weight_reversal','endpoint_reversal']:
            est,lo,hi=boot(u[metric]);records.append(dict(**attrs,metric=metric,value=est,ci_low=lo,ci_high=hi))
            units.extend(dict(**attrs,network_id=i,metric=metric,value=v) for i,v in u[metric].items())
        kind='informed' if key[1]<.5 else 'uninformed'
        for window in ['early','all']:
            for layer in ['face','pair']:
                r=u[f'{window}_{layer}_ref_{kind}'];rt=u[f'{window}_{layer}_ref_informed']+u[f'{window}_{layer}_ref_uninformed']
                o=u[f'{window}_{layer}_opportunity_{kind}'];ot=u[f'{window}_{layer}_opportunity_informed']+u[f'{window}_{layer}_opportunity_uninformed']
                for metric,v,den in [('minority_reference_fraction',r,rt),('minority_opportunity_fraction',o,ot)]:
                    est,lo,hi=boot(v,den)
                    records.append(dict(**attrs,metric=metric,condition=window,stratum=layer,value=est,ci_low=lo,ci_high=hi))
    out=pd.DataFrame(records);out.to_csv(ROOT/'data/minority_audit_summary.csv',index=False)
    append(out.assign(record_type='minority_audit',cohort='noise30',n=300))
    append(pd.DataFrame(units).assign(record_type='minority_audit_unit',cohort='noise30',n=300))
    contrasts=[]
    for key,g in d.groupby(['profile','informed','noise_ratio']):
        attrs=dict(zip(['profile','informed','noise_ratio'],key))
        for metric in ['minority_weight','weight_reversal','endpoint_reversal']:
            u=g.groupby(['network_id','gamma'])[metric].mean().unstack('gamma');est,lo,hi=boot(u[2]-u[0])
            contrasts.append(dict(**attrs,metric=metric,value=est,ci_low=lo,ci_high=hi))
    append(pd.DataFrame(contrasts).assign(record_type='minority_contrast',cohort='noise30',gamma=2,n=300))
    return out

def crossing(r,gain):
    r=np.asarray(r);v=np.asarray(gain);pairs=np.flatnonzero(v[:-1]*v[1:]<=0)
    if not len(pairs):return np.nan,np.nan
    i=int(pairs[0]);s=(v[i+1]-v[i])/(np.log(r[i+1])-np.log(r[i]))
    root=np.exp(np.log(r[i])-v[i]/s)
    return float(root),float(abs(s))

def probe():
    raw=pd.read_csv(ROOT/'data/transition_probe_terminal.csv.gz')
    rows=[];cross=[];unitrows=[];riskchecks=[]
    for n in [300,1000,2000]:
        for gamma in [0,2]:
            for T in [20,40,80]:
                g=raw[(raw.n==n)&(raw.gamma==gamma)&(raw.time==T)]
                u=g.groupby(['network_id','ratio']).mean(numeric_only=True).reset_index()
                risk=u.pivot(index='network_id',columns='ratio',values='mse').sort_index(axis=1).to_numpy()
                initial=u.pivot(index='network_id',columns='ratio',values='mse0').sort_index(axis=1).to_numpy()
                draw=np.random.default_rng(20261125).integers(10,size=(4000,10))
                gains=100*(1-risk[draw].mean(axis=1)/initial[draw].mean(axis=1))
                point=100*(1-risk.mean(axis=0)/initial.mean(axis=0))
                roots=[];slopes=[]
                for b in gains:
                    a,s=crossing(RATIOS,b);roots.append(a);slopes.append(s)
                rp,sp=crossing(RATIOS,point)
                for metric,p,vals in [('risk_crossover',rp,roots),('local_slope',sp,slopes)]:
                    finite=np.asarray(vals)[np.isfinite(vals)]
                    low,high=np.quantile(finite,[.025,.975]) if len(finite) else [np.nan,np.nan]
                    cross.append(dict(n=n,gamma=gamma,time=T,metric=metric,value=p,ci_low=low,ci_high=high,denominator=len(finite)/4000))
                for ri,r in enumerate(RATIOS):
                    z=u[u.ratio==r]
                    lo,hi=np.quantile(gains[:,ri],[.025,.975])
                    rows.append(dict(n=n,gamma=gamma,time=T,noise_ratio=r,metric='relative_wisdom_gain_pct',value=point[ri],ci_low=lo,ci_high=hi))
                    for metric in ['mse','node_variance','informed_influence','drift_budget','jump_budget','dynkin_residual',
                                   'accurate_consensus_001','accurate_consensus_002','accurate_consensus_004']:
                        p,lo,hi=boot(z[metric]);rows.append(dict(n=n,gamma=gamma,time=T,noise_ratio=r,metric=metric,value=p,ci_low=lo,ci_high=hi))
                    p,lo,hi=boot(z.delta_mse)
                    rows.append(dict(n=n,gamma=gamma,time=T,noise_ratio=r,metric='delta_mse',value=p,ci_low=lo,ci_high=hi))
                    if T==80 and r in [1.4,1.8,2.2]:
                        p,lo,hi=boot(z.dynkin_residual)
                        riskchecks.append(dict(n=n,gamma=gamma,ratio=r,residual=p,low=lo,high=hi))
    frame=pd.DataFrame(rows);frame.to_csv(ROOT/'data/transition_probe_summary.csv',index=False)
    c=pd.DataFrame(cross);c.to_csv(ROOT/'data/transition_probe_crossovers.csv',index=False)
    append(frame.assign(record_type='probe_estimate',cohort='transition_probe10',profile='d_ring',informed=.6,common_bias=.2))
    append(c.assign(record_type='probe_crossover',cohort='transition_probe10',profile='d_ring',informed=.6,common_bias=.2))
    taskrows=raw.rename(columns={'ratio':'noise_ratio'})
    ids=['profile','n','network_id','task_id','gamma','noise_ratio','time']
    append(taskrows[ids+['aligned_mean','mse','node_variance','mse0','drift_budget','jump_budget']].melt(id_vars=ids,var_name='metric',value_name='value').assign(record_type='probe_task',cohort='transition_probe10'))
    # Store network-level temporal means, preserving the paired replication unit.
    for n in [300,1000,2000]:
        for net in range(10):
            cache=ROOT/'data/transition_probe_blocks'/f'ring_N{n}_{net:02d}.csv.npz'
            curves=np.load(cache)['curves']
            for ri,r in enumerate(RATIOS):
                for gi,gamma in enumerate([0,2]):
                    for mi,metric in enumerate(METRICS):
                        unitrows.extend(dict(n=n,network_id=net,noise_ratio=r,gamma=gamma,time=t,metric=metric,value=v)
                                        for t,v in zip(POINTS,curves[ri,gi,:,mi]))
    append(pd.DataFrame(unitrows).assign(record_type='probe_curve',cohort='transition_probe10',profile='d_ring'))
    return c,riskchecks

def main():
    con=sqlite3.connect(ROOT/'data/analysis.sqlite')
    con.execute("DELETE FROM observations WHERE record_type IN ('minority_audit','minority_audit_unit','minority_contrast','probe_estimate','probe_crossover','probe_task','probe_curve')")
    con.commit();con.close()
    audit=minority();cross,risk=probe()
    completion=json.loads((ROOT/'data/transition_probe_completion.json').read_text())
    report=dict(status='passed',probe=completion,
        minority_definition='informed minority at q=.4; uninformed minority at q=.6; weight>half and endpoint reversals are separate events',
        phase_interpretation='performance boundary; compare finite-size/time diagnostics, without equating an MSE zero with a phase transition',
        risk_budget_interpretation='predictable event-mark estimates of Dynkin integrals; equality is in expectation, not per trajectory',
        selected_risk_residuals=risk)
    (ROOT/'data/teacher_analysis_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print('MINORITY q=.6 r=4 M2:')
    print(audit[(audit.informed==.6)&(audit.noise_ratio==4)&(audit.gamma==2)&audit.metric.isin(['minority_weight','weight_reversal','endpoint_reversal'])].to_string(index=False))
    print('PROBE CROSSOVERS:');print(cross.to_string(index=False))

if __name__=='__main__':main()
