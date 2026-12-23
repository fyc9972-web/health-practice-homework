"""Alternate verifications from original tables: row provenance, ranks, stored pipelines and recomputed metrics."""
from pathlib import Path
import os,sys,hashlib,io,csv,zipfile,gzip,json
from collections import defaultdict,Counter
import pandas as pd,numpy as np
from scipy.stats import rankdata
from threadpoolctl import threadpool_limits
import joblib
os.chdir(Path(__file__).resolve().parents[2])
def h(f):return hashlib.sha256(Path(f).read_bytes()).hexdigest()
log=[]
def check(ok,msg):
    if not ok:raise AssertionError(msg)
    print('PASS',msg,flush=True);log.append('PASS  '+msg)
L=Path('logs');O=Path('analysis/output')
freeze=json.loads((L/'before_scoring.json').read_text(encoding='utf8'))
info=json.loads((L/'external_inference.json').read_text(encoding='utf8'))
check(info['pred_sha']==h(O/'predictions.csv') and freeze['external_sha']==h('data/clean/external_pairs.csv') and all(h(k)==v for k,v in json.loads((L/'development_hashes.json').read_text()).items()),'原始开发样本、锁定的外部样本、旧版向量和预测文件的哈希一致。')
a=pd.read_csv('data/clean/external_pairs.csv',dtype={'pmid':str})
p=pd.read_csv(O/'predictions.csv',dtype={'pmid':str})
assert (a[p.columns[:10]]==p.iloc[:,:10]).all().all()
K=['cdr3_TRA','cdr3_TRB']
keys=set(zip(*[a[k] for k in K]))
dev=pd.read_csv('input/full_training_set_146pmhc.csv',keep_default_na=False)
devpairs=set(zip(*[dev[k].str.strip().str.upper() for k in K]))
assert len(keys)==len(p)==4353 and len(set(p.pair_id))==4353
check(not (keys&devpairs),'外部 4,353 个唯一配对与开发原始 17,715 行中的 14,144 对交集为 0。')
def stream(ver):
    with zipfile.ZipFile('data/raw/vdjdb-'+ver+'.zip') as f:
        name=next(x for x in f.namelist() if x.endswith('vdjdb_full.txt'))
        with f.open(name) as fh:
            yield from csv.DictReader(io.TextIOWrapper(fh,'utf-8-sig'),delimiter='\t')
refs={'PMID:'+t for t in a.pmid.unique()};idx=dict(zip(a.source_row,a.index));n=0
for r in stream('2023-06-01'):
    assert r['reference.id'] not in refs
    assert (r['cdr3.alpha'].strip().upper(),r['cdr3.beta'].strip().upper()) not in keys
check(True,'全部配对和十个 PMID 均未出现在 VDJdb 2023-06-01 历史快照中。')
for i,r in enumerate(stream('2026-06-03'),1):
    if r['reference.id'] in refs:
        key=r['cdr3.alpha'].strip().upper(),r['cdr3.beta'].strip().upper()
        assert key not in devpairs
    if i in idx:
        t=a.loc[idx[i]]
        assert (t.cdr3_TRA,t.cdr3_TRB)==key and r['reference.id']=='PMID:'+t.pmid and t.epitope==r['antigen.epitope'].strip().upper()
        assert (r['species']=='HomoSapiens')==bool(t.y) and r['method.identification'].replace('.','-')=='tetramer-sort'
        n+=1
check(n==4353,'逐行回查本版 VDJdb 编号、物种、分选方式、抗原、两条链和论文。入选研究全体记录与原始完整配对无交集。')
geo=defaultdict(lambda:defaultdict(set))
with gzip.open('data/raw/GSE309696_filtered_contig_annotations.csv.gz','rt') as fh:
    for d in csv.DictReader(fh):
        if d['origin'].split('-')[0] in ['TP','TS'] and all(d[k]=='true' for k in ['is_cell','productive','high_confidence','full_length']):
            geo[d['origin'],d['barcode']][d['chain']].add(d['cdr3'])
