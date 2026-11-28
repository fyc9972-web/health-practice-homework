# 第11讲课堂操作与清单

本包是已完成的课堂实验材料，包含Q1–Q7、E4修改条件实验及Q8 A设计。完整清单为“课堂清单.md”，图表内嵌于同名Word交付文件。

## 阅读顺序

1. 课堂清单.md：知识点、操作、发现与课堂回答。
2. tables/：适合检查数字的汇总CSV，Q3并列按训练索引升序排序。
3. figures/：9张PNG与可缩放SVG，Q8为评价流程设计。
4. results/：课程全部原始逐轮CSV；modified_experiment/为k=5、50的新实验。
5. fit范围审查.md及scripts/course_experiments_annotated.py：Q4每次fit的信息范围。

## 重现

建议Python 3.12。创建自己的虚拟环境后执行：

```powershell
python -m pip install -r requirements.txt
python scripts/reproduce.py
```

只运行一个实验：

```powershell
python scripts/reproduce.py --experiment E3
```

入口从本包data读取，不访问原E盘路径，不联网获取数据，不重建原始CSV。
默认将新结果写入rerun目录，以保留本次结果；全部运行时包含k=5、50补充实验。
原课程脚本保留其原有输出目录逻辑，因此请通过reproduce.py运行。
原脚本summarize中的个案删除并列排序未指定次级顺序，重现入口与本次清单均已按工作单要求补充升序索引排序。

## 结果的使用边界

- WDBC固定留出集是验证集，不是独立临床测试集。AUC阳性为恶性。
- E4和E5为随机标签模拟；E6随机评分，E7人为中心变化；不解释为医学实证发现。
- CV的折和重复留出结果有相关性，标准差不等于置信区间。
- Q8是流程设计，增强与时间划分未在本次另做实验。
- 课堂基线和补充条件实际运行使用Python 3.12.14、sklearn 1.8.0，详见run_manifest.json。
- E4补充实验预测在执行前写入prediction_before_run.json。其余题“基于概念的预期”为概念推演，不冒充学生原始预测记录。

## 来源

课程来源：所提供的19页课件、学生工作单、实验设计及原课程脚本。
数据来源和许可见data/README.md；真实WDBC来源UCI，DOI 10.24432/C5DW2B，CC BY 4.0。
原数据和课程脚本SHA256记录在run_manifest.json。本包未包含未使用的Golub备选数据。
