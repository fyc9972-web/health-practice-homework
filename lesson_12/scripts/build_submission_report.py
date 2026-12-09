"""Create an editable, journal-style course report from the completed E1–E3 results."""
from pathlib import Path
import html
import json
import re
import sys

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / '.deps'))
import pandas as pd
import pymupdf
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

OUT = BASE / 'results'
SUP = OUT / 'report'
SUP.mkdir(exist_ok=True)
T = OUT / 'tables'
e1 = pd.read_csv(T / 'E1-comparison.csv').query("split == 'locked_test'")
coeff = pd.read_csv(T / 'E1-coefficients.csv').pivot(index='feature',columns='model',values='coefficient')
cv = pd.read_csv(T / 'E2-cv-grid.csv')
folds = pd.read_csv(T / 'E2-nested-folds.csv')
cal = pd.read_csv(T / 'E3-calibration.csv')
ci = pd.read_csv(T / 'E3-bootstrap.csv').set_index('metric')
settings = json.loads((T / 'run-settings.json').read_text(encoding='utf-8'))
best = cv.query('selected == 1').iloc[0]
outer_mean, outer_sd = folds.outer_auc.mean(), folds.outer_auc.std(ddof=1)
model_name = {'Nearly unregularized':'近似无惩罚','L1':'L1','L2':'L2','Elastic Net':'Elastic Net',
              'L2 C=1':'L2，C=1','L2 C=0.01':'L2，C=0.01'}

pages = []
def page(title, label):
    x={'title':title,'label':label,'blocks':[]}; pages.append(x); return x
def text(p,s,kind='p'): p['blocks'].append({'type':kind,'text':s})
def h(p,s): text(p,s,'h')
def eq(p,s,number): p['blocks'].append({'type':'equation','text':s,'number':number})
def tab(p,caption,headers,rows,widths=None,note=''):
    p['blocks'].append({'type':'table','caption':caption,'headers':headers,'rows':rows,'widths':widths,'note':note})
def fig(p,stem,caption,width=16.7):
    p['blocks'].append({'type':'figure','stem':stem,'caption':caption,'width':width})
def flow(p,caption,steps): p['blocks'].append({'type':'flow','caption':caption,'steps':steps})

p = page('正则化与验证策略：从系数约束到可信评价', '方法与实践  /  REGULARIZATION AND VALIDATION')
text(p,'基于乳腺肿块诊断数据的课堂实验','subtitle')
text(p,'Regularization and validation in breast mass classification','english')
text(p,'姓名：________________　学号：________________　课程：生物医学数据科学　第12讲','author')
text(p,'摘要','h')
text(p,'正则化能够限制模型复杂度，但模型是否可信仍取决于评价设计。本实践采用569份WDBC样本及30个连续特征，在固定分层划分下比较近似无惩罚、L1、L2和Elastic Net逻辑回归；通过普通与嵌套交叉验证区分参数选择和流程评价，并考察阈值指标、bootstrap区间及折外概率校准。L1将非零系数从30个降至14个，测试AUC为0.9960；L2保留30个特征，测试AUC为0.9954。普通交叉验证选中配置的平均AUC为0.9958，嵌套外层均值为0.9916。固定L2模型在测试集中检出40/42份恶性样本，正确排除71/72份良性样本。三种惩罚强度的折外AUC均超过0.98，Brier分数却为0.0191–0.0473，表明排序能力与概率准确性需要分别评价。最后据此提出患者级分组、折内预处理和独立外部验证方案。')
text(p,'关键词　正则化；稀疏性；嵌套交叉验证；概率校准；临床预测模型','keywords')
h(p,'1　研究问题与实验协议')
text(p,'内部高AUC可以反映较好的样本排序，却不能单独说明模型在新患者中的误差、预测概率的可靠性及跨中心适用性。本实践围绕三个待检验判断展开：系数稀疏是否必须以预测损失为代价；用于选择参数的最高交叉验证分数是否可直接作为最终表现；高区分度是否同时意味着良好校准。上述判断依次对应E1、E2和E3。[1,2]')
h(p,'1.1　研究对象与数据角色')
text(p,'WDBC记录乳腺肿块细针穿刺图像的细胞核形态特征，包含569份样本，其中恶性212份、良性357份。30个连续输入覆盖形态特征的均值、标准误和极端值；结局定义为malignant=1，即恶性。sample_id和旧split字段不进入模型。本讲以样本为划分单位，随机种子设为42，按结局分层；数据中没有可核查的患者分组或中心字段。[1]')
tab(p,'表1｜各数据部分的样本构成与用途。',['数据部分','n','恶性/良性','分析用途'],[
 ['训练集','341','127 / 214','E1拟合；E3固定L2拟合'],
 ['验证集','114','43 / 71','E1读取正则化路径表现'],
 ['开发集','455','170 / 285','E2调参与流程评价；E3五折折外校准'],
 ['锁定测试集','114','42 / 72','预设模型测试指标与固定L2区间']],
 widths=[2.4,1.1,2.5,11.2],note='开发集=训练集+验证集。四个E1模型事先规定；测试结果仅作教学对照，不据其排名追加选参。')
