# Problem Pipeline 产品需求文档（PRD）

## 一、项目信息

| 项 | 内容 |
| --- | --- |
| Language | 简体中文 |
| Programming Language | Python 3.10+（与现有仓库一致，纯标准库 + 复用 agent_core/tools 依赖） |
| Project Name | `problem_pipeline` |
| 原始需求复述 | 为 Challenge-Cup-2026 数学推理智能体评测系统新增一个**独立离线题目研发工具**，围绕题库、运行结果和 trace 工作：题目采集 → 清洗去重分类 → 调用当前系统批量解题 → 对照标准答案识别错误 → 聚类相似错误 → 总结候选规则 → 检索类比题和历史方案。该工具不接入正式评测的 `ReasoningAgent.solve()`，而是离线分析现有 `outputs/` 产物和 `trace`，输出错题归因、候选规则建议和类比案例，**绝不自动修改** `router_taxonomy.py` / `rule_solvers.py` 等生产代码。 |

---

## 二、产品定义

### 2.1 产品目标

本工具定位为**离线研发辅助工具**，解决"系统解错了为什么错、错在哪、怎么改进"的闭环问题。

1. **把粗粒度归因升级为可定位的细粒度归因**：现有 `build_ledger.py` 的 `infer_failure_type()` 只给出 5 类粗归因（missing_output / runtime_error / rule_error / route_or_subject_mismatch / answer_mismatch / model_or_verify_error），无法直接指出"是路由错了、规则没触发、还是答案抽取错了"。本工具在此基础上细分为 12 类，每类标注错误阶段（failure_stage）和证据（evidence），让开发者能直接定位到 `agent_core` 的具体模块。

2. **把零散错题沉淀为可复用的改进建议**：现有 `eval_sample.py` / `build_ledger.py` 只产出逐题账本和汇总报告，错题看完即丢。本工具通过"聚类 → 总结 → 找反例 → 回归测试"流程，把高频相似错误归纳成带证据、反例和置信度的**候选规则**，供人工评审后采纳，形成持续改进的知识沉淀（`data/knowledge/`）。

3. **建立错误与历史案例的类比检索能力**：当前无任何"这道错题历史上有没有类似的、当时怎么修的"检索能力。本工具用题目/错误双指纹实现轻量类比检索，第一版不依赖向量库，返回成功和失败案例及历史修复方案，降低同类问题重复排查成本。

**与现有 `build_ledger` / `eval_sample` 的关系**：本工具**复用而非替代**它们——采集复用 `eval_sample.load_jsonl` / `load_output`；答案校验复用 `answer_check.answers_match`（含 SymPy 等价判断 `sympy_equivalent`）；trace 解析复用 `build_ledger.trace_events` / `trace_content` / `trace_contents_prefix`；粗归因复用 `build_ledger.infer_failure_type` 作为第一层过滤，再在其基础上做细粒度细分。本工具不修改这些文件，只 import 调用。

### 2.2 用户故事

- **US-1（analyze 命令）**：作为智能体开发者，我想对一批已跑过 `main.py` 的题目做离线错误分析，自动把每道错题归因到 12 种细粒度错误类型之一并附上 trace 证据，这样我就能快速知道这批错题主要卡在路由、规则、抽取还是推理环节，而不必逐条翻 trace。

- **US-2（mine-rules 命令）**：作为智能体开发者，我想让工具自动把相似错题聚类并总结出候选规则建议（指明要改哪个文件的哪个组件、带支持案例和反例），这样我能集中精力评审高价值改进点，而不是手动从几十道错题里找规律，且工具保证只给建议、绝不自动改我的生产代码。

- **US-3（retrieve 命令）**：作为智能体开发者，当我在排查某道新错题时，我想用题目 ID 检索历史上最相似的 3~5 道案例（含成功和失败案例及当时的修复方案），这样我能借鉴已有经验快速定位问题，而不是从零开始分析。

- **US-4（collect 命令）**：作为题库维护者，我想把外部 JSONL 题目导入并自动做内容哈希去重和字段校验，只有来源明确、答案已确认的题目才能进入正式自测集，这样保证后续错误分析的输入质量可靠。

