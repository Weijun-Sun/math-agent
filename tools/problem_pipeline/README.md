# tools/problem_pipeline 目录说明

这里是问题分析和知识抽取管线，用于把题目样本整理成可分析、可统计、可复用的形式。

## 文件说明

- `validate.py`：数据与样本验证。
- `schemas.py`：管线内部数据结构。
- `rule_miner.py`：规则挖掘。
- `report.py`：分析报告生成。
- `normalize.py`：题目和标签归一化。
- `error_detector.py`：错误检测。
- `error_cluster.py`：错误聚类。
- `deduplicate.py`：去重。
- `analogy.py`：相似题检索。
- `cli.py` / `__main__.py`：命令行入口。
- `collectors/`：数据采集器。
