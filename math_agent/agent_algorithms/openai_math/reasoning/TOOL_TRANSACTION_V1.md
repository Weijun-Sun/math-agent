# Tool Protocol Reliability V1

## 目标

V1 不保证 Controller LLM 总能选择正确工具。V1 保证无论 LLM 提出什么
Tool Intent，Harness 都满足以下边界：

1. 非法或当前不可用的工具不会执行；
2. 每个发送给 Dispatcher 的请求都有明确成功或失败结果；
3. 成功结果不会静默丢失，并且一定物化为 Tool Artifact；
4. 模型辅助工具执行成功不等于数学结论正确；
5. 同一题、Step、Attempt 中的等价成功请求不会再次真实执行；
6. 协议、网络、超时、工具和预算错误不增加数学失败次数，也不触发 Replan。

## 受控链路

```text
Controller LLM
    -> Tool Intent
    -> Allowed Tool Gate
    -> Schema Validation
    -> State Validation
    -> Semantic Precheck
    -> Tool Transaction: VALIDATED
    -> Dispatcher: EXECUTING
    -> Tool Result: SUCCEEDED or FAILED
    -> Tool Artifact: MATERIALIZED
    -> Next Context: CONSUMED
```

LLM 只能提出 Tool Intent。只有 `register_tool_intents()` 三层校验全部通过的
Intent 才能进入 `pending_tool_requests`，只有 Execute 节点可以调用 Dispatcher。

## 三层校验

### Schema Validation

- 请求必须是对象；
- `tool_name` 非空；
- `arguments` 必须是 JSON 对象且可序列化；
- 参数的深层类型和必填字段继续由 Dispatcher 的原生 Schema 校验负责。

### State Validation

- 工具必须属于当前 `allowed_tools`；
- 工具不能在 `disabled_tools` 中；
- 当前 Step 必须仍有工具预算；
- 同一幂等事务不能重复并发执行；
- 已成功的等价事务直接复用已有 Artifact。

### Semantic Precheck

这里只执行最低限度的安全检查，不判断数学正确性：

- 显式 `fact_id/fact_ids` 必须对应 active verified Fact；
- 显式 `artifact_id/artifact_ids` 不能指向不存在、Rejected、Revoked、
  Superseded 或 Archived 的 Artifact；
- `expected_output` 不能把“最终答案是某值”写成既定前提。

## 事务标识与幂等

```text
idempotency_key = sha256(
    problem_id,
    step_id,
    attempt_id,
    tool_name,
    canonical_arguments
)
```

同一幂等键已经达到 `SUCCEEDED/MATERIALIZED/CONSUMED` 时，Harness 直接重建
Dispatcher 形状的缓存结果，并复用原 `artifact_id`。模型辅助工具不使用
Dispatcher 全局缓存，避免 Helper 结果跨题或跨 Step 泄漏。

## 事务字段

每笔事务至少包含：

- `transaction_id`
- `problem_id`
- `step_id`
- `attempt_id`
- `request_id`
- `tool_call_id`
- `tool_name`
- `arguments`
- `idempotency_key`
- `status/status_history`
- `execution_status`
- `raw_result`
- `artifact_id`
- `error_code/error/retryable`

## 核心不变量

1. `SUCCEEDED/MATERIALIZED/CONSUMED` 必须有非空 `raw_result`；
2. 上述成功状态必须有存在于 `tool_artifacts` 的 `artifact_id`；
3. Dispatcher 少返回一个结果时，Harness 必须合成 `TOOL_RESULT_MISSING`；
4. 无法绑定事务或无法物化时产生 `HARNESS_INVARIANT_VIOLATION`；
5. Tool Artifact 初始状态固定为 `candidate`、`usable_as_premise=false`；
6. 只有稳定确定性工具的 ToolEvidence 可标记为 verified evidence；
7. Helper/Code Agent 的 `llm_returned` 结果必须经过 Step Verifier 才能成为 Fact；
8. 下一轮 LLM 前，所有 MATERIALIZED 结果通过
   `R_tool_transaction_results` 确定性回填，随后状态变为 CONSUMED。

## 协议恢复

普通和证明 Reason 节点都只允许一次短协议修复：

- `temperature=0`
- `thinking_mode=false`
- `max_tokens<=512`
- 只允许返回一个当前可用的原生 Function Call

修复仍失败后直接进入确定性 Finalize/Proof Finalize，不调用 Planner，不将错误
写入 Failed Strategy Ledger，也不继续相同 Action 循环。

## V1 验收指标

| 指标 | 要求 |
|---|---:|
| Successful Tool Result Loss | 0 |
| Successful Tool Without Artifact | 0 |
| Unavailable Tool Execution | 0 |
| 等价成功请求重复真实执行 | 0 |
| 连续非法 Action | 最多 1 个最终拒绝事件 |
| 协议错误触发数学 Replan | 0 |
| 无 `error_code` 的工具失败 | 0 |