- **US-5（report）**：作为团队负责人，我想看到一份汇总报告（错误类型分布、各 subfield 错误率、高频错误聚类、候选规则清单），这样我能据此安排下一阶段的优化优先级。

---

## 三、需求池

### P0（Must have — 核心分析链必做）

| ID | 需求 | 验收要点 |
| --- | --- | --- |
| P0-1 | **collect 最小导入**：读取外部 JSONL，按 `content_hash` 去重，校验必填字段（id/problem/answer/source），输出标准题目记录到 `data/candidates/` | 重复 hash 被剔除；缺 answer/source 的题标记 `verification_status: unverified` 且不进正式集；输出 `imported.jsonl` |
| P0-2 | **error_detector（有标准答案）**：遍历 `outputs/{idx}.json`，用 `answers_match()` 判定对错，读 trace 用 `trace_content`/`trace_contents_prefix` 提取路由/规则/验证信息，细分 12 类错误类型，输出错误记录到 `data/knowledge/error_cases.jsonl` | 能稳定区分至少 8 种错误类型；每条错误记录含 failure_stage / failure_type / evidence / confidence |
| P0-3 | **error_detector（无标准答案）**：用双求解器不一致 / 答案代回验证 / SymPy 数值符号检查 / 多次采样不一致 / verifier 约束未满足 / 历史相似题答案模式冲突 等手段标记 `suspected_error` + confidence，不混入已确认错题集 | 无标准答案的题输出 `{"status":"suspected_error","confidence":x}`，与已确认错题物理分离 |
| P0-4 | **error_cluster**：按 `subfield` → `failure_type` → 题目/错误双指纹 聚类，统计高频共同特征 | 每个聚类有 cluster_id、成员数、共同特征摘要 |
| P0-5 | **rule_miner**：对每个聚类统计高频共同特征 → 生成候选规则 → 在历史正确题上找反例 → 回归检查 → 标 `status: needs_review` | 候选规则含 rule_id/scope/trigger/proposed_action/supporting_cases/counterexamples/support/confidence/status；进入门槛见 §5.2 |
| P0-6 | **analogy（双指纹检索）**：题目指纹（subfield + 数学操作 + 表达式结构 + 目标格式 + 关键约束）+ 错误指纹（failure_stage + failure_type + route_subfield + rule_name + 报错 + 缺失知识点），按优先级排序返回 top-k 相似案例（含成功和失败） | 每个错题能找出 3~5 道类比题；结果含 similarity/shared_pattern/historical_fix |
| P0-7 | **report**：生成汇总 Markdown 报告（错误类型分布、各 subfield 错误率、高频聚类、候选规则清单） | 报告含可执行的 Next Actions |
| P0-8 | **cli**：跑通三个核心命令 `analyze` / `mine-rules` / `retrieve`（+ collect 最小版） | 见 §6 验收标准中的四条命令均可执行 |
| P0-9 | **安全约束**：候选规则只生成建议，绝不自动修改 `router_taxonomy.py` / `rule_solvers.py`；必须经人工确认 + 回归测试 | 代码中无对生产文件的写操作；候选规则 status 均为 needs_review |

### P1（Should have — 增强）

| ID | 需求 | 说明 |
| --- | --- | --- |
| P1-1 | 置信度校准：错误归因的 confidence 基于证据强度（trace 步骤数、匹配关键词数、反例数）动态计算 | 降低误归因 |
| P1-2 | 候选规则的回归测试 hook：提供 dry-run 接口，在不改生产代码的前提下模拟"如果加这条规则会怎样" | 人工确认前先看模拟效果 |
| P1-3 | 聚类可解释性：每个聚类输出可读的共同特征描述（自然语言摘要） | 便于人工评审 |
| P1-4 | report 支持按 subfield / failure_type / 时间窗 过滤 | 灵活查看 |
| P1-5 | analogy 返回结果的去重和多样性保证（避免返回 5 道几乎相同的题） | 提升检索价值 |

### P2（Nice to have — 后续）

