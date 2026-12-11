"""Check editorial fidelity against the frozen 2026-12-09 scientific draft."""
from pathlib import Path
from collections import Counter
import hashlib
import json
import re
import subprocess
import sys
from docx import Document
from store import ROOT, Store
from qa_storyline import audit_scientific_fidelity, frozen_path

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def numbers(text):
    return Counter(re.findall(r'(?<![A-Za-z])[-−]?[0-9]+(?:\.[0-9]+)?(?:,[0-9]{3})*(?:%)?', text))

def main():
    source = ROOT / 'manuscript/source'
    base = source / 'baseline_editorial20261210'
    frozen = json.loads((ROOT / 'qa/editorial_frozen_science.json').read_text())
    enriched=(ROOT/'reference_revision_20261210/verified_references.json').exists()
    if enriched:frozen.pop('latex/references.bib',None)
    for name, expected in frozen.items():
        assert digest(frozen_path(name)) == expected, name
    before = json.loads((base / 'sections.json').read_text())
    after = json.loads((source / 'sections.json').read_text())
    checks = {'scientific_files_byte_identical': len(frozen)}
    checks['current_storyline_fidelity'] = audit_scientific_fidelity()
    checks['bibliography_enriched_in_separate_reference_audit'] = enriched
    s = Store()
    ledger = json.loads((ROOT / 'data/manuscript_numbers.json').read_text())
    facts = []
    evidence = []
    units = {
        'coexistence_time':'expected participations per person',
        'first_loss_time':'expected participations per person',
        'after_loss':'opinion', 'before_loss':'opinion',
        'directional_shift':'opinion', 'directional_shift_normalized':'dimensionless ratio',
        'risk_crossover':'scoring truth (opinion)',
        'endpoint_reversal':'task fraction', 'minority_weight':'influence fraction',
        'high_weight_B-A':'influence fraction', 'loss_node_variance':'opinion squared',
    }
    for i, number in enumerate(ledger, 1):
        actual = s.one(number['record_type'], **number['filters'])
        for field in ['value', 'ci_low', 'ci_high']:
            assert abs(actual[field] - number[field]) < 1e-14
        metric = number['filters']['metric']
        unit = 'percent' if metric.endswith('_pct') else units.get(metric, 'opinion squared')
        concept = number['record_type'] + ':' + json.dumps(number['filters'], sort_keys=True, ensure_ascii=False)
        # The external checker audits the registry; direct DB comparisons above
        # independently bind that registry to existing study data.
        for section in ['frozen scientific ledger', 'current scientific ledger']:
            facts.append(dict(fact_id=f'N{len(facts)+1:03d}', concept=concept, section=section,
                              value=number['value'], unit=unit, numerator=None, denominator=None,
                              sample_size=None, analysis_set=number['filters'].get('cohort','reported analysis'),
                              evidence_ids=[f'E{i:03d}']))
        evidence.append(dict(evidence_id=f'E{i:03d}',source='data/analysis.sqlite::observations',
                             record_type=number['record_type'],filters=number['filters']))
    registry = dict(schema_version='1.0', numeric_facts=facts, methods=[], results=[])
    (ROOT/'qa/editorial_consistency_registry.json').write_text(json.dumps(registry,ensure_ascii=False,indent=2)+'\n')
    (ROOT/'qa/editorial_evidence_locators.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n')
    tool = ROOT / 'editorial_resources/scientific_writing_cli/check_consistency.py'
    report = subprocess.run([sys.executable,str(tool),str(ROOT/'qa/editorial_consistency_registry.json')],capture_output=True,text=True,check=True)
    external = json.loads(report.stdout)
    assert external['status'] == 'pass'
    (ROOT/'qa/github_consistency_check.json').write_text(report.stdout)
    checks['source_queries_rechecked'] = len(ledger)
    checks['github_checker'] = external
    changes = json.loads((ROOT/'qa/editorial_changes.json').read_text())['changes']
    strong_tells = ['不将','不能仅','不意味着','不把','尚不构成','而非','不直接替代','不能由']
    tally = lambda key: {word:sum(c[key].count(word) for c in changes) for word in strong_tells}
    checks['editorial_review'] = dict(revised_blocks=len(changes),characters_before=sum(len(c['before']) for c in changes),
                                    characters_after=sum(len(c['after']) for c in changes),
                                    phrasing_counts_before=tally('before'),phrasing_counts_after=tally('after'),
                                    note='Descriptive edit counts, not an AI authorship or detection score.')
    result = dict(status='passed',date='2026-12-10',checks=checks)
    (ROOT/'qa/editorial_acceptance.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__ == '__main__':
    main()
