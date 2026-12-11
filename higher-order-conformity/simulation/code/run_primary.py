"""Unified 30-network primary cohort. Archive inputs are immutable."""
from pathlib import Path
from dataclasses import replace
from concurrent.futures import ProcessPoolExecutor,as_completed
import json,sys,hashlib,time,argparse
import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter1d

HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;BASE=ROOT.parent
sys.path.insert(0,str(HERE))
from experiments import graph,initial,Condition,FAMILY_CODE,random_stream
from crowd_sim.dynamics import sample_observation_lists,make_clock_tape
from crowd_sim.initial_conditions import draw_initial,draw_matched_initial,shuffle_within_trades
from crowd_sim.network_d import build_network_D_matched
from revision_engine import run,exposure_projection,compile_kernel

SHAPES=['uniform','unimodal','bimodal','skewed','asymmetric_bimodal']
SCHEMES={'P':dict(eta=0,gamma=0,beta=5),
 'P*':dict(eta=.5,gamma=0,beta=5,projected=True),
 'M0':dict(eta=.5,gamma=0,beta=5),'M1':dict(eta=.5,gamma=1,beta=5),
 'M2':dict(eta=.5,gamma=2,beta=5),
 'Random':dict(eta=.5,gamma=0,beta=0),'SupportOnly':dict(eta=.5,gamma=2,beta=0),
 'Mean':dict(eta=.5,gamma=0,beta=0,mean_rule=True)}
TIMES=np.arange(0,20.01,.5);BW=[.02,.025,.03];THRESHOLDS=[1.,1.25,1.5]
SCHEMA={'date':'2026-12-08','n':300,'networks':30,'tasks':20,'duration':20,'step':.5,
        'model':dict(n_observe=5,k=2,beta=5,h=.1,mu=.25),'schemes':SCHEMES,
        'shapes':SHAPES,'seed':20261125,'matched_seed':20261126,
        'families':['d_ring','b_degree7'],'bandwidths':BW,'threshold_factors':THRESHOLDS,
        'density_bins':500,'sampling_keys':'20261207 scale-cohort keys, unchanged',
        'matching':'each face of rate lambda2 -> 3 pair events of rate lambda2/2',
        'intervals':'4000 network-block bootstrap draws; ratio of pooled means for relative effects'}

def histograms(states):
    nt,n=states.shape
    indexes=np.minimum(np.searchsorted(np.linspace(0,1,501),states,side='right')-1,499)
    return np.bincount((indexes+500*np.arange(nt)[:,None]).ravel(),minlength=nt*500).reshape(nt,500)

def smooth(hist,n,bw=.025):return gaussian_filter1d(hist.astype(float),bw*500,axis=1,mode='reflect')*500/n

def cluster_counts(hist,density,n,sigma=.12,factor=1.25):
    active=density>factor/(2*np.sqrt(3)*sigma);out=[]
    for counts,mask in zip(hist,active):
        endpoints=np.flatnonzero(np.diff(np.r_[False,mask,False])).reshape(-1,2)
        prefix=np.r_[0,np.cumsum(counts)]
        out.append(np.sum(prefix[endpoints[:,1]]-prefix[endpoints[:,0]]>=.10*n))
    return np.asarray(out,dtype=int)

def draw(shape,family,net,task):
    if shape in ['uniform','unimodal']:
        rng=random_stream(20261125,201,FAMILY_CODE[family],300,net,task,7+SHAPES.index(shape))
        x=draw_initial(300,shape,.12,rng)
        return x,dict(mode=.5 if shape=='unimodal' else np.nan,population_mean=.5,population_sd=.12,
                      unique_mode=int(shape=='unimodal'),truth=.5)
    x,info=initial(Condition(shape=shape),300,family,net,task)
    if not info['unique_mode']:info['mode']=np.nan
    return x,info

