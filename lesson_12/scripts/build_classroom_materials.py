"""Build the evidence figures, completed classroom checklist and runnable notebook."""
import csv
import hashlib
import json
import os
import platform
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / '.deps'))
sys.path.insert(0, str(BASE / 'scripts'))
os.environ.setdefault('MPLCONFIGDIR', str(BASE / '.mplconfig'))
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib.font_manager import FontProperties
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
import nbformat
import run_experiments as rx

OUT = BASE / 'results'
TABLE = OUT / 'tables'
FIG = OUT / 'figures'
FIG.mkdir(parents=True, exist_ok=True)
FONT = FontProperties(fname='C:/Windows/Fonts/msyh.ttc').get_name()
plt.rcParams.update({'font.family': FONT, 'axes.unicode_minus': False,
                     'font.size': 10, 'axes.spines.top': False, 'axes.spines.right': False,
                     'axes.titleweight': 'bold', 'axes.labelcolor': '#233843',
                     'text.color': '#233843', 'axes.edgecolor': '#9aabb3',
                     'grid.alpha': .18, 'savefig.facecolor': 'white'})
COLORS = ['#147D92', '#D37B35', '#765C9C']
names = {'Nearly unregularized': '近似无惩罚', 'L1': 'L1', 'L2': 'L2', 'Elastic Net': 'Elastic Net',
         'L2 C=1': 'L2 C=1', 'L2 C=0.01': 'L2 C=0.01'}

def read(name):
    return pd.read_csv(TABLE / name)

def savefig(fig, stem):
    fig.savefig(FIG / (stem + '.png'), dpi=220, bbox_inches='tight')
    fig.savefig(FIG / (stem + '.pdf'), bbox_inches='tight')
    plt.close(fig)

def mdtable(headers, rows):
    return '\n'.join(['| ' + ' | '.join(map(str, headers)) + ' |',
                      '| ' + ' | '.join(['---'] * len(headers)) + ' |'] +
                     ['| ' + ' | '.join(map(str, row)) + ' |' for row in rows])

comparison = read('E1-comparison.csv')
test = comparison.query("split == 'locked_test'")
coef = read('E1-coefficients.csv').pivot(index='feature', columns='model', values='coefficient')
path = read('E1-path.csv')
grid = read('E2-cv-grid.csv')
folds = read('E2-nested-folds.csv')
metrics = read('E3-metrics.csv').iloc[0]
ci = read('E3-bootstrap.csv').set_index('metric')
cal = read('E3-calibration.csv')
best = grid.query('selected == 1').iloc[0]
outer_mean, outer_sd = folds.outer_auc.mean(), folds.outer_auc.std(ddof=1)
gap = best.mean_auc - outer_mean
cal_summary = cal.drop_duplicates('model')[['model', 'C', 'auc', 'brier']]
cal_summary.to_csv(TABLE / 'E3-calibration-summary.csv', index=False, encoding='utf-8-sig')
pd.DataFrame([dict(selected_model=best.model, selected_C=best.C, selected_cv_auc=best.mean_auc,
                   selected_cv_sd=best.sd_auc, nested_outer_mean=outer_mean,
                   nested_outer_sd=outer_sd, selected_minus_nested=gap)]).to_csv(
    TABLE / 'E2-summary.csv', index=False, encoding='utf-8-sig')

# Preserve exact sample roles for subsequent inspection and reuse.
X, y, features = rx.load_wdbc()
train, val, dev, locked = rx.split_wdbc(y)
source = pd.read_csv(rx.WDBC)
split = source[['sample_id', 'malignant']].copy()
split['role'] = ''
for label, ids in [('train', train), ('validation', val), ('locked_test', locked)]:
    split.loc[ids, 'role'] = label
split['in_development'] = split.index.isin(dev).astype(int)
split.to_csv(TABLE / 'sample-splits.csv', index=False, encoding='utf-8-sig')
split.groupby('role').agg(n=('malignant','size'), positives=('malignant','sum')).reset_index().to_csv(
    TABLE / 'split-summary.csv', index=False, encoding='utf-8-sig')
fixed = rx.model('L2', 1.0).fit(X[train], y[train])
prob = fixed.predict_proba(X[locked])[:, 1]
pd.DataFrame(dict(sample_id=source.iloc[locked].sample_id.to_numpy(), malignant=y[locked],
                  probability=prob, predicted=(prob >= .5).astype(int))).to_csv(
    TABLE / 'E3-locked-test-predictions.csv', index=False, encoding='utf-8-sig')

# Checks evaluate the data boundaries and results, rather than matching a reference answer.
assert X.shape == (569, 30) and y.sum() == 212
assert np.isfinite(X).all() and set(np.unique(y)) == {0, 1}
assert source.sample_id.is_unique
assert not ({'sample_id', 'malignant', 'split'} & set(features))
assert set(train).isdisjoint(val) and set(dev).isdisjoint(locked)
assert set(train) | set(val) == set(dev)
assert len(train) == 341 and len(val) == len(locked) == 114
assert int(metrics.tp + metrics.fn) == int(metrics.positives) == 42
assert int(metrics.tn + metrics.fp) == 72
recomputed = rx.scores(y[locked], prob)
for key in ['auc', 'sensitivity', 'specificity', 'brier', 'tp', 'fn', 'tn', 'fp']:
    assert np.isclose(recomputed[key], metrics[key])
