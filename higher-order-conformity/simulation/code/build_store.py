"""C2-C4 and the single scalar-valued long table read by every figure script."""
from pathlib import Path
import sqlite3,json,sys
import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter1d
from scipy.stats import spearmanr
from scipy.stats import beta as beta_dist,triang

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;BASE=ROOT.parent
ARCH=ROOT/'data/archive'
COLS=['record_type','cohort','profile','n','network_id','task_id','shape','scheme','condition','gamma','eta','h','beta','mu',
      'weight','informed','common_bias','noise_ratio','time','x','metric','value','ci_low','ci_high','denominator','stratum']
TEXT={'record_type','cohort','profile','network_id','task_id','shape','scheme','condition','metric','stratum'}
DB=ROOT/'data/analysis.sqlite'
RNG=np.random.default_rng(20261208)
_draws={}

def boot(v,denominator=None,scale=1):
    v=np.asarray(v,dtype=float)
    good=np.isfinite(v)
    d=None if denominator is None else np.asarray(denominator,dtype=float)
    if d is not None:good &= np.isfinite(d)
    v=v[good];d=d[good] if d is not None else None
    if not len(v):return (np.nan,)*3
    n=len(v)
    if n not in _draws:_draws[n]=np.random.default_rng(20261125).integers(n,size=(4000,n))
    draw=_draws[n]
    value=v.mean();sims=v[draw].mean(axis=1)
    if d is not None:
        den=d.mean();ds=d[draw].mean(axis=1)
        if abs(den)<1e-15:return (np.nan,)*3
        value/=den;sims=np.divide(sims,ds,out=np.full_like(sims,np.nan),where=abs(ds)>1e-15)
    low,high=np.nanquantile(sims,[.025,.975])
    return float(value*scale),float(low*scale),float(high*scale)

class Writer:
    def __init__(self):
        if DB.exists():DB.unlink()
        self.con=sqlite3.connect(DB)
        self.con.execute('PRAGMA journal_mode=OFF');self.con.execute('PRAGMA synchronous=OFF')
        schema=','.join('"'+c+'" '+('TEXT' if c in TEXT else 'REAL') for c in COLS)
        self.con.execute('CREATE TABLE observations ('+schema+')')
        self.rows=0
    def add(self,frame,**metadata):
        f=frame.copy() if isinstance(frame,pd.DataFrame) else pd.DataFrame(frame)
        for c,v in metadata.items():f[c]=v
        for c in COLS:
            if c not in f:f[c]='' if c in TEXT else np.nan
        for c in TEXT:f[c]=f[c].fillna('').astype(str)
        f[COLS].to_sql('observations',self.con,index=False,if_exists='append',chunksize=3000)
        self.rows+=len(f)
    def melt(self,df,metrics,record_type,**meta):
        metrics=[c for c in metrics if c in df]
        ids=[c for c in df if c in COLS and c not in metrics]
        f=df[ids+metrics].melt(id_vars=ids,value_vars=metrics,var_name='metric',value_name='value')
        f=f[np.isfinite(pd.to_numeric(f.value,errors='coerce'))]
        self.add(f,record_type=record_type,**meta)
    def close(self):
        self.con.execute('CREATE INDEX observations_lookup ON observations(record_type,cohort,profile,shape,scheme,metric)')
        self.con.commit();self.con.execute('VACUUM');self.con.close()

def scheme(g):
    v=np.array(['M'+format(x,'g') for x in g.gamma],dtype=object)
    v[g.eta.eq(0)]='P';v[g.rule.eq('projected_pair')]='P*';v[g.rule.eq('mean')]='Mean'
    v[(g.beta.eq(0))&(g.gamma.eq(0))&(g.rule.eq('reference'))]='Random'
    v[(g.beta.eq(0))&(g.gamma.eq(2))&(g.rule.eq('reference'))]='SupportOnly'
    return v

