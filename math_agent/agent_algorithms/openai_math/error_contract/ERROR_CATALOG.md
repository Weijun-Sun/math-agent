# OpenAI-Math 完整错误目录

本文档是 `catalog.py` 的中文说明。程序判断必须读取 `ERROR_CATALOG`，本文档用于开发、测试和错题审计。错误应记录第一次出现的位置；后续被放大的问题写入 `secondary_causes`。

## 1. 启动与官方环境错误 `startup_error`

| 错误码 | 含义与常见原因 | 默认处理 |
|---|---|---|
| `ENTRYPOINT_IMPORT_FAILED` | `user_agent.py` 无法导入；依赖缺失、模块路径改变或导入期代码异常 | 终止预检并输出完整导入堆栈 |
| `AGENT_INITIALIZATION_FAILED` | `ReasoningAgent` 构造失败；配置字段不兼容、官方Client能力缺失或构造器执行了不安全工作 | 终止预检，不开始批量测试 |
| `SOLVER_ASSEMBLY_FAILED` | Solver注册目标、构造签名、工具或Workflow初始化失败 | 保留入口，禁用故障Solver并报告装配对象 |
| `GRAPH_BUILD_FAILED` | LangGraph节点、边、State Schema或依赖版本导致编译失败 | 在提交前图编译门禁中失败 |
| `CONFIGURATION_INVALID` | 预算为负、类型错误、互斥开关同时启用或模型配置缺失 | 使用明确安全默认值，否则终止预检 |
| `DEPENDENCY_MISSING` | `requirements.txt`遗漏依赖、ARM环境无Wheel或版本被错误降级 | 修复依赖和锁定版本后重新部署 |
| `PLATFORM_CLIENT_INCOMPATIBLE` | 官方Client方法、参数或响应字段与本地假设不一致 | 只修Client边界，并运行官方接口Smoke Test |

## 2. 协议错误 `protocol_error`

| 错误码 | 含义与常见原因 | 默认处理 |
|---|---|---|
| `PROTOCOL_PARSE_ERROR` | 模型已返回内容，但Tool Call、JSON或Marker无法解析；最常见上游原因是输出截断 | 短协议修复一次，再由Controller强制安全调度 |
| `UNSUPPORTED_PROTOCOL_VERSION` | Producer与Consumer协议版本不一致，或重放了旧请求 | 用当前版本重建请求 |
| `INVALID_MESSAGE_TYPE` | Action、Response、Review等消息类型混用或标签未知 | 按当前节点要求重建消息类型 |
| `INVALID_ACTION` | Controller没有原生Tool Call、动作名未知或复用了旧动作 | 修复一次；仍失败则选择确定性默认动作 |
| `ACTION_NOT_ALLOWED` | 动作本身存在，但当前State、预算或Step生命周期不允许 | 返回允许动作集合，不计数学失败 |
| `INVALID_ARGUMENTS` | 参数缺失、类型错误、定义域错误或带入旧请求参数 | 只修参数并重试一次，不重规划 |
| `SCHEMA_VALIDATION_FAILED` | 结构化数据字段、枚举或嵌套类型不符合Schema | 返回字段级错误并修复Payload |
| `EMPTY_MODEL_RESPONSE` | Content和Tool Calls均为空，或网关返回空成功响应 | 原请求重试一次，之后标记服务不可用 |
| `RESPONSE_TRUNCATED` | `finish_reason=length`；输出预算不足、Controller承担长证明或上下文重复 | 优先解析完整前缀，否则改用短契约重试 |
| `REVIEW_PROTOCOL_ERROR` | Reviewer缺少合法`REVIEW_STATUS`、Marker损坏或输出截断 | Artifact保持`pending_review`，只重试失败Reviewer |
| `PLANNER_PROTOCOL_ERROR` | Planner步骤字段、ID、依赖列表或输出结构损坏 | 只修协议字段，保留可解析计划内容 |
| `FORMATTER_PROTOCOL_ERROR` | 最终答案Marker、Part ID或Formatter输出为空 | 丢弃Formatter结果，保留原始Artifact |

## 3. 限流、网络和超时

