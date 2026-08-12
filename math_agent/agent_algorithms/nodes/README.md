# nodes 目录说明

这里放的是 Intern 数学求解流程的节点实现。每个文件负责一个明确阶段，节点函数使用语义化命名，不再使用统一的 `run()` 入口。

## 文件说明

- `extract.py`：题意抽取节点，导出 `extract_problem_node()`
- `tool_selection.py`：主线局部工具激活与状态数据整理
- `context.py`：Skill 上下文装配节点，导出 `build_skill_context_node()`
- `reason.py`：推理与动作生成节点，导出 `reason_node()`
- `execute.py`：工具请求执行节点，导出 `execute_node()`
- `verify.py`：候选答案验证节点，导出 `verify_node()`
- `recover.py`：验证后的恢复决策与重路由实现，导出 `recover_node()`、`reroute_node()`
- `finalize.py`：所有题型共用的最终答案编排节点，导出 `finalize_answer_node()`

## 设计要求

1. 节点文件只放该阶段的实现，不放流程拓扑。
2. 节点函数名必须表达职责，避免使用 `run()` 这种泛化名字。
3. 主节点函数统一返回 `NodeResult`，内容只允许是 `solve_state` 和 `trace`；`finalize` 另外返回最终结果字段。
4. 流程顺序只由 `workflows/general.py` 统一编排。
5. `nodes/` 内部可以调用算法环境中的辅助方法，但不直接承担算法装配职责。