h(p,'1.2　统一建模条件')
text(p,'输入先通过StandardScaler，再进入逻辑回归；标准化参数只在相应训练部分估计。E1/E3固定模型的训练范围为341份，E2仅使用455份开发样本。固定分类阈值为0.5。L2采用lbfgs，L1和Elastic Net采用saga，max_iter=10,000。各图表均使用本次保存的实验CSV，数值未直接抄用课件参考结果。')

p = page('2　惩罚项如何改变系数结构', 'E1  /  COEFFICIENT STRUCTURE')
h(p,'2.1　原理：拟合损失与系数约束')
text(p,'逻辑回归以线性预测子η=β₀+βᵀz确定恶性概率p=1/(1+e⁻η)。未经约束时，近乎可分的训练数据可使系数不断增大，将拟合概率推向0和1。正则化在经验损失之外引入系数代价；以损失求和表示，目标可写为：')
eq(p,'min  Σᵢ{log[1+exp(ηᵢ)] − yᵢηᵢ} + C⁻¹Rα(β)',1)
eq(p,'Rα(β) = αΣⱼ|βⱼ| + (1−α)Σⱼβⱼ²/2',2)
text(p,'其中截距β₀不受惩罚，z为训练部分标准化后的输入。α=1对应L1，α=0对应L2，0<α<1为Elastic Net；本次混合惩罚取α=0.5。C越小，惩罚越强。L1允许部分系数恰好为零，L2主要收缩系数的整体规模；相关输入存在时，个别系数会重新分配，不能把收缩理解为每个系数等比例变小。[2]')
h(p,'2.2　实践：固定划分下的四模型比较')
text(p,'近似无惩罚模型使用L2、C=10⁶，另三类惩罚固定C=1。全部模型只用341份训练样本拟合，并在同一114份锁定测试样本上比较。非零系数按|β|>10⁻⁶计数，平均|β|在30个标准化系数上计算。')
tab(p,'表2｜四种预设惩罚的系数结构与测试表现。',['模型','非零数','平均|β|','测试AUC','敏感度','特异度'],[
 [model_name[r.model],str(r.nonzero),f'{r.mean_abs_coefficient:.3f}',f'{r.auc:.4f}',f'{r.sensitivity:.4f}',f'{r.specificity:.4f}'] for r in e1.itertuples()],
 widths=[3.9,1.7,2.2,2.5,2.5,2.4],note='测试集n=114，恶性42、良性72；阈值0.5。各模型共享测试样本，结果不是相互独立的重复验证。')
tab(p,'表3｜两个输入的标准化系数。',['特征','近似无惩罚','L1','L2','Elastic Net'],[
 [f,*[f'{coeff.loc[f,m]:.4f}' for m in ['Nearly unregularized','L1','L2','Elastic Net']]]
 for f in ['mean_radius','mean_concave_points']],widths=[5.2,3.0,3.0,3.0,3.0],
 note='系数解释为其他输入固定时，特征增加一个训练标准差对应的对数优势变化；不能作因果解释。')
h(p,'2.3　结果解释')
text(p,'L1保留14/30个特征，测试AUC仍达到0.9960，说明本数据中的部分输入可以由其他相关测量替代。mean_radius在L1中被置零，而mean_concave_points保留2.5922的权重；L2则分别保留0.4942和1.1043。这种差异来自惩罚形式与相关结构，并不说明被置零的变量没有生物学信息。')
text(p,'近似无惩罚模型的平均|β|为21.812，训练AUC为1.0000，测试AUC降至0.9828；L2将平均|β|压至0.548，测试AUC为0.9954。稀疏并未明显损害排序，但L1敏感度为39/42，L2为40/42。两者的AUC仅差0.0007，不能据一次划分认定L1更优。Elastic Net相对L2的AUC增量为0.0013，同样缺乏足以确认优势的差异估计。')

p = page('3　正则化强度与欠拟合的边界', 'E1  /  REGULARIZATION PATH')
h(p,'3.1　原理：强惩罚与弱惩罚的代价')
text(p,'惩罚过强会使模型无法利用有效信号，表现为欠拟合；惩罚过弱则允许系数追随训练样本的局部变化。训练拟合与验证表现因此不必同步改善。标准化是比较惩罚强度的前提：相同信息若仅更换量纲，未经标准化的系数及其惩罚代价会改变。标准化仍须在训练部分估计，不能在划分前利用所有样本。')
h(p,'3.2　实践：L1与L2的参数扫描')
text(p,'保持训练/验证划分不变，分别对L1、L2扫描C=0.001、0.003、0.01、0.03、0.1、0.3、1、3、10、100。每个配置重新拟合完整Pipeline，记录非零系数数、平均绝对系数、训练AUC和验证AUC。图1的横轴采用对数尺度。')
fig(p,'E1-regularization-path','图1｜非零系数数量与验证区分度沿正则化路径的变化。a，L1随C增大逐步保留更多输入，L2始终保留30项。b，极强L1惩罚使预测退化为常数，验证AUC=0.5。训练n=341，验证n=114；曲线连接预设离散配置，不表示连续搜索。来源：E1-path.csv。')
tab(p,'表4｜路径上具有解释意义的配置。',['配置','非零数','训练AUC','验证AUC'],[
 ['L1，C=0.001','0','0.5000','0.5000'], ['L1，C=1','14','0.9971','0.9948'],
 ['L1，C=3','21','0.9993','0.9967'], ['L1，C=100','30','1.0000','0.9964'],
 ['L2，C=0.001','30','0.9861','0.9797'], ['L2，C=100','30','1.0000','0.9961']],widths=[6.0,2.6,4.3,4.3])
