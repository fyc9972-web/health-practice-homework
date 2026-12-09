# 本讲 WDBC 数据副本

`wdbc.csv` 原样复制自 `E:/健康实践/lesson_11/data/wdbc.csv`，没有修改相邻课程数据。

- UCI Breast Cancer Wisconsin (Diagnostic)，DOI: 10.24432/C5DW2B，CC BY 4.0；Wolberg、Street、Mangasarian。
- 课程CSV由scikit-learn内置数据导出：569份样本、30个连续特征，恶性212、良性357。
- `malignant=1`为恶性，与sklearn原始标签方向相反。
- `sample_id`为课程生成编号，不是可核实的临床患者ID；无中心字段。
- `sample_id`、`malignant`与旧`split`均不作为特征。旧划分被忽略，本讲seed=42重新分层划分为341/114/114。
- 本次数据SHA256和实际软件版本见`../results/tables/run-settings.json`；样本划分见`../results/tables/sample-splits.csv`。

来源：https://archive.ics.uci.edu/dataset/17/breast+cancer+wisconsin+diagnostic
