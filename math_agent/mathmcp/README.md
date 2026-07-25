# mathmcp 目录说明

这里是项目的 MathMCP 协议与运行时控制层，负责动作、状态、证据、工具执行和状态迁移。

## 文件说明

- `protocol.py`：协议对象、动作、证据和状态规范。
- `action_validator.py`：动作合法性校验。
- `claim_verifier.py`：结论验证与最终编排入口。
- `evidence_ledger.py`：证据账本。
- `event_log.py`：协议事件记录。
- `error_codes.py`：统一错误码。
- `registry.py`：MathMCP 工具/技能注册视图。
- `resources.py`：问题、能力、技能、工具资源对象。
- `skill_registry.py`：技能注册适配层。
- `state.py`：MathMCP 状态定义。
- `state_controller.py`：状态控制辅助。
- `tool_dispatcher.py`：工具调度器。
- `tool_executor.py`：工具执行器。
- `transitions.py`：状态迁移规则。
- `adapters/`：运行时适配器。
- `__init__.py`：包入口。