assert len(test) == 4 and len(grid) == 12 and len(folds) == 5
assert np.all(ci.ci_low <= ci.estimate) and np.all(ci.estimate <= ci.ci_high)
assert (ci.n_bootstrap == 2000).all()
assert (cal.groupby('model').n.sum() == 455).all()
assert (cal.groupby('model').positives.sum() == 170).all()
checks = dict(status='passed', data_shape=list(X.shape), malignant=int(y.sum()),
              missing_values=int(np.isnan(X).sum()), duplicate_sample_ids=int(source.sample_id.duplicated().sum()),
              duplicate_feature_rows=int(pd.DataFrame(X).duplicated().sum()),
              checks=['样本与特征数量、标签方向、缺失值', '样本ID唯一，ID/结局/旧划分不进入特征',
                      '训练/验证/测试集合互斥，开发集组成正确', '从保存的固定模型预测独立核算混淆矩阵与指标',
                      '候选数与折数完整，区间顺序有效', '校准各模型分箱合计455例、170例恶性'],
              interpretation='未在数据中发现患者ID或中心字段，不能验证患者重复采样或外部迁移。',
              package_versions=dict(python=platform.python_version(), numpy=np.__version__,
                                    pandas=pd.__version__, matplotlib=matplotlib.__version__))
(OUT / 'verification.json').write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding='utf-8')

# E1: path figures with the required logarithmic C axis.
fig, axs = plt.subplots(1, 2, figsize=(10.3, 3.4), constrained_layout=True)
for kind, color in zip(['L1', 'L2'], COLORS):
    p = path.query('model == @kind')
    axs[0].plot(p.C, p.nonzero, 'o-', color=color, label=kind, ms=4)
    axs[1].plot(p.C, p.validation_auc, 'o-', color=color, label=kind, ms=4)
for ax in axs:
    ax.set_xscale('log'); ax.set_xlabel('C（越小，惩罚越强）'); ax.grid(True); ax.legend(frameon=False)
axs[0].set(ylabel='非零系数个数', ylim=(-1, 32), title='A  稀疏程度')
axs[1].set(ylabel='验证集 AUC', ylim=(.47, 1.015), title='B  验证表现')
axs[1].annotate('L1：全部系数为0，AUC=0.5', (.001, .5), xytext=(.007, .69),
                arrowprops=dict(arrowstyle='->', color='#607782'), fontsize=8)
savefig(fig, 'E1-regularization-path')

fig, axs = plt.subplots(1, 2, figsize=(10.3, 3.6), constrained_layout=True)
for kind, color in zip(['L1', 'L2', 'Elastic Net'], COLORS):
    g = grid.query('model == @kind')
    axs[0].plot(g.C, g.mean_auc, 'o-', label=kind, color=color)
axs[0].scatter([best.C], [best.mean_auc], marker='*', s=180, color='#233843', zorder=5, label='选中配置')
axs[0].set(xscale='log', xlabel='C', ylabel='五折平均 AUC', title='A  开发集内选参（12个候选）')
axs[0].legend(frameon=False, fontsize=8); axs[0].grid(True)
axs[1].plot(folds.fold, folds.outer_auc, 'o-', color=COLORS[0], label='外层留出折 AUC')
axs[1].axhline(outer_mean, color=COLORS[0], linestyle='--', label=f'外层均值 {outer_mean:.4f}')
axs[1].axhline(best.mean_auc, color=COLORS[1], linestyle=':', label=f'选中候选五折均值 {best.mean_auc:.4f}')
axs[1].set(xticks=range(1, 6), xlabel='外层折', ylabel='AUC', title='B  外层评价整个调参流程', ylim=(.975, 1.001))
axs[1].legend(frameon=False, fontsize=8); axs[1].grid(True)
savefig(fig, 'E2-tuning-and-outer-scores')

fig, axs = plt.subplots(1, 3, figsize=(10.6, 3.7), constrained_layout=True)
for ax, (kind, g), color in zip(axs, cal.groupby('model', sort=False), COLORS):
    g = g.query('n > 0')
    ax.plot([0, 1], [0, 1], '--', color='#acb9bd', linewidth=1)
    ax.plot(g.mean_probability, g.observed_fraction, 'o-', color=color, markersize=4)
    for row in g.itertuples():
        ax.annotate(f'n={row.n}', (row.mean_probability, row.observed_fraction),
                    xytext=(5 if row.observed_fraction < .85 else -6,
                            7 if row.observed_fraction < .85 else -14), textcoords='offset points',
                    ha='left' if row.observed_fraction < .85 else 'right', fontsize=7.5)
    first = g.iloc[0]
    ax.set(xlim=(-.03, 1.03), ylim=(-.03, 1.03), xlabel='平均预测恶性概率',
           title=f'{names[kind]}\nAUC {first.auc:.4f} · Brier {first.brier:.4f}')
    ax.set_aspect('equal'); ax.grid(True)
axs[0].set_ylabel('实际恶性比例')
savefig(fig, 'E3-calibration')

def box(ax, xy, wh, text, color='#EAF3F5', fontsize=10):
    x, yy = xy; w, h = wh
    ax.add_patch(FancyBboxPatch((x, yy), w, h, boxstyle='round,pad=0.008,rounding_size=.012',
                              edgecolor='#c6d9df', facecolor=color))
    ax.text(x+w/2, yy+h/2, text, ha='center', va='center', fontsize=fontsize, linespacing=1.55)

def arrow(ax, a, b):
    ax.annotate('', xy=b, xytext=a, arrowprops=dict(arrowstyle='->', color='#617b88', lw=1.4))

