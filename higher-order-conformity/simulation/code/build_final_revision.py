"""Rebuild the current canonical manuscript/figures; does not run new simulations."""
from pathlib import Path
import subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
STAGES=['code/rewrite_editorial_20261210.py','code/enrich_literature_20261210.py','code/rewrite_storyline_20261210.py','code/export_figkit.py','code/redraw_figkit.py',
 'code/fig_si.py','code/build_latex.py','latex/build.py','code/qa_teacher_revision.py',
 'code/qa_latex.py','code/qa_figkit.py','code/qa_acceptance.py','code/qa_editorial.py','code/qa_literature.py','code/qa_storyline.py']

def main():
 for path in STAGES:
  print('BUILD',path,flush=True)
  subprocess.run([sys.executable,str(ROOT/path)],cwd=ROOT,check=True)
 print('Final manuscript build and checks passed.',flush=True)

if __name__=='__main__':main()
