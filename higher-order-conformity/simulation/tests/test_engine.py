"""Meaningful equivalence tests against the original Python event simulator."""
from pathlib import Path
import json,sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'code'))
from experiments import graph,random_stream
from revision_engine import run,exposure_projection
from crowd_sim.dynamics import simulate,ModelParams,make_clock_tape,sample_observation_lists

records=[]
for family in ['d_ring','b_degree7']:
    g=graph(family,30,0)
    x=random_stream(20261125,8).uniform(.2,.8,30)
    roster=sample_observation_lists(g,5,random_stream(20261125,9))
    tape=make_clock_tape(30,(0,2),random_stream(20261125,10));check=np.arange(0,2.01,.5)
    for eta in [0,.5,1]:
        for gamma in [0,2,4]:
            base=simulate(g,x,roster,tape,tuple(check),ModelParams(),eta=eta,gamma=gamma)
            states,counts,exposure,weight=run(g,x,roster,tape,check,eta=eta,gamma=gamma)
            assert abs(weight-base.weights[x>.5].sum())<2e-13
            error=float(np.max(abs(states-base.states)))
            assert error<2e-13,(family,eta,gamma,error)
            np.testing.assert_array_equal(counts,base.event_counts)
            records.append(dict(family=family,eta=eta,gamma=gamma,max_state_error=error))
    cdf,rate,error=exposure_projection(g,.5)
    assert error<1e-12
    states,counts,exposure,weight=run(g,x,roster,tape,check,mean_rule=True)
    assert np.max(abs(states.mean(axis=1)-x.mean()))<2e-14
    if family=='d_ring':assert np.max(abs(rate-1))<1e-12
    # At eta=0, gamma cannot affect any state because all events are pairs.
    a=run(g,x,roster,tape,check,eta=0,gamma=0)[0]
    b=run(g,x,roster,tape,check,eta=0,gamma=4)[0]
    np.testing.assert_array_equal(a,b)
result={'status':'passed','trajectory_equivalence_cases':len(records),
        'max_state_error':max(r['max_state_error'] for r in records),
        'event_counts_equal':True,'mean_update_conserves_mean':True,
        'expected_node_exposure_matched':True,'eta_zero_support_effect_exactly_zero':True,'cases':records}
(Path(__file__).resolve().parents[1]/'results/engine_validation.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='cases'},indent=2))