def main_job(family,net):
    out=ROOT/'data/primary_blocks';out.mkdir(exist_ok=True,parents=True)
    file=out/f'{family}_{net:02d}.csv.gz';meta=file.with_suffix('.json')
    fingerprint=hashlib.sha256(json.dumps(SCHEMA,sort_keys=True).encode()).hexdigest()
    if meta.exists() and file.exists():
        rec=json.loads(meta.read_text())
        if rec['design_sha256']!=fingerprint:raise RuntimeError('Primary manifest mismatch')
        return dict(family=family,network=net,resumed=True)
    g=graph(family,300,net);cdf,exposure,exposure_error=exposure_projection(g,.5)
    graph_info=dict(edges=len(g.edges),faces=len(g.faces),coverage=np.mean([len(f)>0 for f in g.faces_of]),
                    face_degree=3*len(g.faces)/300,edge_degree=2*len(g.edges)/300,
                    exposure_cv=exposure.std()/exposure.mean(),exposure_error=exposure_error)
    rows=[];curves=np.zeros((5,8,41,3));dens=np.zeros((3,8,41,500));example={}
    for task in range(20):
        roster=sample_observation_lists(g,5,random_stream(20261125,221,FAMILY_CODE[family],300,net,task))
        tape=make_clock_tape(300,(0,20),random_stream(20261125,301,FAMILY_CODE[family],300,net,task))
        for si,shape in enumerate(SHAPES):
            x0,info=draw(shape,family,net,task);m0=float(x0.mean());mode=info['mode']
            for ri,(scheme,params) in enumerate(SCHEMES.items()):
                kwargs={k:v for k,v in params.items() if k!='projected'}
                if params.get('projected'):kwargs.update(eta=0,edge_cdf=cdf)
                states,count,expo,high=run(g,x0,roster,tape,TIMES,**kwargs)
                hist=histograms(states);field=smooth(hist,300);clusters=cluster_counts(hist,field,300)
                means=states.mean(axis=1);multi=clusters>=2;L=float(.5*multi[1:].sum())
                gap=mode-info['population_mean'];direction=np.sign(mode-m0) if np.isfinite(gap) and abs(gap)>1e-10 else np.nan
                hit=np.flatnonzero(~multi);first=float(TIMES[hit[0]]) if len(hit) else 20.
                row=dict(cohort='primary30',profile=family,n=300,network_id=net,task_id=task,shape=shape,scheme=scheme,
                    **{k:v for k,v in params.items() if k not in ['projected','mean_rule']},h=.1,mu=.25,
                    mode=mode,initial_mean=m0,terminal_mean=float(means[-1]),population_mean=.5,
                    displacement=float(means[-1]-m0),directional_shift=float(direction*(means[-1]-m0)),
                    mode_mean_gap=float(abs(mode-m0)),coexistence_time=L,first_loss_time=first,
                    first_loss_right_censored=int(not len(hit)),high_weight=high,**graph_info,
                    pair_events=int(count[-1,0]),triad_events=int(count[-1,1]),
                    initial_mse_mean=(m0-.5)**2,initial_mse_mode=(m0-mode)**2,
                    delta_mse_mean=(means[-1]-.5)**2-(m0-.5)**2,
                    delta_mse_mode=(means[-1]-mode)**2-(m0-mode)**2)
                rows.append(row)
                curves[si,ri,:,0]+=multi/20;curves[si,ri,:,1]+=means/20
                curves[si,ri,:,2]+=np.array([np.sum(multi[1:k+1])*.5 for k in range(41)])/20
                if si>=2:dens[si-2,ri]+=field/20
                if net==0 and task==0 and shape=='bimodal' and scheme in ['P','P*','M0','M1','M2']:example[scheme]=states
                if shape=='bimodal' and scheme in ['M0','M2']:
                    for bw in BW:
                        f=field if bw==.025 else smooth(hist,300,bw)
                        for threshold in THRESHOLDS:
                            cc=cluster_counts(hist,f,300,factor=threshold)
                            rows.append(dict(cohort='sensitivity30',profile=family,n=300,network_id=net,task_id=task,
                                shape=shape,scheme=scheme,bandwidth=bw,threshold_factor=threshold,
                                coexistence_time=.5*np.sum(cc[1:]>=2)))
    pd.DataFrame(rows).to_csv(file,index=False,compression={'method':'gzip','mtime':0})
    np.savez_compressed(out/f'{family}_{net:02d}.npz',curves=curves,dens=dens.astype('float32'),**example)
    meta.write_text(json.dumps(dict(design_sha256=fingerprint,rows=len(rows),sha256=hashlib.sha256(file.read_bytes()).hexdigest()),indent=2)+'\n')
    return dict(family=family,network=net,rows=len(rows),resumed=False)

