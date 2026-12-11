"""Replay every archived bimodal trajectory with the identical original inputs."""
from pathlib import Path
import sys,json
import numpy as np
import pandas as pd
HERE=Path(__file__).resolve().parent;ROOT=HERE.parent;BASE=ROOT.parent
sys.path.insert(0,str(HERE/'archived_model'))
from crowd_sim.config import DEFAULT_CONFIG_PATH,load_experiment
from crowd_sim.network_b import build_network_B
from crowd_sim.network_d import build_network_D
from crowd_sim.initial_conditions import draw_initial,SHAPES
from crowd_sim.common_utils import random_stream
from crowd_sim.dynamics import make_clock_tape,sample_observation_lists,simulate,ModelParams
from crowd_sim.metrics import detect_clusters
from revision_engine import run

def main():
    archive=pd.read_csv(ROOT/'data/archive/formal_terminal.csv')
    report=[]
    for profile in ['d_ring','b_degree7']:
        cfg=load_experiment(DEFAULT_CONFIG_PATH,None,profile,{})
        q=archive[(archive.profile==profile)&(archive.initial=='bimodal')&(archive.bandwidth==.025)&(archive.time==20)]
        maximum_mean=maximum_L=0.;cases=0;deltas={}
        for net in range(12):
            rng=random_stream(cfg.seed,10,net)
            g=build_network_D(cfg.n_nodes,rng) if cfg.network=='d' else build_network_B(cfg.n_nodes,cfg.resolved_p,rng,edge_mode=cfg.edge_mode)
            for task in range(20):
                x=draw_initial(300,'bimodal',.12,random_stream(cfg.seed,20,net,task,SHAPES.index('bimodal')))
                roster=sample_observation_lists(g,5,random_stream(cfg.seed,22,net,task))
                tape=make_clock_tape(300,(0,20),random_stream(cfg.seed,30,net,task))
                for eta,gamma in [(0,0),(.5,0),(.5,1),(.5,2)]:
                    states,count,expo,weight=run(g,x,roster,tape,np.arange(0,20.01,.5),eta=eta,gamma=gamma)
                    old=q[(q.network_id==net)&(q.task_id==task)&(q.eta==eta)&(q.gamma==gamma)].iloc[0]
                    L=.5*sum(len(detect_clusters(v,.025,.12))>=2 for v in states[1:])
                    maximum_mean=max(maximum_mean,abs(states[-1].mean()-old['mean']))
                    maximum_L=max(maximum_L,abs(L-old.coexistence_time));cases+=1
                    if eta==.5:deltas[net,task,gamma]=L
                    if net==0 and task==0 and eta==.5 and gamma==2:
                        python=simulate(g,x,roster,tape,tuple(np.arange(0,20.01,.5)),ModelParams(),eta=eta,gamma=gamma)
                        assert np.max(abs(states-python.states))<2e-13
                        assert abs(weight-python.weights[np.asarray(x)>.5].sum())<2e-13
        assert maximum_mean<2e-13 and maximum_L==0
        effect=np.mean([deltas[n,t,2]-deltas[n,t,0] for n in range(12) for t in range(20)])
        report.append(dict(profile=profile,replayed_trajectories=cases,max_terminal_mean_error=maximum_mean,
            max_L_error=maximum_L,archived_support_increment=float(effect),
            original_keys='graph=(seed,10,net), initial=(seed,20,net,task,shape), roster=(seed,22,net,task), tape=(seed,30,net,task)',
            new_keys='graph=(seed,101,family,N,net), initial=(seed,201,family,N,net,task,shape), roster=(seed,221,...), tape=(seed,301,...)'))
        print(json.dumps(report[-1]),flush=True)
    (ROOT/'data/archive_replay.json').write_text(json.dumps(dict(status='passed',reason='different graph/initial/clock streams and sample sizes; identical-input replay agrees',profiles=report),indent=2)+'\n')

if __name__=='__main__':main()
