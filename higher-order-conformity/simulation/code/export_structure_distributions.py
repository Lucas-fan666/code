"""Reconstruct the frozen graph seeds and record actual node degree distributions."""
from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd
from experiments import graph
from build_store import COLS,TEXT
ROOT=Path(__file__).resolve().parents[1]

def main():
    rows=[];summary=[]
    for family in ['d_ring','b_degree7','small_world','sbm','scale_free','high_school','hospital']:
        n={'high_school':327,'hospital':75}.get(family,300)
        networks=1 if family in ['high_school','hospital'] else 30
        all_edge=[];all_face=[]
        for net in range(networks):
            g=graph(family,n,net);ed=np.array(g.degree);fd=np.array(list(map(len,g.faces_of)))
            all_edge.extend(ed);all_face.extend(fd)
            summary.append(dict(profile=family,n=n,network_id=net,edges=len(g.edges),faces=len(g.faces),
                                edge_degree=ed.mean(),face_degree=fd.mean(),coverage=(fd>0).mean()))
        for metric,values in [('edge_degree',all_edge),('face_degree',all_face)]:
            count=np.bincount(np.array(values,dtype=int));tail=np.cumsum(count[::-1])[::-1]/len(values)
            for k,(prob,ccdf) in enumerate(zip(count/len(values),tail)):
                rows.extend([dict(profile=family,n=n,metric=metric+'_pmf',x=k,value=prob),
                             dict(profile=family,n=n,metric=metric+'_tail',x=k,value=ccdf)])
    d=pd.DataFrame(rows);d['record_type']='degree_distribution';d['cohort']='structure30'
    for c in COLS:
        if c not in d:d[c]='' if c in TEXT else np.nan
    con=sqlite3.connect(ROOT/'data/analysis.sqlite')
    with con:
        con.execute("delete from observations where record_type='degree_distribution'")
        d[COLS].to_sql('observations',con,index=False,if_exists='append')
    con.close()
    d[['profile','n','metric','x','value']].to_csv(ROOT/'data/degree_distributions.csv',index=False)
    pd.DataFrame(summary).to_csv(ROOT/'data/structure_node_summary.csv',index=False)
    print('Frozen topology distributions:',len(summary),'graphs;',len(rows),'long-table values.')

if __name__=='__main__':main()