fig, ax = plt.subplots(figsize=(10, 5.3)); ax.set(xlim=(0,1), ylim=(0,1)); ax.axis('off')
box(ax, (.20,.87), (.60,.10), '开发集 455 例；锁定测试集 114 例始终隔离', fontsize=11)
box(ax, (.02,.64), (.62,.14), '示例：外层第1折的训练部分 364 例\n只有这些数据进入内层4折选参')
box(ax, (.72,.64), (.26,.14), '外层留出 91 例\n不参与任何选择', '#FCF0E5')
box(ax, (.02,.39), (.62,.17), '每个候选 × 每个内层折\n内层训练：fit 标准化 + 逻辑回归\n内层验证：只 transform / predict，计算 AUC')
box(ax, (.02,.16), (.62,.15), '用内层平均 AUC 选出配置\n在外层训练364例上重新 fit 完整 Pipeline')
box(ax, (.72,.16), (.26,.15), '只在此处评分\n外层 AUC\n重复5轮汇总', '#FCF0E5')
arrow(ax,(.38,.87),(.33,.78)); arrow(ax,(.67,.87),(.85,.78))
arrow(ax,(.33,.64),(.33,.56)); arrow(ax,(.33,.39),(.33,.31))
arrow(ax,(.64,.235),(.72,.235)); arrow(ax,(.85,.64),(.85,.31))
ax.text(.5,.045,'最终模型：在全部开发集内重新选参并拟合；E3仍评价事先规定的L2（C=1）教学对照。',
        ha='center', fontsize=9, color='#617b88')
savefig(fig, 'E2-nested-flow')

fig, ax = plt.subplots(figsize=(10, 4.0)); ax.set(xlim=(0,1),ylim=(0,1)); ax.axis('off')
texts = [
 '120位患者 × 5,000特征：先锁定预测时点、结局窗口、可用测量；建立患者ID',
 '外层按患者分组并分层 → 留出患者完全隔离；先核查每折阳性/阴性人数',
 '仅在外层训练患者中：内层分组CV；填补 → 标准化 → 筛选 → 惩罚与C选择',
 '内层OOF预测按预设规则定阈值 → 外层训练集重拟合 → 外层患者评分',
 '汇总内部证据 → 全开发集内重做选择并冻结流程 → 独立外院/时间队列验证']
for i, t in enumerate(texts):
    yy=.83-i*.18
    box(ax,(.02,yy),(.96,.13),t, '#FCF0E5' if i==4 else '#EAF3F5', fontsize=10)
    if i<4: arrow(ax,(.5,yy),(.5,yy-.05))
savefig(fig, 'Q4-patient-validation-plan')

# A shared content model keeps Word and Markdown versions consistent.
pages = []
def page(title, subtitle=''):
    p = {'title':title,'subtitle':subtitle,'blocks':[]}; pages.append(p); return p
def para(p, text): p['blocks'].append(('p',text))
def heading(p, text): p['blocks'].append(('h',text))
def table(p, headers, rows): p['blocks'].append(('table',headers,rows))
def picture(p, stem, caption, width=16): p['blocks'].append(('image',stem,caption,width))

p = page('第12讲｜课堂任务完成清单', '过拟合的对抗：正则化与验证策略 · 2026年12月2日')
para(p, '课堂主问题：内部 AUC 很高，是否足以支持到另一家医院使用？本清单依照20页课件完成必做 E1–E3 与 Q4，所有数值来自本次实际运行。')
heading(p, '课程要求与完成状态')
table(p, ['完成项','课件页','本次交付'], [
 ['☑ Q1 / E1','5–11','四模型系数与测试指标；两项特征对照；正则化路径'],
 ['☑ Q2 / E2','12–14','12个候选曲线；五个外层折结果；嵌套流程图'],
 ['☑ Q3 / E3','15–17','混淆矩阵；分子分母；2,000次bootstrap；三模型校准'],
 ['☑ Q4','18–19','患者分组、折内操作、阈值与外部验证的一页方案'],
 ['☑ 课堂复盘','2、20','3W、证据修订、翻转课堂讲解与待补证据']])
heading(p, '3W：可检验的起始判断')
para(p, '以下为本清单整理的分析预期，并非用户课前作答的原始记录。已知：正则化可约束系数，AUC 衡量排序。尚缺：是否存在调参泄露、阈值表现、概率校准、独立来源评价。下一步：在相同划分中比较惩罚，隔离选参与评价，再报告指标与不确定性。')
heading(p, '数据与操作边界')
para(p, '真实公开 WDBC：569份样本、30个连续特征，恶性212、良性357；malignant=1为阳性。源文件来自 lesson_11/data/wdbc.csv，已原样复制至本讲 data/wdbc.csv。剔除 sample_id、malignant 与旧 split 列后建模。无缺失值，样本ID无重复；数据没有患者分组和中心字段。')
table(p,['数据角色','样本数','恶性/良性','用途'],[
 ['训练','341','127 / 214','E1与E3固定模型拟合'], ['验证','114','43 / 71','E1正则化路径'],
 ['开发=训练+验证','455','170 / 285','E2调参与嵌套评价；E3折外校准'],
 ['锁定测试','114','42 / 72','预设模型对照与固定L2评价，不据此调参']])
para(p, '统一种子42，按标签分层划分。固定阈值0.5；E1四个预设模型共享测试集，E3复用其中预设L2预测。这属于同一次教学评估，不能视为两份独立证据，也不能按测试排名再选模型。')

p = page('Q1｜L1、L2和Elastic Net改变了什么？', '知识讲解 → 已完成操作 → 实测发现 · 课件第5–11页')
heading(p, '重点知识')
para(p, '正则化在逻辑回归损失中增加系数惩罚。L1 惩罚 Σ|β|，能产生零系数；L2 惩罚 Σβ²，主要做整体收缩；Elastic Net 混合两者，本次 l1_ratio=0.5。C 是惩罚强度的倒数：C越小，惩罚越强。标准化必须在训练部分拟合，使不同量纲的特征受到可比较的约束。')
para(p, '提高样本代表性、限制模型复杂度和设计严格评价是三类互补办法。树的深度、Boosting早停、神经网络dropout是课件中的类比；本次编程按要求集中于逻辑回归。')
heading(p, '做了什么')
para(p, '将 StandardScaler 与逻辑回归封装为 Pipeline，仅用341份训练样本拟合。预设近似无惩罚L2（C=10⁶）及 L1、L2、Elastic Net（均C=1）；用 |系数|>10⁻⁶ 统计非零数。下表均为114份锁定测试样本、阈值0.5的结果。')
table(p,['模型','非零数','平均|β|','AUC','敏感度','特异度'],[
 [names[r.model],r.nonzero,f'{r.mean_abs_coefficient:.3f}',f'{r.auc:.4f}',f'{r.sensitivity:.3f}',f'{r.specificity:.3f}'] for r in test.itertuples()])
