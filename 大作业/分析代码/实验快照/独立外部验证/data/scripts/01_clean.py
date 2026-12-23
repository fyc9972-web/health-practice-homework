"""Apply pre-score selection to the frozen VDJdb snapshots and the original GEO cell table."""
import sys,zipfile,re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'analysis/scripts'))
from common import *
from datetime import datetime
raw=Path('data/raw');src=Path('data/source')
def vd(ver):
    path=raw/('vdjdb-'+ver+'.zip')
    assert sha(path)=={'2026-06-03':'9ae7724ab2ce9fdb09b1fb82a90c7462f75269f14f669238f8c154a80239cfc1','2023-06-01':'7c4994ce32eba8e0ff6c23d1ec53b85a982be69651ed1f467ffe64c86c66c1d1'}[ver]
    with zipfile.ZipFile(path) as z:
        k=next(n for n in z.namelist() if n.endswith('vdjdb_full.txt'))
        df=pd.read_csv(z.open(k),sep='\t',dtype=str,keep_default_na=False,low_memory=False)
    df['source_row']=np.arange(1,len(df)+1)
    df=df.rename(columns={'cdr3.alpha':KEY[0],'cdr3.beta':KEY[1],'antigen.epitope':'epitope','reference.id':'ref','meta.subject.id':'subject','mhc.class':'mhc','method.identification':'method','vdjdb.score':'score'})
    for k in KEY+['epitope']:df[k]=df[k].str.strip().str.upper()
    df['key']=df[KEY[0]]+'|'+df[KEY[1]]
    return df
old=vd('2023-06-01')
oldrefs=set(old.ref);oldkeys=set(old.key)
del old
df=vd('2026-06-03')
dev=development();train=mainset()
devkeys=set(dev[KEY[0]]+'|'+dev[KEY[1]])
meta=pd.read_csv(src/'publications.csv',dtype=str,keep_default_na=False).set_index('pmid')
spcode={'HomoSapiens':1,'MusMusculus':0}
flow=[]
def log(label,x):
    flow.append({'操作后范围':label,'记录数':len(x),'人源':(x.species=='HomoSapiens').sum(),'小鼠':(x.species=='MusMusculus').sum(),'不同配对数':x.key.nunique()})
def paired(x):return x[KEY[0]].ne('')&x[KEY[1]].ne('')
df=df[df.species.isin(spcode)].copy()
log('本版 VDJdb 人和小鼠全部记录（含单链）',df)
df=df[paired(df)].copy()
log('两条链都有记录',df)
df['tet']=df.method.str.lower().str.replace('.','-',regex=False).eq('tetramer-sort')
df['pmid']=df.ref.str.extract('^PMID:([0-9]+)$',expand=False).fillna('')
summary=[]; chosen=[]
for (sp,ref),d in df.groupby(['species','ref']):
    pm=d.pmid.iloc[0]
    n=d.key.nunique()
    if n>=50 and pm:assert pm in meta.index
    pub=meta.loc[pm] if pm in meta.index else {}
    date=pub.get('date','')
    ov=len(set(d.key)&devkeys); h=len(set(d.key)&oldkeys)
    if not pm: reason='无规范 PMID'
    elif n<50:reason='不同配对不足 50'
    elif date<'2023-01-01':reason='2023 年前发表'
    elif ov>0:reason='该研究与原表有相同配对'
    elif ref in oldrefs or h>0:reason='历史版已收录研究或配对'
    elif not d.tet.any():reason='无四聚体分选记录'
    else:reason='候选';chosen.append(d.index.to_numpy())
    summary.append(dict(species=sp,reference=ref,pmid=pm,first_publication=date,author=pub.get('author',''),unique_pairs=n,
                        overlap_raw=ov,overlap_historical=h,source_in_historical=int(ref in oldrefs),tetramer_rows=int(d.tet.sum()),screen=reason))
write(summary,C/'source_screen.csv')
z=df.loc[np.concatenate(chosen)].sort_index().copy()
log('符合来源要求的论文中有配对的记录',z)
z['reason']=''
def reject(mask,why):
    z.loc[z.reason.eq('')&mask,'reason']=why
    log(why+'后保留',z[z.reason.eq('')])
