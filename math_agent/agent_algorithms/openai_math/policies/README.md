# 本文件说明 OpenAI-Math 确定性策略目录的职责和文件分工。
# policies 目录说明

这里放的是 `openai_math` 的控制策略，不直接做数学计算，而是决定“什么时候做什么”。

## 文件说明

- `action_policy.py`：动作选择策略。
- `budget_policy.py`：预算控制策略。
- `candidate_policy.py`：候选答案管理策略。
- `evidence_policy.py`：证据门控策略。
- `recovery_policy.py`：失败修复策略。
- `routing_policy.py`：路由与能力选择策略。
- `__init__.py`：包入口。

