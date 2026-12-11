"""The figure layer reads exactly one numeric source and one scalar-valued long table."""
from pathlib import Path
import sqlite3
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
class Store:
    def __init__(self,path=None):self.con=sqlite3.connect('file:'+str(path or ROOT/'data/analysis.sqlite')+'?mode=ro',uri=True)
    def get(self,record_type=None,**filters):
        if record_type is not None:filters['record_type']=record_type
        sql='SELECT * FROM observations';where=[];args=[]
        for key,value in filters.items():
            if not key.replace('_','').isalnum():raise ValueError('Invalid column')
            if isinstance(value,(list,tuple)):
                where.append('"'+key+'" IN ('+','.join('?' for _ in value)+')');args.extend(value)
            else:where.append('"'+key+'" = ?');args.append(value)
        if where:sql+=' WHERE '+' AND '.join(where)
        return pd.read_sql_query(sql,self.con,params=args)
    def field(self,record_type='density',**filters):
        d=self.get(record_type,**filters)
        p=d.pivot(index='time',columns='x',values='value').sort_index().sort_index(axis=1)
        if p.shape!=(41,500):raise RuntimeError(f'Unexpected field {filters}: {p.shape}')
        return p.to_numpy()
    def units(self,cohort='primary30',**filters):
        d=self.get('unit',cohort=cohort,**filters)
        keys=[c for c in ['profile','n','network_id','shape','scheme','condition','gamma','eta','h','beta','mu','weight','informed','common_bias','noise_ratio','stratum'] if d[c].notna().any() and not (d[c].astype(str)=='').all()]
        # Fill unused numeric keys before pivot, so none of the valid unit rows disappear.
        for c in keys:d[c]=d[c].fillna(-999 if c not in ['condition','stratum'] else '')
        return d.pivot_table(index=keys,columns='metric',values='value',aggfunc='first',observed=True).reset_index()
    def one(self,record_type='effect',**filters):
        d=self.get(record_type,**filters)
        if len(d)!=1:raise RuntimeError(f'Expected one row, got {len(d)}: {filters}')
        return d.iloc[0]

def interval_curve(d):
    # Each row is an independent network's task mean; all timepoints remain paired.
    p=d.pivot(index='network_id',columns='time',values='value').sort_index(axis=1)
    v=p.to_numpy();rng=np.random.default_rng(20261125)
    draw=rng.integers(len(v),size=(4000,len(v)));samples=v[draw].mean(axis=1)
    low,high=np.quantile(samples,[.025,.975],axis=0)
    return p.columns.to_numpy(),v.mean(axis=0),low,high