| ID | 需求 | 说明 |
| --- | --- | --- |
| P2-1 | embedding 向量检索：在双指纹基础上叠加语义向量，提升类比召回 | 第一版明确不上向量库 |
| P2-2 | 多源采集：支持 CSV / API / 网页爬取 | 第一版仅做 JSONL |
| P2-3 | 候选规则自动 PR 生成（仍需人工 review merge） | 降低手工改造成本 |
| P2-4 | Web 仪表盘可视化错误趋势 | 离线工具暂不需要 |

---

## 四、数据结构规范

### 4.1 题目记录（ProblemRecord）

```json
{
  "id": "source:12345",
  "problem": "题目文本",
  "answer": "标准答案",
  "subject": "linear_algebra",
  "subfield": "eigen_diagonalization",
  "difficulty": "medium",
  "tags": ["matrix", "eigenvalue"],
  "source": {
    "name": "...",
    "url": "",
    "license": "",
    "collected_at": "2026-07-18"
  },
  "content_hash": "...",
  "verification_status": "verified"
}
```

**校验规则**：
- `id` 格式 `{source}:{原编号}`，全局唯一
- `content_hash` = 题目文本（归一化后）的哈希，用于去重
- `verification_status`：`verified`（答案已确认，可进正式自测集）/ `unverified`（答案缺失或来源不明，仅进 candidates）
- 来源不明或答案未确认的题**不能**进正式自测集（`data/verified/`）

### 4.2 错误记录（ErrorCase）

```json
{
  "problem_id": "source:12345",
  "expected": "2",
  "prediction": "4",
  "subject": "linear_algebra",
  "subfield": "eigen_diagonalization",
  "route_subject": "linear_algebra",
  "route_subfield": "determinant_matrix_ops",
  "rule_name": "",
  "failure_stage": "route",
  "failure_type": "subfield_error",
  "failure_reason": "题目询问特征值，但路由到了普通矩阵运算",
  "evidence": {
    "trace_steps": ["extract_agent", "meta_route"],
    "matched_keywords": ["矩阵"],
    "missing_keywords": ["特征值"]
  },
  "confidence": 0.96
}
```

**字段说明**：
- `failure_stage`：错误发生的阶段，枚举 `data / route / rule / model / verify / extract / format / runtime`
- `failure_type`：细粒度错误类型，枚举见 §5
- `evidence`：支撑归因的 trace 证据，从 `trace_content(trace, step)` 提取
- `confidence`：归因置信度 0~1

### 4.3 候选规则（RuleCandidate）

```json
{
  "rule_id": "eigenvalue_route_001",
  "scope": "eigen_diagonalization",
  "failure_type": "subfield_error",
  "trigger": "题目同时出现矩阵和特征值时优先进入 eigen_diagonalization",
  "proposed_action": {
    "target_file": "agent_core/router_taxonomy.py",
    "target_component": "SubfieldSpec.patterns"
  },
  "supporting_cases": [101, 117, 209],
  "counterexamples": [305],
  "support": 3,
  "confidence": 0.88,
  "status": "needs_review"
}
```

**约束**：
- 候选规则**只生成建议**，不能自动改生产代码
- `status` 固定为 `needs_review`，必须经人工确认 + 回归测试后才可采纳
- `proposed_action` 指明要修改的文件和组件，但不执行修改

---

## 五、错误类型枚举与判定条件

### 5.1 错误类型枚举（12 类确认错误 + 1 类疑似错误）

错误归因分两层。**第一层**复用 `build_ledger.infer_failure_type()` 做粗过滤（missing_output / runtime_error / rule_error / route_or_subject_mismatch / answer_mismatch / model_or_verify_error），**第二层**结合 trace 内容细分为以下类型。判定依据来自 `trace_content(trace, step)` 提取的字段（`meta_route` / `extract_agent` / `rule_solver` / `select_final_response` / `finalize`）和 `trace_contents_prefix(trace, "verifier_call_")` / `"policy_call_"`。

