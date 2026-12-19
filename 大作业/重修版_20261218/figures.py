"""Create corrected, reproducible figures from 重修版/results."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from sklearn.metrics import roc_curve, roc_auc_score

ROOT=Path(__file__).resolve().parent
RES=ROOT/'results'; OUT=ROOT/'figures'; OUT.mkdir(exist_ok=True)
HUMAN='#176B87'; MOUSE='#D9773A'; LENGTH='#7A8186'; LOGISTIC='#2A9D8F'; FOREST='#264653'; NAVY='#17324D'; GRID='#DDE4E8'
plt.rcParams.update({'font.sans-serif':['Microsoft YaHei','SimHei','DejaVu Sans'],'axes.unicode_minus':False,'font.size':10.5,'axes.titlesize':12,'axes.labelsize':10.5,'axes.edgecolor':'#83929B','axes.labelcolor':NAVY,'text.color':'#26343D','xtick.color':'#40515C','ytick.color':'#40515C','legend.frameon':False,'figure.facecolor':'white','axes.facecolor':'white'})
def clean(ax,axis='y'):
    ax.spines['top'].set_visible(False); ax.spines['right'].set_visible(False)
    if axis: ax.grid(axis=axis,color=GRID,linewidth=.8); ax.set_axisbelow(True)
def save(fig,name): fig.savefig(OUT/name,dpi=240,bbox_inches='tight',facecolor='white'); plt.close(fig)
def data_overview():
    c=pd.read_csv(RES/'counts.csv'); fig,axes=plt.subplots(1,2,figsize=(10.6,3.7),gridspec_kw={'wspace':.35})
    for ax,mode in zip(axes,['mhc','peptide']):
        for yi,(y,name) in enumerate([(0,'小鼠'),(1,'人源')]):
            z=c[(c.scope=='all')&(c.human==y)].iloc[0] if mode=='peptide' else c[(c.scope.isin(['MHCI','MHCII']))&(c.human==y)].set_index('scope')
            if mode=='mhc': a,b=int(z.loc['MHCI','rows']),int(z.loc['MHCII','rows']); pct=100*a/(a+b)
            else: pct=100*int(z.largest)/int(z.single)
            ax.barh(yi,pct,color=(MOUSE if y==0 else HUMAN) if mode=='peptide' else LOGISTIC,height=.55)
            ax.barh(yi,100-pct,left=pct,color=('#D7E2E6' if mode=='peptide' else '#E8B85B'),height=.55)
            ax.text(pct/2,yi,f'{pct:.1f}%',ha='center',va='center',color='white',fontweight='bold')
        ax.set_yticks([0,1],['小鼠','人源']); ax.set_xlim(0,100); clean(ax,None)
    axes[0].set_xlabel('原始记录构成（%）'); axes[0].set_title('A  原始记录的 MHC 类别构成',loc='left',color=NAVY,fontweight='bold')
    axes[0].legend(handles=[plt.Rectangle((0,0),1,1,color=LOGISTIC),plt.Rectangle((0,0),1,1,color='#E8B85B')],labels=['MHC-I','MHC-II'],ncol=2,loc='upper center',bbox_to_anchor=(.5,-.28))
    axes[1].set_xlabel('单一抗原归属配对的构成（%）'); axes[1].set_title('B  最大抗原肽组的占比',loc='left',color=NAVY,fontweight='bold')
    axes[1].legend(handles=[plt.Rectangle((0,0),1,1,color=MOUSE),plt.Rectangle((0,0),1,1,color=HUMAN),plt.Rectangle((0,0),1,1,color='#D7E2E6')],labels=['小鼠最大组','人源最大组','其他肽组'],ncol=3,loc='upper center',bbox_to_anchor=(.5,-.28)); fig.subplots_adjust(bottom=.28); save(fig,'fig1_data_overview.png')
def length_distributions():
    d=pd.read_csv(RES/'study_length.csv'); f=pd.read_csv(RES/'features.csv').set_index(['scope','feature'])
    fig,axes=plt.subplots(2,2,figsize=(9.4,6.7),sharey=True,gridspec_kw={'hspace':.28,'wspace':.13})
    for i,scope in enumerate(['all','MHCI']):
        for j,chain in enumerate(['A','B']):
            ax=axes[i,j]; z=d[(d.scope==scope)&(d.chain=='len'+chain)]
            for y,color,label in [(1,HUMAN,'人源'),(0,MOUSE,'小鼠')]:
                q=z[z.human==y].sort_values('length'); ax.plot(q.length,q.share*100,marker='o',ms=3.8,lw=1.9,color=color,label=label)
                ax.axvline(f.loc[(scope,'len'+chain),'human' if y else 'mouse'],color=color,lw=.9,ls=(0,(3,3)),alpha=.75)
            ax.set_xlim(5,25); ax.set_xticks(range(6,25,3)); ax.set_title(f"{'全部去重配对' if scope=='all' else '仅 MHC-I'}  {'CDR3'+('α' if chain=='A' else 'β')}",loc='left',color=NAVY,fontweight='bold'); ax.set_ylabel('组内占比（%）' if j==0 else ''); ax.set_xlabel('CDR3 长度（氨基酸个数）' if i==1 else ''); clean(ax,'y')
    fig.legend(handles=[Line2D([0],[0],color=HUMAN,lw=2,marker='o',label='人源'),Line2D([0],[0],color=MOUSE,lw=2,marker='o',label='小鼠')],loc='upper center',bbox_to_anchor=(.5,.995),ncol=2); save(fig,'fig2_length_distributions.png')
def composition_differences():
    f=pd.read_csv(RES/'features.csv'); aas=list('ACDEFGHIKLMNPQRSTVWY'); order=aas
    fig,axes=plt.subplots(2,2,figsize=(10.4,9.2),sharex=True,gridspec_kw={'hspace':.24,'wspace':.18})
    for i,scope in enumerate(['all','MHCI']):
        for j,chain in enumerate(['A','B']):
            ax=axes[i,j]; z=f[(f.scope==scope)&f.feature.str.startswith(chain+'_')].set_index('feature'); vals=np.array([z.loc[f'{chain}_{aa}','diff']*100 for aa in order]); qs=np.array([z.loc[f'{chain}_{aa}','q'] for aa in order]); yy=np.arange(len(order))
            for k,(v,q) in enumerate(zip(vals,qs)):
                col=HUMAN if v>0 else MOUSE; sig=q<.05; ax.hlines(k,0,v,color=col if sig else '#C6CED3',lw=1.4); ax.plot(v,k,'o',ms=5.2,color=col if sig else 'white',markeredgecolor=col if sig else '#9BA7AF',markeredgewidth=1.1)
            ax.axvline(0,color='#52616B',lw=.9); ax.set_yticks(yy,order,fontsize=8.8); ax.set_title(f"{'全部范围' if scope=='all' else '仅 MHC-I'}  {'CDR3α' if chain=='A' else 'CDR3β'}",loc='left',color=NAVY,fontweight='bold'); ax.set_xlabel('平均组成差：人源 − 小鼠（百分点）'); clean(ax,'x')
    fig.legend(handles=[Line2D([0],[0],marker='o',ls='',color=HUMAN,ms=5.5,label='人源较高，q<0.05'),Line2D([0],[0],marker='o',ls='',color=MOUSE,ms=5.5,label='小鼠较高，q<0.05'),Line2D([0],[0],marker='o',ls='',mfc='white',mec='#9BA7AF',ms=5.5,label='q≥0.05')],loc='upper center',bbox_to_anchor=(.5,.995),ncol=3); save(fig,'fig3_composition_differences.png')
def roc_panels():
    o=pd.read_csv(RES/'oof.csv'); fig,axes=plt.subplots(2,2,figsize=(8.7,8.0),sharex=True,sharey=True,gridspec_kw={'hspace':.23,'wspace':.12}); titles={'grouped':'按抗原肽分组','random':'分层随机划分','MHCI':'仅 MHC-I 分组','drop':'排除最大肽组'}; styles={'length':('仅长度',LENGTH),'logistic':('逻辑回归',LOGISTIC),'forest':('随机森林',FOREST)}
    for ax,scenario in zip(axes.ravel(),['grouped','random','MHCI','drop']):
        z=o[o.scenario==scenario]; ax.plot([0,1],[0,1],ls=(0,(4,3)),lw=1,color='#A9B4BA')
        for m,(name,col) in styles.items():
            fpr,tpr,_=roc_curve(z.y,z[m]); ax.plot(fpr,tpr,lw=1.9,color=col,label=f'{name}  {roc_auc_score(z.y,z[m]):.3f}')
        ax.set_title(titles[scenario],loc='left',color=NAVY,fontweight='bold'); ax.set_aspect('equal'); ax.set_xlim(-.01,1.01); ax.set_ylim(-.01,1.01); ax.legend(title='AUC',loc='lower right',fontsize=8.8,title_fontsize=8.5); ax.set_xlabel('假阳性率'); ax.set_ylabel('真阳性率'); clean(ax,'both')
    save(fig,'fig4_roc.png')
def performance_summary():
    s=pd.read_csv(RES/'scores.csv'); b=pd.read_csv(RES/'bootstrap.csv'); base=s[s.model.isin(['length','logistic','forest'])].query('fold==0').set_index(['scenario','model']); bs=b.set_index(['scenario','model']); scenarios=['grouped','random','MHCI','drop']; names=['按肽分组','分层随机','仅 MHC-I','排除最大组']; models=['length','logistic','forest']; col={'length':LENGTH,'logistic':LOGISTIC,'forest':FOREST}; fig,axes=plt.subplots(1,2,figsize=(10.8,4.1),sharey=True,gridspec_kw={'wspace':.12}); x=np.arange(len(scenarios)); w=.23
    for p,(metric,ci,title) in enumerate([('ba',('ba_low','ba_high'),'A  按配对加权'),('equal_ba',('equal_ba_low','equal_ba_high'),'B  每种抗原肽等权')]):
        ax=axes[p]
        for j,m in enumerate(models):
            v=np.array([base.loc[(sc,m),metric] for sc in scenarios]); lo=np.array([bs.loc[(sc,m),ci[0]] for sc in scenarios]); hi=np.array([bs.loc[(sc,m),ci[1]] for sc in scenarios]); xx=x+(j-1)*w; ax.bar(xx,v,width=w*.9,color=col[m],label={'length':'仅长度','logistic':'逻辑回归','forest':'随机森林'}[m],zorder=2); ax.errorbar(xx,v,yerr=[v-lo,hi-v],fmt='none',ecolor='#273D4A',elinewidth=.9,capsize=2,zorder=3)
        ax.axhline(.5,color='#7D8A92',lw=.9,ls=(0,(4,3))); ax.set_xticks(x,names); ax.set_ylim(.35,1); ax.set_title(title,loc='left',color=NAVY,fontweight='bold'); ax.set_ylabel('平衡准确率'); clean(ax,'y')
    axes[0].legend(loc='upper center',bbox_to_anchor=(1.02,-.12),ncol=3); save(fig,'fig5_performance.png')
if __name__=='__main__':
    data_overview(); length_distributions(); composition_differences(); roc_panels(); performance_summary(); print('\n'.join(str(p) for p in sorted(OUT.glob('*.png'))))