| 错误码 | 类别 | 含义与常见原因 | 默认处理 |
|---|---|---|---|
| `RATE_LIMITED` | `rate_limit` | Provider返回`-20048`、请求过频；角色没有共享信号量或重试无冷却 | 全局暂停、指数退避、熔断后恢复原请求 |
| `PROVIDER_OVERLOADED` | `transport_error` | Provider返回`-20014`、too busy或模型池暂时无容量 | 退避后重试原请求 |
| `REQUEST_TIMEOUT` | `timeout` | 单次模型请求超过传输超时；响应过长、服务停滞或Thinking耗时过大 | 保存Checkpoint，在请求预算内原地重试 |
| `ITEM_TIMEOUT` | `timeout` | 整道题超过官方1200秒等题目级限制；请求过多或无进展循环 | 立即提交最佳Verified成果并停止 |
| `TOOL_EXECUTION_TIMEOUT` | `timeout` | 代码不终止、符号计算过重或模型工具私有超时 | 杀死工具进程，返回当前Step |
| `TRANSPORT_ERROR` | `transport_error` | 连接重置、DNS、SDK解码或远程关闭流 | 原请求重试，不改变数学计划 |
| `HTTP_ERROR` | `transport_error` | 鉴权、网关、5xx或未分类HTTP失败 | 先按状态码分类，再决定重试或终止请求 |
| `CIRCUIT_OPEN` | `transport_error` | 连续限流或服务不可用达到熔断阈值 | 禁止新LLM请求，只允许本地工具、保存状态和等待 |

## 4. 工具和证据错误 `tool_error`

| 错误码 | 含义与常见原因 | 默认处理 |
|---|---|---|
| `RESOURCE_NOT_FOUND` | Skill、参考文件或资源ID不存在；打包遗漏或ID陈旧 | 路由到现有资源或工具 |
| `TOOL_NOT_FOUND` | Planner请求了未注册工具、工具包加载失败或名称不一致 | 重新选择现有能力 |
| `TOOL_NOT_ACTIVE` | 工具存在但未在当前Route激活，常由旧上下文复用造成 | 合法时激活，否则局部Reroute |
| `TOOL_EXECUTION_FAILED` | 程序异常、深层参数条件不满足或Helper进程崩溃 | 保存失败证据，当前Attempt尝试一个不同方法 |
| `TOOL_RESULT_MISSING` | 请求执行后`results=[]`、`request_id`绑定丢失或State Merge丢结果 | 按`request_id`恢复；只能重复工具一次 |
| `TOOL_EVIDENCE_INVALID` | 工具输出属于其他请求、不完整、内部冲突或不足以支持Claim | 拒绝证据绑定，Claim保持Candidate |
| `EVIDENCE_NOT_COMMITTED` | Controller拥有工具证据但Artifact/Fact未绑定；依赖正文手写`tool_id` | 自动绑定Provenance后重新Commit |
| `MISSING_REQUIRED_EVIDENCE` | Step要求确定性证据，但Solver只提交裸结论或证据未附加 | 回到原Step补齐指定证据 |
| `TOOL_DUPLICATE_FAILED_REQUEST` | 相同失败参数再次调用；失败指纹未检查或私有上下文未清理 | 阻止重复，修改参数或方法 |
| `CODE_AGENT_NO_SUBMISSION` | Code Agent运行后未调用提交协议，常因执行与提交接口不一致或截断 | 要求一次短提交，否则作为工具失败 |

## 5. 内部一致性错误 `internal_error`

| 错误码 | 含义与常见原因 | 默认处理 |
|---|---|---|
| `INTERNAL_RESULT_MISMATCH` | 模型正文、结构化返回值和代码实际输出互相冲突；可能混入旧`request_id`结果 | 拒绝候选，绑定真实输出后重新核验 |

## 6. 规划错误 `plan_error`

| 错误码 | 含义与常见原因 | 默认处理 |
|---|---|---|
| `PLAN_PARSE_FAILED` | Planner没有生成任何可解析Step；输出为空、损坏或协议修复耗尽 | 保留最后Accepted Plan，只修协议 |
| `PLAN_CONTRACT_INVALID` | Step无可验证产物、复制原题或将猜测写成Fact | 只修非法Step或未执行后缀 |
| `PLAN_REQUIREMENT_MISSING` | 多问遗漏、存在与唯一性未拆开、上界与可达构造缺一项 | 插入遗漏Root Obligation对应步骤 |
| `PLAN_UNVERIFIED_ASSUMPTION` | 势函数、公式、答案或定理条件被提前写进allowed facts | 降级为Hypothesis并增加验证Step |
| `PLAN_STEP_OVERSIZED` | Step仍等于整道原题或同时承担多个独立义务 | 细分成可独立验证任务 |
| `PLAN_SUCCESS_CRITERIA_INVALID` | 成功标准使用“合理”“完成分析”等不可检查措辞，或无输出Schema | 只重写成功标准 |
| `PLAN_FAILED_METHOD_REUSED` | Planner忽略Failed Strategy，以不同措辞重复已被反例推翻的方法 | 拒绝该方法并要求实质不同路线 |
| `NO_MATERIAL_PLAN_CHANGE` | Replan后的方法族、桥梁Claim、依赖结构与失败计划相同 | 保留Verified前缀，拒绝无实质变化计划 |

