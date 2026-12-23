from pathlib import Path
import os,numpy as np,pandas as pd
from sklearn.preprocessing import StandardScaler
from sklearn.decomposition import PCA
from threadpoolctl import threadpool_limits
base=Path(os.environ['TCR_ROOT'])
m=base/'Embedding实验_20261220/results'
v=np.load(m/'embedding_640.npz')
p=pd.read_csv(m/'predictions.csv').query("scenario=='grouped'").set_index('row').loc[v['row']]
with threadpool_limits(limits=1,user_api='blas'):
    x=StandardScaler().fit_transform(v['embedding'].astype(float))
    pca=PCA(n_components=2,svd_solver='full');y=pca.fit_transform(x)
print('两轴变异解释率与合计',pca.explained_variance_ratio_*100,pca.explained_variance_ratio_.sum()*100)
pd.DataFrame(dict(row=v['row'],human=p.y.values,PC1=y[:,0],PC2=y[:,1])).to_csv(base/'步骤三读图/PCA坐标.csv',index=False,encoding='utf-8-sig')
