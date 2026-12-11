"""Frozen, deduplicated experimental design. No five-dimensional Cartesian grid."""
from dataclasses import dataclass,asdict,replace
from pathlib import Path
import hashlib,json,sys
import numpy as np
from scipy.special import ndtr,ndtri
from scipy.stats import t as student_t

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'archived_model'))
from crowd_sim.common_utils import make_network,random_stream
from crowd_sim.network_b import build_network_B
from crowd_sim.network_d import build_network_D
from crowd_sim.initial_conditions import draw_initial,skewed_mode

GAMMAS=[0,.5,1,1.5,2,2.5,3,3.5,4]
RADII=[.05,.065,.08,.09,.10,.12,.145,.17,.20]
ETAS=[0,.25,.5,.75,1]
BETAS=[0,2,5,10,20]
MUS=[.1,.2,.25,.4,.6]
FAMILY_CODE={'d_ring':1,'b_degree7':2,'small_world':3,'scale_free':4,'sbm':5,'high_school':6,'hospital':7}
PRIMARY_SHAPES=['bimodal','skewed','asymmetric_bimodal']

@dataclass(frozen=True)
class Condition:
    shape:str='bimodal'
    gamma:float=2
    h:float=.10
    eta:float=.5
    beta:float=5
    mu:float=.25
    rule:str='reference'
    weight:float=.65
    skew:float=5
    informed:float=.5
    common_bias:float=.1

    def canonical(self):
        c=self
        if c.rule=='mean':c=replace(c,gamma=0,beta=0)
        if c.rule=='projected_pair':c=replace(c,gamma=0)
        if c.eta==0:c=replace(c,gamma=0)
        if c.gamma==0:c=replace(c,h=.1)
        return c

    @property
    def id(self):
        blob=json.dumps(asdict(self.canonical()),sort_keys=True,separators=(',',':'))
        return hashlib.sha256(blob.encode()).hexdigest()[:14]

def conditions(stage):
    out=[]
    if stage=='phase':
        for shape in PRIMARY_SHAPES:
            base=Condition(shape=shape)
            out.extend(replace(base,gamma=g,h=h) for g in GAMMAS for h in RADII)
            out.extend(replace(base,gamma=g,eta=e) for g in GAMMAS for e in ETAS)
            out.extend(replace(base,gamma=g,beta=b) for g in [0,2] for b in BETAS)
            out.extend(replace(base,gamma=g,mu=m) for g in [0,2] for m in MUS)
            out.extend(replace(base,rule='projected_pair',eta=e) for e in ETAS if e>0)
            out.extend([replace(base,rule='mean'),replace(base,gamma=0,beta=0)])
    elif stage in ['scale','families']:
        for shape in PRIMARY_SHAPES:
            base=Condition(shape=shape)
            out.extend([base,replace(base,gamma=0),replace(base,gamma=0,beta=0),
                        replace(base,rule='mean'),replace(base,rule='projected_pair')])
    elif stage=='distribution':
        for weight in np.linspace(.5,.9,9):
            out.append(Condition(shape='asymmetric_bimodal',weight=round(float(weight),3)))
        for skew in [3,3.5,4,4.5,5,6,7,8,9]:out.append(Condition(shape='beta_family',skew=skew))
        for weight in [.55,.65,.75]:out.append(Condition(shape='t_mixture',weight=weight))
    elif stage=='information':
        for q in np.linspace(.1,.9,9):
            for b in np.linspace(0,.2,9):
                out.append(Condition(shape='information_mixture',informed=round(float(q),3),common_bias=round(float(b),3)))
    else:raise ValueError(stage)
    # Every support treatment has a paired gamma=0 comparator at the same eta,beta,mu.
    out += [replace(c,gamma=0) for c in list(out) if c.rule=='reference' and c.gamma>0]
    return sorted({c.canonical().id:c.canonical() for c in out}.values(),key=lambda c:c.id)