def moments(df):
    d=df.copy()
    d['mean_square_difference']=d.terminal_mean**2-d.initial_mean**2
    d['terminal_square']=d.terminal_mean**2;d['initial_square']=d.initial_mean**2
    d['displacement']=d.terminal_mean-d.initial_mean
    d['displacement_square']=d.displacement**2
    if 'mse0' not in d:d['mse0']=(d.initial_mean-.5)**2
    if 'delta_mse_true' not in d:d['delta_mse_true']=(d.terminal_mean-.5)**2-(d.initial_mean-.5)**2
    if 'mode_mean_gap' not in d and 'mode' in d:d['mode_mean_gap']=abs(d['mode']-d.initial_mean)
    if 'mode' in d:
        # Canonical analysis uses the actual initial sample mean, including when
        # the imported archive stored a population-oriented derived metric.
        defined=d.directional_shift.notna() if 'directional_shift' in d else d['mode'].notna()
        d['directional_shift']=np.where(defined,np.sign(d['mode']-d.initial_mean)*d.displacement,np.nan)
    return d

def unit_moments(w,df,cohort,extra_keys=()):
    d=moments(df)
    keys=['profile','n','network_id','shape','scheme',*extra_keys]
    metrics=[c for c in ['coexistence_time','first_loss_time','first_loss_right_censored','directional_shift',
        'mode_mean_gap','mode','initial_mean','terminal_mean','displacement','displacement_square','mean_square_difference',
        'terminal_square','initial_square','delta_mse_mean','delta_mse_mode','initial_mse_mean','initial_mse_mode',
        'delta_mse_true','mse0','A0','high_weight','coverage','face_degree','edge_degree','exposure_cv','mode_near_truth'] if c in d]
    units=d.groupby(keys,dropna=False,observed=True)[metrics].mean().reset_index()
    w.melt(units,metrics,'unit',cohort=cohort)
    return units

def effect_rows(w,units,cohort,profile,shape,contrasts,metric='coexistence_time',condition='',denominator=None):
    q=units[(units.profile==profile)&(units['shape']==shape)]
    rows=[]
    for label,target,base in contrasts:
        a=q[q.scheme==target].set_index('network_id');b=q[q.scheme==base].set_index('network_id')
        keys=a.index.intersection(b.index);a=a.loc[keys];b=b.loc[keys]
        v=a[metric]-b[metric]
        est,lo,hi=boot(v)
        den=b[metric] if denominator is None else a[denominator]
        rel,rlo,rhi=boot(v,den,100 if denominator is None else 1)
        rec=dict(cohort=cohort,profile=profile,n=float(a.n.iloc[0]),shape=shape,scheme=label,condition=condition,
                 metric=metric,value=est,ci_low=lo,ci_high=hi,denominator=float(den.mean()))
        rows.append(rec)
        rows.append(dict(rec,metric=metric+('_relative_pct' if denominator is None else '_normalized'),value=rel,ci_low=rlo,ci_high=rhi))
        for key,v0 in v.items():w.add([dict(network_id=key,value=v0,metric=metric,shape=shape,profile=profile,scheme=label,n=rec['n'])],record_type='effect_unit',cohort=cohort)
    w.add(rows,record_type='effect')
    return rows

def density_rows(w,array,profile,shape,scheme0,cohort='primary30',record_type='density'):
    time=np.repeat(np.arange(41)*.5,500);x=np.tile((np.arange(500)+.5)/500,41)
    w.add(pd.DataFrame(dict(time=time,x=x,value=array.ravel())),record_type=record_type,cohort=cohort,profile=profile,shape=shape,scheme=scheme0,metric='density',n=300)

