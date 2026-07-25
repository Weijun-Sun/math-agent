# MathMCP 设计稿

版本：`mathmcp/0.1`

## 1. 定位

MathMCP 是我们这套数学智能体的统一协议层，用来管四件事：

1. 上下文怎么进来
2. 工具怎么选、怎么调
3. 证据怎么记、怎么验
4. 状态怎么流转、怎么回退

它不是“再加一个智能体”，而是把现有 `ReasoningAgent`、`router_taxonomy`、`tool_dispatcher`、`answer_compiler`、`answer_extractor` 统一到一个可验证的控制层里。

## 2. 当前仓库映射

| MathMCP 概念 | 现有实现 |
| --- | --- |
| Host | `ReasoningAgent.solve()` + `LangGraph` |
| Client | `MathMCPClient`（后续补） |
| Service | `MathMCPService`（后续补） |
| ProblemResource | `ParsedProblem` / `ProblemPart` |
| CapabilityResource | `RouteDecision` |
| ToolCatalogResource | `agent_core/tool_dispatcher.py` |
| SkillResource | `agent_core/router_taxonomy.py` + `rule_solvers.py` |
| SolveStateResource | `SolveState` / `MathState` |
| Observation | 工具执行结果、route 结果、verifier 结果 |
| Claim | `derived_conclusions` / `verified_claims` |
| FinalResult | `structured_result` + `final_response` |
| ProtocolError | 统一错误码 |

## 3. 核心资源

### 3.1 ProblemResource

只负责结构化题面，不负责解题。

```json
{
  "problem_id": "problem_001",
  "raw_problem": "...",
  "target": "...",
  "variables": ["x", "y"],
  "conditions": [],
  "domain": "real",
  "subproblems": [
    {
      "part_id": 1,
      "target": "...",
      "answer_type": "point_set"
    }
  ]
}
```

### 3.2 CapabilityResource

只描述“本题可用能力域”，不硬编码完整求解路径。

```json
{
  "subject": "calculus",
  "subfield": "derivatives_extrema",
  "capabilities": ["calculus.multivariable", "verification.symbolic"],
  "route_confidence": 0.88,
  "tool_policy": "mandatory"
}
```

### 3.3 ToolCatalogResource

记录真实可执行工具，但不全部暴露给模型。

```json
{
  "namespace": "calculus.multivariable",
  "tools": [
    {
      "name": "critical_points",
      "input_schema": {},
      "output_schema": {
        "result_type": "point_set"
      }
    }
  ]
}
```

### 3.4 SkillResource

记录流程知识，不记录题目答案。

```json
{
  "skill_id": "multivariable_extrema",
  "procedure": [
    "compute first derivative",
    "find all critical points",
    "compute Hessian",
    "classify stationary points"
  ],
  "constraints": [
    "If Hessian test fails, do not conclude directly"
  ]
}
```

### 3.5 SolveStateResource

唯一权威状态。

```json
{
  "phase": "investigate",
  "problem_resource": {},
  "capability_resource": {},
  "loaded_tools": [],
  "loaded_skills": [],
  "observations": [],
  "claims": [],
  "verified_claims": [],
  "failed_claims": [],
  "remaining_budget": {
    "tool_calls": 3,
    "reasoning_rounds": 2,
    "reroutes": 1
  }
}
```

## 4. 允许动作

模型只允许发出以下动作：

```json
{
  "action": "search_tools | read_resource | call_tool | submit_claims | submit_candidate | request_reroute",
  "payload": {}
}
```

系统侧保留：

- `stop`
- `finalize`
- `accept_answer`

也就是说，模型只能“请求”，不能“终结”。

## 5. Claim 设计

我们把数学结论拆成三类：

- `given`
- `computed`
- `inferred`

### 5.1 computed

必须绑定真实 Observation。

```json
{
  "claim_id": "claim_001",
  "part_id": 1,
  "role": "computed",
  "content": "critical points are (0,0), (2,2), (-2,2)",
  "evidence_refs": ["obs_001"],
  "status": "verified"
}
```

### 5.2 inferred

可以只依赖已验证事实，但不能依赖未验证计算。

## 6. Observation 规则

工具执行后必须先生成 Observation，才能写入 EvidenceLedger。

Observation 至少包含：

- `status`
- `source`
- `result`
- `result_type`
- `verified`

## 7. 状态机

```text
INITIALIZE
  -> PARSE
  -> DISCOVER
  -> INVESTIGATE
  -> SYNTHESIZE
  -> VERIFY
  -> REPAIR
  -> FINAL
```

### 阶段职责

- `PARSE`：题面结构化
- `DISCOVER`：路由、能力、工具、技能加载
- `INVESTIGATE`：工具调用与中间 Claim 生成
- `SYNTHESIZE`：生成候选答案
- `VERIFY`：结构、符号、数值、逻辑验证
- `REPAIR`：修复失败 Claim 或重路由
- `FINAL`：只输出已验证最终答案

## 8. 验证分层

1. 协议验证
2. 资源验证
3. 工具验证
4. Claim 验证
5. 结构验证
6. 最终结果验证

验证失败不直接沉默退出，而是返回统一错误：

```json
{
  "error_code": "MISSING_REQUIRED_EVIDENCE",
  "recoverable": true,
  "suggested_action": "call_tool"
}
```

## 9. 我们当前最需要优化的点

结合最近的跑题结果，优先修这三类：

1. `action` 解析不稳，`call_tools` 被误压成 `stop`
2. `required_evidence` 过严，把验证器阶段的证据混进了提交前门控
3. `answer_extractor` 容易抽到内层碎片 JSON，而不是整份 policy

## 10. 第一轮优化目标

这一轮不追求“全量重构”，只做协议收敛：

- 统一 `MathMCPSolveState`
- 统一 `ActionRequest`
- 统一 `Observation`
- 统一 `Claim`
- 统一 `VerificationReport`
- 统一 `ProtocolError`

## 11. 建议的实现顺序

1. 先落协议 schema
2. 再落 action validator
3. 再落 observation / evidence ledger
4. 再收敛 verifier
5. 最后把 `answer_extractor` 降级成兜底

## 12. 成功标准

- `call_tools` 不再被误解析成 `stop`
- 计算类结论必须有 Observation
- 逻辑类结论允许不调用工具
- `final_response` 只从 verified claims 生成
- `protocol_error` 可恢复、可定位、可回退

