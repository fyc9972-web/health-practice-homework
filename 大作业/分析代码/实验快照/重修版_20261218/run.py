"""Reproducible course analysis. Run: python run.py --source DATA.csv."""
import argparse, hashlib, urllib.request
from pathlib import Path
from collections import Counter
import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu, false_discovery_control
from sklearn.model_selection import StratifiedKFold
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import confusion_matrix, roc_auc_score
from threadpoolctl import threadpool_limits

URL = 'https://raw.githubusercontent.com/GfellerLab/MixTCRpred/acd6f57444bde675840890207c74ca3b0c7ffac2/full_training_set_146pmhc.csv'
SHA = '90653a5753a4f17dbbb76be9ead85f15186069952be973b73e41e2b34e1ecb2a'
AA = 'ACDEFGHIKLMNPQRSTVWY'
KEY = ['cdr3_TRA','cdr3_TRB']
COL = ['lenA','lenB'] + [chain+'_'+aa for chain in 'AB' for aa in AA]
SEED = 42
BOOT_SEED = 20261217
N_BOOT = 1000

def save(df,name):
    df.to_csv(out/(name+'.csv'),index=False,encoding='utf-8-sig',float_format='%.10g',lineterminator='\n')

def load(source):
    if not source.exists() and args.source is None:
        source.parent.mkdir(parents=True,exist_ok=True)
        urllib.request.urlretrieve(URL,source)
    data=source.read_bytes()
    if hashlib.sha256(data).hexdigest()!=SHA:
        assert hashlib.sha256(data.replace(b'\r\n',b'\n')).hexdigest()==SHA or hashlib.sha256(data.replace(b'\r\n',b'\n').replace(b'\n',b'\r\n')).hexdigest()==SHA, '原表哈希不符，请核对版本'
    d=pd.read_csv(source,keep_default_na=False)
    d['row']=np.arange(1,len(d)+1)
    d['y']=d.species.map({'HomoSapiens':1,'MusMusculus':0})
    assert d.y.notna().all() and d.MHC_class.isin(['MHCI','MHCII']).all()
    for k in KEY+['epitope']:
        d[k]=d[k].str.strip().str.upper()
    for k in KEY:
        assert d[k].str.fullmatch('['+AA+']+').all()
    assert d.epitope.ne('').all() and len(d)==17715
    assert d.groupby(KEY).y.nunique().max()==d.groupby('epitope').y.nunique().max()==1
    d['group']=pd.factorize(d.epitope,sort=True)[0]
    return d

def prepare(raw,scope):
    # 先选范围再去重。row 是原表中第一次出现的记录序号，不进入模型。
    d=raw if scope=='all' else raw.loc[raw.MHC_class==scope]
    d=d.assign(multi=d.groupby(KEY).group.transform('nunique')>1)
    v=d.drop_duplicates(KEY).copy()
    for k,c in zip(KEY,'AB'):
        v['len'+c]=v[k].str.len()
        for a in AA:
            v[c+'_'+a]=v[k].str.count(a)/v['len'+c]
        assert np.allclose(v[[c+'_'+a for a in AA]].sum(axis=1),1)
    for y,t in v.groupby('y'):
        s=t[~t.multi]
        basic.append(dict(scope=scope,human=y,rows=sum(d.y==y),pairs=len(t),single=len(s),
                          groups=s.group.nunique(),largest=s.group.value_counts().max(),
                          **{c+'_'+f:getattr(t[c],f)() for c in COL[:2] for f in ['mean','median','std']}))
        for col in COL[:2]:
            for length,n in t[col].value_counts().sort_index().items():
                hist.append([scope,y,col,length,n,n/len(t)])
    return v

def describe(v,scope):
    # 每个肽组整体重抽，组大小随抽中的组变化。区间描述对组构成的敏感性。
    rng=np.random.default_rng(SEED)
    samples=[]; means=[]; groups=[]
    for y in [1,0]:
        z=v[v.y==y]
        g=z.groupby('group')[COL]
        sizes=z.groupby('group').size().to_numpy()
        w=rng.multinomial(len(sizes),np.ones(len(sizes))/len(sizes),size=2000)
        samples.append((w@g.sum().to_numpy())/(w@sizes)[:,None])
        groups.append(g.mean().to_numpy())
        means.append(z[COL].mean().to_numpy())
    ci=np.percentile(samples[0]-samples[1],[2.5,97.5],axis=0)
    p=mannwhitneyu(groups[0][:,2:],groups[1][:,2:],axis=0,method='asymptotic').pvalue
    return pd.DataFrame(dict(scope=scope,feature=COL,human=means[0],mouse=means[1],
        diff=means[0]-means[1],low=ci[0],high=ci[1],
        equal_group=groups[0].mean(axis=0)-groups[1].mean(axis=0),
        p=np.r_[np.nan,np.nan,p],q=np.r_[np.nan,np.nan,false_discovery_control(p)]))

