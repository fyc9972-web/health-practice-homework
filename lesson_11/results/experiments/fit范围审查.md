# Q4 fit 范围审查

对应带注释脚本 `scripts/course_experiments_annotated.py`。注释只解释信息边界，不改变实验算法。

## E3 标准化

错误 scaler 在训练398条与验证171条合计569条的X上 fit；正确 scaler 只在训练398条X上 fit。
两个分支的逻辑回归均只在398条训练X/y上 fit。验证171条只做transform和predict_proba后计算AUC，验证标签不参与fit。

## E4 特征筛选

每轮标签置乱后共有180条，分层五折每折训练144、验证36。
全局 SelectKBest.fit_transform(X,y) 看到全部180条及标签，因此看到了之后每折的36条验证标签。
该错误分支后续的scaler和模型虽只fit训练144条，但无法消除上游已发生的泄露。
正确分支整个Pipeline.fit(data[a],y[a])让SelectKBest、scaler和逻辑回归均只fit当折144条；验证36条仅transform/predict。
同一轮每折重新拟合；20轮各用新的置乱标签与指定随机种子。

## 可定位的 fit 行

- 第 170 行：`scaler = StandardScaler().fit(X_all if scope == 'all_X_leaky' else X_tr)`
- 第 172 行：`model = LogisticRegression(C=0.1, max_iter=2000).fit(scaler.transform(X_tr), y_tr)`
- 第 191 行：`X_selected = SelectKBest(f_classif, k=K_SELECT).fit_transform(X, y)`
- 第 204 行：`model.fit(data[a], y[a])`