"""Restartable network-block parallel runner, fixed design, one long table per block."""
from pathlib import Path
from dataclasses import asdict,replace
from concurrent.futures import ProcessPoolExecutor,as_completed
import argparse,csv,hashlib,json,os,time
import numpy as np
from scipy.ndimage import gaussian_filter1d
from experiments import (HERE,Condition,FAMILY_CODE,manifest,graph,initial,random_stream)
from crowd_sim.dynamics import sample_observation_lists,make_clock_tape
from engine import run,exposure_projection,compile_kernel

ROOT=HERE.parent
CHECKPOINTS=np.arange(0,20.01,.5)

def clusters(states,sigma):
    nt,n=states.shape;bins=500
    indexes=np.minimum((states*bins).astype(int),bins-1)
    histogram=np.bincount((indexes+np.arange(nt)[:,None]*bins).ravel(),minlength=nt*bins).reshape(nt,bins)
    density=gaussian_filter1d(histogram.astype(float),12.5,axis=1,mode='reflect')/(n/bins)
    active=density>1.25/(2*np.sqrt(3)*sigma)
    cluster_count=[]
    for counts,mask in zip(histogram,active):
        endpoints=np.flatnonzero(np.diff(np.r_[False,mask,False])).reshape(-1,2)
        prefix=np.r_[0,np.cumsum(counts)]
        cluster_count.append(int(np.sum(prefix[endpoints[:,1]]-prefix[endpoints[:,0]]>=.10*n)))
    count=np.asarray(cluster_count)
    return count