h(p,'3.3　结论：复杂度增加不保证验证改善')
text(p,'当C≤0.003时，L1的全部系数均为零；截距仍可反映训练集类别比例，但所有样本得到同一预测概率，故AUC为0.5。C从1增至3后，L1非零项由14增至21，验证AUC由0.9948升至0.9967；继续增至100，训练AUC达到1，验证AUC却为0.9964。后者变化幅度很小，足以否定“训练拟合越充分、验证分数必然越高”，却不足以证明发生了严重过拟合。')
text(p,'L2在整个扫描范围内均保留30项，平均|β|由0.040增至3.259。与L1的变量进入过程不同，L2主要改变权重幅度。因而，特征数量适合刻画L1稀疏程度，却不足以单独描述L2的复杂度；本实践同时保留系数规模和验证表现作为判断依据。')

p = page('4　参数选择与流程评价的分离', 'E2  /  NESTED CROSS-VALIDATION')
h(p,'4.1　原理与实验设计')
text(p,'同一组交叉验证结果既用于选出最高分配置，又被用来报告性能，会把偶然有利的划分纳入选择。嵌套交叉验证在每个外层训练集中独立完成调参，外层留出折仅评价；其对象是“选参并拟合”的完整流程，而非某个固定C。[3]')
text(p,'E2仅使用455份开发样本，比较L1/L2/Elastic Net与C={0.01,0.1,1,10}的12个候选。普通CV及嵌套外层使用相同分层五折；内层为分层四折。标准化与模型共同置于Pipeline，在每个内层训练折重新fit；外层留出折只执行transform、预测与评分。')
flow(p,'图2｜一个外层折的数据边界；全部流程在其余四个外层折中独立重复。',[
 '开发集455份 → 外层训练364份 / 外层留出91份（始终隔离）',
 '仅外层训练364份 → 内层4折：训练折fit标准化与模型，验证折比较AUC',
 '内层选出惩罚和C → 在外层训练364份重新fit完整Pipeline',
 '冻结本轮配置 → 对91份外层留出样本预测、评分 → 汇总5个外层AUC'])
fig(p,'E2-tuning-and-outer-scores','图3｜候选配置的普通五折均值与嵌套外层表现。a，星号标识选中的L2、C=1；b，外层逐折AUC与两种均值。普通五折和外层使用相同划分；两类数值的统计角色不同。来源：E2-cv-grid.csv、E2-nested-folds.csv。',16.3)
tab(p,'表5｜各外层训练集独立选出的配置与外层评价。',['外层折','所选配置','内层最高均值','外层AUC'],[
 [str(r.fold),f'{r.model}，C={r.C:g}',f'{r.inner_best_auc:.4f}',f'{r.outer_auc:.4f}'] for r in folds.itertuples()],widths=[1.8,6.0,4.7,4.7],note='每折训练364份、留出91份。各折所选配置可以不同；这属于流程评价的正常结果。')
h(p,'4.2　结果与推断范围')
text(p,f'普通五折选中L2、C=1，平均AUC={best.mean_auc:.4f}，折间样本SD={best.sd_auc:.4f}；嵌套外层均值={outer_mean:.4f}，样本SD={outer_sd:.4f}。两种均值相差{best.mean_auc-outer_mean:.4f}。本数据区分信号较强、候选数量有限，差距较小并不意味着选择与评价可以合并；该差值还包含外层训练规模及划分波动的影响，不能直接视为精确的选择偏差。')

p = page('5　固定阈值下的误差与不确定性', 'E3  /  THRESHOLD PERFORMANCE AND UNCERTAINTY')
h(p,'5.1　原理：排序、决策与估计精度')
text(p,'AUC可解释为随机抽取一个阳性和一个阴性时，模型将阳性排在阴性之前的概率，平分时计半分。它不指定决策阈值，也不说明漏诊和误报的数量。阈值给定后，敏感度以全部阳性为分母，特异度以全部阴性为分母；阳性样本较少时，少量病例便可明显改变敏感度。')
eq(p,'Sensitivity = TP/(TP+FN),   Specificity = TN/(TN+FP)',3)
text(p,'bootstrap以样本重采样近似统计量的抽样分布。对固定模型而言，标签和预测应成对抽取；若只重采样预测或重新排列标签，便破坏了两者的对应关系。百分位区间回答固定模型在同来源样本中的估计精度，不包含全部重新训练与选参的不确定性。')
h(p,'5.2　实践：固定模型与成对重采样')
text(p,'按课件预设，使用341份训练样本拟合L2、C=1，并在114份锁定测试样本上以0.5为阈值评价。这里没有根据E1测试排名选模型，也没有把E2选中的配置在455份上重训后替换进来。E3与E1的L2共享同一测试预测，不能被视为新的独立验证。')
tab(p,'表6｜阈值0.5下的测试集混淆矩阵。',['实际类别','预测恶性','预测良性','合计'],[
 ['恶性','TP=40','FN=2','42'], ['良性','FP=1','TN=71','72'], ['合计','41','73','114']],widths=[4.2,4.3,4.3,4.4],note='敏感度40/42=0.9524；特异度71/72=0.9861。漏检2份恶性样本，误报1份良性样本。')
