"""Package the editable manuscript and its actual vector figures, without simulations."""
from pathlib import Path
import hashlib
import json
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    source = ROOT / 'latex'
    files = [p for p in source.rglob('*') if p.is_file()
             and 'build' not in p.relative_to(source).parts
             and '__pycache__' not in p.parts
             and p.suffix in {'.tex', '.bib', '.py', '.md', '.json', '.pdf'}]
    manifest = json.loads((source / 'source_manifest.json').read_text())
    canonical=set(manifest['figures'])
    files=[p for p in files if 'figures' not in p.relative_to(source).parts or p.stem in canonical]
    assert len(manifest['figures']) == 20
    for name in manifest['figures']:
        assert source / 'figures' / (name + '.pdf') in files
    # Compilation uses local sources and embedded figures only.
    for name in ['main.tex', 'body.tex', 'supplement.tex']:
        tex = (source / name).read_text()
        for target in re.findall(r'\\(?:input|includegraphics)(?:\[[^\]]*\])?\{([^}]+)\}', tex):
            assert (source / target).exists() or (source / 'figures' / target).exists(), target
    out = ROOT / 'deliverables' / '高阶从众_LaTeX源码与图表.zip'
    out.parent.mkdir(exist_ok=True)
    entries = {str(p.relative_to(source)): p for p in files}
    entries['修改落实说明.md'] = ROOT / '修改落实说明.md'
    entries['网络命名映射表.csv'] = ROOT / 'data/network_name_map.csv'
    checks = json.loads((ROOT / 'qa/latex_acceptance.json').read_text())
    assert checks['status'] == 'passed'
    entries['validation.json'] = ROOT / 'qa/latex_acceptance.json'
    entries['visual_review.json'] = ROOT / 'qa/visual_review_latex.json'
    entries['语言与叙事修订说明.md'] = ROOT / '语言与叙事修订说明.md'
    entries['SOFTWARE_CREDITS.md'] = ROOT / 'SOFTWARE_CREDITS.md'
    entries['editorial_changes.json'] = ROOT / 'qa/editorial_changes.json'
    entries['editorial_acceptance.json'] = ROOT / 'qa/editorial_acceptance.json'
    entries['网络模型与群体智慧定义_依据核查.md'] = ROOT / '网络模型与群体智慧定义_依据核查.md'
    entries['参考文献核对表.csv'] = ROOT / 'reference_revision_20261210/参考文献核对表.csv'
    entries['citation_locations.json'] = ROOT / 'reference_revision_20261210/citation_locations.json'
    entries['literature_acceptance.json'] = ROOT / 'qa/literature_acceptance.json'
    entries['模型创新与全文叙事落实说明.md'] = ROOT / '模型创新与全文叙事落实说明.md'
    entries['核心图件科学叙事说明.md'] = ROOT / '核心图件科学叙事说明.md'
    entries['storyline_acceptance.json'] = ROOT / 'qa/storyline_acceptance.json'
    package_manifest = dict(date='2026-12-10', engine='XeLaTeX + BibTeX',
        main_figures=7, supplementary_figures=13,
        files=[dict(path=name, bytes=p.stat().st_size,
                    sha256=hashlib.sha256(p.read_bytes()).hexdigest())
               for name, p in sorted(entries.items())])
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED, compresslevel=7) as z:
        for name, p in sorted(entries.items()):
            z.write(p, name)
        z.writestr('package_manifest.json', json.dumps(package_manifest, ensure_ascii=False, indent=2)+'\n')
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        assert not any('/build/' in p or p.endswith(('.log', '.fmt', '.aux')) for p in z.namelist())
    result = dict(status='passed', file=str(out), bytes=out.stat().st_size,
                  files=len(entries)+1, sha256=hashlib.sha256(out.read_bytes()).hexdigest())
    (ROOT / 'qa/latex_package_validation.json').write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