| # | failure_type | failure_stage | 判定条件（基于 trace + output） |
| --- | --- | --- | --- |
| 1 | `data_error` | data | 标准答案缺失（`item.answer` 为空/None）、题目文本为空、或 `verification_status != verified`。对应 `eval_sample` 的 `skipped_no_answer`。 |
| 2 | `route_error` | route | `meta_route.subject` 与题目标注 `subject` 不一致（大类路由错误）。对应粗归因 `route_or_subject_mismatch` 的大类层面。 |
| 3 | `subfield_error` | route | `meta_route.subject` 正确但 `meta_route.subfield` 与标注 subfield 不一致（子领域路由错误，如特征值题路由到 `determinant_matrix_ops`）。 |
| 4 | `rule_missing` | rule | 路由 subfield 正确但 `meta_route.rule_priority` 为空，或 `RULE_CATALOG` 不含该 subfield 期望规则，导致只能走 LLM。 |
| 5 | `rule_not_triggered` | rule | `rule_priority` 非空且 subfield 正确，但 trace 中无 `rule_solver` step（`rule_hit=False`），规则因 pattern/条件不匹配未被触发。 |
| 6 | `rule_error` | rule | trace 有 `rule_solver` step（规则被触发）但 `answers_match()` 判定 `gold_match=False`，规则给出错误答案。对应粗归因 `rule_error`。 |
| 7 | `parse_error` | model | `extract_agent` content 的 `problem_type` 含 `unknown`/为空，或 `structured_result` 标记解析失败，导致规则/工具无法求解。 |
| 8 | `model_reasoning_error` | model | 非规则路径（无 `rule_solver`），`policy_call_*` 候选已生成但 `select_final_response` 选出的答案 `answers_match` 失败，且非抽取/格式/验证问题——LLM 推理本身出错。 |
| 9 | `verify_error` | verify | `verifier_call_*` 的 verdict 与实际答案正确性矛盾（错误候选被 verifier 放行 / 正确候选被否决），或 verifier_issue_count > 0 但仍选了错答案。 |
| 10 | `extract_error` | extract | `final_response` 中含正确答案（启发式/人工复核），但 `answers_match().extracted_answer` 抽取错误，`match_type` 非 none。 |
| 11 | `format_error` | format | 答案数值等价但表示格式不匹配（如 `1/2` vs `0.5`、`[0,1]` vs `(0,1)`），`answers_match().match_type` 为 `text_mismatch` 但 SymPy 可判等价，或仅格式差异。 |
| 12 | `runtime_error` | runtime | `output.status == "error"`，output 含 `error.type` / `error.message`。对应粗归因 `runtime_error`。 |

| # | failure_type | failure_stage | 判定条件（无标准答案场景） |
| --- | --- | --- | --- |
| 13 | `suspected_error` | — | **无标准答案时专用**。不能断言"解错"，只标记疑似 + confidence。可用手段：两求解器结果不一致 / 答案代回原题验证失败 / SymPy 数值符号检查不一致 / 多次采样不一致 / verifier 指出约束未满足 / 与历史高置信相似题答案模式冲突。输出 `{"status":"suspected_error","confidence":0.67}`，**不混入**已确认错题集（物理分离存储）。 |

### 5.2 候选规则进入开发的门槛

候选规则必须同时满足以下条件，否则不生成：
1. 至少 **3 个独立错题**支持（`support >= 3`）
2. 有**明确可检测的触发条件**（trigger 可程序化判定）
3. 能**指出要修改的组件**（proposed_action.target_file + target_component）
4. 在历史正确题上**无明显回归**（counterexamples 为空或可解释）
5. **不是针对某题的常数硬编码**（需是可泛化的模式）

---

## 六、验收标准（第一版 MVP）

- [ ] 能导入和校验 JSONL（collect 命令）
- [ ] 能按 `content_hash` 去重
- [ ] 能读取当前系统输出（`outputs/{idx}.json`）和 trace
- [ ] 能稳定区分**至少 8 种**错误类型（目标 12 种全覆盖）
- [ ] 能按 `subfield` + `failure_type` 聚类
- [ ] 能为每个错题找出 **3~5 道**类比题
- [ ] 能输出带证据、反例和置信度的候选规则
- [ ] **不自动修改** `router_taxonomy.py` 或 `rule_solvers.py`

### CLI 命令（第一版四命令）

