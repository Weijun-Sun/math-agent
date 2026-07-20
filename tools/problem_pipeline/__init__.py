"""problem_pipeline 离线题目研发工具包。

提供题目采集、错误检测、聚类、候选规则挖掘和类比检索能力。
所有模块均为纯标准库实现，复用 agent_core 和 tools.evaluation 的现有接口。
"""

from __future__ import annotations

__all__: list[str] = [
    "schemas",
    "normalize",
    "deduplicate",
    "validate",
    "error_detector",
    "error_cluster",
    "analogy",
    "rule_miner",
    "report",
    "cli",
]