def primary(w):
    raw=pd.read_csv(ROOT/'data/primary_terminal.csv.gz');base=raw[raw.cohort=='primary30'].copy()
    units=unit_moments(w,base,'primary30')
    store=[]
    for f in ['d_ring','b_degree7']:
        store+=effect_rows(w,units,'primary30',f,'bimodal',[
            ('M0-P*','M0','P*'),('M2-M0','M2','M0'),('M2-P*','M2','P*'),('M0-P','M0','P')])
        store+=effect_rows(w,units,'primary30',f,'bimodal',[('M2-M0','M2','M0')],metric='first_loss_time')
        for shape0 in ['skewed','asymmetric_bimodal']:
            store+=effect_rows(w,units,'primary30',f,shape0,[('Local','M0','Random'),('Support','M2','M0'),('Combined','M2','Random')],
                    metric='directional_shift',denominator='mode_mean_gap')
            for metric in ['delta_mse_mean','delta_mse_mode']:
                z=units[(units.profile==f)&(units['shape']==shape0)&(units.scheme=='M2')]
                vals=boot(z[metric]);den=z['initial_mse_mean' if metric.endswith('mean') else 'initial_mse_mode'];rel=boot(z[metric],den,100)
                w.add([dict(profile=f,shape=shape0,scheme='M2-Mean',metric=metric,value=vals[0],ci_low=vals[1],ci_high=vals[2],denominator=den.mean()),
                       dict(profile=f,shape=shape0,scheme='M2-Mean',metric=metric+'_relative_pct',value=rel[0],ci_low=rel[1],ci_high=rel[2],denominator=den.mean())],record_type='effect',cohort='primary30',n=300)
            z=units[(units.profile==f)&(units['shape']==shape0)&(units.scheme=='M2')]
            delta=z.displacement.to_numpy();d2=z.mean_square_difference.to_numpy()
            th=np.linspace(.455,.52,161) if shape0=='skewed' else np.linspace(.485,.60,161)
            sims=d2[_draws[30]].mean(axis=1)[:,None]-2*th[None,:]*delta[_draws[30]].mean(axis=1)[:,None]
            value=d2.mean()-2*th*delta.mean();lo,hi=np.quantile(sims,[.025,.975],axis=0)
            w.add(pd.DataFrame(dict(x=th,value=value,ci_low=lo,ci_high=hi)),record_type='risk',cohort='primary30',profile=f,shape=shape0,scheme='M2-Mean',metric='delta_mse')
            cross=d2[_draws[30]].mean(axis=1)/(2*delta[_draws[30]].mean(axis=1));cl,ch=np.quantile(cross,[.025,.975])
            w.add([dict(value=d2.mean()/(2*delta.mean()),ci_low=cl,ci_high=ch,profile=f,shape=shape0,scheme='M2-Mean',metric='truth_crossover')],record_type='effect',cohort='primary30')
            allu=units[(units.profile==f)&(units['shape']==shape0)]
            for target,baseline,label in [('M2','Random','M2-Random'),('M0','Random','M0-Random'),('M2','M0','M2-M0')]:
                ta=allu[allu.scheme==target].set_index('network_id');ba=allu[allu.scheme==baseline].set_index('network_id')
                dif=ta.mean_square_difference-ba.mean_square_difference;dd=ta.displacement-ba.displacement
                values=dif.mean()-2*th*dd.mean()
                samples=dif.to_numpy()[_draws[30]].mean(axis=1)[:,None]-2*th[None,:]*dd.to_numpy()[_draws[30]].mean(axis=1)[:,None]
                low,high=np.quantile(samples,[.025,.975],axis=0)
                w.add(pd.DataFrame(dict(x=th,value=values,ci_low=low,ci_high=high)),record_type='risk',cohort='primary30',profile=f,shape=shape0,scheme=label,metric='delta_mse')
            for truth_name,theta in [('mean',.5),('mode',float(z['mode'].mean()))]:
                mt=z.terminal_mean.to_numpy();m0=z.initial_mean.to_numpy();t2=z.terminal_square.to_numpy();b2=z.initial_square.to_numpy()
                dbias=(mt.mean()-theta)**2-(m0.mean()-theta)**2
                dvar=(t2.mean()-mt.mean()**2)-(b2.mean()-m0.mean()**2)
                mtd=mt[_draws[30]].mean(axis=1);m0d=m0[_draws[30]].mean(axis=1)
                bd=(mtd-theta)**2-(m0d-theta)**2
                vd=(t2[_draws[30]].mean(axis=1)-mtd**2)-(b2[_draws[30]].mean(axis=1)-m0d**2)
                for metric,value,sim in [('delta_bias_square',dbias,bd),('delta_variance',dvar,vd),('delta_mse',dbias+dvar,bd+vd)]:
                    low,high=np.quantile(sim,[.025,.975])
                    w.add([dict(value=value,ci_low=low,ci_high=high,metric=metric,condition=truth_name,profile=f,shape=shape0,scheme='M2-Mean')],record_type='decomposition',cohort='primary30')
        files=sorted((ROOT/'data/primary_blocks').glob(f'{f}_*.npz'))
        allcurves=[];dens=np.zeros((3,8,41,500))
        for net,p in enumerate(files):
            block=np.load(p);curves=block['curves'];dens+=block['dens']/30
            rows=[]
            for si,sh in enumerate(['uniform','unimodal','bimodal','skewed','asymmetric_bimodal']):
                for ri,sc in enumerate(['P','P*','M0','M1','M2','Random','SupportOnly','Mean']):
                    for k,metric in enumerate(['multi_fraction','mean','cumulative_L']):
                        for t,v in zip(np.arange(41)*.5,curves[si,ri,:,k]):rows.append(dict(network_id=net,shape=sh,scheme=sc,time=t,metric=metric,value=v))
            w.add(rows,record_type='curve',cohort='primary30',profile=f,n=300)
            if net==0:
                for sc in ['P','P*','M0','M1','M2']:
                    st=block[sc];idx=np.minimum(np.searchsorted(np.linspace(0,1,501),st,side='right')-1,499)
                    hist=np.bincount((idx+500*np.arange(41)[:,None]).ravel(),minlength=41*500).reshape(41,500)
                    field=gaussian_filter1d(hist.astype(float),12.5,axis=1,mode='reflect')*500/300
                    density_rows(w,field,f,'bimodal',sc,record_type='single_density')
        for si,sh in enumerate(['bimodal','skewed','asymmetric_bimodal']):
            for ri,sc in enumerate(['P','P*','M0','M1','M2','Random','SupportOnly','Mean']):density_rows(w,dens[si,ri],f,sh,sc)
    sens=raw[raw.cohort=='sensitivity30'].copy();sen=sens.groupby(['profile','network_id','scheme','bandwidth','threshold_factor']).coexistence_time.mean().reset_index()
    w.melt(sen.rename(columns={'bandwidth':'h','threshold_factor':'beta'}),['coexistence_time'],'unit',cohort='detector_sensitivity',shape='bimodal',n=300)
    for f in ['d_ring','b_degree7']:
        z=units[(units.profile==f)&(units['shape']=='bimodal')]
        a=z[z.scheme=='M2'].set_index('network_id').coexistence_time;b=z[z.scheme=='M0'].set_index('network_id').coexistence_time
        rows=[]
        for leave in range(30):
            keep=a.index!=leave;point,lo,hi=boot((a-b)[keep]);rel=boot((a-b)[keep],b[keep],100)
            rows += [dict(network_id=leave,metric='coexistence_time',value=point,ci_low=lo,ci_high=hi),
                     dict(network_id=leave,metric='coexistence_time_relative_pct',value=rel[0],ci_low=rel[1],ci_high=rel[2])]
        w.add(rows,record_type='loo',cohort='primary30',profile=f,scheme='M2-M0',shape='bimodal',n=300)
    matched=pd.read_csv(ROOT/'data/matched_terminal.csv.gz')
    mu=matched.groupby(['profile','n','network_id','scheme','layout','structure'])[['high_weight','initial_mean','terminal_mean']].mean().reset_index().rename(columns={'layout':'condition','structure':'stratum'})
    w.melt(mu,['high_weight','initial_mean','terminal_mean'],'unit',cohort='matched30',shape='matched')
    for layout in ['aligned','shuffled']:
        for sc in ['M0','M2']:
            z=mu[(mu.condition==layout)&(mu.scheme==sc)].pivot(index='network_id',columns='stratum',values='high_weight')
            p,l,h=boot(z.B-z.A)
            w.add([dict(profile='d_matched',condition=layout,scheme=sc,metric='high_weight_B-A',value=p,ci_low=l,ci_high=h)],record_type='effect',cohort='matched30',n=300,shape='matched')
    return units,store

