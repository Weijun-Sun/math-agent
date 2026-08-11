# 本文件说明 OpenAI-Math Workflow 节点目录的职责和文件分工。
# nodes 目录说明

这里放的是 `openai_math` 的流程节点实现。每个文件负责一个明确阶段，节点函数使用语义化命名，不再使用统一的 `run()` 入口。

## 文件说明

- `extract.py`：题意抽取节点，导出 `extract_problem_node()`
- `route.py`：路由与能力选择节点，导出 `build_route_node()`
- `context.py`：Skill 上下文装配节点，导出 `build_skill_context_node()`
- `reason.py`：推理与动作生成节点，导出 `reason_node()`
- `execute.py`：工具请求执行节点，导出 `execute_node()`
- `verify.py`：候选答案验证节点，导出 `verify_node()`
- `recover.py`：验证后的恢复决策与重路由实现，导出 `recover_node()`、`reroute_node()`
- `finalize.py`：普通题最终答案编排节点，导出 `finalize_answer_node()`
- `proof_reason.py`：证明题单轮推理节点，提交工具动作或结构化完整证明
- `proof_precheck.py`：证明题确定性预检，拒绝空证明、占位证明和遗漏小问
- `proof_verify.py`：使用独立上下文逐段核验候选证明
- `proof_recover.py`：根据验证反馈和预算控制证明修复循环
- `proof_fallback.py`：主证明循环失败后的无工具 LLM 接力
- `proof_finalize.py`：只从已验证证明生成最终输出，不调用普通答案 formatter

## 设计要求

1. 节点文件只放该阶段的实现，不放流程拓扑。
2. 节点函数名必须表达职责，避免使用 `run()` 这种泛化名字。
3. 主节点函数统一返回 `NodeResult`，内容只允许是 `solve_state` 和 `trace`；`finalize` 另外返回最终结果字段。
4. 流程顺序只由 `workflows/` 中对应的工作流统一编排。
5. `nodes/` 内部可以调用 `agent` 的辅助方法，但不直接承担算法装配职责。

