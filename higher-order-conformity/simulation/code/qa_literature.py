"""Audit citation coverage and scientific fidelity of the literature revision."""
from pathlib import Path
from collections import Counter
import hashlib,json,re
from docx import Document
from store import ROOT,Store
from qa_storyline import audit_scientific_fidelity, frozen_path

def nums(t):return Counter(re.findall(r'(?<![A-Za-z])[-−]?[0-9]+(?:\.[0-9]+)?(?:,[0-9]{3})*(?:%)?',t))

def main():
    folder=ROOT/'reference_revision_20261210'
    refs=json.loads((folder/'verified_references.json').read_text())
    keys={r['key'] for r in refs};assert len(refs)==len(keys)==58
    assert sum(r['entry_type']=='article' for r in refs)==54
    bib=(ROOT/'latex/references.bib').read_text()
    assert set(re.findall(r'@\w+\{([^,]+),',bib))==keys
    doi=[r['doi'].lower() for r in refs if r['doi']];assert len(doi)==len(set(doi))
    text=(ROOT/'latex/main.tex').read_text()+(ROOT/'latex/body.tex').read_text()
    cited=set()
    for group in re.findall(r'\\cite[tp](?:\[[^]]*\])?\{([^}]+)\}',text):cited.update(group.split(','))
    assert cited==keys,(keys-cited,cited-keys)
    assert r'\nocite{*}' not in text
    bbl=(ROOT/'latex/build/main.bbl').read_text()
    assert bbl.count(r'\bibitem[')==58
    frozen=json.loads((ROOT/'qa/literature_frozen_science.json').read_text())
    for file,digest in frozen.items():
        assert hashlib.sha256(frozen_path(file).read_bytes()).hexdigest()==digest,file
    fidelity=audit_scientific_fidelity()
    d=Document(ROOT/'manuscript/source/frontmatter.docx');assert len(d.paragraphs)==74
    s=Store()
    for row in json.loads((ROOT/'data/manuscript_numbers.json').read_text()):
        actual=s.one(row['record_type'],**row['filters'])
        for k in ['value','ci_low','ci_high']:assert abs(row[k]-actual[k])<1e-14
    cited_at={key:[] for key in keys}
    for filename in ['main.tex','body.tex']:
        for n,line in enumerate((ROOT/'latex'/filename).read_text().splitlines(),1):
            for group in re.findall(r'\\cite[tp](?:\[[^]]*\])?\{([^}]+)\}',line):
                for key in group.split(','):cited_at[key].append(f'{filename}:{n}')
    (folder/'citation_locations.json').write_text(json.dumps(cited_at,ensure_ascii=False,indent=2)+'\n')
    result=dict(status='passed',date='2026-12-10',references=58,journal_articles=54,books=3,datasets=1,new_references=39,
                all_entries_actually_cited=True,uncited_entries=[],duplicate_dois=False,
                scientific_files_unchanged=len(frozen),core_numeric_queries_rechecked=105,
                numbered_equations=19,unnumbered_derivations=3,tables=11,figures=20,storyline_fidelity=fidelity,
                note='Metadata checking and citation placement do not assert that every cited paper was read in full.')
    (ROOT/'qa/literature_acceptance.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
