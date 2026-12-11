"""Rebuild the supplied large-size and fixed observed-topology reference endpoints."""
from pathlib import Path
from dataclasses import asdict
from concurrent.futures import ProcessPoolExecutor,as_completed
import argparse,json
import pandas as pd
from experiments import conditions
import run_batch as batch
from run_extension30 import detector
from revision_engine import compile_kernel

ROOT=Path(__file__).resolve().parents[1]
def job(spec,design):
    batch.clusters=detector
    return batch.run_job(spec,design)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--contacts',action='store_true');p.add_argument('--workers',type=int,default=6);a=p.parse_args()
    stage='contacts' if a.contacts else 'scale';scope='reproduce_'+stage
    jobs=([dict(stage=stage,family=f,n=n,network_id=0,tasks=240) for f,n in [('high_school',327),('hospital',75)]] if a.contacts else
          [dict(stage=stage,family=f,n=n,network_id=i,tasks=20) for f in ['d_ring','b_degree7'] for n in [1000,2000] for i in range(30)])
    design=dict(schema=1,scope=scope,duration=20,seed=20261125,checkpoint_step=.5,
                stages={stage:dict(conditions=[dict(id=c.id,**asdict(c)) for c in conditions('scale')],jobs=jobs)})
    compile_kernel()
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        for f in as_completed([pool.submit(job,j,design) for j in jobs]):print(json.dumps(f.result()),flush=True)
    files=sorted((ROOT/'results'/scope/stage).glob('*.csv'))
    df=pd.concat([pd.read_csv(p) for p in files],ignore_index=True)
    df.loc[df.unique_mode==0,['mode','mse_mode','delta_mse_mode','A0']]=float('nan')
    df.loc[df.directional_defined==0,'directional_shift']=float('nan')
    output=ROOT/'data/reference'/('observed_contact_trajectories.csv.gz' if a.contacts else 'scale_trajectories.csv.gz')
    df.to_csv(output,index=False,compression={'method':'gzip','mtime':0})
    print('Reference endpoints rebuilt:',len(df),flush=True)