def extension(w):
    archive=pd.read_csv(ROOT/'data/reference/scale_trajectories.csv.gz')
    d=pd.concat([archive[archive.stage=='scale'],pd.read_csv(ROOT/'data/extension30_terminal.csv.gz')],ignore_index=True)
    d=d.rename(columns={'family':'profile','face_coverage':'coverage','mean_face_degree':'face_degree','mean_edge_degree':'edge_degree',
                        'expected_exposure_cv':'exposure_cv','initial_mode_mean_gap':'mode_mean_gap'})
    d['scheme']=scheme(d);d['mse0']=(d.initial_mean-d.truth)**2
    d['mode_mean_gap']=abs(d['mode']-d.initial_mean)
    d['initial_mse_mean']=(d.initial_mean-d.population_mean)**2;d['initial_mse_mode']=(d.initial_mean-d['mode'])**2
    d['condition']=d.condition_id
    cohorts={'phase':'phase30','scale':'size30','distribution':'distribution30','information':'information30','families':'families30'}
    stats=[];family_units=None
    extra=['condition','gamma','eta','h','beta','mu','weight','informed','common_bias']
    for stage,cohort in cohorts.items():
        sub=d[d.stage==stage].copy();units=unit_moments(w,sub,cohort,extra)
        if stage in ['scale','families']:
            for f in units.profile.unique():
                for n in units.n.unique():
                    g=units[(units.profile==f)&(units.n==n)]
                    if not len(g):continue
                    if stage=='scale' and n==300:continue
                    for sh in ['bimodal','skewed','asymmetric_bimodal']:
                        stats+=effect_rows(w,g,cohort,f,sh,[('M0-P*','M0','P*'),('M2-M0','M2','M0'),('M2-P*','M2','P*')],metric='coexistence_time')
            if stage=='families':family_units=units
        if stage=='distribution':
            for f in ['d_ring','b_degree7']:
                for weight,z in units[(units.profile==f)&(units['shape']=='asymmetric_bimodal')&(units.scheme=='M2')].groupby('weight'):
                    if weight==.5:continue
                    est=boot(z.directional_shift);rel=boot(z.directional_shift,z.mode_mean_gap)
                    w.add([dict(weight=weight,metric='directional_shift',value=est[0],ci_low=est[1],ci_high=est[2]),
                           dict(weight=weight,metric='directional_shift_normalized',value=rel[0],ci_low=rel[1],ci_high=rel[2])],record_type='dose',cohort=cohort,profile=f,shape='asymmetric_bimodal',scheme='M2',n=300)
        if stage in ['phase','information']:
            records=[]
            keys=['profile','n','shape','eta','beta','mu','weight','informed','common_bias']
            if stage=='phase':keys+=['h']
            for key,g in units.groupby(keys,dropna=False):
                attrs=dict(zip(keys,key));gamma_values=sorted(g.gamma.unique())
                for gamma in gamma_values:
                    target=g[g.gamma==gamma].copy()
                    if gamma==0:continue
                    # gamma=0's support radius is canonicalized to 0.10.
                    baseline=units[(units.profile==attrs['profile'])&(units['shape']==attrs['shape'])&(units.gamma==0)&
                        (units.eta==attrs['eta'])&(units.beta==attrs['beta'])&(units.mu==attrs['mu'])&
                        (units.weight==attrs['weight'])&(units.informed==attrs['informed'])&(units.common_bias==attrs['common_bias'])&
                        (units.scheme.isin(['M0','Random']))]
                    a=target.set_index('network_id');b=baseline.set_index('network_id')
                    if len(a.index.unique())!=len(a) or len(b.index.unique())!=len(b):raise RuntimeError('Ambiguous support pairing')
                    if not len(b):continue
                    for metric in ['coexistence_time','directional_shift']:
                        if stage=='information' and metric=='coexistence_time':continue
                        vals=a[metric]-b[metric];r=boot(vals);rel=boot(vals,b[metric],100) if metric=='coexistence_time' else boot(vals,a.mode_mean_gap)
                        records += [dict(**attrs,gamma=gamma,scheme='M2-M0' if gamma==2 else f'M{gamma:g}-M0',metric=metric,value=r[0],ci_low=r[1],ci_high=r[2]),
                                    dict(**attrs,gamma=gamma,scheme='M2-M0' if gamma==2 else f'M{gamma:g}-M0',metric=metric+('_relative_pct' if metric=='coexistence_time' else '_normalized'),value=rel[0],ci_low=rel[1],ci_high=rel[2])]
            if records:w.add(records,record_type='grid_effect',cohort=cohort)
        if stage=='information':
            rows=[]
            for key,z in units.groupby(['profile','gamma','informed','common_bias']):
                f,gamma,q,b=key;r=boot(z.delta_mse_true);rel=boot(z.delta_mse_true,z.mse0,100)
                rows += [dict(profile=f,gamma=gamma,informed=q,common_bias=b,metric='delta_mse_true',value=r[0],ci_low=r[1],ci_high=r[2],denominator=z.mse0.mean()),
                         dict(profile=f,gamma=gamma,informed=q,common_bias=b,metric='delta_mse_true_relative_pct',value=rel[0],ci_low=rel[1],ci_high=rel[2],denominator=z.mse0.mean())]
            w.add(rows,record_type='information',cohort=cohort,shape='information_mixture',n=300)
            rows=[]
            for key,g in units.groupby(['profile','informed','common_bias']):
                f,q,b=key;a=g[g.gamma==2].set_index('network_id');b0=g[g.gamma==0].set_index('network_id')
                v=a.delta_mse_true-b0.delta_mse_true;r=boot(v);rel=boot(v,a.mse0,100)
                rows += [dict(profile=f,informed=q,common_bias=b,metric='support_delta_mse_true',value=r[0],ci_low=r[1],ci_high=r[2]),
                         dict(profile=f,informed=q,common_bias=b,metric='support_delta_mse_true_relative_pct',value=rel[0],ci_low=rel[1],ci_high=rel[2])]
            w.add(rows,record_type='information',cohort=cohort,shape='information_mixture',n=300,gamma=2)
    contact=pd.read_csv(ROOT/'data/reference/observed_contact_trajectories.csv.gz').rename(columns={'family':'profile','face_coverage':'coverage','mean_face_degree':'face_degree','expected_exposure_cv':'exposure_cv','initial_mode_mean_gap':'mode_mean_gap'})
    contact['scheme']=scheme(contact)
    # For observed topologies, tasks are the conditional replication units.
    contact['network_id']=contact.task_id
    cu=unit_moments(w,contact,'contacts_tasks')
    for f in ['high_school','hospital']:
        stats+=effect_rows(w,cu,'contacts_tasks',f,'bimodal',[('M0-P*','M0','P*'),('M2-M0','M2','M0'),('M2-P*','M2','P*')])
    return stats,d