```bash
# 最小导入
python -m tools.problem_pipeline collect --input problems.jsonl --output data/candidates/imported.jsonl

# 核心分析链：识别错误
python -m tools.problem_pipeline analyze --problems data/verified/dev.jsonl --outputs outputs/dev --errors data/knowledge/error_cases.jsonl

# 规则挖掘：聚类 + 总结候选规则
python -m tools.problem_pipeline mine-rules --errors data/knowledge/error_cases.jsonl --output data/knowledge/rule_candidates.jsonl

# 类比检索
python -m tools.problem_pipeline retrieve --problem-id 301 --top-k 5
```

---

## 七、复用接口清单（已确认）

以下接口**直接 import 复用，不修改原文件**：

| 来源 | 接口 | 用途 |
| --- | --- | --- |
| `tools.evaluation.eval_sample` | `load_jsonl(path)` | 加载题目 JSONL（自动补 idx） |
| `tools.evaluation.eval_sample` | `load_output(output_dir, idx)` | 加载 `{idx}.json` 输出 |
| `agent_core.answer_check` | `answers_match(prediction, gold, tolerance, options)` | 答案校验，返回 `AnswerCheckResult(gold_match, extracted_answer, normalized_prediction, normalized_gold, match_type, failure_type)`，含 SymPy 等价判断 |
| `agent_core.answer_check` | `extract_answer(raw_output)` | 从 final_response 抽取答案 |
| `tools.evaluation.build_ledger` | `trace_events(output)` | 从 output 提取 trace 列表 |
| `tools.evaluation.build_ledger` | `trace_content(trace, step)` | 取指定 step 的 content dict |
| `tools.evaluation.build_ledger` | `trace_contents_prefix(trace, prefix)` | 取 `policy_call_*` / `verifier_call_*` 等前缀匹配的 content |
| `tools.evaluation.build_ledger` | `infer_failure_type(row)` | 粗粒度 5 类归因（第一层过滤） |
| `agent_core.rule_solvers` | `RULE_CATALOG`, `rule_priority_for_subject(subject)` | 判断规则是否存在/缺失 |
| `agent_core.router_taxonomy` | `SUBFIELD_SPECS`, `SubfieldSpec` | 校验 subfield 合法性、查 patterns/methods |

**trace step 枚举**（来自 `user_agent.py`，error_detector 据此提取证据）：
`extract_agent` / `meta_route` / `route_agent` / `rule_agent` / `rule_solver` / `policy_call_{round}_{sample}` / `verifier_call_{cand}_{vote}` / `select_final_response` / `verification_failed` / `route_adjust` / `finalize`

---

## 八、待确认问题（需 team-lead 拍板）

1. **题目指纹的"数学操作"和"表达式结构"如何提取？** 准 PRD 列了"求导/积分/特征值/同余""矩阵/多项式/分式/方程组"等枚举，但未定义提取算法。建议：第一版用关键词正则 + `extract_agent` 的 `problem_type` / `possible_methods` 字段组合判定，不引入额外 NLP。是否认可？

2. **无标准答案时的"双求解器"指什么？** 当前系统只有 `rule_solvers.solve_by_rules`（确定性）和 LLM 策略两条路径。suspected_error 的"两求解器结果不一致"是否就指"规则求解结果 vs LLM 候选不一致"？还是需要额外跑第二个独立求解器（如纯 SymPy）？建议第一版用前者（规则 vs LLM），避免新增求解依赖。

3. **`data/` 目录下 `candidates/` / `verified/` / `knowledge/` 的分工是否最终确定？** collect 输出到 `candidates/`，人工确认后移到 `verified/`，analyze 读 `verified/`，knowledge 存 `error_cases.jsonl` / `rule_candidates.jsonl`。请确认这个数据流。

4. **历史正确题库从哪来？** rule_miner 找反例需要"历史正确题"。第一版是否直接用 `build_ledger` 产出中 `status==correct` 的题作为反例池？还是需要单独维护一个 verified-correct 集？

5. **confidence 的计算公式是否需要在 PRD 阶段定死？** 建议 P0 阶段用简单启发式（证据步骤数 / 关键词匹配数 / 反例数加权），P1 再做校准。是否同意先不定死公式、留给实现阶段？
