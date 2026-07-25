# tools/evaluation 目录说明

这里存放离线评测脚本，主要用于比较不同规则、路由和答案抽取方案的效果。

## 文件说明

- `benchmark_rules.py`：规则求解命中率与正确率统计。
- `benchmark_router.py`：路由效果统计。
- `ablation_eval.py`：消融实验。
- `eval_sample.py`：样例评测。
- `compare_runs.py`：多次运行结果对比。
- `build_ledger.py`：构建评测账本。
- `__init__.py`：包入口。
