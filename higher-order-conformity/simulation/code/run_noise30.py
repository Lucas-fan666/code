"""Execute the revision plan's 30-network tightness cohort with passive diagnostics."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import json,time
import numpy as np
import pandas as pd
from run_noise import draw,RATIOS
from experiments import graph,random_stream,FAMILY_CODE
from crowd_sim.dynamics import sample_observation_lists,make_clock_tape
from revision_engine import run
from diagnostic_engine import run_diagnostic,compile_diagnostic
ROOT=Path(__file__).resolve().parents[1]

DESIGN=dict(date='2026-12-09',n=300,networks=30,tasks=20,informed=[.4,.6],noise_ratio=RATIOS,
 sigma_uninformed=.035,b=.2,theta=.5,gamma=[0,2],eta=.5,beta=5,h=.1,mu=.25,
 seeds=[20261125,20261126],diagnostics='fixed informed identity by event type, full and first two time units; passive influence weight',
 note='Prospective extension of noise12; networks 0-11 reuse exactly the original random inputs. No extra independent repeats claimed.')

def flags_for(q,family,net,task):
    rng=random_stream(20261126,201,FAMILY_CODE[family],300,net,task,6)
    rng.random();rng.random(300)
    flags=np.zeros(300,dtype=np.int32);flags[np.argsort(rng.random(300))[:round(q*300)]]=1
    return flags

def validate():
    rows=[]
    for family in ['d_ring','b_degree7']:
        g=graph(family,300,0)
        roster=sample_observation_lists(g,5,random_stream(20261125,221,FAMILY_CODE[family],300,0,0))
        tape=make_clock_tape(300,(0,20),random_stream(20261125,301,FAMILY_CODE[family],300,0,0))
        for q in [.4,.6]:
            for ratio in [.25,4.]:
                x,mode,info=draw(q,ratio,family,0,0);flags=flags_for(q,family,0,0)
                for gamma in [0,2]:
                    old=run(g,x,roster,tape,np.arange(41)*.5,gamma=gamma)
                    new=run_diagnostic(g,x,roster,tape,flags,np.arange(41)*.5,gamma=gamma)
                    assert np.array_equal(old[0],new[0]) and np.array_equal(old[1],new[1]) and np.array_equal(old[2],new[2])
                    rows.append(dict(profile=family,informed=q,noise_ratio=ratio,gamma=gamma,max_state_error=0.,counts_identical=True))
    (ROOT/'data/noise30_diagnostic_validation.json').write_text(json.dumps(dict(status='passed',cases=rows),indent=2)+'\n')

def job(family,net):
    start=time.monotonic();folder=ROOT/'data/noise30_blocks';folder.mkdir(exist_ok=True)
    file=folder/f'{family}_{net:02d}.csv.gz'
    if file.exists():return dict(profile=family,network=net,resumed=True)
    g=graph(family,300,net);rows=[]
    for task in range(20):
        roster=sample_observation_lists(g,5,random_stream(20261125,221,FAMILY_CODE[family],300,net,task))
        tape=make_clock_tape(300,(0,20),random_stream(20261125,301,FAMILY_CODE[family],300,net,task))
        for q in [.4,.6]:
            flags=flags_for(q,family,net,task)
            for ratio in RATIOS:
                x,mode,info=draw(q,ratio,family,net,task)
                for gamma in [0,2]:
                    st,count,exposure,influence,diag=run_diagnostic(g,x,roster,tape,flags,gamma=gamma)
                    mt=st[-1].mean();m0=x.mean()
                    row=dict(cohort='noise30',profile=family,n=300,network_id=net,task_id=task,
                        informed=q,common_bias=.2,noise_ratio=ratio,gamma=gamma,scheme='M'+str(gamma),
                        terminal_mean=float(mt),**info,mse0=float((m0-.5)**2),
                        delta_mse_true=float((mt-.5)**2-(m0-.5)**2),informed_influence=influence)
                    for window,offset in [('all',0),('early',8)]:
                        for layer,off in [('pair',0),('face',4)]:
                            for kind,j in [('ref_informed',0),('ref_uninformed',1),('opportunity_informed',2),('opportunity_uninformed',3)]:
                                row[f'{window}_{layer}_{kind}']=int(diag[offset+off+j])
                    rows.append(row)
    tmp=file.with_suffix('.partial');pd.DataFrame(rows).to_csv(tmp,index=False,compression={'method':'gzip','mtime':0});tmp.replace(file)
    return dict(profile=family,network=net,rows=len(rows),seconds=round(time.monotonic()-start,2))

def main():
    p=ROOT/'data/noise30_manifest.json'
    if p.exists() and json.loads(p.read_text())!=DESIGN:raise RuntimeError('Noise30 manifest changed')
    p.write_text(json.dumps(DESIGN,indent=2)+'\n');compile_diagnostic();validate()
    with ProcessPoolExecutor(max_workers=6) as pool:
        jobs=[pool.submit(job,f,n) for f in ['d_ring','b_degree7'] for n in range(30)]
        for i,f in enumerate(as_completed(jobs),1):print(json.dumps(dict(completed=i,**f.result())),flush=True)
    d=pd.concat([pd.read_csv(p) for p in sorted((ROOT/'data/noise30_blocks').glob('*.csv.gz'))],ignore_index=True)
    assert len(d)==43200 and d.groupby(['profile','informed','noise_ratio','gamma']).network_id.nunique().eq(30).all()
    old=pd.read_csv(ROOT/'data/noise_terminal.csv.gz')
    keys=['profile','network_id','task_id','informed','noise_ratio','gamma']
    compare=old.merge(d,on=keys,suffixes=('_old','_new'),validate='one_to_one')
    err=float(abs(compare.terminal_mean_old-compare.terminal_mean_new).max())
    assert len(compare)==17280 and err<1e-15
    d.to_csv(ROOT/'data/noise30_terminal.csv.gz',index=False,compression={'method':'gzip','mtime':0})
    result=dict(status='passed',trajectories=43200,replayed_noise12=17280,max_terminal_difference=err)
    (ROOT/'data/noise30_completion.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result),flush=True)

if __name__=='__main__':main()