text(p,'以种子42从114组“标签—预测”中等概率、有放回抽样，每次仍抽114份；仅保留同时含两类的抽样，共2,000次。以2.5%和97.5%分位数给出95%百分位bootstrap区间。模型系数与阈值全程固定。')
tab(p,'表7｜固定L2模型的测试指标与95%区间。',['指标','点估计','95% bootstrap区间'],[
 [label,f'{ci.loc[k,"estimate"]:.4f}',f'{ci.loc[k,"ci_low"]:.4f}–{ci.loc[k,"ci_high"]:.4f}']
 for k,label in [('auc','AUC'),('sensitivity','敏感度'),('specificity','特异度'),('brier','Brier分数')]],widths=[5.0,4.0,8.2],note='Brier为预测概率与二元结局的均方误差，越小越好；其定义及校准解释见第6节。来源：E3-metrics.csv、E3-bootstrap.csv。')
h(p,'5.3　结论：高点估计不等于充分精确')
text(p,'AUC点估计为0.9954，但敏感度95%区间下限约为0.875。42份恶性样本只支持有限精度的检出率估计，不能把0.9524简化为稳定的“95%检出”。区间上限为1也不意味着真实误差消失，而是部分重采样未抽到原有错误病例。')
text(p,'E2折间SD=0.0057描述不同评价折之间的波动；表7区间来自固定模型的测试样本重采样，二者的对象和生成方式不同。当前结果支持该固定模型在本次同来源留出样本上具有较高区分度，但尚未评价新医院的人群、测量和患病率变化。')

p = page('6　高区分度与概率校准并不等价', 'E3  /  CALIBRATION OF PREDICTED PROBABILITIES')
h(p,'6.1　原理：概率数值是否对应实际比例')
text(p,'区分度关心排序，校准关心预测值与观察比例是否一致。对概率作保持严格排序的单调变换，AUC可以不变，校准却会改变。校准图将相近预测分组，比较组内平均预测和实际阳性比例；点在对角线上仅表示该组描述性一致，不足以证明整条风险函数已准确估计。[4]')
eq(p,'Brier = n⁻¹Σᵢ(pᵢ−yᵢ)²',4)
text(p,'Brier分数衡量概率预测的整体均方误差，同时受校准、区分能力和结局分布影响，不能作为纯校准指标解释。惩罚过弱可产生接近0/1的极端概率；过强惩罚则可能把概率拉向中间，二者均可能偏离实际比例。')
h(p,'6.2　实践：五折折外预测与等宽分箱')
text(p,'在455份开发样本中，对L2的C=10⁶、1、0.01分别进行五折交叉验证，每份样本仅使用未训练过它的模型生成概率。将概率分为五个等宽区间；横轴为箱内平均预测，纵轴为恶性份数/n，空箱不绘制。图4同时标注非空箱样本量。')
fig(p,'E3-calibration','图4｜三种L2惩罚强度的折外概率校准。虚线为理想校准线；每点标注箱内n。各图均来自同一455份开发样本的五折折外预测，恶性170份。最高风险箱和小样本箱需结合n解释，连接线仅辅助阅读。来源：E3-calibration.csv。')
tab(p,'表8｜折外区分度、概率误差及代表性概率箱。',['配置','OOF AUC','OOF Brier','代表性分箱：平均预测 / 观察比例（n）'],[
 ['C=10⁶','0.9827','0.0394','1.000 / 0.947（170）'],
 ['C=1','0.9953','0.0191','0.280 / 0.273（11）'],
 ['C=0.01','0.9913','0.0473','0.281 / 0.161（56）；0.465 / 0.762（21）']],widths=[2.1,2.2,2.3,10.6],note='OOF：out-of-fold，折外预测。此表与表7使用的数据范围不同，不应直接混作同一测试评价。')
h(p,'6.3　结论：惩罚强度仍需检验概率表现')
text(p,'三模型的AUC均大于0.98，Brier分数却存在明显差异。近似无惩罚模型最高风险箱平均预测接近1，但170份样本中实际161份恶性，提示概率过于极端。强惩罚模型把56份样本预测为平均28.1%，实际仅9/56=16.1%；另21份平均预测46.5%，实际16/21=76.2%，说明概率向中间收缩后仍可保留较好排序。')
text(p,'C=1的Brier最低，图形整体更接近对角线，但其中间三个箱仅含11、8、7份样本，局部偏离可能由少数病例驱动。因而本结果支持同时评价排序和概率误差，不支持“惩罚越强，校准越好”。WDBC中的观察比例是诊断标签比例，不能直接转述为未来发病风险。')

