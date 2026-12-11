"""Passive reference-source logging; event states remain bitwise identical.

The approved kernel is not edited. A separate diagnostic build adds counters
and propagates fixed informed labels as passive linear influence tags.
"""
from pathlib import Path
import ctypes as ct
import subprocess
import numpy as np

HERE=Path(__file__).resolve().parent
_LIB=None

def compile_diagnostic():
    original=(HERE/'event_kernel.cpp').read_text()
    text=original.replace('int advance(', 'int advance_with_reference_log(')
    text=text.replace('double* tag_mean) {','double* tag_mean, const int* informed, long long* diagnostics) {')
    text=text.replace('tag[i]=initial[i]>.5 ? 1.0 : 0.0;', 'tag[i]=double(informed[i]);')
    anchor='target=old[selected]; tag_target=old_tag[selected];'
    assert text.count(anchor)==1
    logging='''
            // Counts: whole/early(t<=2) x pairs/faces x selected/opportunity x informed/uninformed.
            // Informed labels remain fixed even when the member's opinion changes.
            for(int window=0; window<2; ++window) {
                if(window==1 && times[event]>2.0) continue;
                int base=window*8+(size==3 ? 4 : 0);
                ++diagnostics[base+(informed[nodes[selected]] ? 0 : 1)];
                for(int s=0;s<size;++s) ++diagnostics[base+2+(informed[nodes[s]] ? 0 : 1)];
            }
'''
    text=text.replace(anchor,anchor+logging)
    source=HERE/'event_kernel_diagnostic.cpp';target=HERE/'event_kernel_diagnostic.so'
    if not source.exists() or source.read_text()!=text:source.write_text(text)
    if not target.exists() or source.stat().st_mtime>target.stat().st_mtime:
        subprocess.run(['g++','-O3','-std=c++17','-shared','-fPIC',str(source),'-o',str(target)],check=True)
    return target

def run_diagnostic(graph,initial,rosters,tape,informed,checkpoints=(0.,20.),gamma=2):
    global _LIB
    if _LIB is None:
        _LIB=ct.CDLL(str(compile_diagnostic()))
        _LIB.advance_with_reference_log.argtypes=[ct.c_int]*6+[ct.c_void_p]*7+[ct.c_double]*5+[ct.c_int]*2+[ct.c_void_p]*7
        _LIB.advance_with_reference_log.restype=ct.c_int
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
    ptr=lambda v:None if v is None else v.ctypes.data
    status=_LIB.advance_with_reference_log(n,len(edges),len(faces),nr,len(times),len(points),
        *[ptr(v) for v in (edges,faces,roster,times,marks,points,x0)],.5,gamma,5.,.1,.25,2,0,
        *[ptr(v) for v in (None,states,counts,exposure,tag_mean,flags,diagnostics)])
    if status:raise RuntimeError(status)
    if exposure.sum()!=2*counts[-1,0]+3*counts[-1,1]:raise RuntimeError('Exposure mismatch')
    if diagnostics[0]+diagnostics[1]!=counts[-1,0] or diagnostics[4]+diagnostics[5]!=counts[-1,1]:
        raise RuntimeError('Reference count mismatch')
    return states,counts,exposure,float(tag_mean[0]),diagnostics
