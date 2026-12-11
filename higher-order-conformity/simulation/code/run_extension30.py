"""Bring every N=300 synthetic configuration used in the main figures to 30 networks."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
import json,sys,time
import pandas as pd
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;BASE=ROOT.parent
sys.path.insert(0,str(HERE))
import run_batch as batch
from experiments import manifest
from revision_engine import run,compile_kernel
from run_primary import histograms,smooth,cluster_counts

def run3(*args,**kwargs):return run(*args,**kwargs)[:3]
def detector(states,sigma):
    hist=histograms(states);return cluster_counts(hist,smooth(hist,states.shape[1]),states.shape[1],sigma=sigma)
def job(spec,design):
    batch.ROOT=ROOT;batch.run=run3;batch.clusters=detector
    return batch.run_job(spec,design)

if __name__=='__main__':
    design=manifest();design['created']='2026-12-08';design['scope']='extension30'
    design['design']='network counts uniformly set to 30 before this confirmatory extension; original seeds and grids retained'
    design['stages']={k:v for k,v in design['stages'].items() if k in ['phase','distribution','information','families']}
    for stage,block in design['stages'].items():
        families=['d_ring','b_degree7'] if stage!='families' else ['small_world','scale_free','sbm']
        block['jobs']=[dict(stage=stage,family=f,n=300,network_id=n,tasks=20) for f in families for n in range(30)]
        block['trajectories']=sum(j['tasks']*len(block['conditions']) for j in block['jobs'])
    design['total_trajectories']=sum(b['trajectories'] for b in design['stages'].values())
    file=ROOT/'data/extension30_manifest.json'
    if file.exists() and json.loads(file.read_text())!=design:raise RuntimeError('Extended design changed')
    if not file.exists():file.write_text(json.dumps(design,indent=2)+'\n')
    compile_kernel();start=time.monotonic();jobs=[j for b in design['stages'].values() for j in b['jobs']]
    with ProcessPoolExecutor(max_workers=6) as pool:
        tasks=[pool.submit(job,j,design) for j in jobs]
        for i,f in enumerate(as_completed(tasks),1):print(json.dumps(dict(completed=i,total=len(tasks),**f.result())),flush=True)
    files=sorted((ROOT/'results/extension30').glob('*/*.csv'))
    df=pd.concat([pd.read_csv(p) for p in files],ignore_index=True)
    df.loc[df.unique_mode==0,['mode','mse_mode','delta_mse_mode','A0']]=float('nan')
    df.loc[df.directional_defined==0,'directional_shift']=float('nan')
    df.to_csv(ROOT/'data/extension30_terminal.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    (ROOT/'data/extension30_completion.json').write_text(json.dumps(dict(status='completed',trajectories=len(df),jobs=len(files),seconds=time.monotonic()-start),indent=2)+'\n')
    print('All N=300 synthetic main-figure configurations have 30 networks.',flush=True)