heading(p, '发现了什么：系数结构')
table(p,['标准化特征','近似无惩罚','L1','L2','Elastic Net'],[
 [f, *[f'{coef.loc[f,k]:.4f}' for k in ['Nearly unregularized','L1','L2','Elastic Net']]]
 for f in ['mean_radius','mean_concave_points']])
para(p, 'mean_radius在L1中为0，而mean_concave_points在L1中仍有较大权重，说明稀疏不是把每个系数等比例缩小。L2保留30项，平均绝对系数由21.812降至0.548；Elastic Net保留25项。相关特征会重新分配权重，不能要求每一个系数都按相同比例缩小，也不能把系数大小直接当作因果效应。')
heading(p, '回答课堂问题')
para(p, 'L1将特征从30减至14，测试AUC仍为0.9960；L2为0.9954。L1敏感度39/42，L2为40/42，差一个恶性样本的检出数，不能据此断定两者错误病例集合完全相同。Elastic Net与L2的AUC只差0.0013，单次测试不足以证明更稳健。应进一步看配对差异区间、重复验证和外部验证；L1特征稳定性本次未另做bootstrap。')

p = page('Q1｜从欠拟合到惩罚过弱', '正则化路径：训练341，验证114 · C轴取对数')
heading(p,'重点知识与操作')
para(p,'惩罚过强会压掉有效信号，惩罚过弱可能拟合训练噪声。对L1、L2分别扫描 C=0.001、0.003、0.01、0.03、0.1、0.3、1、3、10、100；每个点都重新在训练集内拟合标准化和模型，只读取验证AUC。')
picture(p,'E1-regularization-path','图1｜L1、L2非零系数数量及验证AUC随C的变化。来源：E1-path.csv。')
heading(p,'发现了什么')
table(p,['路径位置','实际结果','课堂解释'],[
 ['L1 C≤0.003','0项系数；验证AUC=0.5000','只有截距，给所有人相同概率，明显欠拟合'],
 ['L1 C=1','14项；验证AUC=0.9948','稀疏与排序能力可以同时保留'],
 ['L1 C=100','30项；训练AUC=1.0000，验证0.9964','训练完全分开并不保证泛化继续改善'],
 ['L2 C=0.001→100','始终30项；平均|β| 0.040→3.259','主要改变收缩幅度，而非特征个数']])
para(p,'本次L1非零数依次为0、0、2、4、5、7、14、21、29、30。L1验证AUC在C=3时为0.9967，C=100时为0.9964；本例差异很小，只能说明增大C未持续提高验证分数，不能夸大为已证明严重过拟合。')
heading(p,'为什么近似无惩罚模型系数特别大？')
para(p,'本次近似无惩罚模型训练AUC=1.0000、平均|β|=21.812，但测试AUC=0.9828。训练数据近乎可分且特征相关，弱惩罚允许系数变大，将概率推向0和1；这增加对个别样本和数据变化的敏感性。C=10⁶仍是有限的L2惩罚，应称“近似无惩罚”。')

p = page('Q2｜怎样选参数，又怎样评价选择？', '开发集455份；普通五折与外5折/内4折嵌套CV · 课件第12–14页')
heading(p,'重点知识')
para(p,'普通CV可以选择配置；从同一组CV结果中取最高均值后直接报告，会有选择带来的乐观偏差。嵌套CV把整个调参过程放进外层训练部分，外层留出折只评价。外层各折可以选出不同配置，被评价的对象是建模流程。')
heading(p,'做了什么')
para(p,'只使用开发集455份。候选为L1/L2/Elastic Net × C={0.01,0.1,1,10}，共12个；所有预处理都置于Pipeline中。普通CV与外层均采用相同的分层五折（shuffle=True, seed=42）；每个外层训练集再独立进行四折搜索（seed=42+折号）。')
table(p,['普通CV选择结果','五折均值','折间样本SD'],[[f'{best.model}，C={best.C:g}',f'{best.mean_auc:.4f}',f'{best.sd_auc:.4f}']])
table(p,['外层折','训练/留出','所选配置','内层最高均值','外层AUC'],[
 [r.fold,f'{r.n_train} / {r.n_outer}',f'{r.model}，C={r.C:g}',f'{r.inner_best_auc:.4f}',f'{r.outer_auc:.4f}'] for r in folds.itertuples()])
picture(p,'E2-tuning-and-outer-scores','图2｜候选曲线与外层各折得分。左图连线表示各候选五折均值，SD见原始CSV。',15.8)
heading(p,'发现了什么')
para(p,f'嵌套外层AUC均值={outer_mean:.4f}，样本SD={outer_sd:.4f}；普通CV选中均值比它高{gap:.4f}（{gap*100:.2f}个百分点）。两者接近，与WDBC信号较强、仅12个候选相符；这个差值也混合了外层训练规模和重采样波动，不能当作精确的偏差估计，更不能据此认定嵌套验证没有必要。')

