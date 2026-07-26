# 本文件说明 DRT-Math Workflow 节点目录的职责和文件分工。
# nodes 目录说明

这里放的是 `drt_math` 的流程节点实现。每个文件负责一个明确阶段，节点函数使用语义化命名，不再使用统一的 `run()` 入口。

## 文件说明

- `extract.py`：题意抽取节点，导出 `extract_problem_node()`
- `route.py`：路由与能力选择节点，导出 `build_route_node()` 和 `after_rule()`
- `context.py`：规则上下文装配节点，导出 `build_rule_context_node()`
- `reason.py`：推理与动作生成节点，导出 `generate_policy_node()`
- `verify.py`：候选答案评分与验证节点，导出 `score_candidates_node()`
- `recover.py`：控制分支节点，导出 `action_router_node()`、`protocol_repair_node()`、`route_adjust_node()`
- `rule_solve.py`：确定性规则直解节点，导出 `apply_rule_solve_node()`
- `finalize.py`：最终答案编排节点，导出 `finalize_answer_node()`

## 设计要求

1. 节点文件只放该阶段的实现，不放流程拓扑。
2. 节点函数名必须表达职责，避免使用 `run()` 这种泛化名字。
3. 流程顺序只由 `workflow.py` 统一编排。
4. `nodes/` 内部可以调用 `agent` 的辅助方法，但不直接承担算法装配职责。