## 7. 依赖错误 `dependency_error`

| 错误码 | 含义与常见原因 | 默认处理 |
|---|---|---|
| `PLAN_DEPENDENCY_CYCLE` | 两个Step互相依赖或局部修复引入回边 | 拒绝该计划，重建无环后缀 |
| `PREREQUISITE_MISSING` | 当前Step缺少关键引理；Planner只依赖Step而未依赖具体Fact | 在当前Step前插入前置步骤 |
| `DEPENDENCY_INVALID` | Fact不存在、已撤销、分支作用域错误或ID属于旧Plan | 只撤销依赖该Fact的后缀并局部重规划 |
| `CONCLUSION_DEPENDENCY_FAILED` | `depends_on`中包含Rejected Claim，或所需Fact未进入Ledger | Claim保持Candidate，先恢复依赖 |

## 8. 数学错误 `math_error`

只有具体数学Claim被证据推翻或方法实质失败时，才能使用本类错误。

| 错误码 | 含义与常见原因 | 默认处理 |
|---|---|---|
| `MATH_WRONG_CLAIM` | 具体Claim被反例、精确计算或明确逻辑漏洞推翻 | Reject Claim，记录失败策略，局部修复后缀 |
| `MATH_MISSING_JUSTIFICATION` | 结论可能正确，但递推、定理条件或关键桥梁没有证明 | 保留已验证原子Claim，只补缺失证明 |
| `MATH_METHOD_FAILED` | 候选不变量不单调、构造不满足条件或方法无进展 | 记录方法指纹并创建不同Attempt |
| `MATH_COUNTEREXAMPLE_FOUND` | 小规模枚举或符号工具找到全称命题反例 | 停止Helper，冻结并淘汰该Claim和方法 |
| `MATH_INSUFFICIENT_INFORMATION` | allowed facts不足、缺少前置引理或题意抽取不完整 | 插入前置步骤或修复Step契约 |
| `MATH_CANDIDATE_CONFLICT` | 多个Helper给出互相冲突数值或命题，且至少一个缺少可信证据 | 冻结新调用，按确定性证据等级仲裁一次 |

## 9. 验证和Fact准入错误 `verification_error`

| 错误码 | 含义与常见原因 | 默认处理 |
|---|---|---|
| `REVIEWER_REQUEST_FAILED` | Reviewer因限流、超时、网络或协议失败未完成 | Artifact保持Pending，只重试失败角色 |
| `REVIEW_CONFLICT` | 正向拒绝但对抗未发现问题，或LLM与确定性证据冲突 | 确定性证据优先，否则最多仲裁一次 |
| `ARBITRATION_FAILED` | 仲裁请求失败、协议损坏或未回应争议Claim | 保留现有审查结果，不强行Pass/Reject |
| `DETERMINISTIC_CHECK_FAILED` | 矩阵、等式、枚举、定义域或一致性检查失败 | 只拒绝失败原子Claim |
| `CONCLUSION_VERIFICATION_FAILED` | Claim未满足Verifier Profile要求，缺少证明或计算 | 保留通过的原子Claim，只修失败部分 |
| `VERIFIER_FALSE_ACCEPT` | 事后审计发现错误Claim被接受；Warning当Pass、仲裁忽略漏洞等 | 撤销Fact，失效依赖后缀并登记严重事故 |
| `VERIFIER_FALSE_REJECT` | 正确Claim因等价形式、审查范围或格式被误拒 | 恢复Candidate并按正确Scope重新验证 |
| `BAD_FACT_COMMITTED` | 未验证/错误Claim进入Fact Ledger；Helper success被当作数学正确 | 撤销Fact及其依赖的未验证后缀 |

## 10. 状态机和生命周期错误 `state_error`

