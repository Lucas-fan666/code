"""Audit model-first edits, parallel outcomes, and reordered scientific content."""
from pathlib import Path
from collections import Counter
import hashlib,json,re
from docx import Document
from store import ROOT,Store

FOLDER=ROOT/'storyline_revision_20261210'
ALIASES={'figures/Fig5_wisdom_alignment':'figures/Fig6_wisdom_alignment',
         'figures/Fig6_density_majority':'figures/Fig5_density_majority'}

def frozen_path(name):
    for a,b in ALIASES.items():
        if name==a+'.json':return FOLDER/'baseline'/Path(name).name
        if name.startswith(a):return ROOT/(b+name[len(a):])
    return ROOT/name

def numbers(t):
    # Figure/table numbering is authorized to change; scientific values are not.
    t=re.sub(r'(?:图|表)\s*S?\d+[a-f]?', '',t)
    return Counter(re.findall(r'(?<![A-Za-z])[-−]?[0-9]+(?:\.[0-9]+)?(?:,[0-9]{3})*(?:%)?',t))

def audit_scientific_fidelity():
    base=FOLDER/'baseline';src=ROOT/'manuscript/source'
    hashes=json.loads((FOLDER/'baseline_hashes.json').read_text())
    for name,h in hashes.items():assert hashlib.sha256((base/name).read_bytes()).hexdigest()==h,name
    old=json.loads((base/'sections.json').read_text());new=json.loads((src/'sections.json').read_text())
    mapping=json.loads((FOLDER/'block_map.json').read_text())
    assert len(old)==136 and len(new)==137 and len(mapping)==136
    assert {m['old_index'] for m in mapping}==set(range(len(old)))
    assert len({m['new_index'] for m in mapping})==136
    numerical_results=0
    for m in mapping:
        a=old[m['old_index']];b=new[m['new_index']]
        assert a['kind']==b['kind']
        if a['kind'] in ['eq','display']:assert a==b,(m,'formula')
        if a['kind']=='table':
            assert {k:v for k,v in a.items() if k!='caption'}=={k:v for k,v in b.items() if k!='caption'},m
        if a['kind']=='figure':
            an=a['name'];bn=b['name']
            assert an==bn or (an,bn) in [('Fig5_wisdom_alignment','Fig6_wisdom_alignment'),('Fig6_density_majority','Fig5_density_majority')]
            for k in ['width_mm']:assert a[k]==b[k]
        if a['kind']=='p' and 85<=m['old_index']<124:
            assert numbers(a['text'])==numbers(b['text']),(m,numbers(a['text'])-numbers(b['text']),numbers(b['text'])-numbers(a['text']))
            numerical_results+=1
    for a,b in ALIASES.items():
        before=json.loads((base/Path(a+'.json').name).read_text())
        after=json.loads((ROOT/(b+'.json')).read_text())
        assert {k:v for k,v in before.items() if k!='name'}=={k:v for k,v in after.items() if k!='name'}
        assert after['name']==Path(b).name
    added=[i for i in range(len(new)) if i not in {m['new_index'] for m in mapping}]
    assert len(added)==1 and new[added[0]]['kind']=='table' and new[added[0]]['caption'].startswith('表 1')
    for key in ['DeGroot','Denton','Neuhäuser','泊松','共同参照']:
        assert key in json.dumps(new[added[0]],ensure_ascii=False),key
    oldsi=json.loads((base/'si_sections.json').read_text());newsi=json.loads((src/'si_sections.json').read_text())
    assert len(oldsi)==len(newsi)==83
    for a,b in zip(oldsi,newsi):
        assert a['kind']==b['kind']
        if a['kind'] in ['eq','display','table']:assert a==b
        if a['kind']=='p':assert numbers(a['text'])==numbers(b['text'])
    d0=Document(base/'frontmatter.docx');d1=Document(src/'frontmatter.docx')
    assert len(d0.paragraphs)==len(d1.paragraphs)==74
    assert [p.text for p in d0.paragraphs[15:]]==[p.text for p in d1.paragraphs[15:]]
    assert d1.paragraphs[0].text=='流行意见何时成为群体智慧？\n异步高阶从众模型及其群体效应'
    intro=d1.paragraphs[13].text
    assert all(x in intro for x in ['本文提出一种','共同参照','泊松','联合更新'])
    assert '四类群体效应' in d1.paragraphs[14].text
    # Each phenomenon has its own result subsection, rather than a claimed chain.
    headings=[b['text'] for b in new if b['kind']=='h2' and b['text'].startswith('4.')]
    assert headings[:4]==['4.1　同场支持延长双峰分歧持续','4.2　流行意见获得定向集体影响','4.3　紧密偏差少数获得超额影响','4.4　被放大意见的准确性决定智慧收益与代价']
    figures=[b['name'] for b in new if b['kind']=='figure']
    assert figures[4:6]==['Fig5_density_majority','Fig6_wisdom_alignment']
    assert sum(b['kind']=='table' for b in new)==5
    return dict(baseline_hashes_verified=len(hashes),existing_blocks_mapped=len(mapping),
                result_paragraphs_numeric_tokens_identical=numerical_results,
                existing_equations_and_table_payloads_unchanged=True,
                added_model_comparison_tables=1,parallel_result_sections=headings[:4],
                title_and_abstract_authorized_revision=True,bibliography_entries_preserved=58)

def main():
    checks=audit_scientific_fidelity()
    frozen=json.loads((ROOT/'qa/literature_frozen_science.json').read_text())
    for name,h in frozen.items():assert hashlib.sha256(frozen_path(name).read_bytes()).hexdigest()==h,name
    checks['scientific_files_hash_verified']=len(frozen)
    s=Store();ledger=json.loads((ROOT/'data/manuscript_numbers.json').read_text())
    for v in ledger:
        q=s.one(v['record_type'],**v['filters'])
        for k in ['value','ci_low','ci_high']:assert abs(q[k]-v[k])<1e-14
    checks['numeric_source_queries_rechecked']=len(ledger)
    checks['new_simulations']=0
    r=dict(status='passed',date='2026-12-10',checks=checks)
    (ROOT/'qa/storyline_acceptance.json').write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(r,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