p = page('Q2｜每一步到底能看到哪些数据？', '一个外层折的完整数据流程')
picture(p,'E2-nested-flow','图3｜外层第1折示例：内层选择、外层评价，标准化随每次训练重新拟合。')
heading(p,'操作核对')
table(p,['阶段','允许使用','禁止参与的部分'],[
 ['内层训练','内层训练折：fit标准化与模型','内层验证折、外层留出折、锁定测试集'],
 ['内层选择','内层验证折：预测、比较AUC','外层留出折、锁定测试集'],
 ['外层重拟合','外层全部训练数据：重新fit完整Pipeline','外层留出折、锁定测试集'],
 ['外层评价','外层留出折：transform、预测和评分','不得根据外层得分反向改变搜索方案'],
 ['最终开发','全部开发集内重新搜索、拟合','测试与外部队列不得定C、筛特征、定阈值']])
para(p,'本次E2评价的是选择流程；E3按课件使用事先规定的L2（C=1）、训练341份，不是把E2选中的模型在455份上重训后拿去测试。两者恰好配置相同，但训练范围不同，结果角色不能混淆。')

p = page('Q3｜AUC之外，还要交代什么？', '固定L2（C=1），锁定测试114份，阈值0.5 · 课件第15–17页')
heading(p,'重点知识')
para(p,'AUC反映排序；敏感度与特异度反映某个阈值下的决策；校准比较概率与实际发生率；区间描述不确定性。AUC很高，并不保证预测30%的人群就有30%发生结局。')
heading(p,'做了什么：先核算分母')
table(p,['实际类别','预测恶性（≥0.5）','预测良性（<0.5）','合计'],[
 ['恶性','TP=40','FN=2','42'], ['良性','FP=1','TN=71','72'], ['合计','41','73','114']])
para(p,'敏感度=TP/(TP+FN)=40/42=0.9524；特异度=TN/(TN+FP)=71/72=0.9861。即漏检2份恶性样本，误报1份良性样本。')
heading(p,'做了什么：估计不确定性')
para(p,'固定模型与阈值，将测试标签和预测概率成对、等概率有放回抽样，每次抽114份，保留同时含两类的2,000次重采样；种子42。取指标分布2.5%和97.5%分位数作为95%百分位bootstrap区间，不重新训练模型。')
table(p,['指标','点估计','95% bootstrap区间'],[
 [label,f'{ci.loc[key,"estimate"]:.4f}',f'[{ci.loc[key,"ci_low"]:.4f}, {ci.loc[key,"ci_high"]:.4f}]']
 for key,label in [('auc','AUC'),('sensitivity','敏感度'),('specificity','特异度'),('brier','Brier分数')]])
heading(p,'发现了什么')
para(p,f'AUC={metrics.auc:.4f}，但恶性样本只有42份，敏感度区间下限仍为{ci.loc["sensitivity","ci_low"]:.3f}。高点估计与相对宽的区间可以同时存在，不能以“接近1”掩盖有限阳性样本带来的不确定性。')
heading(p,'课堂易错点')
para(p,'折间SD描述不同验证折之间的表现波动，不是95%置信区间。这里的bootstrap区间只反映固定模型在同来源测试样本上的抽样不确定性，未覆盖重新训练、重新选参或换医院的全部变异；区间上界为1也不代表没有误差或可直接临床使用。')

p = page('Q3｜排序很高，概率就一定准确吗？', '455份开发样本的五折折外预测；五个等宽概率箱')
heading(p,'重点知识与操作')
para(p,'每份开发样本都由没有训练过它的模型产生概率。比较L2的C=10⁶、1、0.01；按[0,0.2)、[0.2,0.4)、[0.4,0.6)、[0.6,0.8)、[0.8,1]分箱。图中横轴为箱内平均预测，纵轴为观察恶性比例，标出每个非空箱的样本数。Brier=平均(p−y)²，越小越好；它综合概率误差，不是纯校准指标。')
picture(p,'E3-calibration','图4｜虚线为理想校准。来源：E3-calibration.csv；小箱折线仅供描述，不代表精确风险曲线。')
table(p,['模型','OOF AUC','OOF Brier'],[
 [names[r.model],f'{r.auc:.4f}',f'{r.brier:.4f}'] for r in cal_summary.itertuples()])
heading(p,'发现了什么')
weak = cal[(cal.model == 'Nearly unregularized') & (cal.lower == .8)].iloc[0]
strong = cal[(cal.model == 'L2 C=0.01') & (cal.lower == .2)].iloc[0]
middle = cal[(cal.model == 'L2 C=0.01') & (cal.lower == .4)].iloc[0]
para(p,f'惩罚很弱：最高风险箱n={int(weak.n)}，平均预测{weak.mean_probability:.3f}，实际恶性比例{weak.observed_fraction:.3f}，概率偏极端。惩罚很强：预测约{strong.mean_probability:.3f}的一箱n={int(strong.n)}，实际比例{strong.observed_fraction:.3f}；预测约{middle.mean_probability:.3f}的一箱n={int(middle.n)}，实际比例{middle.observed_fraction:.3f}，提示概率被压向中间。')
para(p,'C=1的Brier最低，整体更接近对角线，但中间概率箱只有7–11份样本，不宜把局部偏离解释为稳定规律。三模型AUC均超过0.98，概率表现仍明显不同；正则化越强也不意味着校准越好。')
heading(p,'回答课堂问题')
para(p,'对本次C=0.01模型，预测约28%的一组实际恶性约16%；因此“AUC高→概率准”的判断不成立。区分度和校准应一起报告。这里是WDBC诊断标签比例，不能直接解释为未来发病风险或另一家医院的患病率。')