gp={(next(iter(g['TRA'])),next(iter(g['TRB']))) for g in geo.values() if len(g['TRA'])==len(g['TRB'])==1}
q=a[a.pmid=='41315082']
check(len(q)==2385 and set(zip(q.cdr3_TRA,q.cdr3_TRB))<=gp,'最大研究保留的 2,385 对皆有独立原始表中同一个阳性样本细胞的唯一 α、β 配对记录。')
both=(~a.cdr3_TRA.isin(dev.cdr3_TRA))&(~a.cdr3_TRB.isin(dev.cdr3_TRB));nov=~a.epitope.isin(dev.epitope)
check(np.array_equal(both,p.new_both_all) and np.array_equal(nov,p.new_peptide_all) and (both&nov).sum()==3463,'双链均未见与表位未见条件由原表重新判定，交集 3,463 对。')
assert np.array_equal(p.pmid!='41315082',p.mhc=='MHCI')
assert (p.new_both_all==p.new_both_fit).all()
embed=np.load(O/'external_embedding.npz')
assert np.array_equal(embed['row'],p.source_row)
X=embed['embedding'];base=np.array([[len(x),len(y)]+[s.count(c)/len(s) for s in (x,y) for c in 'ACDEFGHIKLMNPQRSTVWY'] for x,y in zip(a.cdr3_TRA,a.cdr3_TRB)])
fs=dict(length=base[:,:2],aac42=base,esm640=X,joint682=np.hstack((base,X)))
models=pd.read_csv(L/'model_freeze.csv');errors=[]
try:
    with threadpool_limits(limits=1,user_api='blas'):
        for r in models.itertuples():
            file=Path('analysis/models')/(r.model+'.joblib')
            assert r.sha256==h(file)
            obj=joblib.load(file)
            y=obj.predict_proba(fs[r.model.split('_')[1]])[:,1]
            errors.append(float(np.max(np.abs(y-p[r.model].values))))
finally:pass
check(len(errors)==8 and max(errors)<1e-10,'重新加载八个模型并重算外部概率，最大偏差 %.3g。'%max(errors))
def stats(d,m):
    y=d.y.values;s=d[m].values;pos=y==1;neg=~pos
    auc=(rankdata(s)[pos].sum()-pos.sum()*(pos.sum()+1)/2)/(pos.sum()*neg.sum())
    hh=np.mean(s[pos]>=.5);mm=np.mean(s[neg]<.5)
    ok=((s>=.5)==y)
    eq=pd.Series(ok,index=d.index).groupby([d.y,d.pmid]).mean().groupby(level=0).mean().mean()
    return [hh,mm,(hh+mm)/2,ok.mean(),auc,eq]
sc={'main':np.ones(len(p),bool),'strict':both,'unseen_peptide':nov,'mhci_drop_largest':a.mhc=='MHCI','post_may2024':a.date>='2024-06-01','strict_novel':both&nov,'strict_mhci':both&(a.mhc=='MHCI'),'strict_fit':both}
s=pd.read_csv(O/'metrics.csv')
for r in s.itertuples():
    table=p[sc[r.scenario]]
    assert len(table)==r.n and np.allclose(stats(table,r.model),[r.hrec,r.mrec,r.ba,r.acc,r.auc,r.equal_study_ba],rtol=0,atol=1e-10)
    assert r.tn+r.tp+r.fn+r.fp==r.n and np.isclose((r.tp+r.tn)/r.n,r.acc)
check(len(s)==64,'独立复算 64 行指标，AUC 采用秩和公式。重复的严格口径只算一次证据。')
diff=pd.read_csv(O/'paired_differences.csv')
ss=s.set_index(['scenario','model'])
for r in diff.itertuples():
    assert np.isclose(r.ba_delta,ss.at[(r.scenario,r.first),'ba']-ss.at[(r.scenario,r.second),'ba'])
    assert r.low<=r.high
for r in pd.read_csv(O/'omit_one_study.csv',dtype={'omitted_pmid':str}).itertuples():
    assert abs(stats(p[p.pmid!=r.omitted_pmid],r.model)[2]-r.ba)<1e-10
check(len(diff)==64,'复核所有原始差值和逐篇排除结果。')
(L/'verification.txt').write_text('\n'.join(log)+'\n',encoding='utf-8-sig')
