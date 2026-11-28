# 第 11 课 欠拟合与过拟合的识别

## 结果入口

- [课堂重点](results/课堂重点.md)
- [AI 学习对话摘录](results/AI学习对话摘录.md)
- [课堂操作与清单](results/课堂操作与清单.docx)
- [课堂实践报告可编辑 Word](results/欠拟合与过拟合_课堂实践报告_可编辑版.docx)
- [课堂实践报告 PDF](results/欠拟合与过拟合_课堂实践报告.pdf)
- [完整实验结果与复现说明](results/experiments/README.md)

本课完成 Q1–Q7 对照实验、修改 E4 特征数的补充实验，以及 Q8 A 的新患者评价流程设计。实践报告按照操作、图表、知识解释展开；学习对话保留实际提问，整理了从术语理解到检查代码和评价范围的学习过程。

## 课堂要求与提交位置

| 课堂要求 | 已提交内容 |
| --- | --- |
| 工作单或改写后的回答 | 课堂操作与清单、课堂重点、12 页实践报告 |
| Q1–Q7 结果表和图 | [逐轮 CSV](results/experiments/results/)、[汇总 CSV](results/experiments/tables/)、[PNG 与 SVG 图件](results/experiments/figures/)及报告 |
| 至少修改一个实验条件 | [E4 的 k=5、50 结果与运行前预测](results/experiments/modified_experiment/)，报告第 7 部分 |
| Q8 流程图或审查记录 | 完成 A；报告第 11 部分及[单独流程图](results/experiments/figures/Q8-evaluation-workflow.svg) |
| AI 学习过程 | [实际提问与解释整理](results/AI学习对话摘录.md)，含代码证据及后续自测 |

Word 报告含 8 张带内嵌数据表的原生图表、2 幅可编辑流程图和 15 张数据或术语表。图表可在 Word 中编辑数据、曲线和坐标文字；流程图可修改框、箭头和文字。PDF 保留本课 results 中已有的报告版本，便于直接阅读。

## 目录与使用

| 目录 | 内容 |
| --- | --- |
| results/ | 课堂重点、学习对话、清单、报告及实验附件 |
| data/ | WDBC 和两份模拟数据、字段与来源说明 |
| slides/ | 19 页课堂 PPT |
| scripts/ | 课程原实验脚本及课件构建脚本 |
| materials/ | 原课程说明、空白工作单、实验设计、教师参考和版式样稿 |

materials/student-worksheet.md 是原始空白模板；已完成的回答在 results 中。原说明见 [course-original-README.md](materials/course-original-README.md)。

## 复现已提交的实验

在 lesson_11 目录运行：

```powershell
python -m pip install -r results/experiments/requirements.txt
python results/experiments/scripts/reproduce.py
```

只运行一项，例如 E4：

```powershell
python results/experiments/scripts/reproduce.py --experiment E4
```

复现入口读取操作包内的数据副本，默认把新结果写入 results/experiments/rerun，不覆盖已提交的 CSV。全部运行包含 k=5、50；单独运行 E4 使用基线 k=20。原课程脚本的默认输出位置保持原样，复现本次成果请使用上述入口。

本次保存的结果使用 Python 3.12.14、scikit-learn 1.8.0、基础随机种子 1111。环境与输入哈希见 [run_manifest.json](results/experiments/run_manifest.json)。Q3 并列排名按工作单要求使用训练索引升序，审查说明见 [fit 范围审查](results/experiments/fit范围审查.md)。

## 结果解释范围

WDBC 的固定留出记录多次用于教学比较，属于验证数据。E4–E7 是机制模拟；Q8 为流程设计，增强、时间划分和真实临床外部验证没有在本次另做实验。重复交叉验证的折并非独立实验，折间标准差不等于置信区间。

数据来源、字段及许可见 [data/README.md](data/README.md)。保留课程材料原有说明和公开数据署名。
