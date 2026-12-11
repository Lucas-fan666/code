"""Validated C++ adapter; the archived scientific model is kept unchanged."""
from pathlib import Path
import ctypes as ct
import subprocess
import numpy as np

HERE=Path(__file__).resolve().parent
_LIB=None

def compile_kernel():
    source=HERE/'event_kernel.cpp'; target=HERE/'event_kernel.so'
    if not target.exists() or source.stat().st_mtime>target.stat().st_mtime:
        subprocess.run(['g++','-O3','-std=c++17','-shared','-fPIC',str(source),'-o',str(target)],check=True)
    return target

def run(graph, initial, rosters, tape, checkpoints, *, eta=.5, gamma=2, beta=5, h=.1, mu=.25,
        k=2, mean_rule=False, edge_cdf=None):
    global _LIB
    if _LIB is None:
        _LIB=ct.CDLL(str(compile_kernel()))
        _LIB.advance.argtypes=[ct.c_int]*6+[ct.c_void_p]*7+[ct.c_double]*5+[ct.c_int]*2+[ct.c_void_p]*5
        _LIB.advance.restype=ct.c_int
    edges=np.asarray(graph.edges,dtype=np.int32).reshape(-1,2)
    faces=np.asarray(graph.faces,dtype=np.int32).reshape(-1,3)
    n=len(initial); nr=max(1,max(map(len,rosters)))
    roster=np.full((n,nr),-1,dtype=np.int32)
    for i,row in enumerate(rosters):roster[i,:len(row)]=row
    times=np.ascontiguousarray(np.concatenate([w.times for w in tape]),dtype=np.float64)
    marks=np.ascontiguousarray(np.concatenate([w.marks for w in tape]),dtype=np.float64)
    points=np.ascontiguousarray(checkpoints,dtype=np.float64)
    x0=np.ascontiguousarray(initial,dtype=np.float64)
    states=np.empty((len(points),n),dtype=np.float64)
    counts=np.zeros((len(points),2),dtype=np.int64)
    exposure=np.zeros(n,dtype=np.int64)
    tag_mean=np.zeros(1,dtype=np.float64)
    cdf=None if edge_cdf is None else np.ascontiguousarray(edge_cdf,dtype=np.float64)
    ptr=lambda v:None if v is None else v.ctypes.data
    code=_LIB.advance(n,len(edges),len(faces),nr,len(times),len(points),
                      *[ptr(v) for v in (edges,faces,roster,times,marks,points,x0)],
                      eta,gamma,beta,h,mu,k,int(mean_rule),
                      *[ptr(v) for v in (cdf,states,counts,exposure,tag_mean)])
    if code:raise RuntimeError(f'Event kernel returned {code}')
    if not np.all(np.isfinite(states)) or states.min()<x0.min()-1e-13 or states.max()>x0.max()+1e-13:
        raise RuntimeError('Convex-hull invariant failed')
    if exposure.sum()!=2*counts[-1,0]+3*counts[-1,1]:raise RuntimeError('Participation count mismatch')
    return states,counts,exposure,float(tag_mean[0])

def exposure_projection(graph,eta):
    """Pair-only rates matching the mixed model's expected exposure at every node.

    Each face of rate lambda2 is replaced by its three edges, each of rate lambda2/2.
    This matches marginal participation rates, not realized event counts or joint events.
    """
    n=graph.n_nodes; ne=len(graph.edges); nf=len(graph.faces)
    effective_eta=eta if nf else 0
    weights=np.full(ne,(1-effective_eta)*n/(2*ne))
    index={tuple(edge):j for j,edge in enumerate(graph.edges)}
    if nf:
        rate=effective_eta*n/(6*nf)
        for a,b,c in graph.faces:
            for edge in ((a,b),(a,c),(b,c)):weights[index[tuple(sorted(edge))]]+=rate
    mixed=(1-effective_eta)*n/(2*ne)*np.asarray(graph.degree,dtype=float)
    if nf:mixed+=effective_eta*n/(3*nf)*np.asarray(list(map(len,graph.faces_of)))
    projected=np.zeros(n)
    for edge,w in zip(graph.edges,weights):projected[list(edge)]+=w
    err=float(np.max(abs(mixed-projected)))
    if err>1e-12 or not np.isclose(weights.sum(),n/2):raise RuntimeError('Exposure projection mismatch')
    cdf=np.cumsum(weights)/weights.sum();cdf[-1]=1
    return cdf,mixed,err
