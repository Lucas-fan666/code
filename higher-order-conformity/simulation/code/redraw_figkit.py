"""Redraw the supplied layout with real data, then update manuscript figure assets."""
from pathlib import Path
import argparse,json,shutil,subprocess,sys
import fitz
from store import ROOT

NAMES=['Fig1_mechanism_design','Fig2_disagreement','Fig3_mechanism_robustness',
       'Fig4_collective_drift','Fig5_density_majority','Fig6_wisdom_alignment','Fig7_human_judgments']

def main():
    p=argparse.ArgumentParser();p.add_argument('--export',action='store_true');a=p.parse_args()
    if a.export:subprocess.run([sys.executable,str(ROOT/'code/export_figkit.py')],check=True)
    subprocess.run([sys.executable,str(ROOT/'figkit/fig1.py')],check=True)
    subprocess.run([sys.executable,str(ROOT/'figkit/run_all.py')],check=True)
    merged=fitz.open()
    for i,name in enumerate(NAMES,1):
        source_i={5:6,6:5}.get(i,i)
        for suffix in ['pdf','png']:
            shutil.copyfile(ROOT/f'figkit/out/Fig{source_i}.{suffix}',ROOT/f'figures/{name}.{suffix}')
        metadata=json.loads((ROOT/f'figkit/out/Fig{source_i}.json').read_text())
        metadata.update(name=name,panels={1:3,2:6,3:2,4:5,5:6,6:4,7:6}[i],numeric_source='analysis.sqlite::observations',
                        layout_source='User-supplied figkit_Fig2-6.zip, adapted for actual data',
                        physical_axes_note='Fig4f contains two independent axes, one per initial law.' if i==4 else '')
        (ROOT/f'figures/{name}.json').write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n')
        if metadata['out_of_canvas_text']:print('LAYOUT CHECK',i,metadata['out_of_canvas_text'],flush=True)
        with fitz.open(ROOT/f'figures/{name}.pdf') as f:
            assert f.page_count==1 and 'DEMO DATA' not in f[0].get_text()
            merged.insert_pdf(f)
    merged.save(ROOT/'figkit/out/Fig1-7_REAL_preview.pdf',garbage=4,deflate=True)
    print('Seven real-data main figures updated.',flush=True)

if __name__=='__main__':main()
