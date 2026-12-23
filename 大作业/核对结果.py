"""只读复核课程论文的统计表和逐对预测。仅使用 Python 标准库。"""
from collections import Counter, defaultdict
from csv import DictReader
from itertools import groupby
from math import isclose
from pathlib import Path

TABLES = Path(__file__).resolve().parent / "06_补充材料"


def read(code):
    file, = TABLES.glob(code + "_*.csv")
    with file.open(encoding="utf-8-sig", newline="") as stream:
        return list(DictReader(stream))


def check(condition, message):
    if not condition:
        raise ValueError(message)


def audit_folds(data):
    groups = defaultdict(set)
    for row in data:
        groups[row["group"]].add(row["fold"])
    check(len(groups) == 144 and all(len(x) == 1 for x in groups.values()), "抗原肽跨折或组数异常")
    table = read("S4")
    for fold in "12345":
        test = [r for r in data if r["fold"] == fold]
        entry, = [r for r in table if r["scenario"] == "grouped" and r["测试折"] == fold]
        check(len(test) == int(entry["测试配对"]), "分折样本数不符")
        check(sum(int(r["y"]) for r in test) == int(entry["测试人源"]), "分折标签数不符")
        check(int(entry["共同肽种数"]) == 0, "S4 抗原肽交集异常")
    print("S4 / S6e    144 个肽组各自仅分入一个测试折，五折样本数与表中一致。")


def audit_bh():
    # 根据表中已保存的双侧检验 P 值，按分析范围分别重算 BH 校正值。
    batches = defaultdict(list)
    for row in read("S3a"):
        if row["按肽检验P"]:
            batches[row["分析范围"]].append(row)
    check(len(batches) == 3, "S3a 分析范围不完整")
    for scope, rows in batches.items():
        n = len(rows)
        check(n == 40, "组成比较应为 40 项")
        ordered = sorted(rows, key=lambda r: float(r["按肽检验P"]))
        q, count = 1.0, 0
        for index in range(n, 0, -1):
            row = ordered[index - 1]
            q = min(q, float(row["按肽检验P"]) * n / index)
            check(abs(q - float(row["校正q"])) < 1e-8, "BH 校正值有差异")
            check((q < 0.05) == (row["是否q小于0.05"] == "是"), "显著性标记有差异")
            count += q < 0.05
        print(f"S3a         {scope}，BH 校正后 q < 0.05 的项目共 {count}/{n}。")


def score(data, column):
    # 人源为阳性。AUC 按人源得分高于小鼠得分的配对比例计算，同分计一半。
    pairs = [(float(r[column]), int(r["y"])) for r in data]
    check(all(0 <= s <= 1 and y in (0, 1) for s, y in pairs), "预测值或标签异常")
    count = Counter((y, int(s >= 0.5)) for s, y in pairs)
    tn, fp, fn, tp = [count[k] for k in ((0, 0), (0, 1), (1, 0), (1, 1))]
    h, m = tp / (tp + fn), tn / (tn + fp)
    lower, wins = 0, 0.0
    for _, rows in groupby(sorted(pairs), key=lambda v: v[0]):
        labels = Counter(y for _, y in rows)
        wins += labels[1] * (lower + 0.5 * labels[0])
        lower += labels[0]
    return dict(n=len(data), tn=tn, fp=fp, fn=fn, tp=tp, hrec=h, mrec=m,
                acc=(tp + tn) / len(data), ba=(h + m) / 2, auc=wins / ((tp + fn) * (tn + fp)))


def main():
    internal, external = read("S6e"), read("S8g")
    strict = [r for r in external if r["new_both_all"] == r["new_peptide_all"] == "1"]
    check(len({r["row"] for r in internal}) == len(internal) == 14064, "内部样本编号或数量异常")
    check(len({r["pair_id"] for r in external}) == len(external) == 4353, "外部样本编号或数量异常")
    check(len(strict) == 3463 and len({r["pmid"] for r in external}) == 10, "外部研究或子集数量异常")
    audit_folds(internal)
    audit_bh()
    for scope, records, table in (("grouped", internal, "S6b"), ("main", external, "S8a"),
                                  ("strict_novel", strict, "S8a")):
        summary = {}
        for row in read(table):
            if row["scenario"] == scope:
                name = row["model"] if table == "S8a" else row["classifier"] + "_" + row["features"]
                summary[name] = row
        check(len(summary) == 8, "汇总表应包含八种组合")
        for name, reference in summary.items():
            result = score(records, name)
            for metric, number in result.items():
                check(isclose(number, float(reference[metric]), rel_tol=0, abs_tol=1e-8),
                      f"{scope} {name} {metric} 与汇总表不一致")
            if name == "lr_esm640":
                print(f"{scope:13} n={len(records):5}   BA={result['ba']:.2%}   "
                      f"ACC={result['acc']:.2%}   AUC={result['auc']:.4f}")
    print("通过。三个分析范围各八种组合的混淆矩阵、召回率、ACC、BA 和 AUC 均与补表一致。")


if __name__ == "__main__":
    main()
