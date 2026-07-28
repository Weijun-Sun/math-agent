# MathMCP 目录说明

MathMCP 借鉴 MCP 的 Host、Client、Server 分工，为数学推理增加动作、工具、证据和状态控制。LLM 只能提出动作，Host 负责校验和执行。

## 运行关系

```text
math_tools 注册工具
→ Host 为本题选择 active_tools
→ Intern-S 返回精简动作主体
→ Host 构造 MathMCPActionRequest
→ 校验动作、工具、参数和预算
→ ToolExecutor 执行工具
→ 结果提交为 ToolEvidence
→ MathConclusion 通过 evidence_ids 绑定证据
→ Workflow 根据验证后的状态继续
```

模型只输出 `action`、`tool_calls`、`conclusions` 和 `reroute`。`protocol_version`、`session_id`、`message_id` 和 `message_type` 由 Host 补齐。

## 文件说明

- `protocol.py`：唯一协议对象和精简 ActionRequest Schema。
- `action_validator.py`：校验动作、激活工具、参数结构和预算。
- `tool_executor.py`：MathMCP 工具执行入口。
- `tool_dispatcher.py`：工具注册查询、双重白名单、缓存和超时执行。
- `evidence_ledger.py`：记录 `ToolEvidence`、`MathConclusion` 和证据检查结果。
- `conclusion_verifier.py`：检查 MathConclusion 是否拥有有效证据。
- `state.py`：MathMCP 会话状态。
- `resources.py`：问题、能力、Skill 和工具资源对象。
- `event_log.py`：协议事件记录。
- `error_codes.py`：统一错误码。
- `transitions.py`：基础状态迁移辅助。
- `skill_registry.py`：Skill 资源适配。
- `adapters/`：进程内执行适配器。
- `__init__.py`：包入口。
