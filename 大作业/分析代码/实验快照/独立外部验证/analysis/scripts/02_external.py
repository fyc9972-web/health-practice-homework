"""Inference only. Read locally fitted classifiers after verifying checksums."""
import os
os.environ['HF_HUB_OFFLINE']='1'
from common import *
import torch,joblib
from transformers import EsmModel,EsmTokenizer
from datetime import datetime
from threadpoolctl import threadpool_limits
start=datetime.now().isoformat()
freeze=json.loads((L/'before_scoring.json').read_text(encoding='utf8'))
assert sha(C/'external_pairs.csv')==freeze['external_sha'] and sha(L/'model_freeze.csv')==freeze['frozen_classifiers']
assert sha('验证方案_评分前锁定.md')==freeze['protocol_sha'] and sha('data/scripts/01_clean.py')==freeze['clean_script_sha']
assert sha(I/'model/model.safetensors')=='24c5fa474c48f3b754b86efe752d5f189d2bcd88190fa2270fc92b2ef3034189'
d=pd.read_csv(C/'external_pairs.csv',keep_default_na=False)
torch.set_num_threads(6)
tok=EsmTokenizer.from_pretrained(I/'model',local_files_only=True)
net,info=EsmModel.from_pretrained(I/'model',local_files_only=True,add_pooling_layer=False,use_safetensors=True,output_loading_info=True,attn_implementation='eager')
assert not info['missing_keys'] and not info['mismatched_keys'] and net.config.hidden_size==320 and net.config.num_hidden_layers==6
net.eval().requires_grad_(False)
@torch.inference_mode()
def encode(strings):
    batch=tok(strings,return_tensors='pt',padding=True,return_special_tokens_mask=True)
    mask=batch.pop('special_tokens_mask').eq(0)&batch.attention_mask.bool()
    assert mask.sum(1).tolist()==list(map(len,strings))
    assert not (batch.input_ids==tok.unk_token_id).any()
    for ids1,m,s in zip(batch.input_ids,mask,strings):
        assert ''.join(tok.convert_ids_to_tokens(ids1[m].tolist()))==s
    states=net(**batch).last_hidden_state
    return ((states*mask.unsqueeze(-1)).sum(1)/mask.sum(1,keepdim=True)).numpy()
seq=sorted(set(d[KEY[0]])|set(d[KEY[1]]),key=lambda s:(len(s),s))
idx={t:i for i,t in enumerate(seq)}
print(len(seq),'unique input chains',flush=True)
vec=np.vstack([encode(seq[i:i+128]) for i in range(0,len(seq),128)])
emb=np.column_stack([vec[d[k].map(idx).to_numpy()] for k in KEY])
dev=mainset()
orig=np.load(I/'embedding_640.npz')['embedding']
test=pd.concat([dev.head(3),dev.tail(3)])
check=np.column_stack([encode(list(test[k])) for k in KEY])
err=np.max(abs(np.vstack([orig[:3],orig[-3:]])-check))
assert err<0.0001,err
np.savez(O/'external_embedding.npz',row=d.source_row.to_numpy(),embedding=emb)
xx=feature_sets(d,emb)
mf=pd.read_csv(L/'model_freeze.csv').set_index('model')
pred=d[['pair_id','source_row','pmid','y','mhc','new_both_all','new_both_fit','new_peptide_all','new_peptide_fit','new_since_2024_05']].copy()
with threadpool_limits(limits=1,user_api='blas'):
    for alg in ALGS:
        for key,x in xx.items():
            model=alg+'_'+key;path=M/(model+'.joblib')
            assert sha(path)==mf.loc[model,'sha256']
            clf=joblib.load(path)
            assert list(clf.classes_)==[0,1]
            pred[model]=clf.predict_proba(x)[:,1]
write(pred,O/'predictions.csv')
dump(dict(first_scoring_call=start,finished=datetime.now().isoformat(),n=len(d),n_chains=len(seq),feature_dim=640,dev_checksum_max_error=float(err),pred_sha=sha(O/'predictions.csv'),script_sha=sha(__file__)),L/'external_inference.json')
print('Scored',len(d), 'development re-encode error',err)