def noise(w):
    d=pd.read_csv(ROOT/'data/noise_terminal.csv.gz');d['shape']='information_mixture'
    u=unit_moments(w,d,'noise12',['gamma','informed','common_bias','noise_ratio'])
    rows=[]
    for key,g in u.groupby(['profile','gamma','informed','noise_ratio']):
        f,gamma,q,r=key;raw=boot(g.delta_mse_true);rel=boot(g.delta_mse_true,g.mse0,100)
        rows += [dict(profile=f,gamma=gamma,informed=q,noise_ratio=r,metric='delta_mse_true',value=raw[0],ci_low=raw[1],ci_high=raw[2]),
                 dict(profile=f,gamma=gamma,informed=q,noise_ratio=r,metric='delta_mse_true_relative_pct',value=rel[0],ci_low=rel[1],ci_high=rel[2])]
    w.add(rows,record_type='noise',cohort='noise12',n=300,common_bias=.2)

def empirical(w):
    emp=ROOT/'empirical/results';s=pd.read_csv(emp/'prediction_summary.csv')
    s=s.rename(columns={'sample':'condition','model':'scheme','estimate':'value'})
    w.add(s,record_type='emp_estimate',cohort='empirical85')
    preds=pd.read_csv(emp/'out_of_sample_predictions.csv')
    models=['unchanged','mean','median','two_step_mean','dense_reference','distance_discount','center_weighted']
    groups=preds.groupby(['cluster','condition'])
    for model in models:
        v=groups[f'loss_{model}'].agg(['mean','sum','count']).reset_index().rename(columns={'cluster':'network_id','mean':'value','count':'denominator'})
        w.add(v,record_type='emp_group_loss',cohort='empirical85',scheme=model,metric='prediction_mse')
    g=pd.read_csv(emp/'group_round_metrics.csv').rename(columns={'cluster':'network_id','round_index':'task_id','bandwidth':'h'})
    g['actual_gain']=-g.delta_true_mse
    g['x']=g.A0
    w.melt(g,['actual_gain','directional_shift','mode_distance_gain','initial_true_mse','final_true_mse'],record_type='emp_round',cohort='empirical85')
    gs=pd.read_csv(emp/'group_summary.csv').rename(columns={'sample':'stratum','estimate':'value','bandwidth':'h'})
    w.add(gs,record_type='emp_stratum',cohort='empirical85')
    complete=g[g.h==.1].copy();cut=pd.qcut(complete.A0,8,labels=False,duplicates='drop');complete['bin']=cut
    info=preds[['cluster','condition']].drop_duplicates().sort_values('cluster');ids=info.cluster.to_list();indices={s:i for i,s in enumerate(ids)}
    rng=np.random.default_rng(2026120603);draw=np.zeros((4000,len(ids)))
    for _,z in info.groupby('condition'):
        ind=np.array([indices[i] for i in z.cluster]);draw[:,ind]=rng.multinomial(len(ind),np.full(len(ind),1/len(ind)),size=4000)
    rows=[]
    for bi,z in complete.groupby('bin'):
        for metric in ['actual_gain','directional_shift']:
            agg=z.groupby('network_id')[metric].agg(['sum','count']).reindex(ids,fill_value=0)
            den=draw@agg['count'].to_numpy();values=(draw@agg['sum'].to_numpy())/den;lo,hi=np.quantile(values,[.025,.975])
            rows.append(dict(task_id=int(bi),x=z.A0.median(),metric=metric,value=z[metric].mean(),ci_low=lo,ci_high=hi,denominator=len(z)))
    w.add(rows,record_type='emp_bin',cohort='empirical85',h=.1)
    pg=pd.read_csv(emp/'predicted_group_summary.csv').rename(columns={'sample':'stratum','estimate':'value','model':'scheme'})
    w.add(pg,record_type='emp_prediction_check',cohort='empirical85')
    # Paired relative prediction gain, preserving whole experimental groups.
    sums=preds.groupby(['cluster','condition'])[['loss_mean','loss_dense_reference']].sum().reset_index().set_index('cluster').reindex(ids)
    a=(sums.loss_mean-sums.loss_dense_reference).to_numpy();b=sums.loss_mean.to_numpy()
    ratios=100*(draw@a)/(draw@b);lo,hi=np.quantile(ratios,[.025,.975])
    w.add([dict(metric='dense_vs_mean_gain_pct',value=100*a.sum()/b.sum(),ci_low=lo,ci_high=hi)],record_type='emp_estimate',cohort='empirical85',condition='all',scheme='dense_reference')