def stage_jobs(stage,screen=False):
    families=['d_ring','b_degree7'] if stage!='families' else ['small_world','scale_free','sbm']
    sizes=[300,1000,2000] if stage=='scale' else [300]
    nets=(3 if screen else 30) if stage=='scale' else (3 if screen else 12)
    tasks=4 if screen else 20
    return [dict(stage=stage,family=f,n=n,network_id=i,tasks=tasks) for f in families for n in sizes for i in range(nets)]

def manifest(screen=False):
    stages=['phase','scale','distribution','information','families']
    data={'schema':1,'created':'2026-12-07','design':'frozen before treatment outcomes',
          'seed':20261125,'information_seed':20261126,'duration':20,'checkpoint_step':.5,
          'cluster_bandwidth':.025,'confidence':'95% percentile bootstrap, resample independent networks, 4000 draws',
          'scope':'screening' if screen else 'formal','gamma':GAMMAS,'h':RADII,'eta':ETAS,'beta':BETAS,'mu':MUS,
          'stages':{}}
    for stage in stages:
        jobs=stage_jobs(stage,screen);cond=conditions(stage)
        data['stages'][stage]={'conditions':[dict(id=c.id,**asdict(c)) for c in cond],
                               'jobs':jobs,'trajectories':sum(j['tasks']*len(cond) for j in jobs)}
    data['total_trajectories']=sum(s['trajectories'] for s in data['stages'].values())
    return data

