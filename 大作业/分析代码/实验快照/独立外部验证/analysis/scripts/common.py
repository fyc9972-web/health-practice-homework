"""Shared settings. Relative paths resolve against this experiment, never against the original project."""
from pathlib import Path
import hashlib,json,os
import numpy as np
import pandas as pd
R=Path(__file__).resolve().parents[2]
os.chdir(R)
I=R/'input'; O=R/'analysis/output'; M=R/'analysis/models'; C=R/'data/clean'; L=R/'logs'; F=R/'analysis/figures'
for p in [O,M,C,L,F]:p.mkdir(exist_ok=True,parents=True)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(d,p): pd.DataFrame(d).to_csv(p,index=False,float_format='%.15g',encoding='utf-8-sig',lineterminator='\n')
def dump(x,p):Path(p).write_text(json.dumps(x,ensure_ascii=False,indent=2),encoding='utf8')
AA='ACDEFGHIKLMNPQRSTVWY'
KEY=['cdr3_TRA','cdr3_TRB']
FEATS=['length','aac42','esm640','joint682']
ALGS=['lr','rf']
def feature_sets(z,vec):
    basic=np.column_stack([z[k].str.len().values for k in KEY]+[z[k].str.count(a)/z[k].str.len() for k in KEY for a in AA])
    assert all(np.allclose(basic[:,i:i+20].sum(axis=1),1) for i in (2,22))
    assert vec.shape==(len(basic),640) and np.isfinite(vec).all()
    return dict(zip(FEATS,[basic[:,:2],basic,vec,np.column_stack([basic,vec])]))
def development():
    assert sha(I/'full_training_set_146pmhc.csv')=='90653a5753a4f17dbbb76be9ead85f15186069952be973b73e41e2b34e1ecb2a'
    d=pd.read_csv(I/'full_training_set_146pmhc.csv',keep_default_na=False)
    d.index+=1
    for k in KEY+['epitope']:d[k]=d[k].str.strip().str.upper()
    assert len(d)==17715 and len(d.drop_duplicates(KEY))==14144
    return d
def mainset():
    d=development()
    z=d[d.groupby(KEY).epitope.transform('nunique')==1].drop_duplicates(KEY)
    assert len(z)==14064 and (z.species=='HomoSapiens').sum()==8305
    return z