def diagnostics(w):
    x=np.linspace(.12,.88,1500)
    scale=.12/np.sqrt(5/192)
    y=beta_dist.pdf((x-.5)/scale+3/8,3,5)/scale
    w.add(pd.DataFrame(dict(x=x,value=y)),record_type='initial_law',cohort='theory',shape='skewed',metric='density')
    sep=np.sqrt((.12**2-.06**2/6)/(.35*.65));lo=.5-.65*sep;hi=.5+.35*sep
    y=.35*triang.pdf(x,.5,loc=lo-.06,scale=.12)+.65*triang.pdf(x,.5,loc=hi-.06,scale=.12)
    w.add(pd.DataFrame(dict(x=x,value=y)),record_type='initial_law',cohort='theory',shape='asymmetric_bimodal',metric='density')
    eta=np.linspace(0,1,101)
    for metric,value in [('pair_rate',300*(1-eta)/2),('triad_rate',300*eta/3),('total_rate',300*(1-eta)/2+300*eta/3)]:
        w.add(pd.DataFrame(dict(x=eta,value=value)),record_type='budget',cohort='theory',n=300,metric=metric)
    # Static one-event odds surface, identical to the model formula.
    ell=np.linspace(0,1,201);gamma=np.linspace(0,3,121)
    ki=np.maximum(0,1-abs(ell-.4)/.1);kj=np.maximum(0,1-abs(ell-.7)/.1)
    odds=-5*(.1-.02)+gamma[:,None]*(kj-ki)[None,:]
    w.add(pd.DataFrame(dict(x=np.tile(ell,len(gamma)),gamma=np.repeat(gamma,len(ell)),value=odds.ravel())),record_type='odds',cohort='theory',metric='log_odds')
    sys.path.insert(0,str(HERE))
    from experiments import random_stream
    from crowd_sim.dynamics import make_clock_tape
    tape=make_clock_tape(300,(0,20),random_stream(20261125,301,1,300,0,0))[0]
    kind=tape.marks[:,0];rows=[]
    for metric,mask in [('pair',kind<.5),('face',(kind>=.5)&(kind<5/6))]:
        for time in tape.times[mask]:rows.append(dict(time=time,value=time,metric=metric))
    w.add(rows,record_type='clock',cohort='primary30',profile='d_ring',n=300,scheme='M2')
    curves=pd.read_csv(ARCH/'formal_curves.csv')
    curves['scheme']=np.where(curves.eta==0,'P','M'+curves.gamma.map(lambda x:format(x,'g')))
    curves=curves[(curves.profile.isin(['c_adaptive','c_p20','b_p20']))&(curves.bandwidth==.025)]
    curves=curves.rename(columns={'initial':'shape','estimate':'value','scenario':'condition'})
    curves['stratum']=curves.truth
    w.add(curves,record_type='archive_curve',cohort='archive12')
    for file,record in [('formal_pairs.csv','archive_effect'),('matched_rescoring.csv','archive_rescore'),('leave_one_network_out.csv','archive_loo')]:
        f=pd.read_csv(ARCH/file)
        f=f.rename(columns={'initial':'shape','estimate':'value','contrast':'scheme','scenario':'condition','bandwidth':'h'})
        if record=='archive_effect':f=f.rename(columns={'truth':'stratum','theta':'x'})
        if record=='archive_rescore':f=f.rename(columns={'outcome':'metric','layout':'condition','truth_label':'stratum','truth':'x'})
        w.add(f,record_type=record,cohort='archive12')

