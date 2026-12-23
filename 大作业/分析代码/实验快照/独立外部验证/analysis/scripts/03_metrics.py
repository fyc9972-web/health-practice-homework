"""All comparisons are paired on identical rows, predictions held fixed."""
from common import *
from sklearn.metrics import confusion_matrix,roc_auc_score
p=pd.read_csv(O/'predictions.csv',dtype={'pmid':str})
z=pd.read_csv(C/'external_pairs.csv',dtype={'pmid':str})
assert np.array_equal(z.pair_id,p.pair_id)
ref=pd.read_csv(I/'summary.csv').query('scenario=="grouped"').set_index(['classifier','features'])
algs=[a+'_'+f for a in ALGS for f in FEATS]
assert (p[algs].ge(0)&p[algs].le(1)).all().all()
largest=p[p.y==0].pmid.value_counts().idxmax()
assert np.array_equal(p.mhc.eq('MHCI'),p.pmid.ne(largest))
scenarios={'main':np.ones(len(p),bool),'strict':p.new_both_all==1,'unseen_peptide':p.new_peptide_all==1,
    'mhci_drop_largest':p.pmid.ne(largest),'post_may2024':p.new_since_2024_05==1,
    'strict_novel':(p.new_both_all==1)&(p.new_peptide_all==1),
    'strict_mhci':(p.new_both_all==1)&(p.mhc=='MHCI'),'strict_fit':p.new_both_fit==1}
scores=[];diffs=[];group_scores=[];drop=[];ns=[];counts=[]
def compute(d,model):
    y=d.y.to_numpy();s=d[model].to_numpy();yes=s>=.5
    tn,fp,fn,tp=confusion_matrix(y,yes,labels=[0,1]).ravel()
    h=tp/(tp+fn);m=tn/(tn+fp)
    return dict(n=len(d),human=sum(y),mouse=len(y)-sum(y),tn=tn,fp=fp,fn=fn,tp=tp,acc=(tn+tp)/len(d),
               hrec=h,mrec=m,ba=(h+m)/2,auc=roc_auc_score(y,s))
def paired_resampling(d):
    b=np.zeros((5000,len(algs)));eq=np.zeros(len(algs))
    rng=np.random.default_rng(20261221)
    for y,w in d.groupby('y'):
        correct=w[algs].ge(.5).eq(y).groupby(w.pmid).sum()
        n=w.groupby('pmid').size()
        assert correct.index.equals(n.index)
        reps=rng.multinomial(len(n),np.ones(len(n))/len(n),size=len(b))
        b+=.5*(reps@correct.to_numpy())/(reps@n.to_numpy()[:,None])
        eq+=.5*(correct.to_numpy()/n.to_numpy()[:,None]).mean(axis=0)
    return b,eq
for key,sel in scenarios.items():
    d=p[sel].copy()
    ns.append(dict(scenario=key,n=len(d),human=d.y.sum(),mouse=len(d)-d.y.sum(),human_studies=d[d.y==1].pmid.nunique(),
           mouse_studies=d[d.y==0].pmid.nunique(),peptides=z.loc[sel,'epitope'].nunique()))
    if d.y.nunique()!=2:continue
    boot,eq=paired_resampling(d)
    results={}
    for j,model in enumerate(algs):
        a,f=model.split('_');r=compute(d,model);results[model]=r
        lo,hi=np.percentile(boot[:,j],[2.5,97.5])
        internal=ref.loc[(a,f),'ba']
        scores.append(dict(scenario=key,model=model,**r,equal_study_ba=eq[j],ba_low=lo,ba_high=hi,internal_ba=internal,
                           change_vs_internal=r['ba']-internal))
    for a in ALGS:
        for u,v in [('esm640','aac42'),('joint682','aac42'),('joint682','esm640'),('aac42','length')]:
            first=a+'_'+u;second=a+'_'+v
            j=algs.index(first);k=algs.index(second)
            lo,hi=np.percentile(boot[:,j]-boot[:,k],[2.5,97.5])
            diffs.append(dict(scenario=key,first=first,second=second,ba_delta=results[first]['ba']-results[second]['ba'],
                        low=lo,high=hi,study_equal_delta=eq[j]-eq[k],auc_delta=results[first]['auc']-results[second]['auc']))
for pm,sub in p.groupby('pmid'):
    assert sub.y.nunique()==1
    for m in algs:
        hits=((sub[m]>=.5)==sub.y).sum()
        group_scores.append(dict(pmid=pm,y=sub.y.iloc[0],model=m,n=len(sub),correct=hits,recall=hits/len(sub)))
        w=p[p.pmid!=pm]
        drop.append(dict(omitted_pmid=pm,model=m,**compute(w,m)))
for m in algs:
    for k,part in p.groupby('y'):
        old=(part[m.split('_')[0]+'_aac42']>=.5)==k;new=(part[m]>=.5)==k
        counts.append(dict(model=m,y=k,corrected=(~old&new).sum(),lost=(old&~new).sum(),both_right=(old&new).sum(),both_wrong=(~old&~new).sum()))
for name,table in [('metrics',scores),('paired_differences',diffs),('by_study',group_scores),('omit_one_study',drop),('population',ns),('prediction_changes',counts)]:write(table,O/(name+'.csv'))
s=pd.DataFrame(scores);diff=pd.DataFrame(diffs)
print(pd.DataFrame(ns).to_string(index=False))
print(s[s.scenario=='main'].round(4).to_string(index=False))
print(diff[diff['first'].eq('lr_esm640')].round(4).to_string(index=False))
print(s[s.model.isin(['lr_aac42','lr_esm640'])].pivot(index='scenario',columns='model',values='ba').round(5))
print(pd.DataFrame(group_scores).pivot(index='pmid',columns='model',values='recall').round(4).to_string())
print('drop single study BA range for LR/ESM',pd.DataFrame(drop).query("model=='lr_esm640'").ba.agg(['min','max']))
