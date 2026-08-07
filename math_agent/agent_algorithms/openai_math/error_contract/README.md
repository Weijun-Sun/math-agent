# OpenAI-Math 错误契约

本目录定义数学智能体唯一允许使用的错误分类、错误码、定位字段和恢复语义。目标不是把日志写得更复杂，而是保证系统能够回答四个问题：

1. 错误第一次发生在哪里；
2. 错误属于数学、协议、状态还是基础设施；
3. 错误是否会污染已验证数学状态；
4. Controller 应该重试、等待、回滚、局部重规划还是结束。

## 目录结构

| 文件 | 职责 |
|---|---|
| `models.py` | 定义类别、严重程度、重试范围、`ErrorDefinition` 和 `ErrorEvent` |
| `catalog.py` | 91 个规范错误码的唯一机器可读事实源 |
| `compatibility.py` | 将旧的 `error_type/reason_type/failure_type` 映射到规范错误码 |
| `validation.py` | 构造错误事件并检查字段、恢复语义和状态不变量 |
| `error_event.schema.json` | 日志、离线分析和外部工具使用的 JSON Schema |
| `error_catalog.zh-CN.json` | 91 个规范错误码的中文名称、含义、常见原因和默认处理 |
| `ERROR_CATALOG.md` | 所有错误码、常见原因和默认恢复动作的中文索引 |

## 五层字段不能再混用

当前旧代码同时存在以下字段。新代码必须按下面的边界使用：

| 字段 | 含义 | 示例 |
|---|---|---|
| `category` | 大类，用于计数、路由和恢复策略 | `protocol_error` |
| `error_code` | 唯一规范错误码，用于程序判断 | `PROTOCOL_PARSE_ERROR` |
| `message` | 本次错误的直接表现 | `Tool Call JSON ended early` |
| `cause` | 已定位的本次主因，不允许写成泛泛的“求解失败” | `finish_reason=length` |
| `secondary_causes` | 放大错误的后续因素 | `retry repeated same state` |

旧字段只允许作为输入兼容：

- `error_type`：工具或 Helper 的历史错误标签；
- `reason_type`：Verifier 对数学候选的历史审查原因；
- `failure_type`：最终整理、集成和提交阶段的历史失败标签；
- `error_category`：旧请求层大类。

写入新日志前必须调用 `canonical_code_from_payload()` 转换为 `error_code`。未知旧标签不能临时创造字符串，必须先加入 `catalog.py` 并补测试。

## 标准 ErrorEvent

```json
{
  "schema_version": "1.0",
  "error_id": "err_...",
  "timestamp": "2026-08-07T02:00:00+00:00",
  "run_id": "run_20260807",
  "problem_id": "problem_17",
  "plan_id": "plan_v2",
  "step_id": "step_3",
  "attempt_id": "attempt_1",
  "artifact_id": "plan_v2:step_3:attempt_1:artifact_1",
  "fact_id": "",
  "request_id": "req_104",
  "reviewer_role": "",
  "node": "reason",
  "phase": "reason",
  "category": "protocol_error",
  "error_code": "PROTOCOL_PARSE_ERROR",
  "message": "Tool Call JSON ended before the arguments object closed.",
  "cause": "finish_reason=length",
  "severity": "error",
  "retryable": true,
  "retry_scope": "same_request",
  "recovery_action": "repair_protocol_once_then_force_safe_dispatch",
  "increments_math_failure": false,
  "affects_math_state": false,
  "replan_allowed": false,
  "evidence_refs": ["request:req_104"],
  "secondary_causes": [],
  "state_before_hash": "state_6f1d...",
  "state_after_hash": "",
  "retry_count": 0,
  "backoff_seconds": 0,
  "details": {
    "finish_reason": "length"
  }
}
```

## 错误分类边界