| 错误码 | 含义与常见原因 | 默认处理 |
|---|---|---|
| `INVALID_STATE_TRANSITION` | Completed Step无新Attempt回到Active、Rejected Artifact被Commit等非法转移 | 拒绝转移并恢复最后合法Checkpoint |
| `STATE_INVARIANT_VIOLATION` | `passed+retry`、`completed+failure`、Root关闭但义务开放等非法组合 | 只做状态对账，不做数学Replan |
| `STALE_FACT_REUSED` | 上下文装配读入Revoked/Superseded Fact或历史Artifact | 删除陈旧Fact，只失效真实依赖者 |
| `ARTIFACT_ID_COLLISION` | 不同Plan/Attempt使用同名Artifact，ID未包含全局作用域 | 生成全局UID并重建引用 |
| `ARTIFACT_LIFECYCLE_INVALID` | Superseded仍为Current、Rejected仍为Current Verified或Revoked未更新Step | 对账Current/Superseded/Revoked指针 |
| `CURRENT_ARTIFACT_MISSING` | Required Step没有`current_verified_artifact_id`，或Final Verifier误查全部历史 | 找到当前Verified Artifact并修复指针 |
| `ROOT_CLOSURE_CONFLICT` | LLM Closure、RootGoalSpec和Final Verifier结果不一致 | 从Verified Fact DAG重新计算闭合 |
| `OBLIGATION_STATE_CONFLICT` | 根义务列表和完成计数不一致，或一个中间值错误关闭多个义务 | 根据supports/closes边重建状态 |
| `NO_PROGRESS_LOOP` | 同一State和Action重复，重复答案/方法被误算为进展 | 停止原样请求，提交或改变方法 |
| `CHECKPOINT_RESTORE_FAILED` | Checkpoint Schema陈旧、Fact/Artifact引用缺失 | 回到最后可序列化的Verified前沿 |
| `HARNESS_INVARIANT_VIOLATION` | 工具事务已经成功却没有非空原始结果或对应Artifact，或者Dispatcher结果无法绑定已登记事务 | 立即停止工具流水线并恢复最后合法Checkpoint，不继续让Agent推理 |

## 11. 最终答案错误 `finalization_error`

| 错误码 | 含义与常见原因 | 默认处理 |
|---|---|---|
| `REROUTE_REQUIRED` | 当前Route无法产生所需答案类型或缺少能力 | 仅在开放义务和预算确实需要时Reroute |
| `FINALIZATION_REJECTED` | 最终结构、证据引用或根义务覆盖检查失败 | 返回具体失败对象，只修最终提交 |
| `ANSWER_FORMATTING_FAILED` | Formatter输出为空、Part Marker损坏或改写数学内容 | 丢弃Formatter，使用原始Verified Artifact |
| `INTEGRATION_FAILED` | 多部分ID、顺序不一致或某一部分无Current Artifact | 只从Required Current Verified Artifacts集成 |
| `INVALID_FINAL_ANSWER` | 最终响应为空、UNKNOWN或不符合答案Schema | 若策略允许，提交最佳Verified成果并记录主因 |
| `PARTIAL_ANSWER` | 最终只输出多问中的一部分，常因Compiler只读取最新Artifact | 重新编译全部Required Verified Parts |
| `OBLIGATION_MISSING` | 必要证明方向、边界、构造或子问题仍未闭合 | 只继续缺失义务 |
| `EVIDENCE_REFERENCE_ERROR` | 将`artifact_id`写进`tool_ids`，或证据命名空间错误 | 只修引用字段，不重新解数学题 |
| `FINAL_SUBMISSION_ERROR` | `submit_answer`结构校验失败、反馈未返回或相同提交循环 | 返回字段错误并修复一次 |
| `CORRECT_BUT_NOT_FINALIZED` | 事后发现数学答案正确，但格式、引用、状态或循环导致未输出 | 修Finalization链并加入回归集 |
| `FINAL_VERIFICATION_FAILED` | 当前最终答案的具体Artifact未验证或内容不完整 | 返回`artifact_id/step_id`并只修对应对象 |

## 12. 预算错误 `budget_exhausted`

| 错误码 | 含义与常见原因 | 默认处理 |
|---|---|---|
| `BUDGET_EXHAUSTED` | 未细分的请求、Token、时间或图递归预算耗尽 | 提交最佳Verified成果并写明原因 |
| `STEP_TOOL_BUDGET_EXHAUSTED` | 当前Step工具调用耗尽；常因重复等价工具且无新证据 | 停止工具，使用现有证据或Refine Step |
| `REASONING_BUDGET_EXHAUSTED` | 推理轮数耗尽；协议错误误计轮数或无进展累积 | 提交可信成果或返回带原因UNKNOWN |
| `REPLAN_BUDGET_EXHAUSTED` | Replan次数耗尽；重复相同计划或基础设施错误误耗预算 | 恢复Best Accepted Plan并结束 |
| `FALLBACK_BUDGET_EXHAUSTED` | Fallback次数耗尽；可恢复错误误触发Fallback或路线重复 | 停止Fallback并提交Verified成果 |

## 错误放大链记录示例

一次运行可以出现多个错误，但只能有一个主因：

```text
primary:
  RESPONSE_TRUNCATED

secondary:
  PROTOCOL_PARSE_ERROR
  INVALID_ACTION
  NO_PROGRESS_LOOP
  REASONING_BUDGET_EXHAUSTED
  INVALID_FINAL_ANSWER
```

主因应选择最早且足以解释后续失败的事件，而不是最后出现的 `INVALID_FINAL_ANSWER`。这样团队才能把问题分配给真正负责的模块。