p = page('7　小样本高维任务的患者级验证方案', 'Q4  /  A PROPOSED PATIENT-LEVEL VALIDATION DESIGN')
h(p,'7.1　原理：划分单位应与预测对象一致')
text(p,'题设为120位患者、5,000个特征，部分患者存在重复采样，目标为预测新患者。若同一患者记录分散于训练和评价部分，模型可能利用个体相似性，评价对象便从新患者变成已见患者的新记录。高维特征筛选、缺失处理和标准化也会从数据中学习，必须与调参一起限制在训练部分。外部验证则进一步检验人群和测量环境的变化。')
h(p,'7.2　实践方案：从预测时点到冻结流程')
flow(p,'图5｜拟实施的患者级验证流程。该题设数据尚未取得，此处为方案设计。',[
 '规定目标人群、基线时点和结局窗口 → 按预设规则形成每位患者的输入',
 '外层按患者分组并分层 → 留出患者隔离；核查每折阳性与阴性人数',
 '外层训练患者内做内层CV：填补 → 标准化 → 可选筛选 → 惩罚与C选择',
 '以内层折外预测定阈值 → 外层训练重拟合 → 外层患者评分',
 '全开发集内重做选择并冻结 → 独立外院或后续时间队列验证'])
tab(p,'表9｜各环节可使用的数据及预先规定的处理。',['环节','实施规则'],[
 ['预测对象与重复采样','主分析按每人预设基线测量形成一行；如需聚合，只允许使用预测时点以前的信息。保留多条记录时，同一患者全程不得跨折。'],
 ['内部评价与类别数量','优先考察外5/内4折的可行性，逐折核查两类患者数。若评价折任一类少于约5人，降为3折或更少并重复划分；5人仅作教学可行性下限，不代表达到所需精度。'],
 ['预处理与特征筛选','填补、标准化、缺失率/方差筛选及监督筛选仅在内层训练患者中fit；筛选数量与惩罚参数由内层CV选择。不得对全体120人先筛选再划分。'],
 ['阈值与最终模型','预先规定阈值选择规则，例如内层OOF敏感度≥0.90时取特异度最高阈值；不能用外层得分反向调整。最终在全开发集内重做选择并冻结完整流程。'],
 ['外部评价与区间','另收集符合目标定义的独立外院/后续时间患者，报告AUC、混淆矩阵、阈值指标、校准图和Brier。固定模型以患者成对bootstrap≥2,000次给区间；多记录时按患者聚类抽样。']],widths=[3.2,14.0])
h(p,'7.3　设计依据与证据边界')
text(p,'E2的选择均值0.9958与外层均值0.9916说明参数选择和流程评价应分开；E3中预测28.1%的一箱实际仅16.1%，说明外部评价不能仅保留AUC。E1的L1保留14/30项支持稀疏建模的可行性，但不能外推为5,000个输入中的标志物已稳定。')
text(p,'独立测试数据不足时，当前可提供的是分组嵌套验证形成的内部证据。报告外层各折与均值/SD，并描述重复划分分布，不将折间SD写成95%置信区间；如果需要估计重新学习流程的不确定性，还须另行设计重采样与重训。外部队列未取得前，应保留“外部验证尚未完成”的结论。')