def assign(v,scheme):
    folds=np.full(len(v),-1)
    if scheme=='random':
        for i,(_,te) in enumerate(StratifiedKFold(5,shuffle=True,random_state=SEED).split(v,v.y)):
            folds[te]=i
    else:
        # 先分配大组。每个物种单独均衡各折总量，不拆开同一抗原肽。
        for y,z in v.groupby('y'):
            bins=np.zeros(5,int)
            sizes=z.groupby('group').size().sort_values(ascending=False,kind='stable')
            for key,n in sizes.items():
                k=int(bins.argmin())
                folds[v.group.to_numpy()==key]=k
                bins[k]+=n
    assert set(folds)==set(range(5))
    return folds

def metrics(y,s,g):
    tn,fp,fn,tp=confusion_matrix(y,s>=.5,labels=[0,1]).ravel()
    correct=pd.DataFrame(dict(y=y,g=g,ok=(s>=.5)==y))
    equal=correct.groupby(['y','g']).ok.mean().groupby(level=0).mean().mean()
    return dict(n=len(y),tn=tn,fp=fp,fn=fn,tp=tp,hrec=tp/(tp+fn),mrec=tn/(tn+fp),
                ba=(tp/(tp+fn)+tn/(tn+fp))/2,auc=roc_auc_score(y,s),equal_ba=equal)

def weight_draws(groups,y,n_boot=N_BOOT):
    """Resample whole peptide groups separately within each species."""
    rng=np.random.default_rng(BOOT_SEED)
    return {label:rng.multinomial(len(groups[label]),
        np.full(len(groups[label]),1/len(groups[label])),n_boot) for label in sorted(groups)}

def weighted_scores(frame, model, weights):
    """Return sample-weighted and peptide-equal-weighted recall for both species."""
    recall={}; macro={}
    for label in [0,1]:
        z=frame[frame.y==label]
        a=z.groupby('group').apply(lambda q:((q[model]>=.5).astype(int)==q.y).mean(),
                                   include_groups=False).reindex(weights[label].groups.tolist())
        n=z.groupby('group').size().reindex(weights[label].groups).to_numpy(float)
        w=weights[label].draws
        acc=a.to_numpy(float)
        recall[label]=(w@(acc*n))/(w@n)
        macro[label]=(w@acc)/w.sum(axis=1)
    return (recall[0]+recall[1])/2,(macro[0]+macro[1])/2

class BootstrapWeights:
    def __init__(self,draws,groups):
        self.draws=draws; self.groups=groups

def bootstrap_summaries(oof):
    boot=[]; contrast=[]; peptides=[]
    models=['majority','length','logistic','forest']
    for scenario,z in oof.groupby('scenario',sort=False):
        groups={label:np.sort(z.loc[z.y==label,'group'].unique()) for label in [0,1]}
        weights={label:BootstrapWeights(draws,groups[label]) for label,draws in weight_draws(groups,z).items()}
        vals={}
        for model in models:
            ba,eq=weighted_scores(z,model,weights)
            vals[model]=(ba,eq)
            boot.append(dict(scenario=scenario,model=model,ba_low=np.percentile(ba,2.5),
                             ba_high=np.percentile(ba,97.5),equal_ba_low=np.percentile(eq,2.5),
                             equal_ba_high=np.percentile(eq,97.5)))
            q=(z.assign(ok=(z[model]>=.5).astype(int)==z.y)
                .groupby(['y','group']).agg(n=('ok','size'),fold=('fold','first'),
                                             accuracy=('ok','mean')).reset_index())
            q.insert(0,'scenario',scenario); q.insert(1,'model',model)
            peptides.append(q)
        for left,right in [('logistic','length'),('forest','logistic'),('forest','length')]:
            diff=vals[left][0]-vals[right][0]; dm=vals[left][1]-vals[right][1]
            contrast.append(dict(comparison_scenario=scenario,contrast=f'{left} - {right}',
                delta=float(diff.mean()),low=np.percentile(diff,2.5),high=np.percentile(diff,97.5),
                equal_delta=float(dm.mean()),equal_low=np.percentile(dm,2.5),
                equal_high=np.percentile(dm,97.5)))
    paired=oof[oof.scenario.isin(['grouped','random'])]
    groups={label:np.sort(paired.loc[paired.y==label,'group'].unique()) for label in [0,1]}
    draws=weight_draws(groups,paired); weights={}
    for label in [0,1]:
        weights[label]=BootstrapWeights(draws[label],groups[label])
    for model in models:
        a=weighted_scores(paired[paired.scenario=='random'],model,weights)
        b=weighted_scores(paired[paired.scenario=='grouped'],model,weights)
        diff=a[0]-b[0]; dm=a[1]-b[1]
        contrast.append(dict(comparison_scenario='random - grouped',contrast=model,
            delta=float(diff.mean()),low=np.percentile(diff,2.5),high=np.percentile(diff,97.5),
            equal_delta=float(dm.mean()),equal_low=np.percentile(dm,2.5),
            equal_high=np.percentile(dm,97.5)))
    # 点估计直接用原始折外分数相减。重抽样均值另存，不能替代实测差值。
    ct=pd.DataFrame(contrast).rename(columns={'delta':'boot_mean','equal_delta':'boot_equal_mean'})
    m={(r['scenario'],r['model']):r for r in scores if r['fold']==0}
    for i,r in ct.iterrows():
        scope=r.comparison_scenario
        if scope=='random - grouped':
            l,u=('random',r.contrast),('grouped',r.contrast)
        else:
            a,b=r.contrast.split(' - ')
            l,u=(scope,a),(scope,b)
        ct.loc[i,'delta']=m[l]['ba']-m[u]['ba']
        ct.loc[i,'equal_delta']=m[l]['equal_ba']-m[u]['equal_ba']
    return pd.DataFrame(boot),ct,pd.concat(peptides,ignore_index=True)