def graph(family,n,net):
    rng=random_stream(20261125,101,FAMILY_CODE[family],n,net)
    if family in ['high_school','hospital']:
        from crowd_sim.network_g import build_network_G_from_sociopatterns
        name='HighSchool2013_proximity_net.csv.gz' if family=='high_school' else 'hospital_lyon_contacts.dat.gz'
        observed=build_network_G_from_sociopatterns(HERE.parent/'data'/name).network
        if observed.n_nodes!=n:raise RuntimeError('Observed node count changed')
        return observed
    if family=='d_ring':return build_network_D(n,rng)
    if family=='b_degree7':return build_network_B(n,7/(n-1),rng)
    if family=='small_world':
        edges={tuple(sorted((i,(i+d)%n))) for i in range(n) for d in [1,2,3]}
        for i in range(n):
            for d in [1,2,3]:
                old=tuple(sorted((i,(i+d)%n)))
                if rng.random()<.10:
                    options=[j for j in range(n) if j!=i and tuple(sorted((i,j))) not in edges]
                    j=int(rng.choice(options));edges.remove(old);edges.add(tuple(sorted((i,j))))
        while len(edges)<7*n//2:
            a,b=map(int,rng.choice(n,2,replace=False));edges.add(tuple(sorted((a,b))))
        return make_network(n,edges)
    if family=='scale_free':
        edges={(i,j) for i in range(4) for j in range(i+1,4)}
        degree=np.zeros(n);degree[:4]=3
        for new in range(4,n):
            targets=rng.choice(new,3,replace=False,p=degree[:new]/degree[:new].sum())
            for j in targets:edges.add((int(j),new));degree[j]+=1
            degree[new]=3
        while len(edges)<7*n//2:
            a,b=map(int,rng.choice(n,2,replace=False));edges.add(tuple(sorted((a,b))))
        return make_network(n,edges)
    if family=='sbm':
        i,j=np.triu_indices(n,1);labels=np.arange(n)//(n//4)
        p=np.where(labels[i]==labels[j],5/(n//4-1),2/(n-n//4))
        mask=rng.random(len(i))<p
        return make_network(n,zip(i[mask],j[mask]))
    raise ValueError(family)

def _truncnorm(u,mean,sd):
    lo=ndtr((0-mean)/sd);hi=ndtr((1-mean)/sd)
    return mean+sd*ndtri(lo+u*(hi-lo))

def initial(c,n,family,net,task):
    # Initials and clocks are shared across all mechanism conditions of a task.
    shape_code={'bimodal':1,'skewed':2,'asymmetric_bimodal':3,'beta_family':4,'t_mixture':5,'information_mixture':6}[c.shape]
    seed=20261126 if c.shape=='information_mixture' else 20261125
    rng=random_stream(seed,201,FAMILY_CODE[family],n,net,task,shape_code)
    mode=.5;population_mean=.5;population_sd=.12;unique=True;truth=.5
    if c.shape in ['bimodal','skewed']:
        x=draw_initial(n,c.shape,.12,rng)
        mode=skewed_mode(.12) if c.shape=='skewed' else .5
        unique=c.shape!='bimodal'
    elif c.shape=='asymmetric_bimodal':
        w=c.weight;sep=np.sqrt((.12**2-.06**2/6)/(w*(1-w)))
        low=.5-w*sep;high=.5+(1-w)*sep
        x=np.where(rng.random(n)<w,high,low)+rng.triangular(-.06,0,.06,n)
        mode=high;unique=w>.5
    elif c.shape=='beta_family':
        a,b=3,c.skew;mean=a/(a+b);sd=np.sqrt(a*b/((a+b)**2*(a+b+1)))
        scale=min(.12/sd,.49/max(mean,1-mean))
        x=.5+scale*(rng.beta(a,b,n)-mean);mode=.5+scale*((a-1)/(a+b-2)-mean)
        population_sd=scale*sd
    elif c.shape=='t_mixture':
        low,high=.36,.58;scale=.025;w=c.weight
        center=np.where(rng.random(n)<w,high,low)
        lo=student_t.cdf((0-center)/scale,df=3);hi=student_t.cdf((1-center)/scale,df=3)
        x=center+scale*student_t.ppf(lo+rng.random(n)*(hi-lo),df=3)
        grid=np.linspace(.001,.999,9999)
        dens=(1-w)*student_t.pdf((grid-low)/scale,3)/scale/(student_t.cdf((1-low)/scale,3)-student_t.cdf(-low/scale,3))
        dens+=w*student_t.pdf((grid-high)/scale,3)/scale/(student_t.cdf((1-high)/scale,3)-student_t.cdf(-high/scale,3))
        mode=float(grid[np.argmax(dens)]);dens/=np.trapezoid(dens,grid)
        population_mean=float(np.trapezoid(grid*dens,grid))
        population_sd=float(np.sqrt(np.trapezoid((grid-population_mean)**2*dens,grid)))
    elif c.shape=='information_mixture':
        q,b=c.informed,c.common_bias;sd=.035
        shared_sign=1 if rng.random()<.5 else -1
        u=rng.random(n);informed=np.zeros(n,dtype=bool)
        informed[np.argsort(rng.random(n))[:round(q*n)]]=True
        x=_truncnorm(u,np.where(informed,truth,truth+shared_sign*b),sd)
        population_mean=truth+(1-q)*shared_sign*b
        population_sd=np.sqrt(sd**2+q*(1-q)*b*b)
        grid=np.linspace(.15,.85,7001)
        dens=q*np.exp(-.5*((grid-truth)/sd)**2)+(1-q)*np.exp(-.5*((grid-truth-shared_sign*b)/sd)**2)
        mode=float(grid[np.argmax(dens)])
        unique=not (abs(q-.5)<1e-10 and b>2*sd)
    else:raise ValueError(c.shape)
    return np.asarray(x),dict(mode=float(mode),population_mean=float(population_mean),population_sd=float(population_sd),
                               unique_mode=int(unique),truth=truth)

if __name__=='__main__':
    root=HERE.parent;data=manifest('--screen' in sys.argv)
    name='manifest_screen.json' if '--screen' in sys.argv else 'manifest.json'
    (root/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v['trajectories'] for k,v in data['stages'].items()}),data['total_trajectories'])
