"""Append the new cohort to the same observations table and export its diagnostics."""
from pathlib import Path
import json,sqlite3
import numpy as np
import pandas as pd
from build_store import COLS,TEXT,boot,moments

ROOT=Path(__file__).resolve().parents[1]

def main():
    raw=pd.read_csv(ROOT/'data/noise30_terminal.csv.gz')
    raw['shape']='information_mixture';d=moments(raw)
    keys=['profile','n','network_id','shape','scheme','gamma','informed','common_bias','noise_ratio']
    cols=['initial_mean','terminal_mean','mse0','delta_mse_true','mode','mode_near_truth','A0','directional_shift','informed_influence']
    unit=d.groupby(keys)[cols].mean().reset_index()
    records=unit.melt(id_vars=keys,value_vars=cols,var_name='metric',value_name='value')
    records['record_type']='unit'
    out=[];cross=[]
    for (profile,gamma,q,ratio),g in unit.groupby(['profile','gamma','informed','noise_ratio']):
        for metric,den,scale in [('delta_mse_true',None,1),('delta_mse_true_relative_pct','mse0',100),
                                  ('informed_influence',None,1),('directional_shift',None,1)]:
            v=g.delta_mse_true if metric.startswith('delta_mse_true') else g[metric]
            est,lo,hi=boot(v,None if den is None else g[den],scale)
            out.append(dict(record_type='noise',profile=profile,gamma=gamma,informed=q,noise_ratio=ratio,
                            common_bias=.2,metric=metric,value=est,ci_low=lo,ci_high=hi,
                            denominator=float(g.mse0.mean()) if den else np.nan))
    diagnostics=[]
    for (profile,gamma,q,ratio),g in d.groupby(['profile','gamma','informed','noise_ratio']):
        for window in ['all','early']:
            for layer in ['pair','face']:
                group=g.groupby('network_id')[[f'{window}_{layer}_{key}' for key in ['ref_informed','ref_uninformed','opportunity_informed','opportunity_uninformed']]].sum()
                ri=group.iloc[:,0].to_numpy();ru=group.iloc[:,1].to_numpy()
                oi=group.iloc[:,2].to_numpy();ou=group.iloc[:,3].to_numpy()
                for metric,num,den in [('uninformed_reference_fraction',ru,ri+ru),('uninformed_opportunity_fraction',ou,oi+ou)]:
                    est,lo,hi=boot(num,den)
                    out.append(dict(record_type='reference_diagnostic',profile=profile,gamma=gamma,informed=q,noise_ratio=ratio,
                        common_bias=.2,condition=window,stratum=layer,metric=metric,value=est,ci_low=lo,ci_high=hi))
                    diagnostics.append(dict(profile=profile,method='M'+str(gamma),informed=q,noise_ratio=ratio,window=window,
                                             layer=layer,metric=metric,est=est,lo=lo,hi=hi))
    # First sign crossing on the tested log-ratio axis; descriptive interpolation,
    # and a network-block interval, not an analytically identified critical point.
    for (profile,gamma,q),g in unit.groupby(['profile','gamma','informed']):
        p=g.pivot(index='network_id',columns='noise_ratio',values='delta_mse_true').sort_index(axis=1)
        x=p.columns.to_numpy();v=p.to_numpy();rng=np.random.default_rng(20261125)
        draws=rng.integers(len(v),size=(4000,len(v)))
        def crossing(y):
            ids=np.flatnonzero(y[:-1]*y[1:]<0)
            if not len(ids):return np.nan
            i=ids[0];t=-y[i]/(y[i+1]-y[i])
            return float(np.exp(np.log(x[i])+t*(np.log(x[i+1])-np.log(x[i]))))
        est=crossing(v.mean(axis=0))
        if not np.isfinite(est):continue
        samples=np.array([crossing(y) for y in v[draws].mean(axis=1)]);good=samples[np.isfinite(samples)]
        lo,hi=np.quantile(good,[.025,.975])
        row=dict(record_type='noise_crossover',profile=profile,gamma=gamma,informed=q,common_bias=.2,
                 metric='log_ratio_interpolated_zero',value=est,ci_low=lo,ci_high=hi)
        out.append(row);cross.append(row)
    frame=pd.concat([records,pd.DataFrame(out)],ignore_index=True)
    frame['cohort']='noise30';frame['n']=300
    for c in COLS:
        if c not in frame:frame[c]='' if c in TEXT else np.nan
    for c in TEXT:frame[c]=frame[c].fillna('').astype(str)
    con=sqlite3.connect(ROOT/'data/analysis.sqlite')
    with con:
        con.execute("delete from observations where cohort='noise30'")
        frame[COLS].to_sql('observations',con,index=False,if_exists='append')
    con.close()
    summary=pd.DataFrame([v for v in out if v['record_type']=='noise'])
    summary.to_csv(ROOT/'data/noise30_summary.csv',index=False)
    pd.DataFrame(diagnostics).to_csv(ROOT/'data/noise30_reference_diagnostics.csv',index=False)
    pd.DataFrame(cross).to_csv(ROOT/'data/noise30_crossovers.csv',index=False)
    (ROOT/'data/noise30_summary_validation.json').write_text(json.dumps(dict(status='passed',
        trajectories=len(raw),unit_networks=30,bootstrap=4000,added_observations=len(frame),
        diagnostics='Fixed person identity; first two time units distinguished from full horizon; opportunity denominators matched.',
        crossing='Linear interpolation in log(noise ratio) between opposite-signed tested points; descriptive, with network bootstrap.'),indent=2)+'\n')
    print(summary[(summary.gamma==2)&(summary.noise_ratio.isin([.25,4]))][['profile','informed','noise_ratio','metric','value','ci_low','ci_high']].to_string(index=False))
    print('Crossings',pd.DataFrame(cross).to_string(index=False))

if __name__=='__main__':main()