def evaluate(v,scenario):
    print('计算',scenario,len(v),flush=True)
    v=v.reset_index(drop=True)
    y=v.y.to_numpy(); g=v.group.to_numpy()
    X=v[COL].to_numpy()
    folds=assign(v,scenario)
    pred={m:np.full(len(v),np.nan) for m in ['majority','length','logistic','forest']}
    for k in range(5):
        tr,te=folds!=k,folds==k
        overlap=len(set(g[te])&set(g[tr]))
        assert len(set(y[tr]))==len(set(y[te]))==2
        assert not (set(map(tuple,v.loc[te,KEY].values)) & set(map(tuple,v.loc[tr,KEY].values)))
        assert scenario=='random' or overlap==0
        checks.append([scenario,k+1,tr.sum(),te.sum(),sum(y[te]),sum(1-y[te]),len(set(g[te])),overlap,0])
        pred['majority'][te]=int(y[tr].mean()>=.5)
        for name in ['length','logistic','forest']:
            xx=X[:,:2] if name=='length' else X
            model=(RandomForestClassifier(n_estimators=300,min_samples_leaf=5,random_state=SEED,
                     n_jobs=3,class_weight='balanced') if name=='forest' else
                   make_pipeline(StandardScaler(),LogisticRegression(C=1,class_weight='balanced',max_iter=1000)))
            model.fit(xx[tr],y[tr])
            pred[name][te]=model.predict_proba(xx[te])[:,1]
    for name,s in pred.items():
        assert np.isfinite(s).all()
        for fold in range(6):
            ix=(folds==fold-1) if fold else (folds>=0)
            scores.append(dict(scenario=scenario,model=name,fold=fold,**metrics(y[ix],s[ix],g[ix])))
    oof.append(pd.DataFrame(dict(scenario=scenario,row=v.row,y=y,group=g,fold=folds+1,**pred)))

def main():
    raw=load(args.source or Path('data/full_training_set_146pmhc.csv'))
    all_pairs=prepare(raw,'all')
    mhc=prepare(raw,'MHCI')
    prepare(raw,'MHCII')
    save(pd.DataFrame(basic),'counts')
    save(pd.DataFrame(hist,columns=['scope','human','chain','length','count','share']),'length')
    a=all_pairs.loc[~all_pairs.multi]
    b=mhc.loc[~mhc.multi]
    big=a[a.y==0].group.value_counts().idxmax()
    c=a[a.group!=big]
    assert (len(all_pairs),len(a),len(b),len(c))==(14144,14064,9670,10419)
    # 论文使用统一的单肽归属范围。缺少的整数长度以 0 计，避免跨过空档连线。
    profiles=[]
    for scope,d in [('all',a),('MHCI',b),('drop',c)]:
        for y,z in d.groupby('y'):
            for key in COL[:2]:
                for length,n in z[key].value_counts().sort_index().items():
                    profiles.append([scope,y,key,length,n,n/len(z)])
    save(pd.DataFrame(profiles,columns=['scope','human','chain','length','count','share']),'study_length')
    save(pd.concat([describe(v,k) for v,k in [(a,'all'),(b,'MHCI'),(c,'drop')]]),'features')
    if args.describe_only: return
    for name,v in [('grouped',a),('random',a),('MHCI',b),('drop',c)]:
        evaluate(v,name)
    save(pd.DataFrame(checks,columns='scenario fold train test human mouse groups shared_peptides shared_pairs'.split()),'audit')
    save(pd.concat(oof),'oof')
    save(pd.DataFrame(scores),'scores')
    boot,contrast,peptides=bootstrap_summaries(pd.concat(oof,ignore_index=True))
    save(boot,'bootstrap'); save(contrast,'contrasts'); save(peptides,'peptides')
    print(pd.DataFrame(scores).query('fold==0')[['scenario','model','ba','auc','equal_ba']].to_string(index=False))
    print(pd.DataFrame(contrast).to_string(index=False))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source',type=Path)
    parser.add_argument('--out',type=Path,default=Path('results'))
    parser.add_argument('--describe-only',action='store_true')
    args=parser.parse_args()
    out=args.out; out.mkdir(parents=True,exist_ok=True)
    basic=[];hist=[];checks=[];scores=[];oof=[]
    with threadpool_limits(limits=1,user_api='blas'):
        main()