def run_job(job,design):
    stage,family,n,net,tasks=(job[k] for k in ['stage','family','n','network_id','tasks'])
    folder=ROOT/'results'/design['scope']/stage
    folder.mkdir(exist_ok=True,parents=True)
    target=folder/f'{family}_N{n}_network{net:03d}.csv'
    receipt=target.with_suffix('.json')
    blob=json.dumps(design,sort_keys=True).encode();design_hash=hashlib.sha256(blob).hexdigest()
    if receipt.exists() and target.exists():
        saved=json.loads(receipt.read_text())
        if saved['manifest_sha256']==design_hash and saved['sha256']==hashlib.sha256(target.read_bytes()).hexdigest():
            return dict(job,rows=saved['rows'],resumed=True,seconds=0)
        raise RuntimeError(f'Checkpoint identity mismatch: {target}')
    start=time.monotonic();g=graph(family,n,net)
    conditions=[Condition(**{k:v for k,v in c.items() if k!='id'}) for c in design['stages'][stage]['conditions']]
    projections={e:exposure_projection(g,e) for e in set(c.eta for c in conditions)}
    rows=[];saved_states={}
    for task in range(tasks):
        rosters=sample_observation_lists(g,5,random_stream(20261125,221,FAMILY_CODE[family],n,net,task))
        tape=make_clock_tape(n,(0,20),random_stream(20261125,301,FAMILY_CODE[family],n,net,task))
        initials={}
        for c in conditions:
            key=(c.shape,c.weight,c.skew,c.informed,c.common_bias)
            if key not in initials:initials[key]=initial(c,n,family,net,task)
            x0,info=initials[key]
            cdf,exposure_rate,exposure_error=projections[c.eta]
            states,counts,exposure=run(g,x0,rosters,tape,CHECKPOINTS,
                eta=0 if c.rule=='projected_pair' else c.eta,gamma=c.gamma,beta=c.beta,h=c.h,mu=c.mu,
                mean_rule=c.rule=='mean',edge_cdf=cdf if c.rule=='projected_pair' else None)
            cluster_count=clusters(states,info['population_sd'])
            means=states.mean(axis=1);mt=float(means[-1]);m0=float(x0.mean());mode=info['mode'];theta=info['truth']
            multi=cluster_count>=2
            hit=np.flatnonzero(~multi)
            first_loss=float(CHECKPOINTS[hit[0]]) if len(hit) else 20.
            orientation=np.sign(mode-m0) if info['unique_mode'] and abs(mode-info['population_mean'])>1e-10 else 0.
            baseline=replace(c,gamma=0,h=.1).canonical().id if c.rule=='reference' else ''
            row=dict(stage=stage,family=family,n=n,network_id=net,task_id=task,condition_id=c.id,
                     support_baseline_id=baseline,**asdict(c),**info,initial_mean=m0,terminal_mean=mt,
                     displacement=mt-m0,directional_shift=float(orientation*(mt-m0)),
                     directional_defined=int(bool(info['unique_mode']) and abs(mode-info['population_mean'])>1e-10),
                     coexistence_time=float(.5*multi[1:].sum()),first_loss_time=first_loss,
                     first_loss_right_censored=int(not len(hit)),terminal_cluster_count=int(cluster_count[-1]),
                     initial_mode_mean_gap=abs(mode-info['population_mean']),
                     mse_mode=(mt-mode)**2,mse_mean=(mt-info['population_mean'])**2,mse_true=(mt-theta)**2,
                     delta_mse_mode=(mt-mode)**2-(m0-mode)**2,
                     delta_mse_mean=(mt-info['population_mean'])**2-(m0-info['population_mean'])**2,
                     delta_mse_true=(mt-theta)**2-(m0-theta)**2,
                     A0=(m0-theta)**2-(mode-theta)**2,
                     pair_events=int(counts[-1,0]),triad_events=int(counts[-1,1]),
                     realized_participations_per_node=float(exposure.mean()),
                     expected_exposure_cv=float(exposure_rate.std()/exposure_rate.mean()),
                     realized_exposure_cv=float(exposure.std()/exposure.mean()) if exposure.mean() else 0.,
                     exposure_matching_error=exposure_error,edges=len(g.edges),faces=len(g.faces),
                     face_coverage=float(np.mean([len(v)>0 for v in g.faces_of])),
                     mean_face_degree=3*len(g.faces)/n,mean_edge_degree=2*len(g.edges)/n)
            rows.append(row)
            if c.rule=='mean' and np.max(abs(means-m0))>5e-13:raise RuntimeError('Mean-control conservation failed')
            if net==0 and task==0 and c.shape in ['bimodal','skewed','asymmetric_bimodal'] and c.h==.1 and c.eta==.5 and c.beta==5 and c.mu==.25 and c.gamma in [0,2]:
                saved_states[c.id]=states
        # One output row per trajectory; no duplicated scoring-point trajectories.
    tmp=target.with_suffix('.tmp')
    with tmp.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    tmp.replace(target)
    if saved_states:
        np.savez_compressed(target.with_suffix('.npz'),times=CHECKPOINTS,**saved_states)
    result=dict(job,rows=len(rows),seconds=time.monotonic()-start,resumed=False)
    receipt.write_text(json.dumps(dict(**result,manifest_sha256=design_hash,
        sha256=hashlib.sha256(target.read_bytes()).hexdigest()),indent=2)+'\n')
    return result

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--screen',action='store_true')
    parser.add_argument('--stages',nargs='+',default=['phase','scale','distribution','information','families'])
    parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--limit-jobs',type=int)
    args=parser.parse_args()
    if not (ROOT/'results/engine_validation.json').exists():raise SystemExit('Run tests/test_engine.py first.')
    design=manifest(args.screen)
    path=ROOT/('manifest_screen.json' if args.screen else 'manifest.json')
    if json.loads(path.read_text())!=design:raise SystemExit('Frozen manifest mismatch; do not silently regenerate.')
    compile_kernel()
    jobs=[j for s in args.stages for j in design['stages'][s]['jobs']]
    if args.limit_jobs is not None:jobs=jobs[:args.limit_jobs]
    print(json.dumps(dict(scope=design['scope'],jobs=len(jobs),trajectories=sum(j['tasks']*len(design['stages'][j['stage']]['conditions']) for j in jobs),workers=args.workers)),flush=True)
    start=time.monotonic();completed=[]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures={pool.submit(run_job,j,design):j for j in jobs}
        for future in as_completed(futures):
            row=future.result();completed.append(row)
            print(json.dumps(dict(completed=len(completed),total_jobs=len(jobs),**row)),flush=True)
    report=dict(status='completed',scope=design['scope'],jobs=len(completed),rows=sum(r['rows'] for r in completed),
                elapsed_seconds=time.monotonic()-start,stages=args.stages)
    (ROOT/'results'/f'{design["scope"]}_completion.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report),flush=True)

if __name__=='__main__':main()