p = page('Q4｜小样本高维数据的一页验证方案', '教学假设：120位患者、5,000个特征、部分重复采样；目标是预测新患者结局')
picture(p,'Q4-patient-validation-plan','图5｜方案设计，尚未对假设数据执行；重复样本始终随患者分组。',15.5)
heading(p,'划分与预测对象')
para(p,'预先规定纳入人群、基线预测时点与结局窗口，排除预测时点之后的信息。主分析每位患者用预先规定的基线测量形成一行；如需聚合重复测量，只用预测时点之前的信息并锁定规则。患者ID是划分单位，任何保留的重复记录不得跨折。')
para(p,'120人不足以支持稳定的单次留出时，全部用于开发，采用StratifiedGroupKFold嵌套评价。先尝试外5/内4折，逐折核查患者数和阳性/阴性数；若评价折任一类少于约5人，降为3折或更少并重复划分。5人只是教学可行性下限，不能保证精度；阳性人数未知，不承诺五折一定可行。')
heading(p,'建模与阈值放置')
para(p,'每个内层训练折依次拟合：缺失填补→标准化→可选的方差/监督筛选→正则化逻辑回归。缺失率筛选与筛选数量等规则也不得用全体数据学习。内层CV选择惩罚类型、C及筛选参数；阈值仅根据内层OOF预测和预设临床规则确定（如敏感度≥0.90时特异度最高），不根据外层结果修改。外层训练集重拟合后，用冻结阈值对外层患者评价。')
heading(p,'冻结、外部验证与报告')
para(p,'报告外层各折、均值/SD和重复划分分布，明确属于内部证据；最终在全开发集内重做选择，冻结测量、填补、标准化、筛选、系数和阈值。另收集目标人群独立外院或后续时间队列，按患者报告AUC、TP/FN/TN/FP、敏感度/特异度、校准图与Brier；外部固定模型用患者成对bootstrap≥2,000次估计区间。保留多条记录时按患者聚类重采样。需重训流程不确定性时另行重采样整个流程。')
heading(p,'用本次数字支持两项选择')
para(p,f'① E2选中CV均值{best.mean_auc:.4f}，外层均值{outer_mean:.4f}：选参和评价分层隔离。② E3强惩罚模型预测{strong.mean_probability:.3f}的一组实际{strong.observed_fraction:.3f}，而AUC仍>0.98：保留校准与外部验证。E1的L1保留14/30特征只能支持稀疏建模，不能保证5,000特征中的标志物稳定。当前尚无该120人数据及外部队列，不能声称已完成实测验证。')

p = page('课堂复盘｜哪些证据改变了判断？', '课件第2、20页：回到开场问题，准备翻转课堂讲解')
heading(p,'重点知识—做了什么—发现了什么')
table(p,['重点知识','已经做的操作','获得的证据'],[
 ['L1稀疏，L2收缩','相同数据对照四类惩罚','L1 14项，L2 30项；AUC均约0.995'],
 ['C越小惩罚越强','扫描10个C并画路径','L1 C≤0.003时0项、AUC=0.5'],
 ['选择与评价分离','普通五折与嵌套CV',f'选择均值{best.mean_auc:.4f}；外层{outer_mean:.4f}'],
 ['报告阈值与区间','核算矩阵、2,000次bootstrap','40/42检出，71/72排除；区间并不全都窄'],
 ['高AUC不保证校准','三模型折外校准与分箱','预测约0.28的一组实际约0.16'],
 ['外部验证不可替代','制定Q4患者级完整流程','完成设计；外部队列实测仍待取得']])
heading(p,'可用于课堂交流的判断修订')
para(p,'预期“系数小、AUC高即可更可信”，需要改成“惩罚先改善拟合方式，再通过独立评价检验”。E1说明稀疏不必然损害排序；E2说明选中的高分应与外层评价区分；E3说明同样高的AUC可以配上不同的概率误差。是否能在新医院使用，还缺目标人群的外部验证与阈值适用性证据。')
heading(p,'翻转课堂讲解提纲')
para(p,'第一步，用mean_radius在L1为0、L2为0.4942解释稀疏与收缩。第二步，指着图3说明标准化在哪里fit、C在哪里选、外层何时评分。第三步，用40/42和校准箱的28%对16%说明AUC遗漏什么。最后，用Q4说明如何保证重复患者不跨折，以及外部证据从哪里来。')
heading(p,'本次结果的适用范围')
para(p,'这是单一公开诊断数据的教学分析；没有患者分组或中心字段，不能核实患者跨样本重复或中心间迁移。没有证明L1入选特征稳定，没有进行可选Golub实验、可选Heart Disease多中心练习或临床效用评价。课件中这些可选案例的参考数字未冒充本次实测结果。')
heading(p,'后续待补')
para(p,'☐ 获得目标人群、预测时点和重复采样信息；☐ 按临床漏诊/误报代价预设阈值规则；☐ 取得独立外部数据并评价校准与区间；☐ 如需解释标志物，另做折内选择稳定性分析。期刊风格课堂实践报告按用户安排另行制作，本次交付为课堂操作与完成清单。')

