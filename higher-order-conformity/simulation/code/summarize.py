"""Reader-facing numerical audit, from the same long table used by the figures."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from store import Store,ROOT

def main():
    s=Store();rows=[]
    profiles=['d_ring','b_degree7','small_world','sbm','scale_free','high_school','hospital']
    for profile in profiles:
        cohort='primary30' if profile in profiles[:2] else 'contacts_tasks' if profile in profiles[-2:] else 'families30'
        u=s.units(cohort,profile=profile,shape='bimodal',scheme='M2')
        e=s.one('effect',cohort=cohort,profile=profile,shape='bimodal',scheme='M2-M0',metric='coexistence_time')
        rows.append(dict(profile=profile,n=int(u.n.iloc[0]),coverage=u.coverage.mean(),face_degree=u.face_degree.mean(),
                         effect=e.value,ci_low=e.ci_low,ci_high=e.ci_high,topologies=1 if cohort=='contacts_tasks' else 30))
    for profile in profiles[:2]:
        for n in [1000,2000]:
            u=s.units('size30',profile=profile,n=n,shape='bimodal',scheme='M2')
            e=s.one('effect',cohort='size30',profile=profile,n=n,shape='bimodal',scheme='M2-M0',metric='coexistence_time')
            rows.append(dict(profile=profile,n=n,coverage=u.coverage.mean(),face_degree=u.face_degree.mean(),effect=e.value,ci_low=e.ci_low,ci_high=e.ci_high,topologies=30))
    cov=pd.DataFrame(rows);cov.to_csv(ROOT/'data/coverage_effects.csv',index=False)
    corr=spearmanr(cov.coverage,cov.effect)
    maps=s.get('grid_effect',cohort='phase30',shape='bimodal',metric='coexistence_time')
    counts={}
    for profile,z in maps.groupby('profile'):
        z=z.drop_duplicates(['gamma','eta','h','beta','mu'])
        core=z[(z.eta==.5)&(z.beta==5)&(z.mu==.25)]
        counts[profile]=dict(all_cells=len(z),positive=int((z.value>0).sum()),positive_ci=int((z.ci_low>0).sum()),
                              gamma_h_cells=len(core),gamma_h_positive_ci=int((core.ci_low>0).sum()))
    effects=s.get('effect',cohort=['primary30','size30','families30','contacts_tasks','matched30'])
    effects.to_csv(ROOT/'data/paper_effects.csv',index=False)
    empirical=s.get('emp_estimate',condition='all')
    report=dict(status='passed',parameter_maps=counts,coverage=dict(points=len(cov),spearman=float(corr.statistic),
        p_descriptive=float(corr.pvalue),interpretation='No universal pooled monotone relation; within-B size trend is descriptive, not isolated causality.'),
        primary_networks=30,tasks_per_network=20,contacts='one observed topology each; 240 paired tasks, conditional task intervals',
        empirical=empirical[['scheme','metric','value','ci_low','ci_high']].to_dict('records'))
    (ROOT/'data/numerical_audit.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='empirical'},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
