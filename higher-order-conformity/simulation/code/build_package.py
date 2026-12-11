"""Create the compact, self-contained paper/code/data deliverable."""
from pathlib import Path
import hashlib,json,zipfile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'deliverables';OUT.mkdir(exist_ok=True)

def selected():
    paths=set(ROOT/name for name in ['README.md','requirements.txt','DATA_LICENSE.md','CITATION.cff','修改落实说明.md','语言与叙事修订说明.md','SOFTWARE_CREDITS.md','网络模型与群体智慧定义_依据核查.md','模型创新与全文叙事落实说明.md','核心图件科学叙事说明.md'])
    for folder in ['code','tests','manuscript']:
        for p in (ROOT/folder).rglob('*'):
            if p.is_file() and '__pycache__' not in p.parts and p.suffix in ['.py','.cpp','.md','.json','.docx','.pdf']:
                if p.name in ['高阶从众_完整修订稿.docx','高阶从众_补充材料.docx']:continue
                if folder=='manuscript' and p.relative_to(ROOT/'manuscript').parts[0]=='source' and any(v in p.relative_to(ROOT/'manuscript/source').parts for v in ['baseline_20261208','original']):continue
                paths.add(p)
    canonical=set()
    for name in ['sections.json','si_sections.json']:
        canonical.update(b['name'] for b in json.loads((ROOT/'manuscript/source'/name).read_text()) if b['kind']=='figure')
    for p in (ROOT/'figures').iterdir():
        if (p.suffix in ['.pdf','.json'] and p.stem in canonical):paths.add(p)
    paths.update(p for p in (ROOT/'latex').rglob('*') if p.is_file() and 'build' not in p.parts and '__pycache__' not in p.parts and p.suffix in ['.tex','.bib','.py','.md','.json','.pdf'] and ('figures' not in p.relative_to(ROOT/'latex').parts or p.stem in canonical))
    # The supplied layout and its actual CSV interface are part of reproduction.
    # Keep plot PDFs in figures/ only; their duplicate out/ copies and PNGs rebuild.
    for p in (ROOT/'figkit').rglob('*'):
        if p.is_file() and '__pycache__' not in p.parts and not any(v in p.parts for v in ['out','demo_out','demo_data']):
            if p.name=='make_demo_data.py':continue
            if p.suffix in ['.py','.md','.json','.csv']:paths.add(p)
    data_names=['analysis.sqlite','primary_terminal.csv.gz','matched_terminal.csv.gz','noise_terminal.csv.gz',
        'coverage_effects.csv','exposure_decomposition.csv','numerical_audit.json','manuscript_numbers.json',
        'runtime_versions.json','store_validation.json','backend_validation.json','archive_replay.json','sources.json',
        'HighSchool2013_proximity_net.csv.gz','hospital_lyon_contacts.dat.gz',
        'noise30_terminal.csv.gz','noise30_summary.csv','noise30_reference_diagnostics.csv','noise30_crossovers.csv',
        'noise30_diagnostic_validation.json','noise30_summary_validation.json','supplement_map.json',
        'degree_distributions.csv','structure_node_summary.csv',
        'network_name_map.csv','DIAGNOSTIC_SCHEMA.md','teacher_revision_scientific_sources.json','minority_audit_summary.csv',
        'transition_probe_terminal.csv.gz','transition_probe_summary.csv','transition_probe_crossovers.csv',
        'transition_probe_validation.json','teacher_analysis_validation.json','teacher_manuscript_revision.json',
        'timing_replay_tasks.csv.gz','timing_replay_summary.csv','timing_replay_validation.json']
    for name in data_names:paths.add(ROOT/'data'/name)
    for pattern in ['*manifest.json','*completion.json']:
        paths.update((ROOT/'data').glob(pattern))
    paths.update(p for p in (ROOT/'editorial_resources').rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    paths.update(p for p in (ROOT/'data/reference').iterdir() if p.is_file())
    paths.update(p for p in (ROOT/'data/archive').iterdir() if p.is_file())
    paths.update(p for p in (ROOT/'empirical').rglob('*') if p.is_file() and p.suffix in ['.csv','.py','.json','.md'])
    for name in ['qa/acceptance.json','qa/latex_acceptance.json','qa/figkit_acceptance.json','qa/visual_review_latex.json','qa/teacher_revision_acceptance.json','results/engine_validation.json']:paths.add(ROOT/name)
    paths.update((ROOT/'qa').glob('editorial_*.json'))
    paths.add(ROOT/'qa/github_consistency_check.json')
    paths.update((ROOT/'qa').glob('literature_*.json'))
    for p in (ROOT/'reference_revision_20261210').rglob('*'):
        if p.is_file() and p.suffix in ['.json','.csv','.md','.bib','.docx'] and not any(v in p.relative_to(ROOT/'reference_revision_20261210').parts for v in ['metadata_cache','pinned_metadata','existing_metadata','article_sources']):paths.add(p)
    paths.update(p for p in (ROOT/'storyline_revision_20261210').rglob('*') if p.is_file() and p.suffix in ['.json','.docx','.md'])
    paths.update((ROOT/'qa').glob('storyline_*.json'))
    historical={'revise_manuscript.py','adapt_manuscript_figkit.py','apply_revision_plan_20261209.py','package_figkit.py'}
    paths={p for p in paths if p.name!='mechanism_original.png' and not (p.parent.name=='code' and p.name in historical)}
    paths={p for p in paths if not (p.parent==ROOT/'manuscript/source' and p.name in ['build_manuscript.py','equations.docx','equations.md'])}
    assert all(p.exists() for p in paths)
    return sorted(paths)

def main():
    files=selected()
    manifest=dict(date='2026-12-10',numeric_source='data/analysis.sqlite::observations',
        compact_omissions=['reproducible extension task-level duplicate CSV','primary density block caches','reproducible PNG copies','duplicate figkit/out PDFs; canonical PDFs are in figures/'],
        files=[dict(path=str(p.relative_to(ROOT)),bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in files])
    target=OUT/'高阶从众_论文与核心代码数据.zip'
    with zipfile.ZipFile(target,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=7) as z:
        for p in files:z.write(p,'higher_order_conformity/'+str(p.relative_to(ROOT)))
        z.writestr('higher_order_conformity/package_manifest.json',json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    with zipfile.ZipFile(target) as z:
        assert z.testzip() is None
        assert len(z.namelist())==len(files)+1
    result=dict(status='passed',file=str(target),files=len(files)+1,bytes=target.stat().st_size,
        sha256=hashlib.sha256(target.read_bytes()).hexdigest())
    (ROOT/'qa/package_validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(result,ensure_ascii=False,indent=2),flush=True)

if __name__=='__main__':main()