p = page('复现与证据索引', '原始数据、参数、软件版本与可执行文件')
settings = json.loads((TABLE / 'run-settings.json').read_text(encoding='utf-8'))
heading(p,'如何复现')
para(p,'在 E:\\健康实践\\lesson_12 打开终端：python scripts/run_experiments.py；然后运行 python scripts/build_classroom_materials.py。课件提取命令：python scripts/extract_slides.py。也可打开 notebook/lesson12_completed.ipynb，按单元格执行。')
para(p,f'Python {settings["python"]}；scikit-learn {settings["sklearn"]}；NumPy {settings["numpy"]}；pandas {pd.__version__}；matplotlib {matplotlib.__version__}。课件教师参考使用scikit-learn 1.9.0；本次遵从原requirements的1.8.0，报告采用本次运行值。L2用lbfgs；L1/Elastic Net用saga；max_iter=10000，随机种子42。')
para(p,'本次scikit-learn及其配套依赖安装在本目录.deps，由实验脚本优先加载；文档和图形使用现有python-docx、pandas、matplotlib、nbformat。data/wdbc.csv为原数据字节副本，未修改相邻课程文件；旧split不参与本讲划分。')
heading(p,'表与图在哪里')
table(p,['文件（相对于results）','证据用途'],[
 ['tables/E1-comparison.csv / E1-coefficients.csv','四模型指标、全部30项系数'],
 ['tables/E1-path.csv','20个路径点：非零数、系数、训练/验证AUC'],
 ['tables/E2-cv-grid.csv / E2-nested-folds.csv','12候选均值/SD；5个外层配置与AUC'],
 ['tables/E2-summary.csv','两种均值、外层样本SD、均值差'],
 ['tables/E3-metrics.csv / E3-bootstrap.csv','阈值矩阵、指标及95%区间'],
 ['tables/E3-calibration.csv / E3-calibration-summary.csv','三个模型全部分箱与OOF汇总'],
 ['tables/sample-splits.csv / split-summary.csv','569份样本本讲划分及类别数量'],
 ['tables/E3-locked-test-predictions.csv','114份样本固定L2预测，供核算'],
 ['tables/run-settings.json / verification.json','运行参数与数据SHA256；核查结果'],
 ['figures/*.png、*.pdf','5张图，含嵌套流程与Q4方案'],
 ['../materials/课件逐页提取.md','20页课件正文与备注，便于核对要求']])
heading(p,'数据来源与完整性')
para(p,'UCI Breast Cancer Wisconsin (Diagnostic)，Wolberg、Street、Mangasarian；DOI: 10.24432/C5DW2B，CC BY 4.0。课程CSV由sklearn内置数据导出，阳性方向已改为恶性=1；课程sample_id不是临床患者ID。数据文件SHA256：'+settings['data_sha256'])
para(p,'已核查：特征数、样本数、标签方向、缺失与重复样本ID；训练/验证/测试集合互斥；固定模型逐例预测重算指标与E3一致；各校准模型分箱合计455份、170份恶性。详见 verification.json。')

# Appendix: all bins allow the plotted calibration points to be checked numerically.
p = page('附录｜校准分箱的完整课堂记录', '开发集五折OOF预测；每个模型总计455份，其中恶性170份')
for kind, group in cal.groupby('model', sort=False):
    heading(p,names[kind])
    table(p,['概率箱','n','恶性数','平均预测','观察比例'],[
      [f'[{r.lower:.1f}, {r.upper:.1f}{"]" if r.upper == 1 else ")"}', int(r.n),int(r.positives),
       f'{r.mean_probability:.4f}' if r.n else '—', f'{r.observed_fraction:.4f}' if r.n else '—'] for r in group.itertuples()])
para(p,'每个非空概率箱对应图4的一个点。观察比例=恶性数/n；n小的概率箱会受个别样本明显影响。这里只报告描述性校准，没有从这些箱估计稳定的临床阈值，也没有把开发集OOF评价与锁定测试评价混在一起。')

(OUT / 'checklist-content.json').write_text(json.dumps(pages, ensure_ascii=False, indent=2), encoding='utf-8')

# Word styling and layout.
doc = Document()
sec = doc.sections[0]
sec.page_height, sec.page_width = Cm(29.7), Cm(21)
sec.top_margin, sec.bottom_margin = Cm(1.45), Cm(1.4)
sec.left_margin, sec.right_margin = Cm(2.0), Cm(2.0)
sec.header_distance, sec.footer_distance = Cm(.65), Cm(.65)
normal = doc.styles['Normal']
normal.font.name = 'Calibri'; normal.font.size = Pt(9.5)
normal.element.rPr.rFonts.set(qn('w:eastAsia'),'Microsoft YaHei')
normal.paragraph_format.line_spacing = 1.12
normal.paragraph_format.space_after = Pt(4)
for key, size, color in [('Title',22,'173D4D'),('Heading 1',14,'173D4D'),('Heading 2',11,'147D92')]:
    style = doc.styles[key]; style.font.name='Calibri'; style.font.size=Pt(size); style.font.color.rgb=RGBColor.from_string(color)
    style.element.rPr.rFonts.set(qn('w:eastAsia'),'Microsoft YaHei')
    style.paragraph_format.space_before=Pt(7); style.paragraph_format.space_after=Pt(4)
    style.paragraph_format.keep_with_next=True
header = sec.header.paragraphs[0]
header.text='生物医学数据科学  /  LESSON 12                                      课堂完成清单'
header.style='Caption'; header.runs[0].font.color.rgb=RGBColor.from_string('617B88')
footer = sec.footer.paragraphs[0]; footer.alignment=2
footer.add_run('正则化与验证策略  ·  ')
fld = OxmlElement('w:fldSimple'); fld.set(qn('w:instr'),'PAGE'); footer._p.append(fld)
for run in footer.runs: run.font.size=Pt(8)

