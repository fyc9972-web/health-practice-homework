# 分析代码与数据获取

这里保留了统计检验、五折划分、模型比较及外部验证的主要实验脚本。若只需检查论文数值，直接运行上一级目录中的[核对结果.py](../核对结果.py)。下文说明完整实验需要的额外输入。训练流程依赖固定版本的数据与中间文件，仓库未包含整套离线环境。

## 数据和版本

| 用途 | 来源及版本 | 对应输入 |
| --- | --- | --- |
| 开发数据 | [MixTCRpred 固定提交](https://github.com/GfellerLab/MixTCRpred/blob/acd6f57444bde675840890207c74ca3b0c7ffac2/full_training_set_146pmhc.csv) | full_training_set_146pmhc.csv |
| 预训练序列表示 | [ESM-2 8M 固定版本](https://huggingface.co/facebook/esm2_t6_8M_UR50D/tree/c731040fcd8d73dceaa04b0a8e6329b345b0f5df) | 配置、词表、分词器与 model.safetensors |
| 外部研究及历史重叠核对 | [VDJdb 发布页](https://github.com/antigenomics/vdjdb-db/releases) | vdjdb-2026-06-03.zip 和 vdjdb-2023-06-01.zip |
| 一项外部研究的配对核对 | [GEO GSE309696](https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE309696) | GSE309696_filtered_contig_annotations.csv.gz |
| 示意图 | [PDB 1AO7](https://www.rcsb.org/structure/1AO7) | 仅用于图 1，不参与分类 |

完整实验使用 Python 3.12，依赖版本见 [requirements-full.txt](requirements-full.txt)。请遵循各数据源和模型的使用条件。按原始字节保存输入文件，避免用电子表格软件另存后改变原始行号或校验值。

## 运行顺序与核对要点

1. **筛选和分折。** 在 [重修版_20261218](实验快照/重修版_20261218/) 目录中运行 `python run.py`，脚本会在开发原表缺失时尝试从固定版本获取。也可用 `--source` 指定原表路径。若只需统计分布和检验，使用 `python run.py --describe-only`。主分析按双链配对去重并排除多肽归属，核对 14,064 对。该脚本还保留了早期基线比较，论文中的模型差值以第 2 步的 5,000 次配对重抽样为准。
2. **内部比较。** [Embedding 实验](实验快照/Embedding实验_20261220/) 的 `input/oof.csv` 保留了原始行号、分组、折号和基线分数。将开发原表放入同一 input 目录，模型文件放入该实验的 model 目录。依次执行 `python 01_embed.py`、`python 02_models.py --fresh`、`python 03_scores.py`。检查 results 下的向量、逐对预测和汇总表。各模型共用分折和 0.5 判断阈值。绘制降维图时可把环境变量 TCR_ROOT 指向实验快照目录并建立其子目录“步骤三读图”，再运行[主成分分析脚本](论文代码/pca.py)。主成分仅用来展示。
3. **外部验证。** 先阅读[评分前确定的验证方案](实验快照/独立外部验证/验证方案_评分前锁定.md)。在[独立外部验证](实验快照/独立外部验证/)目录下，将前一步的开发原表、input/oof.csv、results/embedding_640.npz 放入当前 input 目录，模型文件放入 input/model。目录内已提供原研究题录和固定的内部汇总表。将两版 VDJdb 和 GEO 文件放在 data/raw。先运行 `python analysis/scripts/01_fit.py` 固定模型，再运行 `python data/scripts/01_clean.py`，随后按编号运行 analysis/scripts 中的 02_external.py、03_metrics.py 和 04_verify.py。外部数据只用于评估。
4. **一致性检查。** 实验脚本保留原始哈希校验，尤其是外部模型拟合所用的开发向量。不同硬件或软件版本产生的向量即便数值接近，文件哈希也可能不同，此时脚本会停止。请检查输入和环境，保留校验。若没有匹配的快照，仍可通过上一级的核对程序复算已存预测的指标。

仓库中的[结果复核](../核对结果.py)覆盖主分析、外部全体和严格子集。完整重训另需下载上表所列数据与模型，并生成符合校验的开发向量。