p = page('8　讨论、结论与复现说明', 'DISCUSSION  /  CONCLUSIONS AND REPRODUCIBILITY')
h(p,'8.1　对起始判断的修订')
text(p,'本实践未观察到“特征减少必然损害排序”：L1保留14项仍得到0.9960的测试AUC。但稀疏模型在阈值0.5下少检出1份恶性样本，说明特征数和排序指标不能代替实际决策评价。对只要求短变量清单的任务，L1值得进一步考察；对需要稳定保留相关输入的预测任务，L2提供了另一种可行约束，当前数据不足以确定唯一优选。')
text(p,'参数搜索得到的最高均值与流程评价的外层均值虽只差0.0041，二者仍承担不同角色。校准实验进一步显示，即使AUC均高于0.98，概率误差也可以从Brier=0.0191变化至0.0473。原先将“内部高AUC”视为充分证据的判断，因而应修订为：模型选择、阈值表现、概率校准和评价不确定性需共同报告；迁移使用还需独立来源数据。')
h(p,'8.2　局限与下一步')
text(p,'本分析使用单一公开数据集和既定随机划分，测试恶性样本仅42份；模型间的小幅AUC差异未做配对差值区间或显著性检验，不据此给出优劣排序。数据没有患者级分组或中心字段，无法核查潜在患者重复及跨中心适用性。L1特征稳定性未进行重采样重拟合，入选特征不能被直接称为稳定生物标志物。E3的bootstrap固定了模型，不能覆盖训练样本变化带来的全部误差。')
text(p,'后续优先补充目标人群、预测时点、测量过程和患者标识，按临床漏诊/误报代价预设阈值规则，再开展患者级外部评价。当前证据只支持课程设定下的内部比较；Q4提出的是待实施流程，没有将假设数据或课件可选案例当作已完成实验。')
h(p,'8.3　结论')
text(p,'在本次WDBC实验中，正则化显著改变了逻辑回归的系数结构，并保留了较高区分度；但稀疏程度、测试AUC和概率准确性没有可相互替代的对应关系。可信评价的关键是按数据角色隔离预处理、选择和评分，并同时交代固定阈值下的错误数量、校准及不确定性。现有结果尚不能确认模型可直接用于新医院。')
h(p,'数据与复现')
text(p,f'数据：本讲data/wdbc.csv，复制自lesson_11/data/wdbc.csv；569×30，无缺失值，malignant=1为恶性。软件：Python {settings["python"]}、scikit-learn {settings["sklearn"]}、NumPy {settings["numpy"]}。种子42，分类阈值0.5，bootstrap 2,000次。运行命令：python scripts/run_experiments.py。表图原始结果见results/tables/E1-*.csv、E2-*.csv、E3-*.csv；完整参数与数据SHA256见run-settings.json。报告生成脚本为scripts/build_submission_report.py。','small')
h(p,'参考资料')
references = [
 '[1] Wolberg WH, Street WN, Mangasarian OL. Breast Cancer Wisconsin (Diagnostic). UCI Machine Learning Repository. doi:10.24432/C5DW2B.',
 '[2] Zou H, Hastie T. Regularization and variable selection via the elastic net. J R Stat Soc B. 2005;67:301–320. doi:10.1111/j.1467-9868.2005.00503.x.',
 '[3] Varma S, Simon R. Bias in error estimation when using cross-validation for model selection. BMC Bioinformatics. 2006;7:91. doi:10.1186/1471-2105-7-91.',
 '[4] Van Calster B, McLernon DJ, van Smeden M, et al. Calibration: the Achilles heel of predictive analytics. BMC Med. 2019;17:230. doi:10.1186/s12916-019-1466-7.',
 '[5] 第12讲课程资料：《过拟合的对抗：正则化与验证策略》，regularization-validation-pbl.pptx；student-worksheet.md；experiment-design.md；scripts/run_experiments.py。'
]
for ref in references: text(p,ref,'ref')

# Word: all body text, tables, equations and flow diagrams remain native editable objects.
doc=Document()
sec=doc.sections[0]
sec.page_width,sec.page_height=Cm(21),Cm(29.7)
sec.top_margin,sec.bottom_margin=Cm(1.55),Cm(1.5)
sec.left_margin,sec.right_margin=Cm(1.9),Cm(1.9)
sec.header_distance,sec.footer_distance=Cm(.6),Cm(.6)
styles=doc.styles
normal=styles['Normal']
normal.font.name='Times New Roman'; normal.font.size=Pt(10)
normal.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'宋体')
normal.paragraph_format.line_spacing=Pt(14.2)
normal.paragraph_format.space_after=Pt(5)
normal.paragraph_format.widow_control=True
for key,size in [('Title',21),('Heading 1',14),('Heading 2',10.5)]:
    s=styles[key];s.font.name='Times New Roman';s.font.size=Pt(size);s.font.bold=True
    s.font.color.rgb=RGBColor.from_string('243E49')
    s.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'黑体')
    s.paragraph_format.space_before=Pt(7);s.paragraph_format.space_after=Pt(5)
    s.paragraph_format.keep_with_next=True
header=sec.header.paragraphs[0]
header.text='生物医学数据科学　第12讲　　　　　　　　　　　　　　　正则化与验证策略'
for r in header.runs:r.font.size=Pt(8);r.font.color.rgb=RGBColor.from_string('66747C')
footer=sec.footer.paragraphs[0];footer.alignment=2
footer.add_run('课堂实践报告　·　')
field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
for r in footer.runs:r.font.size=Pt(8)

def set_run(run,size=10,bold=False,ea='宋体',color='202E35'):
    run.font.name='Times New Roman';run.font.size=Pt(size);run.bold=bold
    run.font.color.rgb=RGBColor.from_string(color)
    run._element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),ea)

def caption(s):
    p=doc.add_paragraph();p.paragraph_format.line_spacing=Pt(11.5);p.paragraph_format.space_after=Pt(4)
    set_run(p.add_run(s),8.5,color='4E5F68');return p

def border(cell,side,val='nil',size='6',color='4E5F68'):
    pr=cell._tc.get_or_add_tcPr();b=pr.find(qn('w:tcBorders'))
    if b is None:b=OxmlElement('w:tcBorders');pr.append(b)
    ln=OxmlElement('w:'+side);ln.set(qn('w:val'),val);ln.set(qn('w:sz'),size);ln.set(qn('w:color'),color);b.append(ln)