reject(~z.tet,'排除非四聚体分选记录')
reject(~(z[KEY[0]].str.fullmatch('['+AA+']+')&z[KEY[1]].str.fullmatch('['+AA+']+')&z.epitope.ne('')),'排除无效链或空表位')
reject(z.key.isin(devkeys|oldkeys),'排除开发原表或历史版重复配对')
t=z[z.reason.eq('')]
bad=t.groupby('key').epitope.nunique().loc[lambda d:d>1].index
reject(z.key.isin(bad),'排除多肽归属')
t=z[z.reason.eq('')]
bad=t.groupby('key').pmid.nunique().loc[lambda d:d>1].index.union(t.groupby('key').species.nunique().loc[lambda d:d>1].index)
reject(z.key.isin(bad),'排除跨研究或物种归属冲突')
# Paper with mouse and human material: verify against public mouse TCR sample annotations, not against HLA field.
geofile=raw/'GSE309696_filtered_contig_annotations.csv.gz'
assert sha(geofile)=='dd9e27cac1842c4e042799b7dfc2cb85b8e2ec30df80175489b232e51428b9dd'
q=pd.read_csv(geofile,keep_default_na=False)
q=q[q.is_cell & q.high_confidence & q.productive & q.full_length & q.chain.isin(['TRA','TRB'])]
g=q.groupby(['donor','origin','barcode','chain']).cdr3.agg(set).unstack().dropna(subset=['TRA','TRB'])
whole=set();unamb=set();confirmed=set()
for (donor,origin,barcode),row in g.iterrows():
    for a in row.TRA:
        for b in row.TRB:
            key=a+'|'+b
            whole.add(key)
            if len(row.TRA)==len(row.TRB)==1 and origin.split('-')[0] in ('TP','TS'):
                unamb.add(key);confirmed.add((donor,key))
ix=z.pmid.eq('41315082')
assert (z.loc[ix,'species']=='MusMusculus').all()
cur=set(z.loc[ix,'key'])
z['geo_check']=['not_applicable' if p!='41315082' else 'confirmed' if (sub,k) in confirmed else 'absent' if k not in whole else 'no_unique_positive_match' for p,sub,k in zip(z.pmid,z.subject,z.key)]
geoa=dict(vdjdb_pairs=len(cur),any_cell_pair=len(cur&whole),unambiguous_positive=len(cur&unamb),
         matching_sample=len(set(z.loc[ix&z.geo_check.eq('confirmed'),'key'])))
dump(geoa,L/'geo_crosscheck.json')
reject(ix&z.geo_check.ne('confirmed'),'排除未通过原始小鼠细胞唯一配对核查的记录')
sel=z[z.reason.eq('')].drop_duplicates('key')
reject(~z.index.isin(sel.index),'每对只保留首次合格记录')
assert len(sel)==z.reason.eq('').sum()
z.loc[z.reason.eq(''),'reason']='保留'
write(z[['source_row','pmid','species','geo_check','reason']],C/'record_decisions.csv')
write(flow,C/'screen_flow.csv')
out=z[z.reason.eq('保留')].copy()
out['y']=out.species.map(spcode)
for label,d in [('all',dev),('fit',train)]:
    out['new_both_'+label]=(~out[KEY[0]].isin(d[KEY[0]])&~out[KEY[1]].isin(d[KEY[1]])).astype(int)
    out['new_peptide_'+label]=(~out.epitope.isin(d.epitope)).astype(int)
out['date']=out.pmid.map(meta.date);out['author']=out.pmid.map(meta.author)
out['new_since_2024_05']=(out.date>='2024-06-01').astype(int)
out['pair_id']=['EXT%05d'%i for i in range(1,len(out)+1)]
out=out[['pair_id','source_row','pmid','author','date','species','y']+KEY+['epitope','mhc','score','geo_check','new_both_all','new_both_fit','new_peptide_all','new_peptide_fit','new_since_2024_05']]
assert not out.duplicated(KEY).any() and len(out)==out.pair_id.nunique() and len(set(out.y))==2
write(out,C/'external_pairs.csv')
co=out.groupby(['pmid','author','date','species'],as_index=False).agg(n=('y','size'),peptides=('epitope','nunique'),strict=('new_both_all','sum'),novel_peptide=('new_peptide_all','sum'),score_zero=('score',lambda x:(x=='0').sum()))
co['doi']=co.pmid.map(meta.doi);co['url']=co.pmid.map(meta.url)
write(co,C/'studies.csv')
dump(dict(timestamp=datetime.now().isoformat(),external_sha=sha(C/'external_pairs.csv'),protocol_sha=sha('验证方案_评分前锁定.md'),clean_script_sha=sha('data/scripts/01_clean.py'),frozen_classifiers=sha(L/'model_freeze.csv')),L/'before_scoring.json')
print(pd.DataFrame(flow).to_string(index=False));print(geoa);print(co.iloc[:,:9].to_string(index=False));print(out.groupby(['species','mhc']).size())