def matched_job(net):
    folder=ROOT/'data/matched_blocks';folder.mkdir(exist_ok=True,parents=True)
    path=folder/f'matched_{net:02d}.csv.gz'
    if path.exists():return dict(matched=net,resumed=True)
    pair=build_network_D_matched(300,random_stream(20261126,10,net));rows=[]
    for task in range(20):
        aligned=draw_matched_initial(300,pair.trades,.12,random_stream(20261126,20,net,task,4))
        shuffled=shuffle_within_trades(aligned,pair.trades,random_stream(20261126,21,net,task))
        roster=sample_observation_lists(pair.first,5,random_stream(20261126,22,net,task))
        tape=make_clock_tape(300,(0,20),random_stream(20261126,30,net,task))
        for layout,x0 in [('aligned',aligned),('shuffled',shuffled)]:
            for structure,g in [('A',pair.first),('B',pair.second)]:
                for gamma in [0,2]:
                    states,counts,expo,weight=run(g,x0,roster,tape,TIMES,gamma=gamma)
                    rows.append(dict(cohort='matched30',profile='d_matched',n=300,network_id=net,task_id=task,
                        shape='matched',scheme='M'+str(gamma),gamma=gamma,eta=.5,beta=5,h=.1,mu=.25,
                        layout=layout,structure=structure,high_weight=weight,initial_mean=x0.mean(),terminal_mean=states[-1].mean()))
    pd.DataFrame(rows).to_csv(path,index=False,compression={'method':'gzip','mtime':0})
    return dict(matched=net,rows=len(rows))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--workers',type=int,default=6);a=parser.parse_args()
    path=ROOT/'data/primary_manifest.json'
    if path.exists() and json.loads(path.read_text())!=SCHEMA:raise RuntimeError('Frozen manifest changed')
    if not path.exists():path.write_text(json.dumps(SCHEMA,indent=2)+'\n')
    compile_kernel();start=time.monotonic();jobs=[]
    with ProcessPoolExecutor(max_workers=a.workers) as pool:
        jobs=[pool.submit(main_job,family,net) for family in ['d_ring','b_degree7'] for net in range(30)]
        jobs += [pool.submit(matched_job,net) for net in range(30)]
        for i,future in enumerate(as_completed(jobs),1):print(json.dumps(dict(completed=i,total=len(jobs),**future.result())),flush=True)
    primary=pd.concat([pd.read_csv(p) for p in sorted((ROOT/'data/primary_blocks').glob('*.csv.gz'))],ignore_index=True)
    matched=pd.concat([pd.read_csv(p) for p in sorted((ROOT/'data/matched_blocks').glob('*.csv.gz'))],ignore_index=True)
    primary.to_csv(ROOT/'data/primary_terminal.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    matched.to_csv(ROOT/'data/matched_terminal.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    (ROOT/'data/primary_completion.json').write_text(json.dumps(dict(status='completed',primary_trajectories=int((primary.cohort=='primary30').sum()),
        matched_trajectories=len(matched),sensitivity_rows=int((primary.cohort=='sensitivity30').sum()),seconds=time.monotonic()-start),indent=2)+'\n')
    print('Unified cohort complete.',flush=True)

if __name__=='__main__':main()