def word_table(b):
    c=caption(b['caption']);c.paragraph_format.keep_with_next=True
    t=doc.add_table(rows=1,cols=len(b['headers']));t.autofit=False
    widths=b.get('widths') or [17.2/len(b['headers'])]*len(b['headers'])
    for col,w in zip(t.columns,widths):col.width=Cm(w)
    for i,value in enumerate(b['headers']):t.rows[0].cells[i].text=str(value)
    for row in b['rows']:
        for cell,value in zip(t.add_row().cells,row):cell.text=str(value)
    repeat=OxmlElement('w:tblHeader');t.rows[0]._tr.get_or_add_trPr().append(repeat)
    for i,row in enumerate(t.rows):
        row._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
        for j,cell in enumerate(row.cells):
            cell.width=Cm(widths[j]);cell.vertical_alignment=1
            for side in ['top','bottom','left','right']:border(cell,side)
            if i==0:border(cell,'top','single','8');border(cell,'bottom','single','5')
            if i==len(t.rows)-1:border(cell,'bottom','single','8')
            for p in cell.paragraphs:
                p.paragraph_format.line_spacing=Pt(12);p.paragraph_format.space_after=Pt(3);p.paragraph_format.space_before=Pt(3)
                p.paragraph_format.keep_with_next=False
                for r in p.runs:set_run(r,8.8,bold=(i==0))
    if b['note']:caption('注：'+b['note'])
    else:
        sp=doc.add_paragraph();sp.paragraph_format.line_spacing=Pt(2);sp.paragraph_format.space_after=Pt(0)

def word_flow(b):
    c=caption(b['caption']);c.paragraph_format.keep_with_next=True
    t=doc.add_table(rows=0,cols=1);t.autofit=False;t.columns[0].width=Cm(17.2)
    for i,step in enumerate(b['steps']):
        cell=t.add_row().cells[0];cell.width=Cm(17.2)
        sh=OxmlElement('w:shd');sh.set(qn('w:fill'),'EDF2F3');cell._tc.get_or_add_tcPr().append(sh)
        for side in ['top','bottom','left','right']:border(cell,side,'single','3','FFFFFF')
        p=cell.paragraphs[0];p.alignment=1;p.paragraph_format.space_before=Pt(3);p.paragraph_format.space_after=Pt(3);p.paragraph_format.line_spacing=Pt(12)
        set_run(p.add_run(('↓　' if i else '')+step),8.7)
        t.rows[-1]._tr.get_or_add_trPr().append(OxmlElement('w:cantSplit'))
    sp=doc.add_paragraph();sp.paragraph_format.line_spacing=Pt(2);sp.paragraph_format.space_after=Pt(0)

for index,p in enumerate(pages):
    if index:doc.add_page_break()
    if index==0:
        label=doc.add_paragraph();set_run(label.add_run(p['label']),8,bold=True,color='526873')
        doc.add_heading(p['title'],0)
    else:doc.add_heading(p['title'],1)
    for b in p['blocks']:
        typ=b['type']
        if typ=='h':doc.add_heading(b['text'],2)
        elif typ=='table':word_table(b)
        elif typ=='flow':word_flow(b)
        elif typ=='figure':
            pp=doc.add_paragraph();pp.alignment=1;pp.paragraph_format.keep_with_next=True
            pp.paragraph_format.space_after=Pt(1)
            pp.add_run().add_picture(str(OUT/'figures'/(b['stem']+'.png')),width=Cm(b['width']))
            caption(b['caption'])
        elif typ=='equation':
            pp=doc.add_paragraph();pp.alignment=1;pp.paragraph_format.line_spacing=Pt(17);pp.paragraph_format.space_after=Pt(5)
            om=OxmlElement('m:oMath');mr=OxmlElement('m:r');mt=OxmlElement('m:t');mt.text=b['text'];mr.append(mt);om.append(mr);pp._p.append(om)
            set_run(pp.add_run('　('+str(b['number'])+')'),9)
        else:
            pp=doc.add_paragraph();size=10;ea='宋体';bold=False;color='202E35'
            if typ=='subtitle':size=11.5;ea='黑体';color='526873'
            elif typ=='english':size=10;color='526873'
            elif typ in ['author','keywords']:size=8.5;color='526873'
            elif typ in ['small','ref']:size=8.6;pp.paragraph_format.line_spacing=Pt(11.7);pp.paragraph_format.space_after=Pt(3)
            set_run(pp.add_run(b['text']),size,bold,ea,color)
doc.core_properties.title='正则化与验证策略：从系数约束到可信评价'
doc.core_properties.subject='第12讲课堂提交报告；E1–E3与Q4'
doc.core_properties.author=''
doc.core_properties.keywords='正则化,嵌套交叉验证,校准,WDBC'
target=OUT/'第12讲_课堂提交报告.docx'
doc.save(target)
(SUP/'report-content.json').write_text(json.dumps(pages,ensure_ascii=False,indent=2),encoding='utf-8')

