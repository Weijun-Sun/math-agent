# 本文件说明 DRT-Math 路由与能力调度目录的职责和文件分工。
# routing 目录说明

这里负责题目路由和能力调度，决定本题应该激活哪些知识、工具和验证方式。

## 文件说明

- `router.py`：路由主逻辑。
- `context_assembler.py`：组装路由所需上下文。
- `tool_selector.py`：挑选可用工具。
- `scorer.py`：路由评分。
- `route_adjuster.py`：路由修正。
- `__init__.py`：包入口。
