"""Verify the revision plan, actual statistics and native LaTeX artifacts."""
from pathlib import Path
import json,re
import numpy as np
import pandas as pd
import fitz
from store import ROOT,Store

def main():
    s=Store();checks={};reports=[]
    for stem,output,nfig,neq in [('main','高阶从众_完整修订稿',7,15),('supplement','高阶从众_补充材料',13,4)]:
        log=(ROOT/f'latex/build/{stem}.log').read_text(errors='replace')
        for bad in ['Missing character:','undefined references','undefined on input','Overfull \\hbox','Undefined control sequence']:
            assert bad not in log,(stem,bad)
        aux=(ROOT/f'latex/build/{stem}.aux').read_text()
        labels=re.findall(r'\\newlabel\{([^}]+)\}',aux)
        for i in range(1,nfig+1):assert 'fig:'+('S' if stem=='supplement' else '')+str(i) in labels
        for i in range(1,neq+1):assert 'eq:'+('S' if stem=='supplement' else '')+str(i) in labels
        path=ROOT/f'manuscript/{output}.pdf'
        with fitz.open(path) as doc:
            content='\n'.join(p.get_text() for p in doc)
            for bad in ['DEMO DATA','【补充数值】','TODO','ZZZPLACEHOLDER','??','正文正文式']:assert bad not in content,(stem,bad)
            assert all(abs(p.rect.width*25.4/72-210)<.05 and abs(p.rect.height*25.4/72-297)<.05 for p in doc)
            # Prevent off-page text, irrespective of TeX's box warnings.
            for p in doc:
                for word in p.get_text('words'):
                    assert word[0]>=-1 and word[2]<=p.rect.width+1 and word[1]>=-1 and word[3]<=p.rect.height+1,(stem,p.number,word)
            report=dict(status='passed',engine='XeLaTeX',pages=len(doc),main_figures=nfig if stem=='main' else 0,
                supplement_figures=nfig if stem=='supplement' else 0,native_equations=neq,
                clean_compilation=True,missing_glyphs=False,unresolved_references=False,
                doi_links=len({l['uri'] for p in doc for l in p.get_links() if l.get('uri')}))
            if stem=='main':
                assert '异步高阶从众模型及其群体效应' in doc[0].get_text()
                assert '紧密偏差少数获得超额影响' in content and '4.6' in content
                assert '37.2' in content and '35.7' in content and '43,200' in content
                assert 'Heinrich Mora' in content and 'Almaatouq' in content
            else:assert '主文六幅图' not in content and '七幅主图' in content
        path.with_suffix('.validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');reports.append(report)
    checks['documents']=reports
    completion=json.loads((ROOT/'data/noise30_completion.json').read_text())
    assert completion['status']=='passed' and completion['trajectories']==43200 and completion['max_terminal_difference']==0
    diagnostic=json.loads((ROOT/'data/noise30_diagnostic_validation.json').read_text())
    assert len(diagnostic['cases'])==16 and all(v['max_state_error']==0 for v in diagnostic['cases'])
    checks['new_cohort_and_passive_diagnostic']=completion
    raw=pd.read_csv(ROOT/'data/noise30_terminal.csv.gz')
    assert len(raw)==43200 and raw.groupby(['profile','informed','noise_ratio','gamma']).network_id.nunique().eq(30).all()
    assert raw.groupby(['profile','informed','noise_ratio','gamma','network_id']).task_id.nunique().eq(20).all()
    for number in json.loads((ROOT/'data/manuscript_numbers.json').read_text()):
        r=s.one(number['record_type'],**number['filters'])
        for k in ['value','ci_low','ci_high']:assert abs(r[k]-number[k])<1e-14
    checks['numeric_ledger_matches_current_long_table']=True
    for profile in ['d_ring','b_degree7']:
        r=s.one('noise',cohort='noise30',profile=profile,informed=.6,noise_ratio=4,gamma=2,metric='delta_mse_true_relative_pct')
        d=raw[(raw.profile==profile)&(raw.informed==.6)&(raw.noise_ratio==4)&(raw.gamma==2)]
        value=100*d.delta_mse_true.mean()/d.mse0.mean()
        assert abs(r.value-value)<1e-10
    blocks=json.loads((ROOT/'manuscript/source/sections.json').read_text())
    first=[]
    for b in blocks:
        for n in re.findall(r'(?<!表 )(?<!表)S(\d{1,2})(?!\d)',b.get('text','')+' '+b.get('caption','')):
            if int(n) not in first:first.append(int(n))
    assert first==list(range(1,14)),first
    checks['supplement_first_citation_order']=first
    q=pd.read_csv(ROOT/'figkit/data/fig6_reference.csv',float_precision='round_trip')
    assert len(q)==144
    for p in ['D','B']:
        a=q[(q.net==p)&(q.informed==.6)&(q.ratio==4)&(q.method=='M2')]
        selected=a[a.metric=='uninformed_reference_fraction'].iloc[0]
        candidate=a[a.metric=='uninformed_opportunity_fraction'].iloc[0]
        assert selected.lo>candidate.hi
    checks['reference_advantage_relative_to_actual_candidate_exposure']=True
    mainblocks=[b for b in blocks if b['kind']=='figure']
    siblocks=[b for b in json.loads((ROOT/'manuscript/source/si_sections.json').read_text()) if b['kind']=='figure']
    assert len(mainblocks)==7 and len(siblocks)==13
    for b in mainblocks+siblocks:assert (ROOT/'latex/figures'/(b['name']+'.pdf')).exists()
    result=dict(status='passed',date='2026-12-10',checks=checks)
    (ROOT/'qa/latex_acceptance.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