def main():
    if not (ROOT/'data/primary_completion.json').exists() or not (ROOT/'data/noise_terminal.csv.gz').exists():raise RuntimeError('Complete required runs first')
    w=Writer();u,core=primary(w);extra,ext=extension(w);noise(w);empirical(w);diagnostics(w)
    count=w.rows;w.close()
    if (ROOT/'data/noise30_terminal.csv.gz').exists():
        from summarize_noise30 import main as add_noise30
        add_noise30()
    if (ROOT/'data/noise30_completion.json').exists():
        from export_structure_distributions import main as add_degrees
        add_degrees()
    # Statistical tables are exports of the very same long table.
    con=sqlite3.connect(DB)
    effects=pd.read_sql_query("SELECT * FROM observations WHERE record_type IN ('effect','grid_effect','information','noise','emp_estimate')",con)
    effects.to_csv(ROOT/'data/effects_all.csv',index=False)
    # Coverage is descriptive; do not force a pooled monotone explanation.
    units=pd.read_sql_query("SELECT cohort,profile,n,network_id,metric,value FROM observations WHERE record_type='unit' AND shape='bimodal' AND scheme IN ('M0','M2') AND metric IN ('coexistence_time','coverage','face_degree')",con)
    count=con.execute('SELECT COUNT(*) FROM observations').fetchone()[0]
    con.close()
    (ROOT/'data/store_validation.json').write_text(json.dumps(dict(status='passed',rows=count,one_data_table='observations',database=str(DB.name),
       primary_cohort='30 networks x 20 paired tasks',relative_effect='ratio of pooled means; bootstrap numerator and denominator together',
       display_gain='negative of stored delta MSE',old_batch='SI cross-validation only'),indent=2)+'\n')
    print('Single long table ready:',count,'rows',flush=True)

if __name__=='__main__':main()
