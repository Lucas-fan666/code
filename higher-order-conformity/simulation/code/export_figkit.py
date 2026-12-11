"""Export the actual unified estimates to the supplied Fig2–6 CSV interface.

No dynamics are run. Every query is read-only and is recorded in provenance.json.
"""
from pathlib import Path
import argparse
import hashlib
import json
import numpy as np
import pandas as pd
from store import Store, ROOT, interval_curve

NAMES = {'d_ring':'D', 'b_degree7':'B', 'small_world':'SW', 'sbm':'SBM',
         'scale_free':'PA', 'high_school':'School', 'hospital':'Hospital'}
LAWS = {'skewed':'right', 'asymmetric_bimodal':'unequal'}
MODELS = {'dense_reference':'Dense reference', 'median':'Median',
          'center_weighted':'Center weighted', 'distance_discount':'Distance discount',
          'two_step_mean':'Two-step mean', 'mean':'Mean', 'unchanged':'No revision'}
CATS = {'mode_more_accurate':'mode', 'mean_more_accurate':'mean', 'not_separated':'none'}

def cohort(profile, n=300):
    if profile in ('d_ring','b_degree7'): return 'primary30' if n == 300 else 'size30'
    return 'contacts_tasks' if profile in ('high_school','hospital') else 'families30'