# A companion PDF is used to check the shared content and provide a stable reading copy.
css='''
@font-face {font-family: song;src:url(simsun.ttc);}
@font-face {font-family: hei;src:url(msyh.ttc);}
@font-face {font-family: times;src:url(times.ttf);}
body {font-family:song;font-size:10pt;line-height:1.25;color:#202e35;}
h1 {font-family:hei;font-size:16pt;line-height:1.2;color:#243e49;margin:0 0 9pt;}
.title {font-size:21pt;}
.label {font-family:times;font-size:8pt;color:#526873;margin-bottom:7pt;}
h2 {font-family:hei;font-size:10.5pt;color:#243e49;margin:8pt 0 4pt;}
p {margin:0 0 5pt;}
.subtitle {font-family:hei;font-size:11.5pt;color:#526873;}
.english {font-family:times;font-size:10pt;color:#526873;}
.author,.keywords {font-size:8.5pt;color:#526873;}
.small,.ref {font-size:8.6pt;line-height:1.2;margin-bottom:3pt;}
.caption {font-size:8.3pt;line-height:1.25;color:#4e5f68;margin:4pt 0;}
.equation {font-family:times;font-size:11pt;text-align:center;margin:7pt 0;}
table {border-collapse:collapse;width:100%;font-size:8.8pt;line-height:1.25;margin:3pt 0 5pt;}
td,th {padding:4pt 3pt;text-align:left;vertical-align:middle;}
th {border-top:1pt solid #4e5f68;border-bottom:.5pt solid #4e5f68;font-weight:bold;}
tr:last-child td {border-bottom:1pt solid #4e5f68;}
.flow {border:0;font-size:8.7pt;margin:0 0 4pt;}
.flow td {text-align:center;background:#edf2f3;border:2pt solid white;padding:4pt;}
img {display:block;width:100%;}
'''
archive=pymupdf.Archive([str(BASE),'C:/Windows/Fonts'])
e=html.escape
pdf=pymupdf.open();layouts=[]
for index,p in enumerate(pages):
    fragments=[]
    if index==0:fragments.append('<p class="label">'+e(p['label'])+'</p>')
    fragments.append('<h1'+(' class="title"' if index==0 else '')+'>'+e(p['title'])+'</h1>')
    for b in p['blocks']:
        typ=b['type']
        if typ=='h':fragments.append('<h2>'+e(b['text'])+'</h2>')
        elif typ=='equation':fragments.append('<p class="equation">'+e(b['text'])+'　('+str(b['number'])+')</p>')
        elif typ=='figure':
            fragments.append('<img src="results/figures/'+b['stem']+'.png"><p class="caption">'+e(b['caption'])+'</p>')
        elif typ=='flow':
            fragments.append('<p class="caption">'+e(b['caption'])+'</p><table class="flow">')
            for k,s in enumerate(b['steps']):fragments.append('<tr><td>'+('↓　' if k else '')+e(s)+'</td></tr>')
            fragments.append('</table>')
        elif typ=='table':
            fragments.append('<p class="caption">'+e(b['caption'])+'</p><table><tr>')
            for k,head in enumerate(b['headers']):
                width=(b['widths'][k]/sum(b['widths'])*100) if b.get('widths') else (100/len(b['headers']))
                fragments.append(f'<th style="width:{width:.2f}%">'+e(str(head))+'</th>')
            fragments.append('</tr>')
            for row in b['rows']:fragments.append('<tr>'+''.join('<td>'+e(str(v))+'</td>' for v in row)+'</tr>')
            fragments.append('</table>')
            if b['note']:fragments.append('<p class="caption">注：'+e(b['note'])+'</p>')
        else:fragments.append('<p class="'+typ+'">'+e(b['text'])+'</p>')
    pp=pdf.new_page(width=595.28,height=841.89)
    spare,scale=pp.insert_htmlbox(pymupdf.Rect(54,45,541,797),''.join(fragments),css=css,archive=archive)
    assert spare>=0
    pp.insert_htmlbox(pymupdf.Rect(54,18,541,38),'<p style="font-size:7.5pt;color:#66747c">生物医学数据科学　第12讲　　　　　　　　　　　　　　正则化与验证策略</p>',css=css,archive=archive)
    pp.insert_htmlbox(pymupdf.Rect(54,810,541,833),f'<p style="text-align:right;font-size:7.5pt;color:#66747c">课堂实践报告　·　{index+1}</p>',css=css,archive=archive)
    layouts.append({'page':index+1,'title':p['title'],'scale':scale,'spare_height':spare})
pdf.set_toc([[1,p['title'],i+1] for i,p in enumerate(pages)])
pdf.set_metadata({'title':doc.core_properties.title,'subject':doc.core_properties.subject})
pdf.subset_fonts();pdf.save(OUT/'第12讲_课堂提交报告.pdf',garbage=4,deflate=True)
(SUP/'layout-check.json').write_text(json.dumps(layouts,ensure_ascii=False,indent=2),encoding='utf-8')
previews=SUP/'previews';previews.mkdir(exist_ok=True)
for i in range(len(pdf)):pdf[i].get_pixmap(matrix=pymupdf.Matrix(1.3,1.3)).save(previews/f'page-{i+1:02d}.png')
print('Created:',target)
print('Pages:',len(pdf),'minimum PDF content scale:',min(x['scale'] for x in layouts))
print('Editable objects:',len(doc.tables),'tables/flows;',len(doc.element.findall('.//'+qn('m:oMath'))),'equations')