md = '# 第12讲 课堂任务完成清单\n\n'
for idx, p in enumerate(pages):
    if idx: doc.add_page_break()
    doc.add_heading(p['title'],0 if idx==0 else 1)
    if p['subtitle']:
        sub=doc.add_paragraph(p['subtitle']); sub.runs[0].font.size=Pt(9); sub.runs[0].font.color.rgb=RGBColor.from_string('617B88')
    md += '## '+p['title']+'\n\n'+p['subtitle']+'\n\n'
    for b in p['blocks']:
        if b[0]=='p':
            doc.add_paragraph(b[1]); md += b[1]+'\n\n'
        elif b[0]=='h':
            doc.add_heading(b[1],2); md += '### '+b[1]+'\n\n'
        elif b[0]=='image':
            paragraph=doc.add_paragraph(); paragraph.alignment=1
            paragraph.add_run().add_picture(str(FIG/(b[1]+'.png')), width=Cm(b[3]))
            paragraph.paragraph_format.space_after=Pt(2)
            cap=doc.add_paragraph(b[2]); cap.paragraph_format.space_after=Pt(6)
            for run in cap.runs: run.font.size=Pt(8); run.font.color.rgb=RGBColor.from_string('617B88')
            md += f'![{b[2]}](figures/{b[1]}.png)\n\n{b[2]}\n\n'
        elif b[0]=='table':
            headers, rows=b[1:]
            t=doc.add_table(rows=1, cols=len(headers)); t.style='Table Grid'
            for cell, text in zip(t.rows[0].cells,headers): cell.text=str(text)
            for row in rows:
                for cell, text in zip(t.add_row().cells,row): cell.text=str(text)
            repeat=OxmlElement('w:tblHeader'); t.rows[0]._tr.get_or_add_trPr().append(repeat)
            for i, row in enumerate(t.rows):
                pr=row._tr.get_or_add_trPr(); pr.append(OxmlElement('w:cantSplit'))
                for cell in row.cells:
                    cell.vertical_alignment=1
                    shd=OxmlElement('w:shd'); shd.set(qn('w:fill'),'173D4D' if i==0 else ('F0F5F7' if i%2 else 'FFFFFF')); cell._tc.get_or_add_tcPr().append(shd)
                    for paragraph in cell.paragraphs:
                        paragraph.paragraph_format.space_after=Pt(3); paragraph.paragraph_format.space_before=Pt(3)
                        paragraph.paragraph_format.line_spacing=1.08
                        for run in paragraph.runs:
                            run.font.size=Pt(8.5); run.bold=i==0
                            if i==0: run.font.color.rgb=RGBColor(255,255,255)
            spacer = doc.add_paragraph()
            spacer.paragraph_format.space_after=Pt(0)
            spacer.paragraph_format.line_spacing=Pt(2)
            for run in spacer.runs: run.font.size=Pt(2)
            md += mdtable(headers, rows)+'\n\n'

doc.core_properties.title='第12讲课堂清单：正则化与验证策略'
doc.core_properties.subject='E1–E3实测结果、知识讲解与Q4验证方案'
doc.core_properties.author='课堂实践'
doc.save(OUT/'第12讲_课堂完成清单.docx')
(OUT/'第12讲_课堂完成清单.md').write_text(md,encoding='utf-8')

nb = nbformat.v4.new_notebook()
nb.cells = [nbformat.v4.new_markdown_cell('# 第12讲：课堂操作与证据复核\n\n配套已完成清单位于 `../results/第12讲_课堂完成清单.docx`。原始结果已保存，以下单元格可重跑E1–E3并展示证据。'),
 nbformat.v4.new_code_cell("from pathlib import Path\nimport sys, subprocess\nBASE = Path.cwd()\nif BASE.name == 'notebook':\n    BASE = BASE.parent\nassert (BASE / 'scripts/run_experiments.py').exists()\nif (BASE / '.deps').exists():\n    sys.path.insert(0, str(BASE / '.deps'))\nimport pandas as pd\nfrom IPython.display import display, Image\nprint(BASE)"),
 nbformat.v4.new_code_cell("# 重跑课程规定的全部实验；只读本讲data，输出至本讲results/tables。\nsubprocess.run([sys.executable, str(BASE/'scripts/run_experiments.py')], cwd=BASE, check=True)"),
 nbformat.v4.new_code_cell("# 生成图表、清单，并进行数据与指标核查。\nsubprocess.run([sys.executable, str(BASE/'scripts/build_classroom_materials.py')], cwd=BASE, check=True)"),
 nbformat.v4.new_markdown_cell('## Q1：四模型对照与正则化路径'),
 nbformat.v4.new_code_cell("e1 = pd.read_csv(BASE/'results/tables/E1-comparison.csv')\ndisplay(e1.query(\"split == 'locked_test'\"))\ndisplay(pd.read_csv(BASE/'results/tables/E1-coefficients.csv').pivot(index='feature',columns='model',values='coefficient').loc[['mean_radius','mean_concave_points']])\ndisplay(Image(filename=str(BASE/'results/figures/E1-regularization-path.png')))"),
 nbformat.v4.new_markdown_cell('## Q2：选择与评价分开'),
 nbformat.v4.new_code_cell("display(pd.read_csv(BASE/'results/tables/E2-cv-grid.csv'))\ndisplay(pd.read_csv(BASE/'results/tables/E2-nested-folds.csv'))\ndisplay(pd.read_csv(BASE/'results/tables/E2-summary.csv'))\ndisplay(Image(filename=str(BASE/'results/figures/E2-nested-flow.png')))"),
 nbformat.v4.new_markdown_cell('## Q3：指标、区间与校准'),
 nbformat.v4.new_code_cell("for name in ['E3-metrics.csv','E3-bootstrap.csv','E3-calibration.csv']:\n    display(pd.read_csv(BASE/'results/tables'/name))\ndisplay(Image(filename=str(BASE/'results/figures/E3-calibration.png')))"),
 nbformat.v4.new_markdown_cell('## Q4：验证方案（设计，未对假设数据执行）\n\n详见清单Q4一页说明；外部验证仍需取得独立数据。'),
 nbformat.v4.new_code_cell("display(Image(filename=str(BASE/'results/figures/Q4-patient-validation-plan.png')))\nprint((BASE/'results/verification.json').read_text(encoding='utf-8'))")]
nb.metadata={'kernelspec':{'display_name':'Python 3','language':'python','name':'python3'},'language_info':{'name':'python','version':platform.python_version()}}
nbformat.write(nb,BASE/'notebook'/'lesson12_completed.ipynb')
print('Created checklist DOCX/Markdown, 5 figures (PNG/PDF), evidence tables and notebook.')
print(f'E2 selected={best.mean_auc:.6f}; outer={outer_mean:.6f} +/- {outer_sd:.6f}; gap={gap:.6f}')
