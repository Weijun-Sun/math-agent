# Probe 225 采纳报告 — route_mismatch 5→4

## 摘要

本轮修复 probe 225（实数域上的向量空间 R^3 的维数）的路由误命中问题。
工程师将 `abstract_algebra` 的 `SubjectSpec.patterns`（L390）里的裸"域"
收紧为"域论"，使题面"实数域"不再被 abstract_algebra 在 subject 层误命中。

- **上一轮**（`probe_route_mismatch_after_222.jsonl`）：5 条 mismatch（210/211/213/215/225）
- **本轮**（`probe_route_mismatch_after_225.jsonl`）：4 条 mismatch（210/211/213/215）
- **变化**：225 已修复并移出 mismatch，无新增回归

## 修复详情

### Probe 225

- **题面**：实数域上的向量空间 R^3 的维数（即任意一组基所含向量的个数）是多少？
- **subject 标签**：高等代数 → `normalize_problem_type` → `general`（即 expected=general）
- **修复前**：题面"实数域"被 abstract_algebra 的裸"域"在 subject 层误命中 →
  abstract_algebra 得分 > 0 → 路由到 abstract_algebra（actual=abstract_algebra）→ mismatch
- **修复后**：裸"域"收紧为"域论"后，题面不含"域论" → subject 层全 0 分 →
  走 subfield 回退 → `classify_subfield` 返回 `general` → 落到 `general`（=expected）→ mismatch 消除
- **改动文件**：`agent_core/router_taxonomy.py` L390，仅 `域` → `域论`

### 回归确认

对其余 15 道探针（210-224）逐一比对，路由结果与上一轮基线逐字一致，无新增回归：
- 211/213 仍为 abstract_algebra（subfield 回退路径不受影响）
- 216/217/218/219 仍为 discrete_math
- 221/222/223 仍为 operations_research
- 212/214/220/224 仍为各自正确大类

## 残余 4 条 mismatch

以下 4 条 mismatch 不在本次 scope 内，仍待各自候选规则闭环：

| Probe | Subject 标签 | Expected | Actual | 根因 |
|-------|-------------|----------|--------|------|
| 210 | 偏微分方程 | partial_differential_equations | ordinary_differential_equations | PDE/ODE 关键词重叠：题面"偏微分方程"同时命中 ODE 的"微分方程"模式，ODE 得分高于 PDE |
| 211 | 常微分方程 | ordinary_differential_equations | abstract_algebra | functional_analysis 缺模式：题面含"方程"但无 ODE subject 级精确词（仅"常微分"），subject 层全 0 分走 subfield 回退，被 abstract_algebra 的"环|理想"等宽泛词误命中 |
| 213 | 泛函分析 | functional_analysis | abstract_algebra | functional_analysis 缺模式：题面"Heine-Borel 定理""紧"无 FA subject 级关键词，subject 层全 0 分走 subfield 回退，被 abstract_algebra 误命中 |
| 215 | 测度积分 | calculus | general | general 无模式：题面"勒贝格测度"不命中任何 subject 模式（calculus 的"积分"也不在题面中），subject 层全 0 分走 subfield 回退仍返回 general |

### 修复路径建议

- **210**：需为 PDE 补充更精确的 subject 级关键词（如"偏微分方程"精确组合词），使其得分高于 ODE
- **211/213**：需为 functional_analysis 补充 subject 级模式（如"紧致""Heine-Borel""压缩映射"等），使其在 subject 层直接命中而非依赖 subfield 回退
- **215**：需为 calculus 或新建 measure_theory subject 补充"勒贝格测度""Lebesgue"等关键词

## 测试更新

`tests/test_router_taxonomy_rules.py` 已同步更新：
- `TestResidualRouteSnapshot`：移除 `(225, "abstract_algebra")` 残余快照断言
- `TestAdoptedRulePositive`：新增 `(225, "general")` 正向断言（含根因注释）
- `EXPECTED_RESIDUAL_IDS`：`{210, 211, 213, 215, 225}` → `{210, 211, 213, 215}`
- `test_mismatch_drops_to_five` → `test_mismatch_drops_to_four`，断言 `len == 4` + `225 not in mismatched`
- 模块/类 docstring 同步修正（5→4、目标探针数 7→8）

全量测试套件（193 条）通过，无回归。

## 数据文件

- 度量结果：`data/knowledge/probe_route_mismatch_after_225.jsonl`（16 条，含 mismatch 标志）
- 上一轮：`data/knowledge/probe_route_mismatch_after_222.jsonl`（5 条 mismatch）