| 类别 | 只在什么情况下使用 | 禁止行为 |
|---|---|---|
| `startup_error` | Agent 导入、构造、Solver 装配或图构建失败 | 不得归因于模型能力 |
| `protocol_error` | 已返回内容但不满足 Tool Call、Marker、JSON 或字段协议 | 不得增加数学失败次数 |
| `rate_limit` | Provider 明确返回限流 | 不得切换数学计划 |
| `timeout` | 请求、工具或整题超过明确时间限制 | 不得声称数学方法错误 |
| `transport_error` | HTTP、连接、SDK 或服务过载 | 不得撤销 Verified Fact |
| `tool_error` | 工具不存在、未激活、执行失败、证据丢失 | 工具调用成功不等于数学结论正确 |
| `plan_error` | 计划遗漏、过大、契约非法或重复失败方法 | 只修复未执行 Step 或后缀 |
| `math_error` | 具体 Claim 被反例、计算或逻辑漏洞推翻 | 不能因协议或Reviewer请求失败而使用 |
| `verification_error` | Reviewer、仲裁、确定性审查或 Fact 准入失败 | 不得让单个LLM无证据否决 |
| `dependency_error` | Fact、分支作用域或证明依赖 DAG 不合法 | 只失效真正依赖错误Fact的后缀 |
| `state_error` | 生命周期、状态组合、Root Closure 或指针冲突 | 先做状态对账，不做数学重规划 |
| `finalization_error` | 已有候选在集成、格式化、最终验证或提交阶段失败 | 不得从头重做已完成数学步骤 |
| `budget_exhausted` | 请求、工具、推理、Replan 或Fallback预算耗尽 | 必须提交已有可信成果或记录主因 |
| `internal_error` | 正文、结构化结果和真实执行结果互相矛盾 | 冲突结果不得成为数学候选 |

## 强制状态不变量

以下规则必须由确定性程序检查：

1. `protocol_error/rate_limit/timeout/transport_error/budget_exhausted` 的 `increments_math_failure` 必须为 `false`；
2. 上述操作类错误的 `affects_math_state` 和 `replan_allowed` 必须为 `false`；
3. `verification.status=passed` 时只能对应 `step_status=completed`、`failure_count=0`、空 `reason_type` 和 `recovery_action=advance`；
4. Reviewer 请求失败时，Artifact 保持 `pending_review`，Step 保持 `verifying`，只重试失败角色；
5. 只有 `active + verified` Fact 可以跨 Step 使用；
6. `root_obligation_closed=true` 时不能仍有 required open obligations；
7. `current_verified_artifact_id` 必须指向当前 Artifact，不能指向 rejected、superseded 或 archived 历史产物；
8. 同一 `state_hash + action_fingerprint` 连续出现两次，应产生 `NO_PROGRESS_LOOP` 并停止原样请求；
9. 每道最终 `UNKNOWN` 必须有且只有一个 `primary error_code`，其他问题进入 `secondary_causes`；
10. 会撤销 Fact 或后缀的错误必须记录 `state_before_hash` 和具体 `fact_id/artifact_id`。

## 使用方式

```python
from math_agent.agent_algorithms.openai_math.error_contract import (
    assert_valid_error_event,
    build_error_event,
)

event = build_error_event(
    "PROTOCOL_PARSE_ERROR",
    problem_id="problem_17",
    request_id="req_104",
    node="reason",
    message="Tool Call JSON was truncated",
    cause="finish_reason=length",
)
assert_valid_error_event(event)
event_log.append(event.to_dict())
```

对旧结果：

```python
from math_agent.agent_algorithms.openai_math.error_contract import (
    canonical_code_from_payload,
)

code = canonical_code_from_payload({"reason_type": "missing_justification"})
assert code == "MATH_MISSING_JUSTIFICATION"
```

## Controller 恢复顺序

1. 先读取 `error_code`，不从 `message` 猜恢复动作；
2. 执行目录规定的 `default_recovery`；
3. 按 `retry_scope` 只重试当前请求、Reviewer、Attempt、Step 或计划后缀；
4. 只有 `replan_allowed=true` 才能调用 Planner；
5. 只有 `increments_math_failure=true` 才能增加数学失败计数；
6. 恢复后重新校验状态不变量；
7. 写入恢复后的 `state_after_hash`，用于检测无进展循环。

## 新增错误码的要求

新增错误码必须同时满足：

1. 现有错误码无法表达该语义；
2. 名称为稳定的大写下划线格式；
3. 明确类别、阶段、常见原因、恢复动作和重试范围；
4. 明确是否污染数学状态、是否增加数学失败、是否允许 Replan；
5. 更新 `ERROR_CATALOG.md`；
6. 增加契约测试；
7. 不得通过自由文本临时创建错误类别。
