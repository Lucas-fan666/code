from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'code'))
from run_extension30 import detector as clusters
from experiments import random_stream
from crowd_sim.metrics import detect_clusters

rng=random_stream(20261125,909)
for n in [30,300,1000,2000]:
    states=np.r_[rng.uniform(0,1,(8,n)),np.clip(.3+.4*rng.integers(0,2,(8,n))+.02*rng.normal(size=(8,n)),0,1)]
    got=clusters(states,.12)
    expected=np.array([len(detect_clusters(x,.025,.12)) for x in states])
    np.testing.assert_array_equal(got,expected)
print('Cluster counts exactly match the archived detector: 64 states, N=30/300/1000/2000.')
