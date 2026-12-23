"""按锁定的旧分折训练；默认复用本次实验内已完成的单折预测，--fresh 强制全部重算。"""
import os, time, warnings, sys, hashlib
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
from datetime import datetime
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.exceptions import ConvergenceWarning
from threadpoolctl import threadpool_limits
import sklearn
warnings.simplefilter("error",ConvergenceWarning)
aa='ACDEFGHIKLMNPQRSTVWY'
raw=pd.read_csv('input/full_training_set_146pmhc.csv',keep_default_na=False)
raw.index+=1
ref=pd.read_csv('input/oof.csv')
arr=np.load('results/embedding_640.npz')
idx=pd.Index(arr['row'])
emb=arr['embedding']
assert idx.is_unique and emb.shape==(14064,640) and np.isfinite(emb).all()
rows=raw.loc[idx].copy()
keys=['cdr3_TRA','cdr3_TRB']
for key in keys+['epitope']: rows[key]=rows[key].str.strip().str.upper()
assert not rows.duplicated(keys).any()
base=np.column_stack([rows[k].str.len() for k in keys]+[rows[k].str.count(c)/rows[k].str.len() for k in keys for c in aa])
assert np.allclose(base[:,2:22].sum(1),1) and np.allclose(base[:,22:].sum(1),1)
X={'length':base[:,:2],'aac42':base,'esm640':emb,'joint682':np.column_stack([base,emb])}
audit=[]
for scenario,d in ref.groupby('scenario',sort=False):
    sub=rows.loc[d.row]
    assert d.row.is_unique and (d.y.values==(sub.species=='HomoSapiens').values).all()
    assert set(d.fold)==set(range(1,6))
    for f in range(1,6):
        te=d.fold.values==f
        overlap=len(set(sub.epitope[te])&set(sub.epitope[~te]))
        assert scenario=='random' or overlap==0
        assert d.y[te].nunique()==d.y[~te].nunique()==2
        audit.append([scenario,f,sum(~te),sum(te),overlap,0])
pd.DataFrame(audit,columns='scenario fold train test shared_peptides shared_pairs'.split()).to_csv('results/folds.csv',index=False)
pred=ref[['scenario','row','y','group','fold']].copy()
stamp=hashlib.sha256(Path(__file__).read_bytes()+Path('results/embedding_640.npz').read_bytes()+Path('input/oof.csv').read_bytes()+Path('input/full_training_set_146pmhc.csv').read_bytes()+sklearn.__version__.encode()).hexdigest()[:12]
Path('cache').mkdir(exist_ok=True)
def fit_one(alg,z,y,tr,te):
    if alg=='lr':
        model=make_pipeline(StandardScaler(),LogisticRegression(class_weight='balanced',C=1,max_iter=10000))
    else:
        model=RandomForestClassifier(n_estimators=300,min_samples_leaf=5,max_features='sqrt',
                        class_weight='balanced',random_state=42,n_jobs=min(9,os.cpu_count() or 1))
    model.fit(z[tr],y[tr])
    it=model[-1].n_iter_[0] if alg=='lr' else model.n_estimators
    return model.predict_proba(z[te])[:,1],it
with threadpool_limits(limits=1,user_api='blas'):
    for alg in ['lr','rf']:
        for sc,d in ref.groupby('scenario',sort=False):
            ix=idx.get_indexer(d.row)
            assert ix.min()>=0
            y=d.y.values
            for feat in ['length','aac42','esm640','joint682']:
                key=alg+'_'+feat
                z=X[feat][ix]
                p=np.zeros(len(d))
                for f in range(1,6):
                    te=d.fold.values==f
                    fp=Path(f'cache/{stamp}_{sc}_{key}_{f}.npz')
                    if not fp.exists() or '--fresh' in sys.argv:
                        t=time.time()
                        proba,it=fit_one(alg,z,y,~te,te)
                        np.savez(fp,proba=proba,it=it,seconds=time.time()-t)
                    obj=np.load(fp)
                    p[te]=obj['proba']
                    with open('logs/training.csv','a',encoding='utf8') as log:
                        print(datetime.now().isoformat(),stamp,sc,key,f,int(obj['it']),round(float(obj['seconds']),3),sep=',',file=log)
                    obj.close()
                old={'lr_length':'length','lr_aac42':'logistic','rf_aac42':'forest'}.get(key)
                if old:
                    assert np.allclose(d[old],p,atol=2e-8), (sc,key,np.max(abs(d[old]-p)))
                pred.loc[d.index,key]=p
                print(datetime.now().strftime('%H:%M:%S'),sc,key,round(np.mean([np.mean((p[y==i]>=.5)==i) for i in [0,1]]),5),flush=True)
                pred.to_csv('cache/progress.csv',index=False)
assert not pred.isna().any().any()
pred.to_csv('results/predictions.csv',index=False,float_format='%.16g')
print('Done')
