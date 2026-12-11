"""Main-figure entry point and the small shared SI query helpers."""
import subprocess,sys
import numpy as np
from store import ROOT
SHAPES=['skewed','asymmetric_bimodal']
PROFILES=['d_ring','b_degree7']
NETS=['d_ring','b_degree7','small_world','sbm','scale_free','high_school','hospital']
def mode(shape):
    if shape=='skewed':return .5+.12*(1/3-3/8)/np.sqrt(5/192)
    return .5+.35*np.sqrt((.12**2-.06**2/6)/(.35*.65))
def effect(s,profile,scheme,metric='coexistence_time',shape='bimodal',cohort='primary30',n=None):
    filters=dict(cohort=cohort,profile=profile,shape=shape,scheme=scheme,metric=metric)
    if n is not None:filters['n']=n
    return s.one('effect',**filters)
def cohort_for(profile,n=300):
    if n!=300:return 'size30'
    if profile in PROFILES:return 'primary30'
    if profile in ['high_school','hospital']:return 'contacts_tasks'
    return 'families30'
if __name__=='__main__':
    subprocess.run([sys.executable,str(ROOT/'code/redraw_figkit.py'),*sys.argv[1:]],check=True)
