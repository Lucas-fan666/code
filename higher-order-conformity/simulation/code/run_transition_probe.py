"""Prespecified finite-size/time probe; original dynamics and old tapes remain intact."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
import hashlib,json,time
import numpy as np
import pandas as pd
from scipy.special import ndtr,ndtri
from experiments import graph,random_stream,FAMILY_CODE
from crowd_sim.dynamics import make_clock_tape,sample_observation_lists
from probe_engine import run_probe,compile_probe
from revision_engine import run

ROOT=Path(__file__).resolve().parents[1]
RATIOS=[round(x/10,1) for x in range(14,23)]
POINTS=np.arange(0,80.01,.5)
METRICS=['mean','mse','node_variance','accurate_consensus_001','accurate_consensus_002','accurate_consensus_004',
         'informed_influence','drift_budget','jump_budget','dynkin_residual','aligned_mean']
DESIGN=dict(date='2026-12-09',cohort='transition_probe10',profile='d_ring',sizes=[300,1000,2000],
 networks=10,tasks=20,q=.6,b=.2,theta=.5,gamma=[0,2],ratios=RATIOS,eta=.5,beta=5,h=.1,mu=.25,n_observe=5,k=2,
 duration=80,checkpoints=[20,40,80],sample_step=.5,thresholds=[.01,.02,.04],
 primary='pooled relative MSE gain against the unchanged initial/Mean baseline',
 criterion='zero crossing describes risk boundary; evaluate size/time behavior without treating slope CI overlap as a phase theorem',
 distribution='align terminal means by the task common-bias sign before examining modes',
 tape='original 0-20 tape (stream301), independent continuation20-80 (stream302); reused prefixes are not independent samples',
 randomness='original family/node/network/task keys20261125/20261126 retained',
 trajectories=10800,terminal_time_rows=32400)

def draw(n,ratio,net,task):
    rng=random_stream(20261126,201,FAMILY_CODE['d_ring'],n,net,task,6)
    sign=1 if rng.random()<.5 else -1;u=rng.random(n)
    flags=np.zeros(n,dtype=np.int32);flags[np.argsort(rng.random(n))[:round(.6*n)]]=1
    means=np.where(flags,.5,.5+sign*.2);sds=np.where(flags,.035*ratio,.035)
    lo=ndtr(-means/sds);hi=ndtr((1-means)/sds)
    return means+sds*ndtri(lo+u*(hi-lo)),flags,sign

def inputs(n,net,task):
    f=FAMILY_CODE['d_ring'];g=graph('d_ring',n,net)
    roster=sample_observation_lists(g,5,random_stream(20261125,221,f,n,net,task))
    first=make_clock_tape(n,(0,20),random_stream(20261125,301,f,n,net,task))
    continuation=make_clock_tape(n,(20,80),random_stream(20261125,302,f,n,net,task))
    return g,roster,first+continuation

def job(n,net):
    folder=ROOT/'data/transition_probe_blocks';folder.mkdir(exist_ok=True)
    path=folder/f'ring_N{n}_{net:02d}.csv.gz';cache=path.with_suffix('.npz')
    if path.exists() and cache.exists():return dict(n=n,network=net,resumed=True)
    start=time.monotonic();g=graph('d_ring',n,net);rows=[]
    curves=np.zeros((9,2,len(POINTS),len(METRICS)))
    for task in range(20):
        f=FAMILY_CODE['d_ring'];roster=sample_observation_lists(g,5,random_stream(20261125,221,f,n,net,task))
        tape=make_clock_tape(n,(0,20),random_stream(20261125,301,f,n,net,task))+make_clock_tape(n,(20,80),random_stream(20261125,302,f,n,net,task))
        for ri,ratio in enumerate(RATIOS):
            x,flags,sign=draw(n,ratio,net,task);m0=x.mean();mse0=(m0-.5)**2
            for gi,gamma in enumerate([0,2]):
                st,count,expo,weight,diag,tags,budgets=run_probe(g,x,roster,tape,flags,POINTS,gamma)
                means=st.mean(axis=1);mse=(means-.5)**2;var=st.var(axis=1)
                values=np.stack([means,mse,var,*[(abs(means-.5)<=ep)&(np.sqrt(var)<=ep) for ep in [.01,.02,.04]],
                    tags,budgets[:,0],budgets[:,1],mse-mse0-budgets.sum(axis=1),sign*(means-.5)],axis=1)
                curves[ri,gi]+=values/20
                for T in [20,40,80]:
                    idx=int(2*T)
                    row=dict(cohort='transition_probe10',profile='d_ring',n=n,network_id=net,task_id=task,
                        ratio=ratio,gamma=gamma,time=T,bias_sign=sign,initial_mean=m0,mse0=mse0)
                    row.update(zip(METRICS,values[idx]));row['delta_mse']=float(mse[idx]-mse0)
                    rows.append(row)
    temp=path.with_suffix('.partial');pd.DataFrame(rows).to_csv(temp,index=False,compression={'method':'gzip','mtime':0});temp.replace(path)
    np.savez_compressed(cache,curves=curves)
    return dict(n=n,network=net,rows=len(rows),seconds=round(time.monotonic()-start,3))

def validate():
    cases=[]
    for n in [300,1000,2000]:
        g,roster,tape=inputs(n,0,0)
        for gamma in [0,2]:
            x,flags,_=draw(n,1.8,0,0)
            a=run(g,x,roster,tape,np.array([0.,20.,40.,80.]),gamma=gamma)
            b=run_probe(g,x,roster,tape,flags,np.array([0.,20.,40.,80.]),gamma)
            assert np.array_equal(a[0],b[0]) and np.array_equal(a[1],b[1]) and np.array_equal(a[2],b[2])
            cases.append(dict(n=n,gamma=gamma,max_state_error=0,counts_identical=True,exposure_identical=True))
    (ROOT/'data/transition_probe_validation.json').write_text(json.dumps(dict(status='passed',cases=cases),indent=2)+'\n')

def main():
    manifest=ROOT/'data/transition_probe_manifest.json'
    if manifest.exists():assert json.loads(manifest.read_text())==DESIGN
    else:manifest.write_text(json.dumps(DESIGN,indent=2)+'\n')
    start=time.monotonic();compile_probe();validate()
    with ProcessPoolExecutor(max_workers=6) as pool:
        jobs=[pool.submit(job,n,i) for n in [300,1000,2000] for i in range(10)]
        for i,f in enumerate(as_completed(jobs),1):print(json.dumps(dict(completed=i,total=30,**f.result())),flush=True)
    d=pd.concat([pd.read_csv(p) for p in sorted((ROOT/'data/transition_probe_blocks').glob('*.csv.gz'))],ignore_index=True)
    assert len(d)==32400
    old=pd.read_csv(ROOT/'data/noise30_terminal.csv.gz')
    old=old[(old.profile=='d_ring')&(old.informed==.6)&(old.network_id<10)&(old.noise_ratio.isin([1.4,2.]))]
    at20=d[(d.n==300)&(d.time==20)&d.ratio.isin([1.4,2.])]
    check=old.merge(at20,left_on=['network_id','task_id','noise_ratio','gamma'],right_on=['network_id','task_id','ratio','gamma'])
    error=float(abs(check.terminal_mean-check['mean']).max());assert len(check)==800 and error<1e-15
    d.to_csv(ROOT/'data/transition_probe_terminal.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    result=dict(status='passed',trajectories=10800,terminal_time_rows=len(d),reused_T20_prefixes=800,
        max_prefix_difference=error,seconds=time.monotonic()-start)
    (ROOT/'data/transition_probe_completion.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)

if __name__=='__main__':main()
