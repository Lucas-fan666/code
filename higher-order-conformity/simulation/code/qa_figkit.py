"""Focused checks of actual plotting inputs, signs, intervals and current figures."""
import hashlib,json
import numpy as np
import pandas as pd
import fitz
from docx import Document
from store import ROOT,Store

def main():
    s=Store(); p=ROOT/'figkit/data'; m=json.loads((p/'provenance.json').read_text())
    checks={}
    assert m['data_kind']=='real' and m['simulation_executed'] is False
    for f in m['files']:
        assert hashlib.sha256((p/f['file']).read_bytes()).hexdigest()==f['sha256']
        d=pd.read_csv(p/f['file']);assert len(d)==f['rows'] and not d.duplicated(f['unique_key']).any()
        assert not d.isna().any().any()
    checks['actual_csv_files']=len(m['files'])
    d=pd.read_csv(p/'fig3_decomp.csv').pivot(index='net',columns='contrast',values='est')
    assert len(d)==7 and np.allclose(d['M0-P*']+d['M2-M0'],d['M2-P*'],atol=1e-13)
    checks['actual_exposure_contrasts']=21
    risk=pd.read_csv(p/'fig5_risk.csv')
    for profile,net in [('d_ring','D'),('b_degree7','B')]:
        for shape,law in [('skewed','right'),('asymmetric_bimodal','unequal')]:
            q=s.get('risk',cohort='primary30',profile=profile,shape=shape,scheme='M2-Mean',metric='delta_mse').sort_values('x')
            v=risk[(risk.net==net)&(risk.law==law)].sort_values('theta')
            assert len(q)==len(v)==161
            assert np.allclose(q.x,v.theta,atol=1e-15)
            assert np.allclose(-q.value*1e4,v.gain,atol=1e-13)
            assert np.allclose(-q.ci_high*1e4,v.lo,atol=1e-13)
            assert np.allclose(-q.ci_low*1e4,v.hi,atol=1e-13)
    checks['risk_points_and_correctly_reversed_intervals']=len(risk)
    info=pd.read_csv(p/'fig5_info_map.csv');z=info[info.b==0]
    assert len(z)==18 and z.undefined.all() and (z.baseline_mse>0).all()
    checks['zero_bias_baseline_is_positive_and_display_masked']=True
    emp=pd.read_csv(p/'fig7_rounds.csv')
    assert len(emp)==1692 and emp.group.nunique()==85
    assert emp.groupby('cat').size().to_dict()=={'mean':468,'mode':1118,'none':106}
    q=s.get('emp_round',h=.1,metric='actual_gain')
    assert np.isclose(emp.gain.mean(),q.value.mean(),atol=1e-14)
    checks['empirical_groups_and_rounds']=[85,1692]
    checks['already_defined_empirical_gain_not_negated_twice']=True
    figures=[]
    for n,name in enumerate(['Fig1_mechanism_design','Fig2_disagreement','Fig3_mechanism_robustness',
                            'Fig4_collective_drift','Fig5_density_majority','Fig6_wisdom_alignment','Fig7_human_judgments'],1):
        meta=json.loads((ROOT/f'figures/{name}.json').read_text())
        assert meta['panels']=={1:3,2:6,3:2,4:5,5:6,6:4,7:6}[n] and meta['panel_letter_pt']==9.5
        assert not meta['out_of_canvas_text']
        with fitz.open(ROOT/f'figures/{name}.pdf') as pdf:
            assert len(pdf)==1 and 'DEMO DATA' not in pdf[0].get_text()
            assert abs(pdf[0].rect.width*25.4/72-180)<.01
        figures.append(name)
    checks['real_figures_no_watermarks_and_180_mm_width']=figures
    blocks=json.loads((ROOT/'manuscript/source/sections.json').read_text())
    fig1=next(b for b in blocks if b.get('name')=='Fig1_mechanism_design')
    assert 'd，' not in fig1['caption'] and 'e，' not in fig1['caption'] and 'P*' not in fig1['caption']
    definitions=[b.get('text','') for b in blocks if '纯边' in b.get('text','') and 'N/(2|E|)' in b.get('text','')]
    assert any(all(v in t for v in ['P','P*','M0','M1','M2']) for t in definitions)
    assert any(all(v in b.get('text','') for v in ['P*','三条','λ₂/2','dᵢλ₁＋fᵢλ₂']) for b in blocks)
    for file,num in [('高阶从众_完整修订稿',7),('高阶从众_补充材料',13)]:
        with fitz.open(ROOT/f'manuscript/{file}.pdf') as pdf:
            assert all('DEMO DATA' not in p.get_text() for p in pdf)
        report=json.loads((ROOT/f'manuscript/{file}.validation.json').read_text())
        assert report['clean_compilation'] and report['native_equations'] in [4,15]
    checks['paper_figures_captions_definitions_and_vector_insertion']=True
    result=dict(status='passed',checks=checks)
    (ROOT/'qa/figkit_acceptance.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
