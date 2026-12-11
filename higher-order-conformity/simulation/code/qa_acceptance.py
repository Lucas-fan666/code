"""Check the requested scientific and artifact acceptance conditions."""
from pathlib import Path
import json,sqlite3,hashlib
import numpy as np
import pandas as pd
from docx import Document
from store import Store,ROOT

def main():
    s=Store();checks={}
    manifest=json.loads((ROOT/'data/extension30_manifest.json').read_text())
    extension_path=ROOT/'data/extension30_terminal.csv.gz'
    extension=pd.read_csv(extension_path) if extension_path.exists() else None
    assert manifest['total_trajectories']==711000
    if extension is not None:
        assert len(extension)==711000
        assert extension.groupby(['stage','family','condition_id']).network_id.nunique().eq(30).all()
        assert extension.groupby(['stage','family','condition_id','network_id']).task_id.nunique().eq(20).all()
    else:
        # The compact package intentionally omits the reproducible raw duplicate.
        counts=pd.read_sql_query("SELECT cohort,profile,shape,scheme,gamma,eta,h,beta,mu,weight,informed,common_bias,COUNT(DISTINCT network_id) AS n_blocks FROM observations WHERE record_type='unit' AND cohort IN ('phase30','distribution30','information30','families30','size30') AND metric='coexistence_time' GROUP BY cohort,profile,shape,scheme,gamma,eta,h,beta,mu,weight,informed,common_bias",s.con)
        assert len(counts)>0 and counts.n_blocks.eq(30).all()
    primary=pd.read_csv(ROOT/'data/primary_terminal.csv.gz')
    p=primary[primary.cohort=='primary30']
    assert len(p)==48000
    assert p.groupby(['profile','shape','scheme']).network_id.nunique().eq(30).all()
    assert p.groupby(['profile','shape','scheme','network_id']).task_id.nunique().eq(20).all()
    checks['uniform_30_network_main_configurations']=True
    checks['extension_condition_runs']=manifest['total_trajectories']
    checks['extension_raw_duplicate_available']=extension is not None
    checks['primary_condition_runs']=len(p)
    expected={('d_ring','M2-M0'):.4491666666667,('b_degree7','M2-M0'):1.0108333333333}
    for (profile,contrast),v in expected.items():
        q=s.one('effect',cohort='primary30',profile=profile,shape='bimodal',scheme=contrast,metric='coexistence_time')
        assert abs(q.value-v)<1e-12
    checks['primary_numbers_unified']=True
    out=[]
    for profile in ['d_ring','b_degree7','small_world','sbm','scale_free','high_school','hospital']:
        cohort='primary30' if profile in ['d_ring','b_degree7'] else 'contacts_tasks' if profile in ['high_school','hospital'] else 'families30'
        estimates=[]
        for contrast in ['M0-P*','M2-M0','M2-P*']:
            a=s.one('effect',cohort=cohort,profile=profile,shape='bimodal',scheme=contrast,metric='coexistence_time')
            r=s.one('effect',cohort=cohort,profile=profile,shape='bimodal',scheme=contrast,metric='coexistence_time_relative_pct')
            assert a.ci_low<=a.value<=a.ci_high
            assert r.ci_low<=r.value<=r.ci_high
            estimates.append(a.value)
            out.append(dict(profile=profile,contrast=contrast,delta_L=a.value,ci_low=a.ci_low,ci_high=a.ci_high,
                relative_pct=r.value,relative_ci_low=r.ci_low,relative_ci_high=r.ci_high,bootstrap_unit='paired tasks, fixed topology' if cohort=='contacts_tasks' else 'independent networks'))
        assert abs(estimates[0]+estimates[1]-estimates[2])<1e-12
    existing=pd.read_csv(ROOT/'data/exposure_decomposition.csv')
    assert np.allclose(existing.delta_L, [v['delta_L'] for v in out],atol=1e-13)
    assert existing[['profile','contrast']].to_dict('records')==[{k:v[k] for k in ['profile','contrast']} for v in out]
    checks['exposure_decomposition_additive_all_7_network_conditions']=True
    maxerr=0
    for d in ([p,extension] if extension is not None else [p]):
        delta=d.terminal_mean-d.initial_mean
        lhs=(d.terminal_mean-.5)**2-(d.initial_mean-.5)**2
        rhs=delta**2+2*(d.initial_mean-.5)*delta
        maxerr=max(maxerr,float(abs(lhs-rhs).max()))
    assert maxerr<1e-14;checks['risk_identity_max_error']=maxerr
    checks['original_python_18_case_validation']=json.loads((ROOT/'results/engine_validation.json').read_text())['status']
    checks['archive_replay']=json.loads((ROOT/'data/archive_replay.json').read_text())['status']
    import fitz
    drawings=[]
    for file,source,nfig,neq in [('高阶从众_完整修订稿.pdf','sections.json',7,15),('高阶从众_补充材料.pdf','si_sections.json',13,4)]:
        blocks=json.loads((ROOT/'manuscript/source'/source).read_text());figs=[b for b in blocks if b['kind']=='figure']
        assert len(figs)==nfig and sum(b['kind']=='eq' for b in blocks)==neq
        for fig in figs:
            meta=json.loads((ROOT/'figures'/(fig['name']+'.json')).read_text())
            if nfig==7:assert meta['panels']<=6
            assert meta['numeric_source']=='analysis.sqlite::observations'
            assert (ROOT/'figures'/(fig['name']+'.pdf')).exists()
        drawings.append(dict(file=file,figures=nfig,native_equations=neq))
    checks['documents']=drawings
    with fitz.open(ROOT/'manuscript/高阶从众_完整修订稿.pdf') as pdf:maintext=''.join(p.get_text() for p in pdf)
    assert '10.5281/' not in maintext
    source=(ROOT/'latex/main.tex').read_text()+(ROOT/'latex/body.tex').read_text()
    assert 'Almaatouq2022' in source and 'Golub2010' in source
    assert '随补充材料提供' in maintext
    checks['terminology_references_and_no_invented_repository_doi']=True
    # Every queried numerical statement is still the same record after prose generation.
    for number in json.loads((ROOT/'data/manuscript_numbers.json').read_text()):
        q=s.one(number['record_type'],**number['filters'])
        for key in ['value','ci_low','ci_high']:assert abs(number[key]-q[key])<1e-14
    checks['numerical_prose_queries_match_long_table']=True
    tables=pd.read_sql_query("SELECT name FROM sqlite_master WHERE type='table'",s.con)
    assert tables.name.tolist()==['observations'];checks['one_long_data_table']=True
    result=dict(status='passed',checks=checks)
    (ROOT/'qa/acceptance.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
