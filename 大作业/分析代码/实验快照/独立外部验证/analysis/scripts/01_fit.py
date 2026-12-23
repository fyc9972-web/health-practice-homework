"""Fit only on the original development sample. No external file is used."""
from common import *
from datetime import datetime
import sklearn,joblib,time,warnings,sys
from threadpoolctl import threadpool_limits
from sklearn.exceptions import ConvergenceWarning
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import make_pipeline
warnings.filterwarnings('error',category=ConvergenceWarning)
dev=mainset()
assert sha(I/'embedding_640.npz')=='5173fd41e6807d48350466ca6b04e788c6144aee8c32253a9c508c4f064bf45a'
v=np.load(I/'embedding_640.npz')
assert np.array_equal(dev.index.to_numpy(),v['row'])
old=pd.read_csv(I/'oof.csv').query("scenario=='grouped'")
assert np.array_equal(old.row,dev.index)
y=(dev.species=='HomoSapiens').astype(int).values
assert np.array_equal(y,old.y)
xx=feature_sets(dev,v['embedding'])
log=[]
with threadpool_limits(limits=1,user_api='blas'):
    for alg in ALGS:
        for f,x in xx.items():
            t=time.time()
            if alg=='lr':
                clf=make_pipeline(StandardScaler(),LogisticRegression(C=1,max_iter=10000,class_weight='balanced'))
            else:
                clf=RandomForestClassifier(n_estimators=300,random_state=42,min_samples_leaf=5,max_features='sqrt',class_weight='balanced',n_jobs=min(8,os.cpu_count() or 1))
            clf.fit(x,y)
            path=M/(alg+'_'+f+'.joblib')
            joblib.dump(clf,path,compress=3)
            assert np.allclose(clf.predict_proba(x[:20]),joblib.load(path).predict_proba(x[:20]))
            log.append(dict(model=path.stem,n=len(y),features=x.shape[1],threshold=0.5,sha256=sha(path),finished=datetime.now().isoformat(),seconds=round(time.time()-t,2),version=sklearn.__version__))
            print(log[-1],flush=True)
write(log,L/'model_freeze.csv')
dump({f:sha(f) for f in ['analysis/scripts/common.py','analysis/scripts/01_fit.py','input/full_training_set_146pmhc.csv','input/embedding_640.npz','input/oof.csv','input/summary.csv','input/model/model.safetensors']},L/'development_hashes.json')
