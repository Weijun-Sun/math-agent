# 采纳规则 route_mismatch 效果重测报告

## 结论：route_mismatch 12 → 6

在 `agent_core/router_taxonomy.py` 采纳两条候选规则（`route_discrete_math_general_001`
、`route_operations_research_general_002`）并向 `discrete_math` / `operations_research`
的 `patterns` 追加关键词后，以 `classify_subject` 作为确定性代理复测 16 道探针题：

| 阶段 | mismatch 数量 | 涉及题号 |
| --- | --- | --- |
| 采纳前（历史基线 `probe_route_mismatches.jsonl`） | 12 | 210/211/213/215/216/217/218/219/221/222/223/225 |
| 采纳后（本次重测 `probe_route_mismatch_after.jsonl`） | 6 | 210/211/213/215/222/225 |

本次采纳**修复 6 道**：216/217/218/219 → `discrete_math`（渐近/正则语言/DFA/树/Cayley），
221/223 → `operations_research`（EOQ/makespan）。这些题不再出现在 mismatch 中。

## 现存 6 条残余及根因类别

### 探针 210（偏微分方程）→ 实际 `ordinary_differential_equations`

- 期望：`partial_differential_equations`　实际：`ordinary_differential_equations`
- 根因：PDE/ODE 关键词重叠：'偏微分方程' 含 '微分方程' 命中 ODE 模式，ODE 打分(14)略高于 PDE(13)，路由到 ordinary_differential_equations。

### 探针 211（常微分方程）→ 实际 `abstract_algebra`

- 期望：`ordinary_differential_equations`　实际：`abstract_algebra`
- 根因：FA 缺模式：'正则摄动法/零阶近似' 无对应关键词，'方程' 命中 abstract_algebra 的多项式模式，路由到 abstract_algebra。

### 探针 213（泛函分析）→ 实际 `abstract_algebra`

- 期望：`functional_analysis`　实际：`abstract_algebra`
- 根因：FA 缺模式：'Heine-Borel/紧/闭区间' 无对应关键词，'方程' 误命中 abstract_algebra，路由到 abstract_algebra。

### 探针 215（测度积分）→ 实际 `general`

- 期望：`calculus`　实际：`general`
- 根因：general→无模式：'勒贝格测度' 无对应大类关键词（测度积分未建模），路由到 general。

### 探针 222（运筹学）→ 实际 `calculus`

- 期望：`operations_research`　实际：`calculus`
- 根因：calculus 抢 OR：'max z=... 约束 x+y<=...' 中 'max' 命中 calculus 导数/极值模式，打分高于 operations_research，路由到 calculus。需单独候选规则闭环。

### 探针 225（高等代数）→ 实际 `abstract_algebra`

- 期望：`general`　实际：`abstract_algebra`
- 根因：general→abstract_algebra '域' 误命中：'实数域上的向量空间/维数' 中 '域' 命中 abstract_algebra 模式，路由到 abstract_algebra。

## 闭环提示

- **探针 222（整数规划 → calculus）** 属于 `calculus` 的 `max` 极值关键词抢占 `operations_research`
  的典型冲突，需**单独候选规则闭环**（建议为 operations_research 增补 '整数规划|integer programming|
  线性规划|max z' 等高优先级模式，或下调 calculus `max` 在 OR 语境的权重），不在本次采纳 scope 内。
- 其余 5 条（210/211/213/215/225）根因分别为 PDE/ODE 关键词重叠、FA 缺模式、general 无模式、
  '域' 误命中，均属分类体系覆盖盲区，建议后续作为新候选规则分别立项，与本次采纳解耦。
- 本次采纳为**纯数据扩充**（仅在两个 SubjectSpec 追加 pattern 字符串），未改函数逻辑、未改候选规则状态，
  已通过 `tests/test_router_taxonomy_rules.py` 的冲突回归断言确认：**新增关键词未劫持任何其它大类的题**。

## 度量方法

- 代理函数：`router_taxonomy.classify_subject(text)`（正则关键词打分，general 基准分 0）。
- 期望：`normalize_problem_type(item['subject'])`（中文标签 → 英文 subject）。
- 判定：`expected != actual` 记为 mismatch。避免重复烧 16 次 LLM。
- 复现：`pytest tests/test_router_taxonomy_rules.py::TestRouteMismatchAfterAdoption`