def main():
    p=argparse.ArgumentParser(); p.add_argument('--db', type=Path, default=ROOT/'data/analysis.sqlite')
    p.add_argument('--out',type=Path,default=ROOT/'figkit/data'); a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True); s=Store(a.db); queries=[]; exported=[]
    def get(kind, **filters):
        d=s.get(kind,**filters)
        queries.append(dict(record_type=kind, filters=filters, rows=len(d)))
        if d.empty: raise ValueError(f'Empty source: {kind}, {filters}')
        return d
    def one(kind='effect',**filters):
        d=get(kind,**filters)
        if len(d)!=1: raise ValueError(f'Nonunique estimate: {kind}, {filters}, {len(d)}')
        return d.iloc[0]
    def triple(r, sign=1, scale=1):
        return dict(est=float(sign*scale*r.value),
                    lo=float(scale*(r.ci_low if sign>0 else -r.ci_high)),
                    hi=float(scale*(r.ci_high if sign>0 else -r.ci_low)))
    def eff(profile, scheme='M2-M0', metric='coexistence_time', n=300, shape='bimodal'):
        return one(cohort=cohort(profile,n),profile=profile,scheme=scheme,metric=metric,n=n,shape=shape)
    def write(name, rows, unique, note=''):
        d=rows if isinstance(rows,pd.DataFrame) else pd.DataFrame(rows)
        assert not d.empty and not d.isna().any().any(), (name,'missing values')
        assert not d.duplicated(unique).any(), (name,'duplicate keys')
        if {'est','lo','hi'} <= set(d):
            assert (d.lo<=d.est+1e-12).all() and (d.est<=d.hi+1e-12).all(), (name,'interval order')
        f=a.out/name; d.to_csv(f,index=False,float_format='%.17g')
        exported.append(dict(file=name,rows=len(d),columns=list(d),unique_key=unique,
                             sha256=hashlib.sha256(f.read_bytes()).hexdigest(),note=note))
        print(name,len(d),flush=True)

    den=get('density',cohort='primary30',profile='d_ring',shape='bimodal',scheme=['M0','M2'],metric='density')
    den=den.assign(net='D').rename(columns={'scheme':'method','time':'t','value':'density'})
    write('fig2_density.csv',den[['net','method','t','x','density']],['net','method','t','x'])
    rows=[]
    for pr, net in list(NAMES.items())[:2]:
        for m in ['P','P*','M0','M1','M2']:
            q=get('curve',cohort='primary30',profile=pr,shape='bimodal',scheme=m,metric='multi_fraction')
            t,mean,lo,hi=interval_curve(q)
            rows.extend(dict(net=net,method=m,t=float(ti),mean=float(v),lo=float(l),hi=float(h)) for ti,v,l,h in zip(t,mean,lo,hi))
    write('fig2_multicluster.csv',rows,['net','method','t'],'4,000 paired network-block bootstrap draws, seed 20261125.')
    rows=[]
    for pr,net in list(NAMES.items())[:2]:
        for metric,short in [('coexistence_time','dL'),('first_loss_time','delay')]:
            r=eff(pr,metric=metric); rel=eff(pr,metric=metric+'_relative_pct')
            rows.append(dict(metric=short,net=net,**triple(r),rel=rel.value,rel_lo=rel.ci_low,rel_hi=rel.ci_high))
    write('fig2_effects.csv',rows,['metric','net'],'delay: first sampled time with fewer than two detected clusters; horizon T=20.')

    q=get('unit',cohort='matched30',metric='high_weight',scheme=['M0','M2'])
    q=q[['network_id','condition','scheme','stratum','value']].rename(columns={'network_id':'network','condition':'layout','scheme':'method','stratum':'face','value':'weight'})
    write('fig3_alloc.csv',q[['network','layout','method','face','weight']],['network','layout','method','face'])
    rows=[]
    for pr,net in NAMES.items():
        n={'high_school':327,'hospital':75}.get(pr,300)
        for contrast in ['M0-P*','M2-M0','M2-P*']:
            rows.append(dict(net=net,contrast=contrast,**triple(eff(pr,contrast,n=n))))
    write('fig3_decomp.csv',rows,['net','contrast'],'All 21 effects are actual paired estimates; contact topologies use 240 task blocks.')
    rows=[]
    for pr,net in list(NAMES.items())[:2]:
        q=get('grid_effect',cohort='phase30',profile=pr,shape='bimodal',metric='coexistence_time',eta=.5,beta=5,mu=.25)
        for r in q.itertuples(): rows.append(dict(net=net,gamma=r.gamma,h=r.h,**triple(r)))
        for h in sorted(q.h.unique()): rows.append(dict(net=net,gamma=0.,h=h,est=0.,lo=0.,hi=0.))
    write('fig3_phase.csv',rows,['net','gamma','h'],'gamma=0 is the exact self-contrast, not a simulated or imputed effect.')
    rows=[]
    for pr,net in list(NAMES.items())[:2]:
        for n in [300,1000,2000]: rows.append(dict(net=net,N=n,**triple(eff(pr,n=n))))
    write('fig3_scaling.csv',rows,['net','N'])
    rows=[]
    for pr,net in NAMES.items():
        for n in ([300,1000,2000] if net=='B' else [{'high_school':327,'hospital':75}.get(pr,300)]):
            q=get('unit',cohort=cohort(pr,n),profile=pr,n=n,shape='bimodal',scheme='M2',metric=['coverage','face_degree'])
            vals=q.groupby('metric').value.mean()
            rows.append(dict(label=net+str(n) if net=='B' else net,family=net,coverage=vals['coverage'],
                             mean_face_degree=vals['face_degree'],**triple(eff(pr,n=n))))
    write('fig3_coverage.csv',rows,['label'],'Nine display points; D300 only because D has full coverage and face degree 3 at all three sizes. All measured, no estimates.')

    rows=[]
    for pr,net in list(NAMES.items())[:2]:
        q=get('dose',cohort='distribution30',profile=pr,metric='directional_shift')
        for r in q.itertuples():
            norm=one('dose',cohort='distribution30',profile=pr,metric='directional_shift_normalized',weight=r.weight)
            rows.append(dict(net=net,frac=r.weight,**triple(r),norm=norm.value,norm_lo=norm.ci_low,norm_hi=norm.ci_high))
    write('fig4_dose.csv',rows,['net','frac'])
    rows=[]
    for shape,law in LAWS.items():
        q=get('density',cohort='primary30',profile='d_ring',shape=shape,scheme=['M2','Random'],metric='density')
        z=q.pivot(index=['time','x'],columns='scheme',values='value')
        z['diff']=z.M2-z.Random; z=z.reset_index().rename(columns={'time':'t'}); z['law']=law
        rows.extend(z[['law','t','x','diff']].to_dict('records'))
    write('fig4_density_diff.csv',rows,['law','t','x'])
    rows=[]
    for pr,net in list(NAMES.items())[:2]:
        for shape,law in LAWS.items():
            for scheme,source in [('Local','Local'),('Support','Joint support'),('Combined','Combined')]:
                rows.append(dict(net=net,law=law,source=source,**triple(eff(pr,scheme,'directional_shift',shape=shape))))
    write('fig4_sources.csv',rows,['net','law','source'])

    rows=[]
    for pr,net in list(NAMES.items())[:2]:
        for shape,law in LAWS.items():
            q=get('risk',cohort='primary30',profile=pr,shape=shape,scheme='M2-Mean',metric='delta_mse').sort_values('x')
            assert len(q)==161
            for r in q.itertuples():
                v=triple(r,sign=-1,scale=1e4)
                rows.append(dict(law=law,net=net,theta=r.x,gain=v['est'],lo=v['lo'],hi=v['hi']))
    write('fig5_risk.csv',rows,['law','net','theta'],'Actual 161-point truth grids, M2 minus Mean only; displayed gain=-delta_MSE*10^4, including paired intervals at every truth.')
    rows=[]; slices=[]
    for pr,net in list(NAMES.items())[:2]:
        q=get('information',cohort='information30',profile=pr,gamma=2,metric='delta_mse_true_relative_pct')
        for r in q.itertuples(): rows.append(dict(net=net,b=r.common_bias,informed=r.informed,rel_gain=-r.value,
                                                 undefined=bool(r.common_bias==0),baseline_mse=r.denominator))
        for gamma,method in [(0,'M0'),(2,'M2')]:
            q=get('information',cohort='information30',profile=pr,gamma=gamma,common_bias=.2,metric='delta_mse_true_relative_pct')
            for r in q.itertuples(): slices.append(dict(net=net,method=method,informed=r.informed,**triple(r,sign=-1)))
    write('fig5_info_map.csv',rows,['net','b','informed'],'undefined is the supplied interface mask flag: b=0 has SMALL POSITIVE finite-sample MSE0, not mathematically undefined. Its relative magnitude is omitted from the display.')
    write('fig5_slice.csv',slices,['net','method','informed'])

    rows=[]; groups=[]
    for model,rule in MODELS.items():
        rows.append(dict(rule=rule,**triple(one('emp_estimate',condition='all',scheme=model,metric='prediction_mse'))))
        q=get('emp_group_loss',scheme=model)
        for r in q.itertuples(): groups.append(dict(rule=rule,group=r.network_id,mse=r.value))
    write('fig7_pred.csv',rows,['rule']); write('fig7_pred_groups.csv',groups,['rule','group'])
    rows=[]
    for cond,label in [('all','All groups'),('static','Static'),('dynamic','Dynamic'),
                       ('dynamic_no_feedback','Dynamic, no feedback'),('dynamic_self_feedback','Dynamic, self feedback'),('dynamic_full_feedback','Dynamic, full feedback')]:
        r=one('emp_estimate',condition=cond,metric='dense_minus_mean')
        rows.append(dict(cond=label,**triple(r,sign=-1,scale=1e3)))
    write('fig7_paired.csv',rows,['cond'],'Displayed units are 10^-3, so values equal -dense_minus_mean * 10^3.')
    g=get('emp_round',h=.1,metric='actual_gain'); d=get('emp_round',h=.1,metric='directional_shift')
    g=g.rename(columns={'network_id':'group','task_id':'round','x':'A0','value':'gain','stratum':'cat'})
    d=d.rename(columns={'network_id':'group','task_id':'round','value':'disp'})
    rounds=g[['group','round','cat','A0','gain']].merge(d[['group','round','disp']],on=['group','round'],validate='one_to_one')
    rounds['cat']=rounds.cat.map(CATS)
    assert len(rounds)==1692 and rounds.group.nunique()==85
    write('fig7_rounds.csv',rounds,['group','round'],'actual_gain is already -delta_MSE and is NOT negated again.')
    rows=[]; summary=[]
    for metric,col in [('actual_gain','gain'),('directional_shift','disp')]:
        q=get('emp_bin',h=.1,metric=metric).sort_values('x')
        for r in q.itertuples():rows.append(dict(outcome=col,A0=r.x,**triple(r)))
    for key,cat in CATS.items():
        for metric,col,sign in [('delta_true_mse','gain',-1),('directional_shift','disp',1)]:
            r=one('emp_stratum',h=.1,stratum=key,metric=metric)
            summary.append(dict(cat=cat,outcome=col,n=int((rounds.cat==cat).sum()),**triple(r,sign=sign)))
    write('fig7_binned.csv',rows,['outcome','A0'],'Shared eight quantile-bin centres and precomputed 4,000-draw group-block intervals, consistent with the manuscript.')
    write('fig7_summary.csv',summary,['cat','outcome'],'Original precomputed group-block estimates and intervals; no low-replicate bootstrap recomputation inside plotting.')

    rows=[]
    for pr,net in list(NAMES.items())[:2]:
        q=get('noise',cohort='noise30',profile=pr,metric='delta_mse_true_relative_pct')
        for r in q.itertuples():
            rows.append(dict(net=net,informed=r.informed,ratio=r.noise_ratio,method='M'+str(int(r.gamma)),**triple(r,sign=-1)))
    write('fig6_noise.csv',rows,['net','informed','ratio','method'],'New 30-network cohort; relative wisdom gain, percent.')
    rows=[]
    for pr,net in list(NAMES.items())[:2]:
        q=get('reference_diagnostic',cohort='noise30',profile=pr,condition='early',stratum='face')
        for r in q.itertuples():rows.append(dict(net=net,informed=r.informed,ratio=r.noise_ratio,method='M'+str(int(r.gamma)),metric=r.metric,**triple(r,scale=100)))
    write('fig6_reference.csv',rows,['net','informed','ratio','method','metric'],'First two time units, higher-order events; immutable initial information identity, percent.')
    rows=[]
    for pr,net in list(NAMES.items())[:2]:
        q=get('noise_crossover',cohort='noise30',profile=pr)
        for r in q.itertuples():rows.append(dict(net=net,informed=r.informed,method='M'+str(int(r.gamma)),**triple(r)))
    write('fig6_crossovers.csv',rows,['net','informed','method'],'Descriptive zero by log-ratio interpolation; network-block uncertainty.')

    weights=[]
    for pr,net in list(NAMES.items())[:2]:
        q=get('minority_audit',cohort='noise30',profile=pr,informed=.6,metric='minority_weight')
        for r in q.itertuples():weights.append(dict(net=net,ratio=r.noise_ratio,method='M'+str(int(r.gamma)),**triple(r,scale=100)))
    write('fig6_weights.csv',weights,['net','ratio','method'],'Passive path weights of the 40% biased minority; no change to opinion dynamics.')

    # Cross-block identities catch a reversed contrast or unintended redefinition.
    decomp=pd.read_csv(a.out/'fig3_decomp.csv').pivot(index='net',columns='contrast',values='est')
    assert np.allclose(decomp['M0-P*']+decomp['M2-M0'],decomp['M2-P*'],atol=1e-12)
    cov=pd.read_csv(a.out/'fig3_coverage.csv')
    assert cov.coverage.between(0,1).all() and (cov.mean_face_degree>=0).all()
    manifest=dict(data_kind='real',date='2026-12-09',source='data/analysis.sqlite::observations',
                  source_rows=s.con.execute('select count(*) from observations').fetchone()[0],
                  source_sha256=hashlib.sha256(a.db.read_bytes()).hexdigest(),
                  simulation_executed=False,files=exported,queries=queries,
                  statistical_units='Synthetic: 30 networks x20 paired tasks; contacts: 240 paired tasks on each fixed topology; empirical: 85 experimental groups.',
                  validation='passed; unique CSV keys, finite inputs, ordered intervals, decomposition additivity, actual risk-grid selection')
    (a.out/'provenance.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    print('PASS:',len(exported),'real CSVs; no simulated or placeholder inputs.',flush=True)

if __name__=='__main__':main()
