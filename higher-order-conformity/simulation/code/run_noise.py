"""C5: density can dominate head count, with truth and bias fixed in advance."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
import json,sys
import numpy as np
import pandas as pd
from scipy.special import ndtr,ndtri
from scipy.stats import truncnorm
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;BASE=ROOT.parent
sys.path.insert(0,str(HERE))
from experiments import graph,random_stream,FAMILY_CODE
from crowd_sim.dynamics import sample_observation_lists,make_clock_tape
from revision_engine import run,compile_kernel

RATIOS=[.25,.35,.5,.7,1.,1.4,2.,2.8,4.]
DESIGN=dict(date='2026-12-08',n=300,networks=12,tasks=20,informed=[.4,.6],noise_ratio=RATIOS,
            sigma_uninformed=.035,b=.2,theta=.5,gamma=[0,2],eta=.5,beta=5,h=.1,mu=.25,
            source='C5, frozen before this block was executed')

def draw(q,ratio,family,net,task):
    rng=random_stream(20261126,201,FAMILY_CODE[family],300,net,task,6)
    sign=1 if rng.random()<.5 else -1;u=rng.random(300)
    flags=np.zeros(300,dtype=bool);flags[np.argsort(rng.random(300))[:round(q*300)]]=True
    means=np.where(flags,.5,.5+sign*.2);sds=np.where(flags,.035*ratio,.035)
    lo=ndtr(-means/sds);hi=ndtr((1-means)/sds)
    initial=means+sds*ndtri(lo+u*(hi-lo))
    x=np.linspace(.001,.999,9981);s1=.035*ratio;s0=.035
    d=q*truncnorm.pdf(x,(0-.5)/s1,(1-.5)/s1,loc=.5,scale=s1)
    d+=(1-q)*truncnorm.pdf(x,-(.5+sign*.2)/s0,(1-.5-sign*.2)/s0,loc=.5+sign*.2,scale=s0)
    mode=float(x[np.argmax(d)]);m0=initial.mean()
    return initial,mode,dict(initial_mean=float(m0),mode=mode,A0=float((m0-.5)**2-(mode-.5)**2),
                             mode_near_truth=int(abs(mode-.5)<abs(mode-.5-sign*.2)))

def job(family,net):
    folder=ROOT/'data/noise_blocks';folder.mkdir(parents=True,exist_ok=True)
    path=folder/f'{family}_{net:02d}.csv.gz'
    if path.exists():return dict(profile=family,network=net,resumed=True)
    g=graph(family,300,net);rows=[]
    for task in range(20):
        roster=sample_observation_lists(g,5,random_stream(20261125,221,FAMILY_CODE[family],300,net,task))
        tape=make_clock_tape(300,(0,20),random_stream(20261125,301,FAMILY_CODE[family],300,net,task))
        for q in [.4,.6]:
            for ratio in RATIOS:
                initial,mode,info=draw(q,ratio,family,net,task)
                for gamma in [0,2]:
                    st,count,exp,weight=run(g,initial,roster,tape,np.array([0.,20.]),gamma=gamma)
                    mt=st[-1].mean();m0=initial.mean()
                    rows.append(dict(cohort='noise12',profile=family,n=300,network_id=net,task_id=task,
                        informed=q,common_bias=.2,noise_ratio=ratio,gamma=gamma,scheme='M'+str(gamma),
                        terminal_mean=mt,**info,mse0=(m0-.5)**2,delta_mse_true=(mt-.5)**2-(m0-.5)**2))
    pd.DataFrame(rows).to_csv(path,index=False,compression={'method':'gzip','mtime':0})
    return dict(profile=family,network=net,rows=len(rows))

if __name__=='__main__':
    file=ROOT/'data/noise_manifest.json'
    if file.exists() and json.loads(file.read_text())!=DESIGN:raise RuntimeError('Noise design changed')
    if not file.exists():file.write_text(json.dumps(DESIGN,indent=2)+'\n')
    compile_kernel()
    with ProcessPoolExecutor(max_workers=6) as pool:
        jobs=[pool.submit(job,f,n) for f in ['d_ring','b_degree7'] for n in range(12)]
        for i,f in enumerate(as_completed(jobs),1):print(json.dumps(dict(completed=i,**f.result())),flush=True)
    df=pd.concat([pd.read_csv(p) for p in sorted((ROOT/'data/noise_blocks').glob('*.csv.gz'))],ignore_index=True)
    assert len(df)==17280
    df.to_csv(ROOT/'data/noise_terminal.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    print('Noise-ratio cohort complete: 17280 trajectories.',flush=True)
