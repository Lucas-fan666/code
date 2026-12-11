"""Scientific and traceability checks specific to the mentor revision."""
import hashlib,json,re
import numpy as np
import pandas as pd
from store import Store,ROOT

def main():
 checks={};s=Store()
 frozen=json.loads((ROOT/'data/teacher_revision_scientific_sources.json').read_text())
 for f in frozen['source_files']:assert hashlib.sha256((ROOT/f['path']).read_bytes()).hexdigest()==f['sha256']
 checks['original_scientific_core_hashes_unchanged']=len(frozen['source_files'])
 # An explicit event-level calculation, independently expanding all references.
 rng=np.random.default_rng(42);worst_cross=worst_risk=0.
 for _ in range(250):
  n=11;x=rng.random(n);g=np.array([0,1,2]);mu=rng.uniform(.01,.99);p=rng.dirichlet(np.ones(3));rate=rng.uniform(.01,1);theta=rng.random()
  vals=[];moments=[];m=x.mean()
  for r in range(3):
   y=x.copy();y[g]=(1-mu)*x[g]+mu*x[r];delta=y-x;dm=y.mean()-m
   vals.append(delta[0]*delta[1]);moments.append([(y.mean()-theta)**2-(m-theta)**2,dm,dm*dm])
  cross=rate*np.dot(p,vals);closed=rate*mu*mu*p[2]*(x[2]-x[0])*(x[2]-x[1]);worst_cross=max(worst_cross,abs(cross-closed))
  z=p@np.array(moments);worst_risk=max(worst_risk,abs(z[0]-(2*(m-theta)*z[1]+z[2])))
 assert worst_cross<1e-14 and worst_risk<1e-14
 checks['cross_jump_and_risk_identity_errors']=[worst_cross,worst_risk]
 probe=json.loads((ROOT/'data/transition_probe_completion.json').read_text());assert probe['trajectories']==10800 and probe['max_prefix_difference']==0
 vals=json.loads((ROOT/'data/transition_probe_validation.json').read_text())
 checks['probe_identity']=probe
 timing=json.loads((ROOT/'data/timing_replay_validation.json').read_text());assert timing['trajectories']==2400 and timing['new_independent_samples']==0 and timing['max_terminal_difference']<1e-14
 checks['same_input_timing_replay']=timing
 raw=pd.read_csv(ROOT/'data/transition_probe_terminal.csv.gz');assert len(raw)==32400
 assert raw.groupby(['n','gamma','ratio','time']).network_id.nunique().eq(10).all()
 assert raw.groupby(['n','gamma','ratio','time','network_id']).task_id.nunique().eq(20).all()
 q=pd.read_csv(ROOT/'data/transition_probe_summary.csv')
 assert (q[q.metric=='jump_budget'].ci_low>=0).all()
 residual=q[(q.metric=='dynkin_residual')&(q.time==80)&q.noise_ratio.isin([1.4,1.8,2.2])]
 assert (residual.ci_low<=0).all() and (residual.ci_high>=0).all();checks['representative_Dynkin_residual_intervals_cover_zero']=len(residual)
 d=pd.read_csv(ROOT/'data/minority_audit_summary.csv');d=d[(d.informed==.6)&(d.noise_ratio==4)&(d.gamma==2)]
 w=d[d.metric=='minority_weight'];assert (w.ci_low>.4).all() and (w.ci_high<.5).all()
 rev=d[d.metric=='weight_reversal'];assert rev.value.eq(0).all()
 checks['excess_influence_separated_from_majority_reversal']=True
 blocks=json.loads((ROOT/'manuscript/source/sections.json').read_text());si=json.loads((ROOT/'manuscript/source/si_sections.json').read_text())
 assert sum(b['kind']=='eq' for b in blocks)==15 and sum(b['kind']=='eq' for b in si)==4
 alltext=' '.join(b.get('text','')+' '+b.get('caption','') for b in blocks+si)
 for bad in ['A/ER-CC','AR(t)','度匹配随机','D 环形','B 度匹配']:assert bad not in alltext,bad
 assert '检出簇数记为 C(t)' in alltext
 assert '效应量均先在各网络内平均' in alltext
 assert sum(b.get('text','').startswith('主批次种子为') for b in blocks)==1
 checks['names_and_mathematical_C_symbol_consistent']=True
 first=[]
 for b in blocks:
  for token in re.findall(r'(?<!表 )(?<!表)S(\d{1,2})(?!\d)',b.get('text','')+' '+b.get('caption','')):
   n=int(token)
   if n not in first:first.append(n)
 assert first==list(range(1,14)),first
 checks['supplement_figure_first_use_order_excludes_table_numbers']=first
 captions=[b['caption'] for b in si if b['kind']=='table']
 assert all(c.startswith('表 S'+str(i+1)+'　') for i,c in enumerate(captions)),captions
 checks['supplement_table_numbers_independent']=len(captions)
 result=dict(status='passed',date='2026-12-10',checks=checks)
 (ROOT/'qa/teacher_revision_acceptance.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
