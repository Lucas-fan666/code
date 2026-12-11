"""Passive checkpoint tags and risk-budget diagnostics; opinions are unchanged."""
from pathlib import Path
import ctypes as ct
import subprocess
import numpy as np
from diagnostic_engine import compile_diagnostic

HERE=Path(__file__).resolve().parent
_LIB=None

def compile_probe():
    compile_diagnostic()
    text=(HERE/'event_kernel_diagnostic.cpp').read_text()
    text=text.replace('int advance_with_reference_log(', 'int advance_probe(')
    text=text.replace('long long* diagnostics) {','long long* diagnostics, double* tag_curve, double* risk_curve) {')
    text=text.replace('int cursor=1; long long pairs=0, triads=0;',
        'double global_mean=0; for(int i=0;i<n;++i) global_mean+=x[i]/n;\n'
        '    double drift_budget=0, jump_budget=0;\n'
        '    tag_curve[0]=0; for(int i=0;i<n;++i) tag_curve[0]+=tag[i]/n;\n'
        '    int cursor=1; long long pairs=0, triads=0;')
    checkpoint='counts[2*cursor]=pairs; counts[2*cursor+1]=triads; ++cursor;'
    assert text.count(checkpoint)==2
    text=text.replace(checkpoint,
        'counts[2*cursor]=pairs; counts[2*cursor+1]=triads;\n'
        '            tag_curve[cursor]=0; for(int z=0;z<n;++z) tag_curve[cursor]+=tag[z]/n;\n'
        '            risk_curve[2*cursor]=drift_budget; risk_curve[2*cursor+1]=jump_budget; ++cursor;')
    anchor='target=old[selected]; tag_target=old_tag[selected];'
    assert text.count(anchor)==1
    text=text.replace(anchor,'''double group_mean=0; for(int r=0;r<size;++r) group_mean+=old[r]/size;
            double expected_dm=0, expected_dm2=0;
            for(int r=0;r<size;++r) {
                double probability=(score[r]-(r ? score[r-1] : 0))/total;
                double dm=mu*size/n*(old[r]-group_mean);
                expected_dm+=probability*dm; expected_dm2+=probability*dm*dm;
            }
            drift_budget+=2*(global_mean-.5)*expected_dm;
            jump_budget+=expected_dm2;
            '''+anchor)
    update='for(int s=0;s<size;++s) { x[nodes[s]]=old[s]+mu*(target-old[s]); tag[nodes[s]]=old_tag[s]+mu*(tag_target-old_tag[s]); }'
    assert text.count(update)==1
    text=text.replace(update,update+'\n        for(int s=0;s<size;++s) global_mean+=(x[nodes[s]]-old[s])/n;')
    source=HERE/'event_kernel_probe.cpp';target=HERE/'event_kernel_probe.so'
    if not source.exists() or source.read_text()!=text:source.write_text(text)
    if not target.exists() or source.stat().st_mtime>target.stat().st_mtime:
        subprocess.run(['g++','-O3','-std=c++17','-shared','-fPIC',str(source),'-o',str(target)],check=True)
    return target

def run_probe(graph,initial,rosters,tape,informed,checkpoints,gamma):
    global _LIB
    if _LIB is None:
        _LIB=ct.CDLL(str(compile_probe()))
        _LIB.advance_probe.argtypes=[ct.c_int]*6+[ct.c_void_p]*7+[ct.c_double]*5+[ct.c_int]*2+[ct.c_void_p]*9
        _LIB.advance_probe.restype=ct.c_int
    edges=np.asarray(graph.edges,dtype=np.int32).reshape(-1,2)
    faces=np.asarray(graph.faces,dtype=np.int32).reshape(-1,3)
    n=len(initial);nr=max(1,max(map(len,rosters)));roster=np.full((n,nr),-1,dtype=np.int32)
    for i,v in enumerate(rosters):roster[i,:len(v)]=v
    times=np.ascontiguousarray(np.concatenate([v.times for v in tape]),dtype=np.float64)
    marks=np.ascontiguousarray(np.concatenate([v.marks for v in tape]),dtype=np.float64)
    points=np.ascontiguousarray(checkpoints,dtype=np.float64);x0=np.ascontiguousarray(initial,dtype=np.float64)
    flags=np.ascontiguousarray(informed,dtype=np.int32)
    states=np.empty((len(points),n));counts=np.zeros((len(points),2),dtype=np.int64)
    exposure=np.zeros(n,dtype=np.int64);tag_mean=np.zeros(1);diagnostics=np.zeros(16,dtype=np.int64)
    tags=np.zeros(len(points));budgets=np.zeros((len(points),2))
    ptr=lambda v:None if v is None else v.ctypes.data
    status=_LIB.advance_probe(n,len(edges),len(faces),nr,len(times),len(points),
        *[ptr(v) for v in (edges,faces,roster,times,marks,points,x0)],.5,gamma,5.,.1,.25,2,0,
        *[ptr(v) for v in (None,states,counts,exposure,tag_mean,flags,diagnostics,tags,budgets)])
    if status:raise RuntimeError(status)
    assert exposure.sum()==2*counts[-1,0]+3*counts[-1,1]
    assert abs(tags[-1]-tag_mean[0])<1e-14
    return states,counts,exposure,float(tag_mean[0]),diagnostics,tags,budgets
