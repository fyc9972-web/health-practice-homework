"""仅对固定的公开课程数据做离线编码。输出行号从 1 起，不含 CSV 表头。"""
import os, hashlib, json, time
from pathlib import Path
os.chdir(Path(__file__).resolve().parent)
os.environ['HF_HUB_OFFLINE']='1'
import torch
from transformers import EsmModel, EsmTokenizer
import numpy as np
import pandas as pd
from datetime import datetime

for d in ['results','logs','figures','cache']: Path(d).mkdir(exist_ok=True)
for p,h in [('model/model.safetensors','24c5fa474c48f3b754b86efe752d5f189d2bcd88190fa2270fc92b2ef3034189'),
 ('input/full_training_set_146pmhc.csv','90653a5753a4f17dbbb76be9ead85f15186069952be973b73e41e2b34e1ecb2a'),
 ('input/oof.csv','8b532a76a7eeff6a918832124a4d1613757e7a63a2a793445556cbe6aca9cd7f')]:
    assert hashlib.sha256(Path(p).read_bytes()).hexdigest()==h,p
raw=pd.read_csv('input/full_training_set_146pmhc.csv',keep_default_na=False)
raw.index+=1
oof=pd.read_csv('input/oof.csv')
ids=np.sort(oof.row.unique())
assert len(ids)==14064
a,b=[raw.loc[ids,col].str.strip().str.upper().to_list() for col in ['cdr3_TRA','cdr3_TRB']]
seq=sorted(set(a+b),key=lambda x:(len(x),x))
idx={s:i for i,s in enumerate(seq)}
torch.set_num_threads(min(6,os.cpu_count() or 1))
tok=EsmTokenizer.from_pretrained('model',local_files_only=True)
net,info=EsmModel.from_pretrained('model',local_files_only=True,add_pooling_layer=False,
        use_safetensors=True,output_loading_info=True,attn_implementation='eager')
assert not info['missing_keys'] and not info['mismatched_keys'],info
net.eval().requires_grad_(False)
assert net.config.hidden_size==320 and net.config.num_hidden_layers==6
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
start=time.time()
print(datetime.now().isoformat(),'unique chains:',len(seq),flush=True)
vectors=[]
for i in range(0,len(seq),128):
    vectors.append(encode(seq[i:i+128]))
    if i%2560==0: print(i,round(time.time()-start,1),'s',flush=True)
v=np.vstack(vectors)
check=[0,len(seq)//3,len(seq)//2,len(seq)-1]
err=float(np.abs(v[check]-encode([seq[i] for i in check])).max())
assert err<0.0001 and np.isfinite(v).all()
ia,ib=[[idx[s] for s in z] for z in [a,b]]
pair=np.column_stack([v[ia],v[ib]])
assert pair.shape==(14064,640)
np.savez('results/embedding_640.npz',row=ids,embedding=pair)
record=dict(model='facebook/esm2_t6_8M_UR50D',revision='c731040fcd8d73dceaa04b0a8e6329b345b0f5df',
            layer=6,pooling='mean of residues only, alpha then beta',shape=list(pair.shape),
            distinct_alpha=len(set(a)),distinct_beta=len(set(b)),unique_chains=len(seq),
            padding_max_abs_error=err,seconds=round(time.time()-start,2),finished=datetime.now().isoformat())
print(record)
Path('logs/embedding.json').write_text(json.dumps(record,indent=2),encoding='utf8')
