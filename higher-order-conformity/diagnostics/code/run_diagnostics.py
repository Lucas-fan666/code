"""Report-driven follow-up; opinion updates and random-input identities preserved."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
import argparse,ctypes as ct,sys,subprocess,json,hashlib,time
import numpy as np
import pandas as pd
from scipy.special import ndtr,ndtri
ROOT=Path(__file__).resolve().parents[1];SRC=None;LIB=None
RATIOS=np.array([1.4,1.5,1.6,1.7,1.8,1.9,2.,2.1,2.2,4.])
SCHEMES=['P*','M0','M2']
POINTS=np.unique(np.round(np.r_[np.arange(0,10.001,.1),np.arange(10.5,20.001,.5),40.,80.],8))
METRICS=['mean','mse','node_variance','biased_weight','informed_residual','biased_residual',
 'drift_budget','jump_budget','range_bound_budget','between_risk_change','cross_informed_change',
 'cross_biased_change','within_risk_change','informed_variance','biased_variance',
 'pair_events','pair_biased_references','pair_biased_opportunities','pair_opportunities',
 'face_events','face_biased_references','face_biased_opportunities','face_opportunities']

def initialize(source):
 global SRC
 SRC=Path(source).resolve();sys.path.insert(0,str(SRC/'code'))
 import experiments

def compile_kernel():
 text=(ROOT/'code/event_kernel_base.cpp').read_text()
 text=text.replace('int advance_focused(','int advance_report(')
 text=text.replace('double* risk_curve) {','double* risk_curve, long long* reference_curve) {')
 text=text.replace('auto snapshot=[&](int row) {','std::vector<long long> reference_counts(8,0);\n    auto snapshot=[&](int row) {\n        for(int a=0;a<8;++a)reference_curve[8*row+a]=reference_counts[a];')
 text=text.replace('double drift=0,jump=0;','double drift=0,jump=0,range_budget=0;')
 text=text.replace('risk_curve[2*cursor]=drift; risk_curve[2*cursor+1]=jump;',
  'risk_curve[3*cursor]=drift; risk_curve[3*cursor+1]=jump; risk_curve[3*cursor+2]=range_budget;')
 anchor='drift+=2*(global_mean-.5)*ed;jump+=ed2;'
 assert text.count(anchor)==1
 text=text.replace(anchor,anchor+'''
            double range=*std::max_element(old,old+size)-*std::min_element(old,old+size);
            range_budget+=mu*mu*(size-1)*(size-1)/(n*double(n))*range*range;
            int rb=size==2 ? 0 : 4;
            ++reference_counts[rb];
            if(labels[nodes[selected]]>.5)++reference_counts[rb+1];
            for(int a=0;a<size;++a) {
                if(labels[nodes[a]]>.5)++reference_counts[rb+2];
                ++reference_counts[rb+3];
            }
''')
 source=ROOT/'code/event_kernel_report.cpp';target=ROOT/'code/event_kernel_report.so';source.write_text(text)
 subprocess.run(['g++','-O3','-std=c++17','-shared','-fPIC',str(source),'-o',str(target)],check=True)
 return hashlib.sha256((SRC/'code/event_kernel.cpp').read_bytes()).hexdigest()

def run(g,x,rosters,tape,labels,scheme,points):
 global LIB
 if LIB is None:
  LIB=ct.CDLL(str(ROOT/'code/event_kernel_report.so'))
  LIB.advance_report.argtypes=[ct.c_int]*6+[ct.c_void_p]*7+[ct.c_double]*5+[ct.c_int]*2+[ct.c_void_p]*9
  LIB.advance_report.restype=ct.c_int
 from revision_engine import exposure_projection
 edges=np.array(g.edges,dtype=np.int32).reshape(-1,2);faces=np.array(g.faces,dtype=np.int32).reshape(-1,3)
 nr=max(1,max(map(len,rosters)));rr=np.full((len(x),nr),-1,dtype=np.int32)
 for i,v in enumerate(rosters):rr[i,:len(v)]=v
 tt=np.ascontiguousarray(np.concatenate([v.times for v in tape]),dtype=np.float64)
 mm=np.ascontiguousarray(np.concatenate([v.marks for v in tape]),dtype=np.float64)
 st=np.empty((len(points),len(x)));counts=np.zeros((len(points),2),dtype=np.int64)
 exposure=np.zeros(len(x),dtype=np.int64);tag=np.zeros(1);lc=np.zeros((len(points),3));risk=np.zeros((len(points),3));refs=np.zeros((len(points),8),dtype=np.int64)
 cdf=np.ascontiguousarray(exposure_projection(g,.5)[0]) if scheme=='P*' else None
 ptr=lambda a:None if a is None else a.ctypes.data
 result=LIB.advance_report(len(x),len(edges),len(faces),nr,len(tt),len(points),
  *[ptr(a) for a in (edges,faces,rr,tt,mm,points,x)],0. if scheme=='P*' else .5,2. if scheme=='M2' else 0.,5.,.1,.25,2,0,
  *[ptr(a) for a in (cdf,st,counts,exposure,tag,labels,lc,risk,refs)])
 assert result==0 and exposure.sum()==2*counts[-1,0]+3*counts[-1,1]
 assert np.max(risk[:,1]-risk[:,2])<1e-12
 assert np.array_equal(refs[-1,[0,4]],counts[-1])
 return st,counts,exposure,lc,risk,refs,cdf

def draw(f,n,task,net,ratio):
 from experiments import random_stream,FAMILY_CODE
 rng=random_stream(20261126,201,FAMILY_CODE[f],n,net,task,6)
 sign=1 if rng.random()<.5 else -1;u=rng.random(n);flags=np.zeros(n,dtype=bool)
 flags[np.argsort(rng.random(n))[:round(.6*n)]]=True
 centers=np.where(flags,.5,.5+sign*.2);sd=np.where(flags,.035*ratio,.035)
 x=np.ascontiguousarray(centers+sd*ndtri(ndtr(-centers/sd)+u*(ndtr((1-centers)/sd)-ndtr(-centers/sd))))
 eps=x-centers;labels=np.ascontiguousarray(np.stack([~flags,eps*flags,eps*(~flags)]),dtype=np.float64)
 return x,labels,sign,flags

def initial_rates(g,x,rosters,cdf,scheme):
 d=np.array([np.mean(sorted(abs(x[list(v)]-x[i]))[:min(2,len(v))]) if len(v) else 0 for i,v in enumerate(rosters)])
 drift=jump=0.
 for nodes in [np.asarray(g.edges),np.asarray(g.faces)]:
  if not len(nodes):continue
  k=nodes.shape[1]
  if k==3 and scheme=='P*':continue
  val=x[nodes];score=-5*d[nodes]
  if k==3 and scheme=='M2':score+=2*(np.maximum(0,1-abs(val[:,:,None]-val[:,None,:])/.1).sum(axis=2)-1)
  probs=np.exp(score-score.max(axis=1,keepdims=True));probs/=probs.sum(axis=1,keepdims=True)
  dm=.25*k/len(x)*(val-val.mean(axis=1,keepdims=True))
  rate=np.diff(np.r_[0,cdf])*len(x)/2 if scheme=='P*' else np.full(len(nodes),.5*len(x)/(k*len(nodes)))
  drift+=np.sum(rate*np.sum(probs*dm,axis=1));jump+=np.sum(rate*np.sum(probs*dm**2,axis=1))
 return -2*(x.mean()-.5)*drift-jump

def job(f,net):
 from experiments import graph,random_stream,FAMILY_CODE
 from crowd_sim.dynamics import sample_observation_lists,make_clock_tape
 from revision_engine import run as original_run
 contact=f in ['high_school','hospital'];n={'high_school':327,'hospital':75}.get(f,300)
 seed_net=0 if contact else net;g=graph(f,n,seed_net);points=np.array([0.,20.]) if contact else POINTS
 file=ROOT/'blocks'/f'{f}_{net:02d}.npz';endpoint=ROOT/'blocks'/f'{f}_{net:02d}.csv.gz'
 if file.exists() and endpoint.exists():return dict(profile=f,block=net,resumed=True)
 started=time.monotonic();curves=np.zeros((len(RATIOS),3,len(points),len(METRICS)));rows=[];checks=[];rate_rows=[]
 for ti in range(20):
  task=20*net+ti if contact else ti
  rr=sample_observation_lists(g,5,random_stream(20261125,221,FAMILY_CODE[f],n,seed_net,task))
  tape=make_clock_tape(n,(0,20),random_stream(20261125,301,FAMILY_CODE[f],n,seed_net,task))
  if not contact:tape+=make_clock_tape(n,(20,80),random_stream(20261125,302,FAMILY_CODE[f],n,seed_net,task))
  for ri,ratio in enumerate(RATIOS):
   x,labels,sign,flags=draw(f,n,task,seed_net,ratio);m0=x.mean();w0=labels[0].mean();ui0=labels[1].mean();ub0=labels[2].mean()
   for si,scheme in enumerate(SCHEMES):
    st,count,expo,lc,risk,refs,cdf=run(g,x,rr,tape,labels,scheme,points)
    means=st.mean(axis=1);mse=(means-.5)**2;wb=lc[:,0];ui=lc[:,1];ub=lc[:,2]
    between=.04*(wb**2-w0**2);cross_i=.4*sign*(wb*ui-w0*ui0);cross_b=.4*sign*(wb*ub-w0*ub0)
    within=(ui+ub)**2-(ui0+ub0)**2
    assert np.max(abs(means-.5-(sign*.2*wb+ui+ub)))<3e-14
    assert np.max(abs(mse-(m0-.5)**2-between-cross_i-cross_b-within))<3e-14
    values=np.stack([means,mse,st.var(axis=1),wb,ui,ub,risk[:,0],risk[:,1],risk[:,2],between,cross_i,cross_b,within,st[:,flags].var(axis=1),st[:,~flags].var(axis=1),*refs.T],axis=1)
    curves[ri,si]+=values/20
    rate=initial_rates(g,x,rr,cdf,scheme)
    rate_rows.append(dict(profile=f,network_id=seed_net,task_id=task,noise_ratio=ratio,scheme=scheme,mse0=(m0-.5)**2,initial_gain_rate=rate))
    times=[20] if contact else [20,40,80]
    if not contact and scheme=='M2' and ratio==1.8:times=[0,1,2,5,10,20,40,80]
    for t in times:
     j=int(np.flatnonzero(points==t)[0]);row=dict(profile=f,n=n,network_id=seed_net,task_id=task,noise_ratio=ratio,scheme=scheme,time=t,bias_sign=sign,mse0=(m0-.5)**2,biased_share=w0)
     row.update(zip(METRICS,values[j]));rows.append(row)
    if net==0 and ti==0 and ratio==1.8:
     original=original_run(g,x,rr,tape,points,eta=0. if scheme=='P*' else .5,gamma=2 if scheme=='M2' else 0,edge_cdf=cdf)
     assert np.array_equal(st,original[0]) and np.array_equal(count,original[1]) and np.array_equal(expo,original[2])
     checks.append(dict(profile=f,scheme=scheme,max_state_error=0,event_counts_identical=True,exposures_identical=True))
 np.savez_compressed(file,curves=curves,points=points)
 pd.DataFrame(rows).to_csv(endpoint,index=False,compression='gzip')
 pd.DataFrame(rate_rows).to_csv(ROOT/'blocks'/f'{f}_{net:02d}_initial.csv.gz',index=False,compression='gzip')
 return dict(profile=f,block=net,seconds=round(time.monotonic()-started,2),checks=checks)

def main():
 p=argparse.ArgumentParser();p.add_argument('--source-root',required=True);p.add_argument('--workers',type=int,default=4);a=p.parse_args();initialize(a.source_root)
 (ROOT/'blocks').mkdir(exist_ok=True);(ROOT/'data').mkdir(exist_ok=True);h=compile_kernel()
 design=dict(date='2026-12-11',cohort='report_followup30_and_contacts240',synthetic_profiles=['d_ring','b_degree7'],synthetic_n=300,synthetic_networks=30,tasks_per_network=20,
  synthetic_T=80,contact_profiles=['high_school','hospital'],contact_n=[327,75],contact_tasks=240,contact_T=20,
  ratios=RATIOS.tolist(),schemes=SCHEMES,informed=.6,bias=.2,theta=.5,checkpoints=POINTS.tolist(),
  seeds=[20261125,20261126],trajectories=30*20*10*3*2+240*10*3*2,source_kernel_sha256=h,
  design='Frozen before this follow-up. Fine boundary grid plus r=4 for the requested within-group cross-term split.',
  replication='Synthetic: network blocks. Empirical contacts: individual paired tasks on each fixed topology.',
  extension='Original first-20 tape and independent stream302 continuation; no change to opinion update or original identities.')
 dest=ROOT/'design.json'
 if dest.exists():assert json.loads(dest.read_text())==design
 else:dest.write_text(json.dumps(design,indent=2)+'\n')
 results=[];jobs=[(f,i) for f in design['synthetic_profiles'] for i in range(30)]+[(f,i) for f in design['contact_profiles'] for i in range(12)]
 with ProcessPoolExecutor(max_workers=a.workers,initializer=initialize,initargs=(a.source_root,)) as pool:
  futures=[pool.submit(job,f,n) for f,n in jobs]
  for i,future in enumerate(as_completed(futures),1):
   row=future.result();results.append(row);print(json.dumps(dict(completed=i,total=len(jobs),**row)),flush=True)
 pd.concat([pd.read_csv(v) for v in sorted((ROOT/'blocks').glob('*[0-9].csv.gz'))]).to_csv(ROOT/'data/tasks.csv.gz',index=False,compression='gzip')
 pd.concat([pd.read_csv(v) for v in sorted((ROOT/'blocks').glob('*_initial.csv.gz'))]).to_csv(ROOT/'data/initial_rates.csv.gz',index=False,compression='gzip')
 validation_path=ROOT/'validation.json'
 previous=json.loads(validation_path.read_text()).get('checks',[]) if validation_path.exists() else []
 checks={(v['profile'],v['scheme']):v for v in previous+[v for r in results for v in r.get('checks',[])]}
 validation_path.write_text(json.dumps(dict(status='passed',checks=list(checks.values())),indent=2)+'\n')

if __name__=='__main__':main()
