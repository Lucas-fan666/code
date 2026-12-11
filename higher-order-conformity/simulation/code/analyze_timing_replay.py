"""Same-input replay, descriptive timing; no new independent tasks."""
from pathlib import Path
import json,sqlite3
import numpy as np
import pandas as pd
from run_primary import graph,draw,SCHEMES,TIMES,histograms,smooth,cluster_counts
from experiments import FAMILY_CODE,random_stream
from crowd_sim.dynamics import sample_observation_lists,make_clock_tape
from revision_engine import run
from analyze_teacher_revision import append
from build_store import boot
ROOT=Path(__file__).resolve().parents[1]

def main():
 raw=pd.read_csv(ROOT/'data/primary_terminal.csv.gz');rows=[];worst=0.
 for pr in ['d_ring','b_degree7']:
  for net in range(30):
   g=graph(pr,300,net)
   for task in range(20):
    roster=sample_observation_lists(g,5,random_stream(20261125,221,FAMILY_CODE[pr],300,net,task))
    tape=make_clock_tape(300,(0,20),random_stream(20261125,301,FAMILY_CODE[pr],300,net,task))
    x,info=draw('asymmetric_bimodal',pr,net,task);direction=np.sign(info['mode']-x.mean())
    for scheme in ['M0','M2']:
     states,*_=run(g,x,roster,tape,TIMES,**SCHEMES[scheme]);means=states.mean(1)
     h=histograms(states);cc=cluster_counts(h,smooth(h,300),300);hits=np.flatnonzero(cc<2)
     hit=int(hits[0]) if len(hits) else len(TIMES)-1
     old=raw[(raw.cohort=='primary30')&(raw.profile==pr)&(raw.network_id==net)&(raw.task_id==task)&(raw['shape']=='asymmetric_bimodal')&(raw.scheme==scheme)].iloc[0]
     worst=max(worst,abs(means[-1]-old.terminal_mean))
     rows.append(dict(profile=pr,network_id=net,task_id=task,scheme=scheme,first_loss=TIMES[hit],censored=int(not len(hits)),
       before_loss=direction*(means[hit]-means[0]),after_loss=direction*(means[-1]-means[hit]),total=direction*(means[-1]-means[0]),
       initial_node_variance=states[0].var(),loss_node_variance=states[hit].var(),terminal_node_variance=states[-1].var()))
 frame=pd.DataFrame(rows);assert worst<1e-14
 assert np.allclose(frame.before_loss+frame.after_loss,frame.total,atol=1e-14)
 frame.to_csv(ROOT/'data/timing_replay_tasks.csv.gz',index=False)
 out=[]
 for (pr,scheme),g in frame.groupby(['profile','scheme']):
  u=g.groupby('network_id').mean(numeric_only=True)
  for metric in ['first_loss','censored','before_loss','after_loss','total','initial_node_variance','loss_node_variance','terminal_node_variance']:
   v,lo,hi=boot(u[metric]);out.append(dict(profile=pr,scheme=scheme,metric=metric,value=v,ci_low=lo,ci_high=hi))
 summary=pd.DataFrame(out);summary.to_csv(ROOT/'data/timing_replay_summary.csv',index=False)
 con=sqlite3.connect(ROOT/'data/analysis.sqlite');con.execute("DELETE FROM observations WHERE record_type IN ('timing_estimate','timing_task')");con.commit();con.close()
 append(summary.assign(record_type='timing_estimate',cohort='primary30_replay',n=300,shape='asymmetric_bimodal'))
 append(frame.melt(id_vars=['profile','network_id','task_id','scheme'],var_name='metric',value_name='value').assign(record_type='timing_task',cohort='primary30_replay',n=300,shape='asymmetric_bimodal'))
 (ROOT/'data/timing_replay_validation.json').write_text(json.dumps(dict(status='passed',trajectories=len(frame),max_terminal_difference=worst,new_independent_samples=0,interpretation='descriptive split at trajectory-specific first loss; not causal mediation'),indent=2)+'\n')
 print(summary.to_string(index=False))
if __name__=='__main__':main()
