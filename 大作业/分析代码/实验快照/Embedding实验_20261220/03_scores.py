"""汇总折外预测，固定预测后，分物种对抗原肽整组配对重抽样。"""
import os
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score,confusion_matrix
N=5000
RNG=20261220
def save(data,name):
    pd.DataFrame(data).to_csv('results/'+name+'.csv',encoding='utf-8-sig',index=False,float_format='%.12g')
def metrics(y,p,g):
    tn,fp,fn,tp=confusion_matrix(y,p>=0.5,labels=[0,1]).ravel()
    hr=tp/(tp+fn); mr=tn/(tn+fp)
    eq=pd.DataFrame(dict(y=y,g=g,ok=(p>=0.5)==y)).groupby(['y','g']).ok.mean().groupby(level=0).mean().mean()
    return dict(n=len(y),tn=tn,fp=fp,fn=fn,tp=tp,hrec=hr,mrec=mr,ba=(hr+mr)/2,auc=roc_auc_score(y,p),equal_ba=eq)
def main():
    data=pd.read_csv('results/predictions.csv')
    models=list(data.columns[5:])
    scores=[]; contrasts=[]; groups=[]; fold_scores=[]
    for sc,d in data.groupby('scenario',sort=False):
        boot=np.zeros((N,len(models))); eqboot=np.zeros_like(boot)
        rng=np.random.default_rng(RNG)
        for y,z in d.groupby('y'):
            ok=z[models].ge(0.5).eq(y)
            n=z.groupby('group').size()
            hit=ok.groupby(z.group).sum()
            weights=rng.multinomial(len(n),np.ones(len(n))/len(n),size=N)
            boot+=0.5*(weights@hit.values)/(weights@n.values[:,None])
            eqboot+=0.5*(weights@(hit.values/n.values[:,None]))/len(n)
            for ix,g in enumerate(n.index):
                groups.append(dict(scenario=sc,y=y,group=g,n=n.iloc[ix],**(hit.iloc[ix]/n.iloc[ix]).to_dict()))
        entries={}
        for j,m in enumerate(models):
            alg,feat=m.split('_')
            for f in range(6):
                a=d if f==0 else d[d.fold==f]
                stat=metrics(a.y.values,a[m].values,a.group.values)
                row=dict(scenario=sc,classifier=alg,features=feat,fold=f,**stat)
                if f:
                    fold_scores.append(row)
                else:
                    l,h=np.quantile(boot[:,j],[.025,.975])
                    entries[m]=row
                    scores.append(dict(**row,ba_low=l,ba_high=h))
        pairs=[(al+'_'+u,al+'_'+v) for al in ('lr','rf') for u,v in
                [('aac42','length'),('esm640','aac42'),('joint682','aac42'),('joint682','esm640')]]
        pairs.extend([('rf_'+k,'lr_'+k) for k in ['length','aac42','esm640','joint682']])
        for a,b in pairs:
            i,j=models.index(a),models.index(b)
            low,high=np.quantile(boot[:,i]-boot[:,j],[.025,.975])
            eql,eqh=np.quantile(eqboot[:,i]-eqboot[:,j],[.025,.975])
            diff={k+'_delta':entries[a][k]-entries[b][k] for k in ('ba','auc','equal_ba','hrec','mrec')}
            contrasts.append(dict(scenario=sc,first=a,second=b,**diff,ba_low=low,ba_high=high,equal_low=eql,equal_high=eqh))
    save(scores,'summary'); save(fold_scores,'by_fold'); save(contrasts,'contrasts'); save(groups,'by_peptide')
    print(pd.DataFrame(scores)[['scenario','classifier','features','ba','hrec','mrec','auc','equal_ba']].round(4).to_string(index=False))
if __name__=='__main__': main()
